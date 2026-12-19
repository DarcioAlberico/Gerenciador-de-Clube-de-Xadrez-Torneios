"""Financeiro — controlador (B-6): lê o banco e fala com ``FinanceService``/``ExportService``. Sem Tk.

O que **não** está aqui: confirmar exclusão, escolher arquivo, mostrar toast.
O controlador responde e executa; quem pergunta "tem certeza?" é a view.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.services.constants import AppError

from ...i18n import t
from .state import (
    PaymentForm,
    PlanForm,
    SponsorForm,
    TransactionForm,
    payment_matches,
    payment_row,
    payment_tags,
    plan_row,
    sponsor_row,
    transaction_row,
)


class FinanceController:
    def __init__(self, db: Any, finance_service: Any, export_service: Any) -> None:
        self.db = db
        self.finance_service = finance_service
        self.export_service = export_service

    # ---- Exigências ------------------------------------------------------- #

    @staticmethod
    def _require(item_id: int | None, message: str) -> int:
        if not item_id:
            raise AppError(message)
        return int(item_id)

    def require_plan(self, plan_id: int | None) -> int:
        return self._require(plan_id, t("finance.error.select_plan"))

    def require_payment(self, payment_id: int | None) -> int:
        return self._require(payment_id, t("finance.error.select_payment"))

    def require_transaction(self, transaction_id: int | None) -> int:
        return self._require(transaction_id, t("finance.error.select_transaction"))

    def require_sponsor(self, sponsor_id: int | None) -> int:
        return self._require(sponsor_id, t("finance.error.select_sponsor"))

    # ---- Mensalidades e planos -------------------------------------------- #

    def members(self) -> list[dict[str, Any]]:
        return list(self.db.list_members(active_only=False))

    def active_plans(self) -> list[dict[str, Any]]:
        return list(self.db.list_membership_plans(active_only=True))

    def plan_rows(self) -> list[tuple[Any, ...]]:
        return [plan_row(plan) for plan in self.db.list_membership_plans(active_only=False)]

    def payment_rows(
        self, query: str, start_date: str, end_date: str, status: str | None
    ) -> list[tuple[tuple[Any, ...], tuple[str, ...]]]:
        """Linhas da tabela de lançamentos com as marcas (``late``)."""
        return [
            (payment_row(payment), payment_tags(payment))
            for payment in self.finance_service.payments_report(start_date, end_date)
            if payment_matches(payment, query, status)
        ]

    def summary(self, start_date: str, end_date: str) -> dict[str, Any]:
        return dict(self.finance_service.finance_summary(start_date, end_date))

    def plan(self, plan_id: int) -> dict[str, Any] | None:
        return self.db.get_membership_plan(plan_id)

    def payment(self, payment_id: int) -> dict[str, Any] | None:
        return self.db.get_payment(payment_id)

    def save_plan(self, form: PlanForm, plan_id: int | None) -> int:
        return int(self.finance_service.save_plan(form.payload(), plan_id))

    def toggle_plan(self, plan_id: int | None) -> int:
        alvo = self.require_plan(plan_id)
        self.finance_service.toggle_plan_active(alvo)
        return alvo

    def save_payment(self, form: PaymentForm, payment_id: int | None) -> int:
        return int(self.finance_service.save_payment(form.payload(), payment_id))

    def mark_paid(self, payment_id: int | None, payment_date: str, method: str) -> int:
        alvo = self.require_payment(payment_id)
        self.finance_service.mark_payment_paid(alvo, payment_date, method)
        return alvo

    def recurring_plan(self, chosen_plan_id: int | None, selected_plan_id: int | None) -> int:
        plan_id = chosen_plan_id or selected_plan_id
        if not plan_id:
            raise AppError(t("finance.error.select_plan_recurring"))
        return int(plan_id)

    def generate_recurring(self, plan_id: int, reference_period: str, due_date: str) -> dict[str, Any]:
        return dict(
            self.finance_service.generate_recurring_payments(plan_id, reference_period.strip(), due_date.strip())
        )

    def export_receipt(self, payment_id: int, path: Path) -> Any:
        return self.export_service.export_payment_receipt(payment_id, path)

    # ---- Fluxo de caixa --------------------------------------------------- #

    def transaction_rows(self) -> list[tuple[Any, ...]]:
        return [transaction_row(item) for item in self.finance_service.list_transactions()]

    def transaction(self, transaction_id: int) -> dict[str, Any] | None:
        return self.db.get_financial_transaction(transaction_id)

    def save_transaction(self, form: TransactionForm, transaction_id: int | None) -> int:
        return int(self.finance_service.save_transaction(form.payload(), transaction_id))

    def delete_transaction(self, transaction_id: int) -> None:
        self.finance_service.delete_transaction(transaction_id)

    # ---- Patrocínios ------------------------------------------------------ #

    def sponsor_rows(self) -> list[tuple[Any, ...]]:
        return [sponsor_row(item) for item in self.finance_service.list_sponsors()]

    def sponsor(self, sponsor_id: int) -> dict[str, Any] | None:
        return self.db.get_sponsor(sponsor_id)

    def save_sponsor(self, form: SponsorForm, sponsor_id: int | None) -> int:
        return int(self.finance_service.save_sponsor(form.payload(), sponsor_id))

    def delete_sponsor(self, sponsor_id: int) -> None:
        self.finance_service.delete_sponsor(sponsor_id)
