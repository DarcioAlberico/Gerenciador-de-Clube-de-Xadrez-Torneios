"""Membros — as abas laterais do cadastro (B-6): frequência, títulos, desligamento,
patrimônio, integração online e contato.

Cada aba é uma classe pequena com ``build(parent)`` e ``load(member)``. Correções
que vieram com a migração:

- frequência e títulos tinham botões "Add"/"Del" em inglês, ficavam mudos sem
  membro selecionado ou com campo vazio, excluíam sem perguntar e não
  tratavam erro de permissão;
- "Desligar membro" não pedia confirmação.
"""
from __future__ import annotations

import webbrowser
from collections.abc import Callable, Mapping
from typing import Any

import customtkinter as ctk

from ...components import danger_button, primary_button, secondary_button, while_alive
from ...i18n import t
from ...support import font_section
from ..shared.tables import selected_id
from .controller import MembersController
from .state import (
    best_online_ratings,
    loan_columns,
    mailto_url,
    online_fields,
    presence_columns,
    title_columns,
    whatsapp_url,
)

# Verde da marca WhatsApp: não acompanha o tema — é identidade de terceiro.
WHATSAPP_VERDE = "#25D366"
WHATSAPP_VERDE_HOVER = "#128C7E"
FIELD_WIDTH = 250


def _set(entry: Any, valor: Any) -> None:
    entry.delete(0, "end")
    if valor not in (None, ""):
        entry.insert(0, str(valor))


class _Tab:
    """Base: acesso ao host, ao controlador e ao membro selecionado."""

    def __init__(self, host: Any, controller: MembersController, member_id: Callable[[], int | None]) -> None:
        self.host = host
        self.controller = controller
        self.member_id = member_id

    def _attempt(self, acao: Callable[[], Any]) -> bool:
        try:
            acao()
            return True
        except Exception as exc:
            self.host._show_error(exc)
            return False

    def _tree(self, parent: Any, columns: tuple[tuple[str, str, int], ...]) -> Any:
        holder = ctk.CTkFrame(parent, fg_color="transparent")
        holder.pack(fill="x", pady=5)
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        return self.host._make_tree(
            holder,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
            visible_rows=8,
        )

    def _fill(self, tree: Any, rows: list[tuple[Any, ...]]) -> None:
        tree.delete(*tree.get_children())
        for valores in rows:
            tree.insert("", "end", values=valores)

    def _delete_selected(self, tree: Any, title: str, message: str, remove: Callable[[int], None]) -> None:
        item_id = selected_id(tree)
        if not item_id:
            self.host._show_warning(t("members.error.select_row"))
            return
        if not self.host._confirm_action(title, message, danger=True):
            return
        if self._attempt(lambda: remove(item_id)):
            self.load()

    def build(self, parent: Any) -> None:  # pragma: no cover - sobrescrito
        raise NotImplementedError

    def load(self, member: Mapping[str, Any] | None = None) -> None:  # pragma: no cover - sobrescrito
        raise NotImplementedError


class PresenceTab(_Tab):
    def build(self, parent: Any) -> None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=5, pady=5)
        self.tree = self._tree(frame, presence_columns())
        self.date_entry = self.host._make_date_entry(frame, width=200)
        self.date_entry.pack(pady=2)
        self.event_entry = ctk.CTkEntry(frame, placeholder_text=t("members.presence.field.event"), width=200)
        self.event_entry.pack(pady=2)
        botoes = ctk.CTkFrame(frame, fg_color="transparent")
        botoes.pack(pady=5)
        primary_button(botoes, t("members.presence.action.add"), self._add, width=90).pack(side="left", padx=2)
        danger_button(botoes, t("members.presence.action.remove"), self._remove, width=90).pack(side="left", padx=2)

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        self._fill(self.tree, self.controller.presences(self.member_id()))

    def _add(self) -> None:
        def registrar() -> None:
            self.host._refuse_invalid_dates(self.date_entry)
            self.controller.add_presence(self.member_id(), self.date_entry.get(), self.event_entry.get())

        if self._attempt(registrar):
            self.event_entry.delete(0, "end")
            self.load()

    def _remove(self) -> None:
        self._delete_selected(
            self.tree,
            t("members.presence.delete.title"),
            t("members.presence.delete.message"),
            self.controller.remove_presence,
        )


class TitlesTab(_Tab):
    def build(self, parent: Any) -> None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=5, pady=5)
        self.tree = self._tree(frame, title_columns())
        self.name_entry = ctk.CTkEntry(frame, placeholder_text=t("members.title.field.name"), width=200)
        self.name_entry.pack(pady=2)
        self.date_entry = self.host._make_date_entry(frame, width=200)
        self.date_entry.pack(pady=2)
        self.issuer_entry = ctk.CTkEntry(frame, placeholder_text=t("members.title.field.issuer"), width=200)
        self.issuer_entry.pack(pady=2)
        botoes = ctk.CTkFrame(frame, fg_color="transparent")
        botoes.pack(pady=5)
        primary_button(botoes, t("members.title.action.add"), self._add, width=90).pack(side="left", padx=2)
        danger_button(botoes, t("members.title.action.remove"), self._remove, width=90).pack(side="left", padx=2)

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        self._fill(self.tree, self.controller.titles(self.member_id()))

    def _add(self) -> None:
        def registrar() -> None:
            self.host._refuse_invalid_dates(self.date_entry)
            self.controller.add_title(
                self.member_id(), self.name_entry.get(), self.date_entry.get(), self.issuer_entry.get()
            )

        if self._attempt(registrar):
            self.name_entry.delete(0, "end")
            self.issuer_entry.delete(0, "end")
            self.load()

    def _remove(self) -> None:
        self._delete_selected(
            self.tree,
            t("members.title.delete.title"),
            t("members.title.delete.message"),
            self.controller.remove_title,
        )


class DepartureTab(_Tab):
    def __init__(self, *args: Any, on_done: Callable[[], None]) -> None:
        super().__init__(*args)
        self.on_done = on_done

    def build(self, parent: Any) -> None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=5, pady=5)
        ctk.CTkLabel(frame, text=t("members.departure.field.date")).pack(anchor="w", pady=(5, 0))
        self.date_entry = self.host._make_date_entry(frame, width=FIELD_WIDTH)
        self.date_entry.pack(fill="x")
        ctk.CTkLabel(frame, text=t("members.departure.field.reason")).pack(anchor="w", pady=(10, 0))
        self.reason_entry = ctk.CTkEntry(frame, width=FIELD_WIDTH)
        self.reason_entry.pack(fill="x")
        ctk.CTkLabel(frame, text=t("members.departure.field.notes")).pack(anchor="w", pady=(10, 0))
        self.notes_entry = ctk.CTkEntry(frame, width=FIELD_WIDTH)
        self.notes_entry.pack(fill="x")
        danger_button(frame, t("members.departure.action"), self._deactivate).pack(pady=20)

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        dados = member or {}
        _set(self.date_entry, dados.get("departure_date"))
        _set(self.reason_entry, dados.get("departure_reason"))
        _set(self.notes_entry, dados.get("transfer_notes"))

    def _deactivate(self) -> None:
        try:
            self.controller.require_member(self.member_id())
            self.host._refuse_invalid_dates(self.date_entry)
        except Exception as exc:
            self.host._show_error(exc)
            return
        if not self.host._confirm_action(
            t("members.departure.confirm.title"), t("members.departure.confirm.message"), danger=True
        ):
            return
        if self._attempt(
            lambda: self.controller.deactivate(
                self.member_id(), self.reason_entry.get(), self.date_entry.get(), self.notes_entry.get()
            )
        ):
            self.host._show_toast(t("members.departure.done"), kind="success")
            self.on_done()


class LoansTab(_Tab):
    def build(self, parent: Any) -> None:
        holder = self.host._make_panel(parent)
        holder.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)
        columns = loan_columns()
        self.tree = self.host._make_tree(
            holder,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
        )

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        self._fill(self.tree, self.controller.loans(self.member_id()))


class IntegrationTab(_Tab):
    """Usuários online e ratings — gravados junto com o cadastro (``entries`` da view)."""

    def __init__(self, *args: Any, entries: dict[str, Any]) -> None:
        super().__init__(*args)
        self.entries = entries

    def build(self, parent: Any) -> None:
        frame = self.host._make_scrollable_panel(parent)
        frame.pack(fill="both", expand=True)
        linha = 0
        for chave, rotulo in online_fields():
            ctk.CTkLabel(frame, text=rotulo).grid(row=linha, column=0, padx=16, pady=(16, 0), sticky="w")
            entrada = ctk.CTkEntry(frame, width=FIELD_WIDTH if "username" in chave else 150)
            entrada.grid(row=linha + 1, column=0, padx=16, pady=(2, 0), sticky="ew" if "username" in chave else "w")
            self.entries[chave] = entrada
            linha += 2
        self.sync_button = primary_button(frame, t("members.online.action.sync"), self._sync)
        self.sync_button.grid(row=linha, column=0, padx=16, pady=16, sticky="ew")

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        """Os campos são preenchidos com o cadastro (view)."""

    def _usernames(self) -> tuple[str, str]:
        return (
            self.entries["lichess_username"].get().strip(),
            self.entries["chesscom_username"].get().strip(),
        )

    def _sync(self) -> None:
        consultados = self._usernames()
        lichess, chesscom = consultados
        if not lichess and not chesscom:
            self.host._show_warning(t("members.online.error.username"))
            return

        def consultar() -> tuple[int, int]:
            """Consulta as plataformas (rede) — fora da thread da UI."""
            from src.services.integration_service import IntegrationService

            servico = IntegrationService()
            ratings = []
            if lichess:
                ratings.append(servico.fetch_lichess_ratings(lichess))
            if chesscom:
                ratings.append(servico.fetch_chesscom_ratings(chesscom))
            return best_online_ratings(*ratings)

        def aplicar(resultado: tuple[int, int]) -> None:
            blitz, rapido = resultado
            # A consulta demora: o formulário pode já ser o de outro membro.
            if not self.sync_button.winfo_exists() or self._usernames() != consultados:
                usuarios = " / ".join(filter(None, consultados))
                self.host._show_info(t("members.online.moved", users=usuarios, blitz=blitz, rapid=rapido))
                return
            _set(self.entries["online_blitz_rating"], blitz)
            _set(self.entries["online_rapid_rating"], rapido)
            self.host._show_info(t("members.online.done", blitz=blitz, rapid=rapido))

        self.host._run_background(
            consultar,
            on_success=aplicar,
            busy_message=t("members.online.busy"),
            busy_widget=self.sync_button,
        )


class ContactTab(_Tab):
    def __init__(self, *args: Any, entries: dict[str, Any]) -> None:
        super().__init__(*args)
        self.entries = entries

    def build(self, parent: Any) -> None:
        frame = self.host._make_scrollable_panel(parent)
        frame.pack(fill="both", expand=True)
        ctk.CTkLabel(frame, text=t("members.contact.section"), font=font_section()).grid(
            row=0, column=0, padx=16, pady=(16, 8), sticky="w"
        )
        ctk.CTkButton(
            frame,
            text=t("members.contact.whatsapp"),
            command=self._whatsapp,
            fg_color=WHATSAPP_VERDE,
            hover_color=WHATSAPP_VERDE_HOVER,
        ).grid(row=1, column=0, padx=16, pady=8, sticky="ew")
        secondary_button(frame, t("members.contact.email"), self._email).grid(
            row=2, column=0, padx=16, pady=8, sticky="ew"
        )

    def load(self, member: Mapping[str, Any] | None = None) -> None:
        """Usa o telefone e o e-mail do formulário — nada a carregar."""

    def _whatsapp(self) -> None:
        url = whatsapp_url(self.entries["phone"].get())
        if url is None:
            self.host._show_warning(t("members.contact.no_phone"))
            return
        webbrowser.open(url)

    def _email(self) -> None:
        url = mailto_url(self.entries["email"].get())
        if url is None:
            self.host._show_warning(t("members.contact.no_email"))
            return
        webbrowser.open(url)
