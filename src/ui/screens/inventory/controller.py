"""Inventário — controlador (B-6): lê o banco e fala com o ``InventoryService``. Sem Tk."""
from __future__ import annotations

from typing import Any

from src.services.constants import AppError

from ...i18n import t
from .state import ItemForm, LoanForm, MaintenanceForm, item_row, loan_row, maintenance_row


class InventoryController:
    def __init__(self, db: Any, inventory_service: Any) -> None:
        self.db = db
        self.inventory_service = inventory_service

    # ---- Leitura ---------------------------------------------------------- #

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=True))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def members(self) -> list[dict[str, Any]]:
        return list(self.db.list_members(active_only=False))

    def summary(self) -> dict[str, Any]:
        return dict(self.inventory_service.inventory_summary())

    def item_rows(self, query: str, item_type: str, active_only: bool) -> list[tuple[Any, ...]]:
        itens = self.db.list_inventory_items(search=query.strip(), item_type=item_type, active_only=active_only)
        return [item_row(item) for item in itens]

    def loan_rows(self, item_id: int | None) -> list[tuple[Any, ...]]:
        if not item_id:
            return []
        return [loan_row(loan) for loan in self.db.list_inventory_loans(item_id=item_id)]

    def maintenance_rows(self, item_id: int | None) -> list[tuple[Any, ...]]:
        if not item_id:
            return []
        return [maintenance_row(row) for row in self.db.list_inventory_maintenance(item_id=item_id)]

    def item(self, item_id: int) -> dict[str, Any] | None:
        return self.db.get_inventory_item(item_id)

    def loan(self, loan_id: int) -> dict[str, Any] | None:
        return self.db.get_inventory_loan(loan_id)

    def maintenance(self, maintenance_id: int) -> dict[str, Any] | None:
        return self.db.get_inventory_maintenance(maintenance_id)

    # ---- Item ------------------------------------------------------------- #

    def save_item(self, form: ItemForm, item_id: int | None) -> int:
        return int(self.inventory_service.save_item(form.payload(), item_id))

    def toggle_item(self, item_id: int | None) -> int:
        if not item_id:
            raise AppError(t("inventory.error.select_item"))
        self.inventory_service.toggle_item_active(item_id)
        return int(item_id)

    # ---- Empréstimo e manutenção ------------------------------------------ #

    def save_loan(self, form: LoanForm, loan_id: int | None) -> int:
        if not form.item_id:
            raise AppError(t("inventory.error.select_item_loan"))
        return int(self.inventory_service.save_loan(form.payload(), loan_id))

    def return_loan(self, loan_id: int | None) -> None:
        if not loan_id:
            raise AppError(t("inventory.error.select_loan"))
        self.inventory_service.return_loan(loan_id)

    def save_maintenance(self, form: MaintenanceForm, maintenance_id: int | None) -> int:
        if not form.item_id:
            raise AppError(t("inventory.error.select_item_maintenance"))
        return int(self.inventory_service.save_maintenance(form.payload(), maintenance_id))

    def close_maintenance(self, maintenance_id: int | None) -> None:
        if not maintenance_id:
            raise AppError(t("inventory.error.select_maintenance"))
        self.inventory_service.close_maintenance(maintenance_id)
