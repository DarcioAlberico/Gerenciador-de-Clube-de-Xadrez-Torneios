"""Árbitros do torneio — o diálogo "Equipe de Arbitragem" (B-6).

Vincular um árbitro já cadastrado, ou cadastrar e vincular de uma vez. A regra
do cadastro e o formato das linhas moram em [`referees_state.py`](referees_state.py).

Três silêncios que a migração tirou: vincular e remover não tratavam a recusa do
serviço (ela virava exceção solta no callback do Tk), "Vincular" sem árbitro
ativo não fazia nada, e "Remover" sem seleção também não.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...components import Dialog, danger_button, primary_button
from ...i18n import t
from ...support import SPACE_XL, THEME_PANEL_BG, font_section
from .referees_state import (
    CATEGORIES,
    DEFAULT_CATEGORY,
    ROLE_FOR_EXISTING,
    ROLE_FOR_NEW,
    ROLES,
    RefereeRegistration,
    assigned_rows,
    referee_options,
    registration_fields,
)


class TournamentRefereesMixin:
    def show_tournament_referees_dialog(self) -> None:
        if not self._require_tournament():
            return
        TournamentRefereesDialog(self).build()


class TournamentRefereesDialog:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.tournament_id = host.current_tournament_id
        self.ref_map: dict[str, int] = {}

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        self.dialog = Dialog(self.host, t("tournament_referees.title"), size=(900, 550), stretch_rows=(0,))
        main = ctk.CTkFrame(self.dialog, fg_color="transparent")
        main.grid(row=0, column=0, padx=SPACE_XL, pady=SPACE_XL, sticky="nsew")
        main.grid_columnconfigure(0, weight=1, minsize=380)
        main.grid_columnconfigure(1, weight=1, minsize=420)
        main.grid_rowconfigure(0, weight=1)

        esquerda = ctk.CTkScrollableFrame(main, fg_color=THEME_PANEL_BG, corner_radius=8)
        esquerda.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        esquerda.grid_columnconfigure(0, weight=1)
        direita = ctk.CTkFrame(main, fg_color="transparent")
        direita.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=1)

        self._build_assign(esquerda)
        self._build_register(esquerda)
        self._build_list(direita)
        self.refresh_options()
        self.reload()

    def _build_assign(self, coluna: ctk.CTkScrollableFrame) -> None:
        ctk.CTkLabel(coluna, text=t("tournament_referees.section.assign"), font=font_section()).grid(
            row=0, column=0, padx=16, pady=(12, 6), sticky="w"
        )
        form = ctk.CTkFrame(coluna, fg_color="transparent")
        form.grid(row=1, column=0, padx=16, pady=4, sticky="ew")
        form.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(form, text=t("tournament_referees.field.referee")).grid(row=0, column=0, sticky="w", pady=(4, 0))
        self.ref_option = ctk.CTkOptionMenu(form, values=[t("tournament_referees.loading")], width=300)
        self.ref_option.grid(row=1, column=0, sticky="ew", pady=(2, 6))
        ctk.CTkLabel(form, text=t("tournament_referees.field.role")).grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.role_option = ctk.CTkOptionMenu(form, values=list(ROLES), width=300)
        self.role_option.set(ROLE_FOR_EXISTING)
        self.role_option.grid(row=3, column=0, sticky="ew", pady=(2, 10))
        primary_button(form, t("tournament_referees.action.assign"), self.assign).grid(
            row=4, column=0, sticky="ew", pady=(10, 5)
        )

    def _build_register(self, coluna: ctk.CTkScrollableFrame) -> None:
        ctk.CTkLabel(coluna, text=t("tournament_referees.section.register"), font=font_section()).grid(
            row=2, column=0, padx=16, pady=(20, 6), sticky="w"
        )
        form = ctk.CTkFrame(coluna, fg_color="transparent")
        form.grid(row=3, column=0, padx=16, pady=4, sticky="ew")
        form.grid_columnconfigure(1, weight=1)

        self.entries: dict[str, ctk.CTkEntry] = {}
        campos = registration_fields()
        for linha, (chave, rotulo) in enumerate(campos):
            ctk.CTkLabel(form, text=rotulo).grid(row=linha, column=0, padx=(0, 10), pady=4, sticky="w")
            entrada = ctk.CTkEntry(form, width=220)
            entrada.grid(row=linha, column=1, padx=0, pady=4, sticky="ew")
            self.entries[chave] = entrada

        linha = len(campos)
        ctk.CTkLabel(form, text=t("tournament_referees.field.category")).grid(
            row=linha, column=0, padx=(0, 10), pady=4, sticky="w"
        )
        self.category_option = ctk.CTkOptionMenu(form, values=list(CATEGORIES), width=220)
        self.category_option.set(DEFAULT_CATEGORY)
        self.category_option.grid(row=linha, column=1, padx=0, pady=4, sticky="ew")

        ctk.CTkLabel(form, text=t("tournament_referees.field.role_short")).grid(
            row=linha + 1, column=0, padx=(0, 10), pady=4, sticky="w"
        )
        self.role_new_option = ctk.CTkOptionMenu(form, values=list(ROLES), width=220)
        self.role_new_option.set(ROLE_FOR_NEW)
        self.role_new_option.grid(row=linha + 1, column=1, padx=0, pady=4, sticky="ew")

        primary_button(form, t("tournament_referees.action.register"), self.register).grid(
            row=linha + 2, column=0, columnspan=2, sticky="ew", pady=(15, 10)
        )

    def _build_list(self, coluna: ctk.CTkFrame) -> None:
        ctk.CTkLabel(coluna, text=t("tournament_referees.section.assigned"), font=font_section()).grid(
            row=0, column=0, padx=12, pady=(12, 6), sticky="w"
        )
        quadro = ctk.CTkFrame(coluna)
        quadro.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        quadro.grid_columnconfigure(0, weight=1)
        quadro.grid_rowconfigure(0, weight=1)
        self.tree = self.host._make_tree(
            quadro,
            ["id", "name", "role", "category"],
            {
                "id": t("tournament_referees.column.id"),
                "name": t("tournament_referees.column.name"),
                "role": t("tournament_referees.column.role"),
                "category": t("tournament_referees.column.category"),
            },
            {"id": 40, "name": 200, "role": 150, "category": 60},
        )
        self.tree.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        botoes = ctk.CTkFrame(coluna, fg_color="transparent")
        botoes.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        danger_button(botoes, t("tournament_referees.action.remove"), self.remove).pack(side="right")

    # ---- Leitura ---------------------------------------------------------- #

    def refresh_options(self) -> None:
        self.ref_map = referee_options(self.host.referee_service.list_referees(active_only=True))
        valores = list(self.ref_map) or [t("tournament_referees.none_active")]
        self.ref_option.configure(values=valores)
        self.ref_option.set(valores[0])

    def reload(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for valores in assigned_rows(self.host.referee_service.list_tournament_referees(self.tournament_id)):
            self.tree.insert("", "end", values=valores)

    def current_registration(self) -> RefereeRegistration:
        return RefereeRegistration(
            **{chave: entrada.get() for chave, entrada in self.entries.items()},
            category=self.category_option.get(),
            role=self.role_new_option.get(),
        )

    # ---- Ações ------------------------------------------------------------ #

    def assign(self) -> None:
        referee_id = self.ref_map.get(self.ref_option.get())
        if not referee_id:
            self.host._show_toast(t("tournament_referees.error.none_to_assign"), kind="warning")
            return
        try:
            self.host.referee_service.assign_tournament_referee(self.tournament_id, referee_id, self.role_option.get())
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.reload()
        self.host._show_toast(t("tournament_referees.toast.assigned"), kind="success")

    def remove(self) -> None:
        selecionado = self.tree.selection()
        if not selecionado:
            self.host._show_toast(t("tournament_referees.error.select_to_remove"), kind="warning")
            return
        referee_id, nome, papel, *_ = self.tree.item(selecionado[0], "values")
        referee_id = int(referee_id)
        if not self.host._confirm_action(
            t("tournament_referees.remove.title"),
            t("tournament_referees.remove.message", nome=nome, papel=papel),
            danger=True,
        ):
            return
        try:
            self.host.referee_service.remove_tournament_referee(self.tournament_id, referee_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.reload()
        self.host._show_toast(t("tournament_referees.toast.removed"), kind="success")

    def register(self) -> None:
        cadastro = self.current_registration()
        erro = cadastro.validation_error()
        if erro:
            self.host._show_toast(erro, kind="error")
            return
        try:
            novo_id = self.host.referee_service.create_referee(cadastro.payload())
            self.host.referee_service.assign_tournament_referee(self.tournament_id, novo_id, cadastro.role)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.refresh_options()
        self.reload()
        for entrada in self.entries.values():
            entrada.delete(0, "end")
        self.category_option.set(DEFAULT_CATEGORY)
        self.role_new_option.set(ROLE_FOR_NEW)
        self.host._show_toast(t("tournament_referees.toast.registered"), kind="success")
