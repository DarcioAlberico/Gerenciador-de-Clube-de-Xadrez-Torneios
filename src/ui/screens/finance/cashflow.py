"""Financeiro — aba "Fluxo de Caixa" (B-6): receitas e despesas avulsas.

Antes da migração a aba não tinha botão algum; a data era texto livre
("AAAA-MM-DD") sem validação e o tipo aparecia cru ("income"/"expense").
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any

from ...components import FormStack
from ...i18n import t
from .records import FIELD_WIDTH, RecordTab
from .state import (
    DEFAULT_TRANSACTION_TYPE,
    TRANSACTION_DATE_FIELDS,
    TransactionForm,
    form_texts,
    transaction_columns,
    transaction_fields,
    transaction_type,
    transaction_type_label,
    transaction_type_labels,
)
from ..shared.tables import fill_entries


class CashflowTab(RecordTab):
    state_key = "transaction_id"

    def section_title(self) -> str:
        return t("finance.cashflow.section")

    def fields(self) -> tuple[tuple[str, str], ...]:
        return transaction_fields()

    def columns(self) -> tuple[tuple[str, str, int], ...]:
        return transaction_columns()

    def actions(self) -> tuple[str, str, str]:
        return (
            t("finance.cashflow.action.save"),
            t("finance.cashflow.action.new"),
            t("finance.cashflow.action.delete"),
        )

    def messages(self) -> dict[str, str]:
        return {
            "saved": t("finance.cashflow.toast.saved"),
            "deleted": t("finance.cashflow.toast.deleted"),
            "delete_title": t("finance.cashflow.delete.title"),
            "delete_message": t("finance.cashflow.delete.message"),
        }

    def build_extra_fields(self, pilha: FormStack) -> None:
        self.type_option = pilha.select(
            t("finance.cashflow.field.type"), list(transaction_type_labels().values()), width=FIELD_WIDTH
        )

    def build_field(self, pilha: FormStack, key: str, label: str) -> Any:
        if key in TRANSACTION_DATE_FIELDS:
            return pilha.field(label, lambda box: self.host._make_date_entry(box, width=30))
        return super().build_field(pilha, key, label)

    def rows(self) -> list[tuple[Any, ...]]:
        return self.controller.transaction_rows()

    def record(self, record_id: int) -> Mapping[str, Any] | None:
        return self.controller.transaction(record_id)

    def reset_form(self) -> None:
        self.type_option.set(transaction_type_label(DEFAULT_TRANSACTION_TYPE))
        fill_entries(self.entries, {"transaction_date": datetime.date.today().isoformat()})

    def fill_form(self, record: Mapping[str, Any]) -> None:
        self.type_option.set(transaction_type_label(record.get("type") or DEFAULT_TRANSACTION_TYPE))
        fill_entries(self.entries, form_texts(record, transaction_fields()))

    def current_form(self) -> TransactionForm:
        self.host._refuse_invalid_dates(self.entries)
        return TransactionForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            type=transaction_type(self.type_option.get()),
        )

    def save(self) -> int:
        return self.controller.save_transaction(self.current_form(), self.selected)

    def require(self, record_id: int | None) -> int:
        return self.controller.require_transaction(record_id)

    def delete(self, record_id: int) -> None:
        self.controller.delete_transaction(record_id)
