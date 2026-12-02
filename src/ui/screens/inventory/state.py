"""Inventário — dado puro (B-6): campos, colunas, linhas, resumo, filtros e formulários.

Sem Tk, sem banco. Tipo, estado e status são rótulos de ``constants`` (o que
vai ao banco é a chave). Dinheiro (valor de aquisição, custo da manutenção)
sai por ``format_brl``; antes a tabela mostrava o float cru ("150.0").

O resumo ganhou o cartão "Atrasados": ``inventory_summary`` já contava os
empréstimos vencidos, e a tela nunca mostrava.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.domain.numbers import format_brl
from src.services.constants import (
    INVENTORY_CONDITIONS,
    INVENTORY_ITEM_TYPES,
    INVENTORY_LOAN_STATUSES,
    INVENTORY_MAINTENANCE_STATUSES,
)

from ...i18n import t

DEFAULT_TYPE = "other"
DEFAULT_CONDITION = "good"
DEFAULT_LOAN_STATUS = "open"
DEFAULT_MAINTENANCE_STATUS = "open"
DEFAULT_CLUB_ID = 1
DEFAULT_QUANTITY = "1"

ITEM_DATE_FIELDS: frozenset[str] = frozenset({"acquisition_date"})


def item_fields() -> tuple[tuple[str, str], ...]:
    """Campos de texto do item, na ordem da tela: chave e rótulo."""
    return (
        ("code", t("inventory.field.code")),
        ("name", t("inventory.field.name")),
        ("quantity_total", t("inventory.field.quantity_total")),
        ("storage_location", t("inventory.field.storage_location")),
        ("acquisition_date", t("inventory.field.acquisition_date")),
        ("acquisition_value", t("inventory.field.acquisition_value")),
        ("notes", t("inventory.field.notes")),
    )


def summary_items() -> tuple[tuple[str, str], ...]:
    return (
        ("total_quantity", t("inventory.summary.total_quantity")),
        ("available_quantity", t("inventory.summary.available_quantity")),
        ("borrowed_quantity", t("inventory.summary.borrowed_quantity")),
        ("open_loans", t("inventory.summary.open_loans")),
        ("overdue_loans", t("inventory.summary.overdue_loans")),
        ("open_maintenance", t("inventory.summary.open_maintenance")),
    )


def summary_texts(summary: Mapping[str, Any]) -> dict[str, str]:
    return {chave: str(summary.get(chave) or 0) for chave, _ in summary_items()}


def item_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("inventory.column.id"), 50),
        ("code", t("inventory.column.code"), 90),
        ("name", t("inventory.column.name"), 190),
        ("type", t("inventory.column.type"), 105),
        ("total", t("inventory.column.total"), 55),
        ("available", t("inventory.column.available"), 55),
        ("condition", t("inventory.column.condition"), 95),
        ("location", t("inventory.column.location"), 120),
        ("club", t("inventory.column.club"), 130),
    )


def loan_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("inventory.loan.column.id"), 50),
        ("member", t("inventory.loan.column.member"), 150),
        ("quantity", t("inventory.loan.column.quantity"), 55),
        ("loan", t("inventory.loan.column.loan"), 85),
        ("due", t("inventory.loan.column.due"), 85),
        ("return", t("inventory.loan.column.return"), 85),
        ("status", t("inventory.loan.column.status"), 100),
    )


def maintenance_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("inventory.maintenance.column.id"), 50),
        ("description", t("inventory.maintenance.column.description"), 190),
        ("opened", t("inventory.maintenance.column.opened"), 85),
        ("resolved", t("inventory.maintenance.column.resolved"), 85),
        ("cost", t("inventory.maintenance.column.cost"), 90),
        ("status", t("inventory.maintenance.column.status"), 110),
    )


# ---- Filtros --------------------------------------------------------------- #


def type_filter_values() -> list[str]:
    return [t("inventory.filter.all_types"), *INVENTORY_ITEM_TYPES.values()]


def type_filter_key(label: str) -> str:
    """Rótulo do filtro → chave do tipo; "Todos" (ou desconhecido) → ``""``."""
    for chave, rotulo in INVENTORY_ITEM_TYPES.items():
        if rotulo == label:
            return chave
    return ""


def scope_filter_values() -> list[str]:
    return [t("inventory.filter.active_only"), t("inventory.filter.all")]


def scope_is_active_only(label: str) -> bool:
    return label == t("inventory.filter.active_only")


# ---- Linhas ---------------------------------------------------------------- #


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def _rotulo(mapa: Mapping[str, str], valor: Any) -> str:
    return mapa.get(_texto(valor), _texto(valor))


def item_row(item: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        item["id"],
        item.get("code") or "",
        item.get("name") or "",
        _rotulo(INVENTORY_ITEM_TYPES, item.get("item_type")),
        item.get("quantity_total") or 0,
        item.get("available_quantity") or 0,
        _rotulo(INVENTORY_CONDITIONS, item.get("condition_status")),
        item.get("storage_location") or "",
        item.get("club_name") or "",
    )


def loan_row(loan: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        loan["id"],
        loan.get("member_name") or "",
        loan.get("quantity") or 0,
        loan.get("loan_date") or "",
        loan.get("due_date") or "",
        loan.get("return_date") or "",
        _rotulo(INVENTORY_LOAN_STATUSES, loan.get("status")),
    )


def maintenance_row(maintenance: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        maintenance["id"],
        maintenance.get("description") or "",
        maintenance.get("opened_date") or "",
        maintenance.get("resolved_date") or "",
        format_brl(maintenance.get("cost")),
        _rotulo(INVENTORY_MAINTENANCE_STATUSES, maintenance.get("status")),
    )


def item_texts(item: Mapping[str, Any]) -> dict[str, str]:
    """O item gravado como a tela mostra para editar; dinheiro em formato brasileiro."""
    textos = {chave: _texto(item.get(chave)) for chave, _ in item_fields()}
    textos["acquisition_value"] = money_text(item.get("acquisition_value"))
    return textos


def money_text(valor: Any) -> str:
    """Quantia gravada para o campo de edição ("150,00"); vazio continua vazio."""
    if valor in (None, ""):
        return ""
    return format_brl(valor).removeprefix("R$ ")


# ---- Formulários ----------------------------------------------------------- #


@dataclass(frozen=True)
class ItemForm:
    texts: Mapping[str, str]
    item_type: str = DEFAULT_TYPE
    condition_status: str = DEFAULT_CONDITION
    club_id: int | None = DEFAULT_CLUB_ID
    active: bool = True

    def payload(self) -> dict[str, Any]:
        """O que vai para ``InventoryService.save_item`` (o serviço lê números e valida)."""
        dados: dict[str, Any] = {chave: self.texts.get(chave, "") for chave, _ in item_fields()}
        dados.update(
            club_id=self.club_id or DEFAULT_CLUB_ID,
            item_type=self.item_type,
            condition_status=self.condition_status,
            active=1 if self.active else 0,
        )
        return dados


@dataclass(frozen=True)
class LoanForm:
    item_id: int | None = None
    member_id: int | None = None
    quantity: str = DEFAULT_QUANTITY
    due_date: str = ""
    status: str = DEFAULT_LOAN_STATUS
    notes: str = ""

    def payload(self) -> dict[str, Any]:
        """O que vai para ``InventoryService.save_loan``."""
        return {
            "item_id": self.item_id,
            "member_id": self.member_id,
            "quantity": self.quantity,
            "due_date": self.due_date,
            "status": self.status,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class MaintenanceForm:
    item_id: int | None = None
    description: str = ""
    cost: str = ""
    status: str = DEFAULT_MAINTENANCE_STATUS
    vendor: str = ""
    notes: str = ""

    def payload(self) -> dict[str, Any]:
        """O que vai para ``InventoryService.save_maintenance``."""
        return {
            "item_id": self.item_id,
            "description": self.description,
            "cost": self.cost,
            "status": self.status,
            "vendor": self.vendor,
            "notes": self.notes,
        }


@dataclass
class InventoryState:
    """O que a tela lembra entre um clique e outro — uma seleção por tabela."""

    item_id: int | None = None
    loan_id: int | None = None
    maintenance_id: int | None = None

    def select_item(self, item_id: int | None) -> None:
        self.item_id = item_id
        self.loan_id = None
        self.maintenance_id = None
