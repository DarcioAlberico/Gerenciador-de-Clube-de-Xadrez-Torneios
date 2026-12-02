"""Financeiro — dado puro (B-6): campos, colunas, linhas, filtros e formulários das três abas.

Sem Tk, sem banco. Dinheiro sai sempre por ``format_brl`` ("R$ 1.500,00"): o
resumo usava ``f"R$ {valor:,.2f}"`` e mostrava "R$ 1,500.00", e as tabelas
mostravam o float cru ("1500.0").

Ciclos e status de pagamento são rótulos de ``constants`` (o que vai ao banco é
a chave). O tipo da transação, por outro lado, aparecia cru ("income" /
"expense"); agora ele tem rótulo de catálogo e a volta é ``transaction_type``.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from src.domain.numbers import format_brl
from src.services.constants import BILLING_CYCLES, PAYMENT_STATUSES

from ...i18n import t

DEFAULT_CYCLE = "monthly"
DEFAULT_PAYMENT_STATUS = "pending"
DEFAULT_TRANSACTION_TYPE = "income"
LATE = "late"

PAYMENT_DATE_FIELDS: frozenset[str] = frozenset({"due_date", "payment_date"})
TRANSACTION_DATE_FIELDS: frozenset[str] = frozenset({"transaction_date"})
SUMMARY_KEYS: tuple[str, ...] = ("net_balance", "paid_amount", "income_amount", "expense_amount", "late_amount")
PAYMENT_SEARCH_KEYS: tuple[str, ...] = ("member_name", "plan_name", "description", "reference_period")


# ---- Campos ---------------------------------------------------------------- #


def plan_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("name", t("finance.plan.field.name")),
        ("amount", t("finance.plan.field.amount")),
        ("notes", t("finance.plan.field.notes")),
    )


def payment_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("description", t("finance.payment.field.description")),
        ("reference_period", t("finance.payment.field.reference_period")),
        ("due_date", t("finance.payment.field.due_date")),
        ("payment_date", t("finance.payment.field.payment_date")),
        ("amount", t("finance.payment.field.amount")),
        ("method", t("finance.payment.field.method")),
        ("notes", t("finance.payment.field.notes")),
    )


def transaction_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("description", t("finance.cashflow.field.description")),
        ("amount", t("finance.cashflow.field.amount")),
        ("transaction_date", t("finance.cashflow.field.transaction_date")),
        ("category", t("finance.cashflow.field.category")),
        ("payment_method", t("finance.cashflow.field.payment_method")),
        ("notes", t("finance.cashflow.field.notes")),
    )


def sponsor_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("name", t("finance.sponsor.field.name")),
        ("sponsor_type", t("finance.sponsor.field.sponsor_type")),
        ("contribution_amount", t("finance.sponsor.field.contribution_amount")),
        ("frequency", t("finance.sponsor.field.frequency")),
        ("benefits_notes", t("finance.sponsor.field.benefits_notes")),
    )


def summary_items() -> tuple[tuple[str, str], ...]:
    return (
        ("net_balance", t("finance.summary.net_balance")),
        ("paid_amount", t("finance.summary.paid_amount")),
        ("income_amount", t("finance.summary.income_amount")),
        ("expense_amount", t("finance.summary.expense_amount")),
        ("late_amount", t("finance.summary.late_amount")),
    )


def summary_texts(summary: Mapping[str, Any]) -> dict[str, str]:
    """Os cartões do resumo, já em reais."""
    return {chave: format_brl(summary.get(chave, 0)) for chave in SUMMARY_KEYS}


# ---- Colunas --------------------------------------------------------------- #


def payment_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("finance.payment.column.id"), 55),
        ("member", t("finance.payment.column.member"), 190),
        ("description", t("finance.payment.column.description"), 180),
        ("reference", t("finance.payment.column.reference"), 80),
        ("due", t("finance.payment.column.due"), 90),
        ("paid", t("finance.payment.column.paid"), 90),
        ("amount", t("finance.payment.column.amount"), 100),
        ("status", t("finance.payment.column.status"), 90),
        ("plan", t("finance.payment.column.plan"), 130),
    )


def plan_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("finance.plan.column.id"), 55),
        ("name", t("finance.plan.column.name"), 240),
        ("amount", t("finance.plan.column.amount"), 100),
        ("cycle", t("finance.plan.column.cycle"), 120),
        ("active", t("finance.plan.column.active"), 70),
        ("payments", t("finance.plan.column.payments"), 70),
    )


def transaction_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("finance.cashflow.column.id"), 55),
        ("date", t("finance.cashflow.column.date"), 90),
        ("type", t("finance.cashflow.column.type"), 80),
        ("description", t("finance.cashflow.column.description"), 250),
        ("category", t("finance.cashflow.column.category"), 120),
        ("amount", t("finance.cashflow.column.amount"), 100),
        ("method", t("finance.cashflow.column.method"), 100),
    )


def sponsor_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("finance.sponsor.column.id"), 50),
        ("name", t("finance.sponsor.column.name"), 200),
        ("type", t("finance.sponsor.column.type"), 150),
        ("amount", t("finance.sponsor.column.amount"), 100),
        ("frequency", t("finance.sponsor.column.frequency"), 100),
    )


# ---- Tipo da transação ----------------------------------------------------- #


def transaction_type_labels() -> dict[str, str]:
    """Chave gravada → rótulo da tela."""
    return {
        "income": t("finance.cashflow.type.income"),
        "expense": t("finance.cashflow.type.expense"),
    }


def transaction_type(label: str) -> str:
    """Rótulo da tela → chave gravada (o rótulo desconhecido vira receita, o padrão do serviço)."""
    for chave, rotulo in transaction_type_labels().items():
        if rotulo == label:
            return chave
    return DEFAULT_TRANSACTION_TYPE


def transaction_type_label(key: Any) -> str:
    return transaction_type_labels().get(str(key or ""), str(key or ""))


# ---- Linhas ---------------------------------------------------------------- #


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def payment_matches(payment: Mapping[str, Any], query: str, status: str | None) -> bool:
    """Filtro da tabela: ``status`` é a chave gravada (``None`` = todos) e ``query`` a busca livre."""
    if status is not None and payment.get("effective_status") != status:
        return False
    alvo = query.strip().casefold()
    if not alvo:
        return True
    return alvo in " ".join(_texto(payment.get(chave)) for chave in PAYMENT_SEARCH_KEYS).casefold()


def payment_row(payment: Mapping[str, Any]) -> tuple[Any, ...]:
    status = _texto(payment.get("effective_status"))
    return (
        payment["id"],
        payment.get("member_name") or "",
        payment.get("description") or "",
        payment.get("reference_period") or "",
        payment.get("due_date") or "",
        payment.get("payment_date") or "",
        format_brl(payment.get("amount")),
        PAYMENT_STATUSES.get(status, status),
        payment.get("plan_name") or "",
    )


def payment_tags(payment: Mapping[str, Any]) -> tuple[str, ...]:
    return (LATE,) if payment.get("effective_status") == LATE else ()


def plan_row(plan: Mapping[str, Any]) -> tuple[Any, ...]:
    ciclo = _texto(plan.get("billing_cycle"))
    return (
        plan["id"],
        plan.get("name") or "",
        format_brl(plan.get("amount")),
        BILLING_CYCLES.get(ciclo, ciclo),
        t("finance.yes") if plan.get("active") else t("finance.no"),
        plan.get("payments_count") or 0,
    )


def plan_option_label(plan: Mapping[str, Any]) -> str:
    return f"{plan['id']} - {plan['name']} ({format_brl(plan.get('amount'))})"


def transaction_row(transaction: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        transaction["id"],
        transaction.get("transaction_date") or "",
        transaction_type_label(transaction.get("type")),
        transaction.get("description") or "",
        transaction.get("category") or "",
        format_brl(transaction.get("amount")),
        transaction.get("payment_method") or "",
    )


def sponsor_row(sponsor: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        sponsor["id"],
        sponsor.get("name") or "",
        sponsor.get("sponsor_type") or "",
        format_brl(sponsor.get("contribution_amount")),
        sponsor.get("frequency") or "",
    )


def recurring_message(result: Mapping[str, Any]) -> str:
    return t(
        "finance.recurring.done",
        plan=result.get("plan_name", ""),
        reference=result.get("reference_period", ""),
        created=result.get("created", 0),
        skipped=result.get("skipped", 0),
    )


def receipt_file_name(payment_id: int) -> str:
    return f"recibo_{int(payment_id):06d}.pdf"


# ---- Formulários ----------------------------------------------------------- #


@dataclass(frozen=True)
class PlanForm:
    name: str = ""
    amount: str = ""
    notes: str = ""
    billing_cycle: str = DEFAULT_CYCLE
    active: bool = True

    def payload(self) -> dict[str, Any]:
        """O que vai para ``FinanceService.save_plan`` (o serviço lê o valor e valida)."""
        return {
            "name": self.name,
            "amount": self.amount,
            "billing_cycle": self.billing_cycle,
            "active": 1 if self.active else 0,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class PaymentForm:
    texts: Mapping[str, str]
    member_id: int | None = None
    plan_id: int | None = None
    status: str = DEFAULT_PAYMENT_STATUS

    def payload(self) -> dict[str, Any]:
        """O que vai para ``FinanceService.save_payment``."""
        dados: dict[str, Any] = {chave: self.texts.get(chave, "") for chave, _ in payment_fields()}
        dados.update(member_id=self.member_id, plan_id=self.plan_id, status=self.status)
        return dados


@dataclass(frozen=True)
class TransactionForm:
    texts: Mapping[str, str]
    type: str = DEFAULT_TRANSACTION_TYPE

    def payload(self) -> dict[str, Any]:
        """O que vai para ``FinanceService.save_transaction``."""
        dados: dict[str, Any] = {chave: self.texts.get(chave, "") for chave, _ in transaction_fields()}
        dados["type"] = self.type
        return dados


@dataclass(frozen=True)
class SponsorForm:
    texts: Mapping[str, str]

    def payload(self) -> dict[str, Any]:
        """O que vai para ``FinanceService.save_sponsor``."""
        return {chave: self.texts.get(chave, "") for chave, _ in sponsor_fields()}


def form_texts(record: Mapping[str, Any], fields: tuple[tuple[str, str], ...]) -> dict[str, str]:
    """O registro gravado como a tela mostra para editar (``None`` vira vazio)."""
    return {chave: _texto(record.get(chave)) for chave, _ in fields}


@dataclass
class FinanceState:
    """O que a tela lembra entre um clique e outro — uma seleção por tabela."""

    plan_id: int | None = None
    payment_id: int | None = None
    transaction_id: int | None = None
    sponsor_id: int | None = None
    members: dict[str, int] = field(default_factory=dict)
