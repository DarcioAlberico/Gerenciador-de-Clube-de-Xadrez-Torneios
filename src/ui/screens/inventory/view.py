"""Inventário — a tela (B-6): itens, resumo e as caixas de empréstimo/manutenção.

Antes: um método de 580 linhas em ``admin_exercises_inventory.py``. A regra
(linhas, filtros, formulários) é ``state``; a conversa com o serviço é o
``InventoryController``; empréstimo e manutenção são
[`details.py`](details.py).
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import INVENTORY_CONDITIONS, INVENTORY_ITEM_TYPES

from ...components import FormStack, WrapRow, debounce, secondary_button
from ...i18n import t
from ...support import (
    CLUB_KIND_LABELS,
    INVENTORY_CONDITION_VALUES,
    INVENTORY_ITEM_TYPE_VALUES,
    THEME_APP_BG,
    THEME_TEXT_SUB,
    font_kpi_value,
)
from ..shared.options import OptionMenuState, club_label
from ..shared.tables import fill_entries, make_tree, select_row, selected_id
from .controller import InventoryController
from .details import ItemDetails
from .state import (
    DEFAULT_CLUB_ID,
    DEFAULT_CONDITION,
    DEFAULT_QUANTITY,
    DEFAULT_TYPE,
    ITEM_DATE_FIELDS,
    InventoryState,
    ItemForm,
    item_columns,
    item_fields,
    item_texts,
    loan_columns,
    maintenance_columns,
    scope_filter_values,
    scope_is_active_only,
    summary_items,
    summary_texts,
    type_filter_key,
    type_filter_values,
)

FIELD_WIDTH = 260


class InventoryMixin:
    def show_inventory(self) -> None:
        self._inventory_view = InventoryView(self)
        self._inventory_view.build()


class InventoryView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.state = InventoryState()
        self.controller = InventoryController(host.db, host.inventory_service)
        self.clubs = OptionMenuState(fallback=(t("inventory.club.default"), DEFAULT_CLUB_ID))
        self.details = ItemDetails(host, self.controller, self.state, on_change=self.refresh_all)

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("inventory.title"), t("inventory.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_right(body)
        self.clear_item_form()
        self.refresh_all()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        self.entries: dict[str, Any] = {}
        for chave, rotulo in item_fields():
            if chave in ITEM_DATE_FIELDS:
                self.entries[chave] = pilha.field(rotulo, lambda box: host._make_date_entry(box, width=30))
            else:
                self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.type_option = pilha.select(t("inventory.field.type"), list(INVENTORY_ITEM_TYPE_VALUES), width=FIELD_WIDTH)
        self.condition_option = pilha.select(
            t("inventory.field.condition"), list(INVENTORY_CONDITION_VALUES), width=FIELD_WIDTH
        )
        self.club_option = pilha.select(t("inventory.field.club"), [""], width=FIELD_WIDTH)
        self.active_check = pilha.widget(ctk.CTkCheckBox(form, text=t("inventory.field.active")))
        pilha.submit(self._save_item)
        acoes = [
            (t("inventory.action.new"), self.clear_item_form),
            (t("inventory.action.save"), self._save_item),
            (t("inventory.action.toggle"), self._toggle_item),
        ]
        host._grid_form_buttons(form, acoes, pilha.row)

    def _build_right(self, body: ctk.CTkFrame) -> None:
        host = self.host
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=2)
        right.grid_rowconfigure(4, weight=1)

        resumo = host._make_panel(right)
        resumo.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.summary_labels: dict[str, ctk.CTkLabel] = {}
        for indice, (chave, rotulo) in enumerate(summary_items()):
            resumo.grid_columnconfigure(indice, weight=1)
            cartao = ctk.CTkFrame(resumo, fg_color=THEME_APP_BG, corner_radius=8)
            cartao.grid(row=0, column=indice, padx=8, pady=10, sticky="ew")
            valor = ctk.CTkLabel(cartao, text="0", font=font_kpi_value())
            valor.pack(anchor="w", padx=12, pady=(10, 0))
            ctk.CTkLabel(cartao, text=rotulo, text_color=THEME_TEXT_SUB).pack(anchor="w", padx=12, pady=(0, 10))
            self.summary_labels[chave] = valor

        controls = WrapRow(right)
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.search_entry = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("inventory.filter.search")), width=240, grow=True
        )
        self.type_filter = controls.add(
            ctk.CTkOptionMenu(
                controls.frame, values=type_filter_values(), width=140, command=lambda _v: self.refresh_all()
            ),
            width=140,
        )
        self.scope_filter = controls.add(
            ctk.CTkOptionMenu(
                controls.frame, values=scope_filter_values(), width=105, command=lambda _v: self.refresh_all()
            ),
            width=105,
        )
        controls.add(
            secondary_button(controls.frame, t("inventory.action.filter"), self.refresh_all, width=100), width=100
        )
        controls.bind_to(host.content)

        self.items_tree = make_tree(host, right, 2, item_columns(), pady=(0, 10))

        detalhe = host._make_panel(right)
        detalhe.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        detalhe.grid_columnconfigure(0, weight=1)
        detalhe.grid_columnconfigure(1, weight=1)
        self.details.build(detalhe)

        tabelas = ctk.CTkFrame(right, fg_color="transparent")
        tabelas.grid(row=4, column=0, sticky="nsew")
        tabelas.grid_columnconfigure(0, weight=1)
        tabelas.grid_columnconfigure(1, weight=1)
        tabelas.grid_rowconfigure(0, weight=1)
        self.loans_tree = self._side_tree(tabelas, 0, loan_columns(), padx=(0, 8))
        self.maintenance_tree = self._side_tree(tabelas, 1, maintenance_columns(), padx=(8, 0))
        self.details.bind_trees(self.loans_tree, self.maintenance_tree)

        self.items_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_item_select())
        self.search_entry.bind("<KeyRelease>", debounce(self.search_entry, self.refresh_all))

    def _side_tree(self, area: Any, column: int, columns: tuple[tuple[str, str, int], ...], padx: Any) -> Any:
        holder = self.host._make_panel(area)
        holder.grid(row=0, column=column, sticky="nsew", padx=padx)
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        return self.host._make_tree(
            holder,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
        )

    # ---- Leitura ---------------------------------------------------------- #

    def reload_clubs(self, selected: Any = None) -> None:
        valores = self.clubs.load(self.controller.clubs(), lambda c: club_label(c, CLUB_KIND_LABELS))
        self.club_option.configure(values=valores)
        self.club_option.set(self.clubs.label_for(selected))

    def _fill_tree(self, tree: Any, rows: list[tuple[Any, ...]]) -> None:
        tree.delete(*tree.get_children())
        for valores in rows:
            tree.insert("", "end", values=valores)

    def reload_summary(self) -> None:
        for chave, texto in summary_texts(self.controller.summary()).items():
            self.summary_labels[chave].configure(text=texto)

    def refresh_all(self) -> None:
        self._fill_tree(
            self.items_tree,
            self.controller.item_rows(
                self.search_entry.get(),
                type_filter_key(self.type_filter.get()),
                scope_is_active_only(self.scope_filter.get()),
            ),
        )
        self.reload_summary()
        self._fill_tree(self.loans_tree, self.controller.loan_rows(self.state.item_id))
        self._fill_tree(self.maintenance_tree, self.controller.maintenance_rows(self.state.item_id))

    # ---- Formulário do item ----------------------------------------------- #

    def current_item_form(self) -> ItemForm:
        self.host._refuse_invalid_dates(self.entries)
        return ItemForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            item_type=INVENTORY_ITEM_TYPE_VALUES[self.type_option.get()],
            condition_status=INVENTORY_CONDITION_VALUES[self.condition_option.get()],
            club_id=self.clubs.id_for(self.club_option.get()),
            active=bool(self.active_check.get()),
        )

    def clear_item_form(self) -> None:
        self.state.select_item(None)
        fill_entries(self.entries, {"quantity_total": DEFAULT_QUANTITY})
        self.type_option.set(INVENTORY_ITEM_TYPES[DEFAULT_TYPE])
        self.condition_option.set(INVENTORY_CONDITIONS[DEFAULT_CONDITION])
        self.active_check.select()
        self.reload_clubs()
        self.details.clear_loan()
        self.details.clear_maintenance()
        self.items_tree.selection_remove(*self.items_tree.selection())
        for tree in (self.loans_tree, self.maintenance_tree):
            tree.delete(*tree.get_children())

    def _on_item_select(self) -> None:
        item_id = selected_id(self.items_tree)
        item = self.controller.item(item_id) if item_id else None
        if item:
            self._show_item(item)

    def _show_item(self, item: dict[str, Any]) -> None:
        self.state.select_item(int(item["id"]))
        fill_entries(self.entries, item_texts(item))
        self.type_option.set(INVENTORY_ITEM_TYPES.get(str(item.get("item_type")), INVENTORY_ITEM_TYPES[DEFAULT_TYPE]))
        self.condition_option.set(
            INVENTORY_CONDITIONS.get(str(item.get("condition_status")), INVENTORY_CONDITIONS[DEFAULT_CONDITION])
        )
        if item.get("active"):
            self.active_check.select()
        else:
            self.active_check.deselect()
        self.reload_clubs(int(item.get("club_id") or DEFAULT_CLUB_ID))
        self.details.clear_loan()
        self.details.clear_maintenance()
        self._fill_tree(self.loans_tree, self.controller.loan_rows(self.state.item_id))
        self._fill_tree(self.maintenance_tree, self.controller.maintenance_rows(self.state.item_id))

    def _attempt(self, acao: Any) -> Any:
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _save_item(self) -> None:
        item_id = self._attempt(lambda: self.controller.save_item(self.current_item_form(), self.state.item_id))
        if item_id:
            self.refresh_all()
            select_row(self.items_tree, item_id, self._on_item_select)

    def _toggle_item(self) -> None:
        item_id = self._attempt(lambda: self.controller.toggle_item(self.state.item_id))
        if not item_id:
            return
        self.refresh_all()
        select_row(self.items_tree, item_id, self._on_item_select)
        # Inativado some da tabela (filtro "Ativos"); o formulário relê do banco
        # para não seguir marcado "Ativo" e reativar o item no próximo salvar.
        item = self.controller.item(item_id)
        if item:
            self._show_item(item)
