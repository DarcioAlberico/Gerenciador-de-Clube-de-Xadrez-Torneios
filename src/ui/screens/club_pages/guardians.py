"""Responsáveis (B-6): contatos responsáveis e o vínculo deles com os alunos.

Correções que vieram com a migração: "Remover vínculo" excluía sem perguntar;
e o menu de membros mostrava "()" vazio para quem não tem clube.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...components import debounce
from ...i18n import t
from ...support import MEMBER_STATUS_LABELS
from ..shared.tables import fill_entries, make_tree, select_row, selected_id
from .controller import ClubPagesController
from .state import (
    LinkForm,
    guardian_columns,
    guardian_fields,
    guardian_filter_key,
    guardian_filter_labels,
    guardian_row,
    linked_columns,
    linked_row,
    member_option_label,
    minor_columns,
    minor_row,
)

FIELD_WIDTH = 260


class GuardiansMixin:
    def show_guardians(self) -> None:
        self._guardians_view = GuardiansView(self)
        self._guardians_view.build()


class GuardiansView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.controller = ClubPagesController(host)
        self.guardian_id: int | None = None
        self.entries: dict[str, Any] = {}
        self.member_map: dict[str, int] = {}
        self.linked: dict[str, int] = {}  # linha da árvore → membro

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("club.guardian.title"), t("club.guardian.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_right(body)
        self.clear_form()
        self.filter_option.set(guardian_filter_labels()["all"])
        self.reload_member_options()
        self.reload_guardians()
        self.reload_minors()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        linha = 0
        for chave, rotulo in guardian_fields():
            ctk.CTkLabel(form, text=rotulo).grid(row=linha, column=0, padx=16, pady=(8, 0), sticky="w")
            entrada = ctk.CTkEntry(form, width=FIELD_WIDTH)
            entrada.grid(row=linha + 1, column=0, padx=16, pady=(2, 0), sticky="ew")
            self.entries[chave] = entrada
            linha += 2
        self.active_check = ctk.CTkCheckBox(form, text=t("club.guardian.field.active"))
        self.active_check.grid(row=linha, column=0, padx=16, pady=(10, 2), sticky="w")
        self.active_check.select()
        host._grid_form_buttons(
            form,
            [
                (t("club.guardian.action.new"), self.clear_form),
                (t("club.guardian.action.add"), self._add),
                (t("club.guardian.action.update"), self._update),
                (t("club.guardian.action.toggle"), self._toggle),
                (t("club.guardian.action.link"), self._link),
                (t("club.guardian.action.unlink"), self._unlink),
            ],
            linha + 1,
        )

    def _build_right(self, body: ctk.CTkFrame) -> None:
        host = self.host
        direita = ctk.CTkFrame(body, fg_color="transparent")
        direita.grid(row=0, column=1, sticky="nsew")
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=2)
        direita.grid_rowconfigure(3, weight=1)
        direita.grid_rowconfigure(5, weight=1)

        filtros = ctk.CTkFrame(direita, fg_color="transparent")
        filtros.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        filtros.grid_columnconfigure(0, weight=1)
        self.search_entry = ctk.CTkEntry(filtros, placeholder_text=t("club.guardian.filter.search"))
        self.search_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.filter_option = ctk.CTkOptionMenu(
            filtros, values=list(guardian_filter_labels().values()), width=130,
            command=lambda _v: self.reload_guardians(),
        )
        self.filter_option.grid(row=0, column=1)

        self.guardian_tree = make_tree(host, direita, 1, guardian_columns(), pady=(0, 12))
        self._build_link_panel(direita)
        self.linked_tree = make_tree(host, direita, 3, linked_columns(), pady=(0, 12))
        cabecalho = ctk.CTkFrame(direita, fg_color="transparent")
        cabecalho.grid(row=4, column=0, sticky="ew")
        cabecalho.grid_columnconfigure(0, weight=1)
        host._section_title(cabecalho, t("club.minor.section")).grid(row=0, column=0, sticky="w")
        self.minors_tree = make_tree(host, direita, 5, minor_columns())

        self.guardian_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.search_entry.bind("<KeyRelease>", debounce(self.search_entry, self.reload_guardians))

    def _build_link_panel(self, direita: Any) -> None:
        painel = self.host._make_panel(direita)
        painel.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(painel, text=t("club.link.field.member")).grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        self.member_option = ctk.CTkOptionMenu(painel, values=[t("club.option.no_members")], width=280)
        self.member_option.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")
        ctk.CTkLabel(painel, text=t("club.link.field.relationship")).grid(row=0, column=1, padx=8, pady=(10, 2), sticky="w")
        self.relationship_entry = ctk.CTkEntry(painel, width=180)
        self.relationship_entry.grid(row=1, column=1, padx=8, pady=(0, 10), sticky="ew")
        ctk.CTkLabel(painel, text=t("club.link.field.notes")).grid(row=0, column=2, padx=8, pady=(10, 2), sticky="w")
        self.link_notes_entry = ctk.CTkEntry(painel, width=170)
        self.link_notes_entry.grid(row=1, column=2, padx=8, pady=(0, 10), sticky="ew")
        self.primary_check = ctk.CTkCheckBox(painel, text=t("club.link.field.primary"))
        self.primary_check.grid(row=1, column=3, padx=8, pady=(0, 10), sticky="w")
        self.emergency_check = ctk.CTkCheckBox(painel, text=t("club.link.field.emergency"))
        self.emergency_check.grid(row=1, column=4, padx=8, pady=(0, 10), sticky="w")

    # ---- Leitura ---------------------------------------------------------- #

    def reload_member_options(self) -> None:
        self.member_map = {
            member_option_label(m["id"], self.host._member_display_name(m), m.get("club_name")): int(m["id"])
            for m in self.controller.members()
        }
        valores = list(self.member_map) or [t("club.option.no_members")]
        self.member_option.configure(values=valores)
        self.member_option.set(valores[0])

    def reload_guardians(self) -> None:
        self.guardian_tree.delete(*self.guardian_tree.get_children())
        escopo = guardian_filter_key(self.filter_option.get())
        for responsavel in self.controller.guardians(self.search_entry.get(), escopo):
            self.guardian_tree.insert("", "end", values=guardian_row(responsavel))

    def reload_linked(self) -> None:
        self.linked_tree.delete(*self.linked_tree.get_children())
        self.linked = {}
        for item in self.controller.linked_members(self.guardian_id):
            linha = self.linked_tree.insert("", "end", values=linked_row(item, MEMBER_STATUS_LABELS))
            self.linked[linha] = int(item["member_id"])

    def reload_minors(self) -> None:
        self.minors_tree.delete(*self.minors_tree.get_children())
        for membro in self.controller.minors_without_guardian():
            self.minors_tree.insert("", "end", values=minor_row(membro))

    def _reset_link_fields(self) -> None:
        self.relationship_entry.delete(0, "end")
        self.link_notes_entry.delete(0, "end")
        self.primary_check.deselect()
        self.emergency_check.deselect()

    def clear_form(self) -> None:
        self.guardian_id = None
        fill_entries(self.entries, {})
        self.active_check.select()
        self.guardian_tree.selection_remove(*self.guardian_tree.selection())
        self.reload_linked()
        self._reset_link_fields()

    def _on_select(self) -> None:
        guardian_id = selected_id(self.guardian_tree)
        responsavel = self.controller.guardian(guardian_id) if guardian_id else None
        if not responsavel:
            return
        self.guardian_id = int(responsavel["id"])
        fill_entries(self.entries, {chave: str(responsavel.get(chave) or "") for chave in self.entries})
        if responsavel.get("active"):
            self.active_check.select()
        else:
            self.active_check.deselect()
        self.reload_linked()

    def _payload(self) -> dict[str, Any]:
        dados: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.entries.items()}
        dados["active"] = self.active_check.get()
        return dados

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Any) -> Any:
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _add(self) -> None:
        guardian_id = self._attempt(lambda: self.controller.create_guardian(self._payload()))
        if guardian_id:
            self.clear_form()
            self.reload_guardians()
            select_row(self.guardian_tree, guardian_id, self._on_select, self.clear_form)
            self.reload_member_options()

    def _update(self) -> None:
        guardian_id = self._attempt(lambda: self.controller.update_guardian(self.guardian_id, self._payload()))
        if guardian_id:
            self.reload_guardians()
            select_row(self.guardian_tree, guardian_id, self._on_select, self.clear_form)

    def _toggle(self) -> None:
        def alternar() -> bool:
            self.controller.toggle_guardian(self.guardian_id)
            return True

        if self._attempt(alternar):
            self.clear_form()
            self.reload_guardians()

    def _after_link_change(self) -> None:
        self.reload_linked()
        self.reload_guardians()
        self.reload_minors()
        if self.guardian_id:
            for item in self.guardian_tree.get_children():
                if int(self.guardian_tree.item(item, "values")[0]) == self.guardian_id:
                    self.guardian_tree.selection_set(item)
                    break

    def _link(self) -> None:
        formulario = LinkForm(
            guardian_id=self.guardian_id,
            member_id=self.member_map.get(self.member_option.get()),
            relationship=self.relationship_entry.get(),
            primary_contact=bool(self.primary_check.get()),
            emergency_contact=bool(self.emergency_check.get()),
            notes=self.link_notes_entry.get(),
        )

        def vincular() -> bool:
            self.controller.link(formulario)
            return True

        if self._attempt(vincular):
            self._reset_link_fields()
            self._after_link_change()

    def _unlink(self) -> None:
        selecionado = self.linked_tree.selection()
        member_id = self.linked.get(selecionado[0]) if selecionado else None
        if not self.guardian_id or not member_id:
            self.host._show_warning(t("club.error.select_link"))
            return
        if not self.host._confirm_action(t("club.link.delete.title"), t("club.link.delete.message"), danger=True):
            return

        def desvincular() -> bool:
            self.controller.unlink(self.guardian_id, member_id)
            return True

        if self._attempt(desvincular):
            self._after_link_change()
