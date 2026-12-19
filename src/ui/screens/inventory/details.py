"""Inventário — empréstimo e manutenção do item selecionado (B-6).

Correção que veio com a migração: a data prevista de devolução era um campo
de texto livre, e o serviço só aceita ISO — quem digitava "10/03/2026" levava
"Data prevista de devolução inválida". Agora é o campo de data do app, com a
mesma máscara e a mesma recusa de data inválida das outras telas. O custo da
manutenção volta ao campo em formato brasileiro ("150,00").
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from src.services.constants import INVENTORY_LOAN_STATUSES, INVENTORY_MAINTENANCE_STATUSES

from ...i18n import t
from ...support import INVENTORY_LOAN_STATUS_VALUES, INVENTORY_MAINTENANCE_STATUS_VALUES, font_subsection
from ...components import primary_button, secondary_button
from ..shared.tables import selected_id
from .controller import InventoryController
from .state import (
    DEFAULT_LOAN_STATUS,
    DEFAULT_MAINTENANCE_STATUS,
    DEFAULT_QUANTITY,
    InventoryState,
    LoanForm,
    MaintenanceForm,
    money_text,
)


def _set(entry: Any, valor: Any) -> None:
    entry.delete(0, "end")
    if valor not in (None, ""):
        entry.insert(0, str(valor))


class ItemDetails:
    """As duas caixas sob a tabela de itens. ``on_change`` redesenha a tela."""

    def __init__(
        self, host: Any, controller: InventoryController, state: InventoryState, on_change: Callable[[], None]
    ) -> None:
        self.host = host
        self.controller = controller
        self.state = state
        self.on_change = on_change
        self.member_map: dict[str, int] = {}

    # ---- Montagem --------------------------------------------------------- #

    def build(self, parent: Any) -> None:
        self._build_loan(parent)
        self._build_maintenance(parent)

    def _build_loan(self, parent: Any) -> None:
        caixa = ctk.CTkFrame(parent, fg_color="transparent")
        caixa.grid(row=0, column=0, columnspan=2, padx=12, pady=(10, 4), sticky="ew")
        caixa.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(caixa, text=t("inventory.loan.section"), font=font_subsection()).grid(
            row=0, column=0, columnspan=4, sticky="w"
        )
        self.member_option = ctk.CTkOptionMenu(caixa, values=[t("inventory.option.no_members")], width=190)
        self.member_option.grid(row=1, column=0, padx=(0, 6), pady=(8, 4), sticky="ew")
        self.loan_quantity = ctk.CTkEntry(caixa, placeholder_text=t("inventory.loan.field.quantity"), width=70)
        self.loan_quantity.grid(row=1, column=1, padx=4, pady=(8, 4))
        self.loan_due = self.host._make_date_entry(caixa, width=12)
        self.loan_due.grid(row=1, column=2, padx=4, pady=(8, 4))
        self.loan_status = ctk.CTkOptionMenu(caixa, values=list(INVENTORY_LOAN_STATUS_VALUES), width=120)
        self.loan_status.grid(row=1, column=3, padx=(4, 0), pady=(8, 4))
        self.loan_notes = ctk.CTkEntry(caixa, placeholder_text=t("inventory.loan.field.notes"))
        self.loan_notes.grid(row=2, column=0, columnspan=2, padx=(0, 6), pady=4, sticky="ew")
        acoes = ctk.CTkFrame(caixa, fg_color="transparent")
        acoes.grid(row=2, column=2, columnspan=2, pady=4, sticky="e")
        primary_button(acoes, t("inventory.loan.action.save"), self._save_loan, width=76).grid(
            row=0, column=0, padx=(0, 4)
        )
        secondary_button(acoes, t("inventory.loan.action.return"), self._return_loan, width=82).grid(row=0, column=1)

    def _build_maintenance(self, parent: Any) -> None:
        caixa = ctk.CTkFrame(parent, fg_color="transparent")
        caixa.grid(row=1, column=0, columnspan=2, padx=12, pady=(4, 10), sticky="ew")
        caixa.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(caixa, text=t("inventory.maintenance.section"), font=font_subsection()).grid(
            row=0, column=0, columnspan=4, sticky="w"
        )
        self.maintenance_description = ctk.CTkEntry(
            caixa, placeholder_text=t("inventory.maintenance.field.description")
        )
        self.maintenance_description.grid(row=1, column=0, padx=(0, 6), pady=(8, 4), sticky="ew")
        self.maintenance_cost = ctk.CTkEntry(caixa, placeholder_text=t("inventory.maintenance.field.cost"), width=80)
        self.maintenance_cost.grid(row=1, column=1, padx=4, pady=(8, 4))
        self.maintenance_status = ctk.CTkOptionMenu(
            caixa, values=list(INVENTORY_MAINTENANCE_STATUS_VALUES), width=125
        )
        self.maintenance_status.grid(row=1, column=2, padx=4, pady=(8, 4))
        self.maintenance_vendor = ctk.CTkEntry(caixa, placeholder_text=t("inventory.maintenance.field.vendor"))
        self.maintenance_vendor.grid(row=2, column=0, padx=(0, 6), pady=4, sticky="ew")
        self.maintenance_notes = ctk.CTkEntry(caixa, placeholder_text=t("inventory.maintenance.field.notes"))
        self.maintenance_notes.grid(row=2, column=1, padx=4, pady=4, sticky="ew")
        acoes = ctk.CTkFrame(caixa, fg_color="transparent")
        acoes.grid(row=2, column=2, pady=4, sticky="e")
        primary_button(acoes, t("inventory.maintenance.action.save"), self._save_maintenance, width=76).grid(
            row=0, column=0, padx=(0, 4)
        )
        secondary_button(acoes, t("inventory.maintenance.action.close"), self._close_maintenance, width=82).grid(
            row=0, column=1
        )

    def bind_trees(self, loans_tree: Any, maintenance_tree: Any) -> None:
        self.loans_tree = loans_tree
        self.maintenance_tree = maintenance_tree
        loans_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_loan_select())
        maintenance_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_maintenance_select())

    # ---- Formulários ------------------------------------------------------ #

    def reload_members(self, selected: int | None = None) -> None:
        self.member_map = {
            f"{membro['id']} - {self.host._member_display_name(membro)}": int(membro["id"])
            for membro in self.controller.members()
        }
        valores = list(self.member_map) or [t("inventory.option.no_members")]
        self.member_option.configure(values=valores)
        self.member_option.set(next((r for r, mid in self.member_map.items() if mid == selected), valores[0]))

    def clear_loan(self) -> None:
        self.state.loan_id = None
        _set(self.loan_quantity, DEFAULT_QUANTITY)
        _set(self.loan_due, "")
        _set(self.loan_notes, "")
        self.loan_status.set(INVENTORY_LOAN_STATUSES[DEFAULT_LOAN_STATUS])
        self.reload_members()

    def clear_maintenance(self) -> None:
        self.state.maintenance_id = None
        for campo in (
            self.maintenance_description,
            self.maintenance_cost,
            self.maintenance_vendor,
            self.maintenance_notes,
        ):
            _set(campo, "")
        self.maintenance_status.set(INVENTORY_MAINTENANCE_STATUSES[DEFAULT_MAINTENANCE_STATUS])

    def current_loan(self) -> LoanForm:
        self.host._refuse_invalid_dates(self.loan_due)
        return LoanForm(
            item_id=self.state.item_id,
            member_id=self.member_map.get(self.member_option.get()),
            quantity=self.loan_quantity.get(),
            due_date=self.loan_due.get(),
            status=INVENTORY_LOAN_STATUS_VALUES[self.loan_status.get()],
            notes=self.loan_notes.get(),
        )

    def current_maintenance(self) -> MaintenanceForm:
        return MaintenanceForm(
            item_id=self.state.item_id,
            description=self.maintenance_description.get(),
            cost=self.maintenance_cost.get(),
            status=INVENTORY_MAINTENANCE_STATUS_VALUES[self.maintenance_status.get()],
            vendor=self.maintenance_vendor.get(),
            notes=self.maintenance_notes.get(),
        )

    # ---- Seleção ---------------------------------------------------------- #

    def _on_loan_select(self) -> None:
        loan_id = selected_id(self.loans_tree)
        emprestimo = self.controller.loan(loan_id) if loan_id else None
        if not emprestimo:
            return
        self.state.loan_id = int(emprestimo["id"])
        self.reload_members(int(emprestimo["member_id"]))
        _set(self.loan_quantity, emprestimo.get("quantity") or DEFAULT_QUANTITY)
        _set(self.loan_due, emprestimo.get("due_date"))
        _set(self.loan_notes, emprestimo.get("notes"))
        self.loan_status.set(
            INVENTORY_LOAN_STATUSES.get(str(emprestimo.get("status")), INVENTORY_LOAN_STATUSES[DEFAULT_LOAN_STATUS])
        )

    def _on_maintenance_select(self) -> None:
        maintenance_id = selected_id(self.maintenance_tree)
        manutencao = self.controller.maintenance(maintenance_id) if maintenance_id else None
        if not manutencao:
            return
        self.state.maintenance_id = int(manutencao["id"])
        _set(self.maintenance_description, manutencao.get("description"))
        _set(self.maintenance_cost, money_text(manutencao.get("cost")))
        _set(self.maintenance_vendor, manutencao.get("vendor"))
        _set(self.maintenance_notes, manutencao.get("notes"))
        self.maintenance_status.set(
            INVENTORY_MAINTENANCE_STATUSES.get(
                str(manutencao.get("status")), INVENTORY_MAINTENANCE_STATUSES[DEFAULT_MAINTENANCE_STATUS]
            )
        )

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Callable[[], Any]) -> bool:
        try:
            acao()
            return True
        except Exception as exc:
            self.host._show_error(exc)
            return False

    def _save_loan(self) -> None:
        # O formulário solta o que salvou: preso a ele, o próximo empréstimo
        # digitado trocava o membro deste em vez de abrir outro.
        if self._attempt(lambda: self.controller.save_loan(self.current_loan(), self.state.loan_id)):
            self.clear_loan()
            self.on_change()

    def _return_loan(self) -> None:
        if self._attempt(lambda: self.controller.return_loan(self.state.loan_id)):
            self.clear_loan()
            self.on_change()

    def _save_maintenance(self) -> None:
        if self._attempt(
            lambda: self.controller.save_maintenance(self.current_maintenance(), self.state.maintenance_id)
        ):
            self.clear_maintenance()
            self.on_change()

    def _close_maintenance(self) -> None:
        if self._attempt(lambda: self.controller.close_maintenance(self.state.maintenance_id)):
            self.clear_maintenance()
            self.on_change()
