"""Níveis de aprendizagem (B-6): cadastro dos níveis que acompanham a evolução dos alunos."""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...components import FormStack
from ...i18n import t
from ..shared.tables import fill_entries, select_row, selected_id
from .controller import ClubPagesController
from .state import LevelForm, level_columns, level_row

FIELD_WIDTH = 270


class LevelsMixin:
    def show_learning_levels(self) -> None:
        self._levels_view = LevelsView(self)
        self._levels_view.build()


class LevelsView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.controller = ClubPagesController(host)
        self.level_id: int | None = None
        self.entries: dict[str, Any] = {}

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("club.level.title"), t("club.level.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        form = host._make_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        for chave, rotulo in (
            ("name", t("club.level.field.name")),
            ("display_order", t("club.level.field.order")),
            ("description", t("club.level.field.description")),
        ):
            self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.active_check = pilha.widget(ctk.CTkCheckBox(form, text=t("club.level.field.active")))
        self.active_check.select()
        pilha.submit(self._save)
        host._grid_form_buttons(
            form,
            [
                (t("club.level.action.new"), self.clear_form),
                (t("club.level.action.save"), self._save),
                (t("club.level.action.toggle"), self._toggle),
            ],
            pilha.row,
        )

        lista = host._make_panel(body)
        lista.grid(row=0, column=1, sticky="nsew")
        lista.grid_columnconfigure(0, weight=1)
        lista.grid_rowconfigure(0, weight=1)
        colunas = level_columns()
        self.tree = host._make_tree(
            lista,
            [code for code, _, _ in colunas],
            {code: titulo for code, titulo, _ in colunas},
            {code: largura for code, _, largura in colunas},
        )
        self.tree.grid(row=0, column=0, padx=12, pady=12, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.reload()

    def reload(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for nivel in self.controller.levels():
            self.tree.insert("", "end", values=level_row(nivel))

    def clear_form(self) -> None:
        self.level_id = None
        fill_entries(self.entries, {})
        self.active_check.select()
        self.tree.selection_remove(*self.tree.selection())

    def _on_select(self) -> None:
        level_id = selected_id(self.tree)
        nivel = self.controller.level(level_id) if level_id else None
        if not nivel:
            return
        self.level_id = int(nivel["id"])
        fill_entries(
            self.entries,
            {
                "name": str(nivel.get("name") or ""),
                "display_order": str(nivel.get("display_order") or 0),
                "description": str(nivel.get("description") or ""),
            },
        )
        if nivel.get("active"):
            self.active_check.select()
        else:
            self.active_check.deselect()

    def _form(self) -> LevelForm:
        return LevelForm(
            name=self.entries["name"].get(),
            display_order=self.entries["display_order"].get(),
            description=self.entries["description"].get(),
            active=bool(self.active_check.get()),
        )

    def _save(self) -> None:
        try:
            self.controller.save_level(self._form(), self.level_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.clear_form()
        self.reload()

    def _toggle(self) -> None:
        level_id = self.level_id
        try:
            self.controller.toggle_level(level_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.reload()
        if level_id:
            select_row(self.tree, level_id, self._on_select, self.clear_form)
