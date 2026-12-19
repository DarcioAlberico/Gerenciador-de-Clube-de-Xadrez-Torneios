"""Financeiro — aba "Patrocínios" (B-6): patrocinadores e contrapartidas.

Tipo e frequência continuam texto livre ("Empresa", "Mensal"): é o que o
serviço grava, e o rótulo do campo dá o exemplo.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ...i18n import t
from ..shared.tables import fill_entries
from .records import RecordTab
from .state import SponsorForm, form_texts, sponsor_columns, sponsor_fields


class SponsorsTab(RecordTab):
    state_key = "sponsor_id"

    def section_title(self) -> str:
        return t("finance.sponsor.section")

    def fields(self) -> tuple[tuple[str, str], ...]:
        return sponsor_fields()

    def columns(self) -> tuple[tuple[str, str, int], ...]:
        return sponsor_columns()

    def actions(self) -> tuple[str, str, str]:
        return (
            t("finance.sponsor.action.save"),
            t("finance.sponsor.action.new"),
            t("finance.sponsor.action.delete"),
        )

    def messages(self) -> dict[str, str]:
        return {
            "saved": t("finance.sponsor.toast.saved"),
            "deleted": t("finance.sponsor.toast.deleted"),
            "delete_title": t("finance.sponsor.delete.title"),
            "delete_message": t("finance.sponsor.delete.message"),
        }

    def rows(self) -> list[tuple[Any, ...]]:
        return self.controller.sponsor_rows()

    def record(self, record_id: int) -> Mapping[str, Any] | None:
        return self.controller.sponsor(record_id)

    def fill_form(self, record: Mapping[str, Any]) -> None:
        fill_entries(self.entries, form_texts(record, sponsor_fields()))

    def save(self) -> int:
        texts = {chave: entrada.get() for chave, entrada in self.entries.items()}
        return self.controller.save_sponsor(SponsorForm(texts), self.selected)

    def require(self, record_id: int | None) -> int:
        return self.controller.require_sponsor(record_id)

    def delete(self, record_id: int) -> None:
        self.controller.delete_sponsor(record_id)
