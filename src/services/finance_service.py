from __future__ import annotations
import csv
import html
import json
import logging
import math
import secrets
import shutil
import sqlite3
import unicodedata
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Mapping, TYPE_CHECKING

from src.domain.dates import Data, is_iso_date, parse_date
from src.domain.reference_period import normalize_reference_period
from src.core.database import BASE_DIR, DEFAULT_CERTIFICATE_TEMPLATES, Database
from src.services.constants import *
from src.services.numeric_fields import money_field
from src.services.permissions import requires
from src.services.records import save_record, toggle_active

if TYPE_CHECKING:
    from src.services.club_service import ClubService
    from src.services.member_service import MemberService, GuardianService
    from src.services.tournament_service import TournamentService, RefereeService, TeamService
    from src.services.pairing_service import PairingService
    from src.services.finance_service import FinanceService
    from src.services.event_service import EventService, CalendarService
    from src.services.education_service import TrainingService, ExerciseService, LibraryService, LearningLevelService
    from src.services.inventory_service import InventoryService
    from src.services.security_service import SecurityService
    from src.services.export_service import ExportService, ImportService, CertificateService
    from src.services.rating_service import OfficialRatingService, InternalRatingService
    from src.services.dashboard_service import DashboardService, CommunicationService

logger = logging.getLogger(__name__)

class FinanceService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @requires("finance_write")
    def save_plan(self, data: dict[str, Any], plan_id: int | None = None) -> int:
        payload = self._validated_plan_payload(data)
        return save_record(
            payload, plan_id,
            get=self.db.get_membership_plan, create=self.db.create_membership_plan, update=self.db.update_membership_plan,
            not_found="Plano não encontrado.", label="plan",
        )

    @requires("finance_write")
    def toggle_plan_active(self, plan_id: int) -> int:
        return toggle_active(
            plan_id, get=self.db.get_membership_plan, set_active=self.db.set_membership_plan_active,
            not_found="Plano não encontrado.", label="plan",
        )

    @requires("finance_write")
    def save_payment(self, data: dict[str, Any], payment_id: int | None = None) -> int:
        payload = self._validated_payment_payload(data)
        if payment_id and self._is_reversal(self.db.get_payment(payment_id), payload):
            payload["payment_date"] = ""
        return save_record(
            payload, payment_id,
            get=self.db.get_payment, create=self.db.create_payment, update=self.db.update_payment,
            not_found="Pagamento não encontrado.", label="payment",
        )

    @staticmethod
    def _is_reversal(saved: dict[str, Any] | None, payload: dict[str, Any]) -> bool:
        """Pago que volta a dever com a mesma data: ela era do pagamento desfeito, e pagar de novo a repetiria."""
        return bool(
            saved
            and saved["status"] == "paid"
            and payload["status"] in {"pending", "late"}
            and payload["payment_date"] == saved["payment_date"]
        )

    def mark_payment_paid(
        self,
        payment_id: int,
        payment_date: str = "",
        method: str = "",
    ) -> None:
        payment = self.db.get_payment(payment_id)
        if not payment:
            raise AppError("Pagamento não encontrado.")
        payload = dict(payment)
        payload["status"] = "paid"
        payload["payment_date"] = payment_date.strip() or date.today().isoformat()
        if method.strip():
            payload["method"] = method
        self.save_payment(payload, payment_id)

    def generate_recurring_payments(
        self,
        plan_id: int,
        reference_period: str,
        due_date: str,
        member_ids: list[int] | None = None,
        club_id: int | None = None,
        class_id: int | None = None,
    ) -> dict[str, Any]:
        plan = self.db.get_membership_plan(int(plan_id or 0))
        if not plan:
            raise AppError("Plano não encontrado.")
        if not plan.get("active"):
            raise AppError("Selecione um plano ativo para gerar mensalidades.")

        reference = self._validated_reference_period(reference_period)
        due = due_date.strip()
        self._validate_optional_date(due, "Vencimento inválido.")
        if not due:
            raise AppError("Informe o vencimento das mensalidades.")

        members = self._members_for_recurring_payments(member_ids, club_id, class_id)
        if not members:
            raise AppError("Não há membros ativos para gerar mensalidades.")

        created_ids: list[int] = []
        skipped = 0
        amount = float(plan.get("amount") or 0.0)
        description = f"{plan['name']} - {reference}"
        for member in members:
            member_id = int(member["id"])
            if self._has_open_payment_for_reference(member_id, int(plan["id"]), reference):
                skipped += 1
                continue
            created_ids.append(
                self.save_payment(
                    {
                        "member_id": member_id,
                        "plan_id": int(plan["id"]),
                        "description": description,
                        "reference_period": reference,
                        "due_date": due,
                        "amount": amount,
                        "status": "pending",
                    }
                )
            )

        logger.info(
            "Mensalidades geradas para plano %s referencia %s: %s criadas, %s puladas",
            plan_id,
            reference,
            len(created_ids),
            skipped,
        )
        return {
            "created": len(created_ids),
            "skipped": skipped,
            "payment_ids": created_ids,
            "reference_period": reference,
            "due_date": due,
            "plan_name": str(plan.get("name") or ""),
        }

    def payments_report(
        self,
        start_date: str = "",
        end_date: str = "",
        member_id: int | None = None,
    ) -> list[dict[str, Any]]:
        self._validate_optional_date(start_date, "Data inicial inválida.")
        self._validate_optional_date(end_date, "Data final inválida.")
        rows = self.db.list_payments(
            start_date=start_date.strip(),
            end_date=end_date.strip(),
            member_id=member_id,
            include_canceled=False,
        )
        return [self._with_effective_status(row) for row in rows]

    def finance_summary(
        self,
        start_date: str = "",
        end_date: str = "",
    ) -> dict[str, Any]:
        payments = self.payments_report(start_date=start_date, end_date=end_date)
        transactions = self.list_transactions(start_date=start_date, end_date=end_date)
        
        summary = {
            "total_payments": len(payments),
            "paid": 0,
            "pending": 0,
            "late": 0,
            "exempt": 0,
            "paid_amount": 0.0,
            "pending_amount": 0.0,
            "late_amount": 0.0,
            "exempt_amount": 0.0,
            "total_transactions": len(transactions),
            "income_amount": 0.0,
            "expense_amount": 0.0,
            "net_balance": 0.0,
        }
        
        # 1. Process Member Payments
        for payment in payments:
            status = payment["effective_status"]
            amount = float(payment.get("amount") or 0.0)
            if status in {"paid", "pending", "late", "exempt"}:
                summary[status] += 1
                summary[f"{status}_amount"] += amount
                
        # 2. Process Financial Transactions (Fluxo de Caixa Livre)
        for tx in transactions:
            amount = float(tx.get("amount") or 0.0)
            if tx.get("type") == "income":
                summary["income_amount"] += amount
            elif tx.get("type") == "expense":
                summary["expense_amount"] += amount
                
        # 3. Calculate Consolidated Balance
        # Net = (Paid Mensalidades + Other Income) - Other Expenses
        summary["net_balance"] = round(
            summary["paid_amount"] + summary["income_amount"] - summary["expense_amount"], 2
        )
        for total in [chave for chave in summary if chave.endswith("_amount")]:
            summary[total] = round(summary[total], 2)

        return summary

    def member_financial_status(self, member_id: int) -> dict[str, Any]:
        if not self.db.get_member(member_id):
            raise AppError("Membro não encontrado.")
        payments = [
            self._with_effective_status(payment)
            for payment in self.db.list_payments(member_id=member_id, include_canceled=False)
        ]
        if not payments:
            return {"status": "none", "label": "Sem lançamentos", "open_amount": 0.0, "late_amount": 0.0}

        late_amount = sum(
            float(payment.get("amount") or 0.0)
            for payment in payments
            if payment["effective_status"] == "late"
        )
        pending_amount = sum(
            float(payment.get("amount") or 0.0)
            for payment in payments
            if payment["effective_status"] == "pending"
        )
        if late_amount:
            status = "late"
        elif pending_amount:
            status = "pending"
        elif payments and all(payment["effective_status"] == "exempt" for payment in payments):
            status = "exempt"
        else:
            status = "paid"
        return {
            "status": status,
            "label": PAYMENT_STATUSES.get(status, "Sem lançamentos"),
            "open_amount": round(pending_amount + late_amount, 2),
            "late_amount": round(late_amount, 2),
        }

    def list_transactions(self, start_date: str = "", end_date: str = "") -> list[dict[str, Any]]:
        self._validate_optional_date(start_date, "Data inicial inválida.")
        self._validate_optional_date(end_date, "Data final inválida.")
        return self.db.list_financial_transactions(start_date=start_date.strip(), end_date=end_date.strip())

    @requires("finance_write")
    def save_transaction(self, data: dict[str, Any], transaction_id: int | None = None) -> int:
        amount = self._parse_amount(data.get("amount", 0.0), "Valor inválido")
        if amount < 0:
            raise AppError("Valor da transação não pode ser negativo: o tipo já diz se entra ou sai.")
        transaction_date = str(data.get("transaction_date") or "").strip() or date.today().isoformat()
        self._validate_optional_date(transaction_date, "Data da transação inválida.")
        payload = {
            "type": data.get("type", "income"),
            "amount": amount,
            "transaction_date": transaction_date,
            "description": data.get("description", "").strip(),
            "category": data.get("category", "").strip(),
            "payment_method": data.get("payment_method", "").strip(),
            "notes": data.get("notes", "").strip()
        }
        if not payload["description"]:
            raise AppError("A descrição da transação é obrigatória.")

        if transaction_id:
            self.db.update_financial_transaction(transaction_id, **payload)
            logger.info("Transacao financeira atualizada: %s", transaction_id)
            return transaction_id
        saved_id = self.db.create_financial_transaction(**payload)
        logger.info("Transacao financeira criada: %s", saved_id)
        return saved_id

    @requires("delete_records")
    def delete_transaction(self, transaction_id: int) -> None:
        self.db.delete_financial_transaction(transaction_id)
        logger.info("Transacao financeira removida: %s", transaction_id)

    # generate_dre_report movido para report_engine.py
    @requires("finance_write")
    def save_sponsor(self, data: dict[str, Any], sponsor_id: int | None = None) -> int:
        payload = {
            "name": str(data.get("name", "")).strip(),
            "sponsor_type": str(data.get("sponsor_type", "company")).strip(),
            "contribution_amount": self._parse_amount(data.get("contribution_amount", 0.0), "Valor do patrocínio inválido"),
            "frequency": str(data.get("frequency", "monthly")).strip(),
            "benefits_notes": str(data.get("benefits_notes", "")).strip(),
        }
        if not payload["name"]:
            raise AppError("O nome do patrocinador é obrigatório.")
            
        if sponsor_id:
            self.db.update_sponsor(sponsor_id, **payload)
            logger.info("Patrocinador atualizado: %s", sponsor_id)
            return sponsor_id
        saved_id = self.db.create_sponsor(**payload)
        logger.info("Patrocinador criado: %s", saved_id)
        return saved_id

    def list_sponsors(self) -> list[dict[str, Any]]:
        return self.db.list_sponsors()

    @requires("delete_records")
    def delete_sponsor(self, sponsor_id: int) -> None:
        self.db.delete_sponsor(sponsor_id)
        logger.info("Patrocinador removido: %s", sponsor_id)

    def _members_for_recurring_payments(
        self,
        member_ids: list[int] | None,
        club_id: int | None,
        class_id: int | None,
    ) -> list[dict[str, Any]]:
        if member_ids is not None:
            members = []
            for member_id in member_ids:
                member = self.db.get_member(int(member_id))
                if not member:
                    raise AppError("Membro selecionado para mensalidade não encontrado.")
                members.append(member)
        else:
            members = self.db.list_members(active_only=True, club_id=club_id, class_id=class_id)
        billable_types = {"socio", "aluno"}
        return [
            member
            for member in members
            if str(member.get("status") or "") == "active"
            and str(member.get("member_type") or "") in billable_types
        ]

    def _has_open_payment_for_reference(self, member_id: int, plan_id: int, reference_period: str) -> bool:
        return any(
            int(payment.get("plan_id") or 0) == plan_id
            and normalize_reference_period(str(payment.get("reference_period") or "")) == reference_period
            for payment in self.db.list_payments(member_id=member_id, include_canceled=False)
        )

    @staticmethod
    def _validated_reference_period(value: str) -> str:
        reference = normalize_reference_period(value)
        parts = reference.split("-")
        if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
            raise AppError("Informe a referência no formato AAAA-MM.")
        try:
            year = int(parts[0])
            month = int(parts[1])
            date(year, month, 1)
        except ValueError as exc:
            raise AppError("Referência financeira inválida.") from exc
        return reference

    def _validated_plan_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        name = str(data.get("name", "")).strip()
        if not name:
            raise AppError("Informe o nome do plano.")
        billing_cycle = str(data.get("billing_cycle", "monthly")).strip() or "monthly"
        if billing_cycle not in BILLING_CYCLES:
            raise AppError("Ciclo de cobrança inválido.")
        amount = self._parse_amount(data.get("amount"), "Valor do plano inválido.")
        if amount < 0:
            raise AppError("Valor do plano não pode ser negativo.")
        return {
            "name": name,
            "amount": amount,
            "billing_cycle": billing_cycle,
            "active": 1 if data.get("active", 1) else 0,
            "notes": str(data.get("notes", "")),
        }

    def _validated_payment_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        try:
            member_id = int(data.get("member_id") or 0)
        except ValueError as exc:
            raise AppError("Membro do pagamento inválido.") from exc
        if not self.db.get_member(member_id):
            raise AppError("Membro do pagamento não encontrado.")

        try:
            plan_id = int(data.get("plan_id") or 0)
        except ValueError as exc:
            raise AppError("Plano do pagamento inválido.") from exc
        plan = self.db.get_membership_plan(plan_id) if plan_id else None
        if plan_id and not plan:
            raise AppError("Plano do pagamento não encontrado.")

        status = str(data.get("status", "pending")).strip() or "pending"
        if status not in PAYMENT_STATUSES:
            raise AppError("Status financeiro inválido.")

        due_date = str(data.get("due_date", "")).strip()
        payment_date = str(data.get("payment_date", "")).strip()
        self._validate_optional_date(due_date, "Vencimento inválido.")
        self._validate_optional_date(payment_date, "Data de pagamento inválida.")

        # Em branco vale o do plano; o que foi digitado vale como está, inclusive 0.
        plan_amount = float(plan.get("amount") or 0.0) if plan else 0.0
        amount = money_field(data.get("amount"), "Valor do pagamento inválido.", vazio=plan_amount)
        if amount < 0:
            raise AppError("Valor do pagamento não pode ser negativo.")

        description = str(data.get("description", "")).strip()
        if not description and plan:
            description = str(plan.get("name") or "")
        if not description:
            description = "Lançamento financeiro"

        if status == "paid" and not payment_date:
            payment_date = date.today().isoformat()

        return {
            "member_id": member_id,
            "plan_id": plan_id or None,
            "description": description,
            "reference_period": normalize_reference_period(str(data.get("reference_period", ""))),
            "due_date": due_date,
            "payment_date": payment_date,
            "amount": amount,
            "status": status,
            "method": str(data.get("method", "")),
            "notes": str(data.get("notes", "")),
        }

    @staticmethod
    def _parse_amount(value: Any, message: str) -> float:
        return money_field(value, message)

    @staticmethod
    def _validate_optional_date(value: str, message: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            return
        # Regra única de data (RGS-07); o serviço grava o texto como veio,
        # então só a forma canônica ISO passa.
        if not is_iso_date(cleaned):
            raise AppError(message)

    @classmethod
    def _with_effective_status(cls, payment: dict[str, Any]) -> dict[str, Any]:
        row = dict(payment)
        row["effective_status"] = cls._effective_payment_status(row)
        return row

    @staticmethod
    def _effective_payment_status(payment: dict[str, Any]) -> str:
        status = str(payment.get("status") or "pending")
        due_date = str(payment.get("due_date") or "").strip()
        if status == "pending" and due_date:
            vencimento = parse_date(due_date)
            if isinstance(vencimento, Data) and vencimento.valor < date.today():
                return "late"
        return status