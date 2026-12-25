"""Clubes, escolas e turmas (B-6): painel do clube, unidades e turmas.

Correção que veio com a migração: ao abrir, a tela marcava a **primeira
unidade como selecionada** só por dentro — o formulário aparecia vazio, como
"Nova unidade". Quem digitava uma unidade nova e salvava **sobrescrevia a
primeira** (``save_profile`` com id atualiza). Agora a primeira unidade abre
selecionada na tabela, com os dados no formulário: o que se vê é o que se edita.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...components import FormStack, primary_button, secondary_button
from ...i18n import t
from ...support import CLUB_KIND_LABELS, CLUB_KIND_VALUES, THEME_TEXT_SUB
from ..shared.record_form import SaveLabel
from ..shared.tables import fill_entries, make_tree, select_row, selected_id
from .controller import ClubPagesController
from .state import (
    DEFAULT_KIND,
    class_columns,
    class_fields,
    class_row,
    club_columns,
    club_fields,
    club_row,
    dashboard_columns,
    summary_cards,
)

FIELD_WIDTH = 270


class UnitsMixin:
    def show_club(self) -> None:
        self._club_view = UnitsView(self)
        self._club_view.build()


class UnitsView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.controller = ClubPagesController(host)
        self.club_id: int | None = None
        self.class_id: int | None = None
        self.entries: dict[str, Any] = {}
        self.class_entries: dict[str, Any] = {}

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("club.title"), t("club.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        direita = ctk.CTkScrollableFrame(body, fg_color="transparent", corner_radius=0)
        direita.grid(row=0, column=1, sticky="nsew")
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(2, weight=1, minsize=118)
        direita.grid_rowconfigure(4, weight=1, minsize=118)
        self._build_dashboard(direita)
        self.club_tree = make_tree(host, direita, 2, club_columns(), pady=(0, 12))
        self._build_class_form(direita)
        self.class_tree = make_tree(host, direita, 4, class_columns())
        self.club_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_club_select())
        self.class_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_class_select())

        self.clear_club_form()
        self.reload_clubs()
        clubes = self.controller.clubs()
        if clubes:
            # A primeira unidade abre SELECIONADA de verdade (formulário cheio),
            # e não só por dentro: salvar edita o que está na tela.
            select_row(self.club_tree, int(clubes[0]["id"]), self._on_club_select, self.clear_club_form)

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        for chave, rotulo in club_fields():
            self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.kind_option = pilha.select(t("club.field.kind"), list(CLUB_KIND_VALUES), width=FIELD_WIDTH)
        self.active_check = pilha.widget(ctk.CTkCheckBox(form, text=t("club.field.active")))
        self.active_check.select()
        pilha.submit(self._save_club)
        pilha.widget(secondary_button(form, t("club.action.new"), self.clear_club_form))
        salvar = pilha.widget(primary_button(form, t("club.action.save"), self._save_club))
        self.save_label = SaveLabel(salvar, t("club.action.save"))
        pilha.widget(secondary_button(form, t("club.action.members"), host.show_members))

    def _build_dashboard(self, direita: Any) -> None:
        host = self.host
        painel = host._make_panel(direita)
        painel.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        dados = self.controller.dashboard()
        cartoes = summary_cards(dados)
        for indice, (rotulo, valor) in enumerate(cartoes):
            painel.grid_columnconfigure(indice, weight=1)
            host._kpi_card(painel, rotulo, valor).grid(row=0, column=indice, padx=6, pady=8, sticky="ew")
        colunas = host._make_panel(direita)
        colunas.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for indice, (titulo, linhas) in enumerate(dashboard_columns(dados)):
            colunas.grid_columnconfigure(indice, weight=1)
            secao = ctk.CTkFrame(colunas, fg_color="transparent")
            secao.grid(row=0, column=indice, padx=12, pady=8, sticky="nsew")
            host._section_title(secao, titulo, subsection=True).pack(anchor="w")
            for linha in linhas:
                ctk.CTkLabel(secao, text=linha, text_color=THEME_TEXT_SUB, wraplength=230, justify="left").pack(
                    anchor="w", pady=(2, 0)
                )

    def _build_class_form(self, direita: Any) -> None:
        secao = self.host._make_panel(direita)
        secao.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        for coluna in range(3):
            secao.grid_columnconfigure(coluna, weight=1)
        for chave, rotulo, largura, linha, coluna in class_fields():
            margem = (12 if coluna == 0 else 4, 4)
            ctk.CTkLabel(secao, text=rotulo).grid(row=linha, column=coluna, padx=margem, pady=(10, 2), sticky="w")
            entrada = ctk.CTkEntry(secao, width=largura)
            entrada.grid(row=linha + 1, column=coluna, padx=margem, pady=(0, 10), sticky="ew")
            self.class_entries[chave] = entrada
        self.class_active_check = ctk.CTkCheckBox(secao, text=t("club.class.field.active"))
        self.class_active_check.grid(row=3, column=2, padx=8, pady=(0, 10), sticky="w")
        self.class_active_check.select()
        acoes = ctk.CTkFrame(secao, fg_color="transparent")
        acoes.grid(row=4, column=0, columnspan=3, padx=12, pady=(0, 10), sticky="ew")
        acoes.grid_columnconfigure(0, weight=1)
        acoes.grid_columnconfigure(1, weight=1)
        secondary_button(acoes, t("club.class.action.new"), self.clear_class_form).grid(
            row=0, column=0, padx=(0, 4), sticky="ew"
        )
        primary_button(acoes, t("club.class.action.save"), self._save_class).grid(row=0, column=1, padx=(4, 0), sticky="ew")
        secondary_button(acoes, t("club.class.action.students"), self._jump_to_members).grid(
            row=1, column=0, columnspan=2, pady=(8, 0), sticky="ew"
        )

    # ---- Leitura ---------------------------------------------------------- #

    def reload_clubs(self) -> None:
        self.club_tree.delete(*self.club_tree.get_children())
        for clube in self.controller.clubs():
            self.club_tree.insert("", "end", values=club_row(clube, CLUB_KIND_LABELS))

    def reload_classes(self) -> None:
        self.class_tree.delete(*self.class_tree.get_children())
        for turma in self.controller.classes(self.club_id):
            self.class_tree.insert("", "end", values=class_row(turma))

    def clear_club_form(self) -> None:
        self.club_id = None
        self.save_label.show(None)
        fill_entries(self.entries, {})
        self.kind_option.set(CLUB_KIND_LABELS[DEFAULT_KIND])
        self.active_check.select()
        self.club_tree.selection_remove(*self.club_tree.selection())
        self.clear_class_form()
        self.reload_classes()

    def clear_class_form(self) -> None:
        self.class_id = None
        fill_entries(self.class_entries, {})
        self.class_active_check.select()

    def _on_club_select(self) -> None:
        club_id = selected_id(self.club_tree)
        clube = self.controller.club(club_id) if club_id else None
        if not clube:
            return
        self.club_id = int(clube["id"])
        self.save_label.show(str(clube.get("name") or ""))
        fill_entries(self.entries, {chave: str(clube.get(chave) or "") for chave in self.entries})
        tipo = str(clube.get("kind") or DEFAULT_KIND)
        self.kind_option.set(CLUB_KIND_LABELS.get(tipo, CLUB_KIND_LABELS[DEFAULT_KIND]))
        if clube.get("active"):
            self.active_check.select()
        else:
            self.active_check.deselect()
        self.clear_class_form()
        self.reload_classes()

    def _on_class_select(self) -> None:
        class_id = selected_id(self.class_tree)
        turma = self.controller.class_info(class_id) if class_id else None
        if not turma:
            return
        self.class_id = int(turma["id"])
        fill_entries(self.class_entries, {chave: str(turma.get(chave) or "") for chave in self.class_entries})
        if turma.get("active"):
            self.class_active_check.select()
        else:
            self.class_active_check.deselect()

    # ---- Ações ------------------------------------------------------------ #

    def _save_club(self) -> None:
        payload: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.entries.items()}
        payload["kind"] = CLUB_KIND_VALUES[self.kind_option.get()]
        payload["active"] = self.active_check.get()
        try:
            salvo = self.controller.save_club(payload, self.club_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.reload_clubs()
        select_row(self.club_tree, salvo, self._on_club_select, self.clear_club_form)
        self.host._show_toast(t("club.toast.saved"), kind="success")

    def _save_class(self) -> None:
        payload: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.class_entries.items()}
        payload["active"] = self.class_active_check.get()
        try:
            self.controller.save_class(self.club_id, payload, self.class_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.clear_class_form()
        self.reload_classes()
        club_id = self.club_id
        self.reload_clubs()
        if club_id:
            # Recarregar a tabela de unidades tira a seleção; volta para a mesma.
            for item in self.club_tree.get_children():
                if int(self.club_tree.item(item, "values")[0]) == club_id:
                    self.club_tree.selection_set(item)
                    break
            self.club_id = club_id

    def _jump_to_members(self) -> None:
        if not self.class_id:
            self.host._show_warning(t("club.error.select_class"))
            return
        self.host.show_members(initial_class_id=self.class_id)
