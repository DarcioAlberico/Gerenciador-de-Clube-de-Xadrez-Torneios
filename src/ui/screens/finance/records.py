"""Financeiro — o molde das abas "Fluxo de Caixa" e "Patrocínios" (B-6).

As duas abas são o mesmo desenho: formulário à esquerda, tabela à direita e
Salvar / Novo / Excluir. Antes cada uma repetia o desenho com defeitos
diferentes — o Fluxo de Caixa **não tinha botão nenhum** (salvar e excluir
existiam, mas ninguém os chamava), e as duas excluíam sem perguntar e sem
tratar erro, mostrando o erro de salvar como toast em vez do diálogo de erro.
Aqui o desenho é um só, e as abas dizem só o que muda.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import customtkinter as ctk

from ...components import DangerAction, FormStack
from .controller import FinanceController
from ..shared.record_form import after_save
from ..shared.tables import fill_entries, make_tree, selected_id
from .state import FinanceState

FIELD_WIDTH = 260


class RecordTab:
    """Uma aba de cadastro simples. As subclasses preenchem os ganchos abaixo."""

    #: chave do ``FinanceState`` que guarda a seleção desta aba
    state_key = ""

    def __init__(
        self, host: Any, controller: FinanceController, state: FinanceState, on_change: Any = None
    ) -> None:
        self.host = host
        self.controller = controller
        self.state = state
        self.on_change = on_change
        self.entries: dict[str, Any] = {}

    # ---- Ganchos ---------------------------------------------------------- #

    def section_title(self) -> str:
        raise NotImplementedError

    def fields(self) -> tuple[tuple[str, str], ...]:
        raise NotImplementedError

    def columns(self) -> tuple[tuple[str, str, int], ...]:
        raise NotImplementedError

    def actions(self) -> tuple[str, str, str]:
        """Rótulos de salvar, novo e excluir."""
        raise NotImplementedError

    def build_extra_fields(self, pilha: FormStack) -> None:
        """Campos antes dos de texto (o tipo da transação)."""

    def build_field(self, pilha: FormStack, key: str, label: str) -> Any:
        return pilha.text(label, width=FIELD_WIDTH)

    def rows(self) -> list[tuple[Any, ...]]:
        raise NotImplementedError

    def record(self, record_id: int) -> Mapping[str, Any] | None:
        raise NotImplementedError

    def fill_form(self, record: Mapping[str, Any]) -> None:
        raise NotImplementedError

    def reset_form(self) -> None:
        fill_entries(self.entries, {})

    def save(self) -> int:
        raise NotImplementedError

    def require(self, record_id: int | None) -> int:
        raise NotImplementedError

    def delete(self, record_id: int) -> None:
        raise NotImplementedError

    def messages(self) -> dict[str, str]:
        """Textos de ``saved``, ``deleted``, ``delete_title`` e ``delete_message``."""
        raise NotImplementedError

    # ---- Estado ----------------------------------------------------------- #

    @property
    def selected(self) -> int | None:
        return getattr(self.state, self.state_key)

    @selected.setter
    def selected(self, value: int | None) -> None:
        setattr(self.state, self.state_key, value)

    # ---- Montagem --------------------------------------------------------- #

    def build(self, parent: Any) -> None:
        host = self.host
        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        pilha.section(self.section_title())
        self.build_extra_fields(pilha)
        for chave, rotulo in self.fields():
            self.entries[chave] = self.build_field(pilha, chave, rotulo)
        pilha.submit(self._save)
        salvar, novo, excluir = self.actions()
        host._grid_form_buttons(
            form,
            [(salvar, self._save), (novo, self.clear_form), DangerAction(excluir, self._delete)],
            pilha.row,
        )

        area = ctk.CTkFrame(body, fg_color="transparent")
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(0, weight=1)
        self.tree = make_tree(host, area, 0, self.columns())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.clear_form()
        self.reload()

    # ---- Leitura ---------------------------------------------------------- #

    def reload(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for valores in self.rows():
            self.tree.insert("", "end", values=valores)

    def clear_form(self) -> None:
        self.selected = None
        self.reset_form()
        self.tree.selection_remove(*self.tree.selection())

    def _on_select(self) -> None:
        record_id = selected_id(self.tree)
        registro = self.record(record_id) if record_id else None
        if not registro:
            return
        self.selected = int(registro["id"])
        self.fill_form(registro)

    def _changed(self) -> None:
        self.reload()
        if self.on_change is not None:
            self.on_change()

    # ---- Ações ------------------------------------------------------------ #

    def _save(self) -> None:
        editando = self.selected
        try:
            record_id = self.save()
        except Exception as exc:
            self.host._show_error(exc)
            return
        self._changed()
        after_save(self.tree, record_id, editing=editando, reopen=self._on_select, clear=self.clear_form)
        self.host._show_toast(self.messages()["saved"], kind="success")

    def _delete(self) -> None:
        try:
            record_id = self.require(self.selected)
        except Exception as exc:
            self.host._show_error(exc)
            return
        textos = self.messages()
        if not self.host._confirm_action(textos["delete_title"], textos["delete_message"], danger=True):
            return
        try:
            self.delete(record_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.clear_form()
        self._changed()
        self.host._show_toast(textos["deleted"], kind="success")

