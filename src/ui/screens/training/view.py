"""Aulas e presenças — a tela (B-6): monta widgets e faz a ponte com o controlador.

Antes: um método de 500 linhas em ``admin_training_finance.py``. Agora a regra
(busca, linhas, menus) é ``state`` e a conversa com o serviço é o
``TrainingController``; aqui sobra montar, ler campo e redesenhar.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import ATTENDANCE_STATUSES, TRAINING_SESSION_STATUSES, TRAINING_SESSION_TYPES

from ...components import FormStack, WrapRow, debounce, secondary_button
from ...i18n import t
from ...support import (
    ATTENDANCE_STATUS_VALUES,
    CLUB_KIND_LABELS,
    TRAINING_STATUS_VALUES,
    TRAINING_TYPE_VALUES,
)
from ..shared.options import OptionMenuState, club_label, id_name_label
from .controller import TrainingController
from .state import (
    DATE_FIELDS,
    DEFAULT_ATTENDANCE,
    DEFAULT_CLUB_ID,
    DEFAULT_STATUS,
    DEFAULT_TYPE,
    SessionForm,
    TrainingState,
    attendance_columns,
    attendance_row,
    session_columns,
    session_fields,
)

FIELD_WIDTH = 260


class TrainingMixin:
    def show_training(self) -> None:
        self._training_view = TrainingView(self)
        self._training_view.build()


class TrainingView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.state = TrainingState()
        self.controller = TrainingController(host.db, host.training_service)
        self.clubs = OptionMenuState(fallback=(t("training.club.default"), DEFAULT_CLUB_ID))
        self.classes = OptionMenuState(none_label=t("training.option.no_class"))
        self.levels = OptionMenuState(none_label=t("training.option.no_level"))
        self.lists = OptionMenuState(none_label=t("training.option.no_list"))

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("training.title"), t("training.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_right(body)
        self.clear_form()
        self.reload_sessions()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        self.entries: dict[str, Any] = {}
        for chave, rotulo in session_fields():
            if chave in DATE_FIELDS:
                self.entries[chave] = pilha.field(rotulo, lambda box: host._make_date_entry(box, width=30))
            else:
                self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.type_option = pilha.select(t("training.field.type"), list(TRAINING_TYPE_VALUES), width=FIELD_WIDTH)
        self.status_option = pilha.select(
            t("training.field.status"), list(TRAINING_STATUS_VALUES), width=FIELD_WIDTH
        )
        self.club_option = pilha.select(
            t("training.field.club"), [""], width=FIELD_WIDTH, command=lambda _v: self._on_club_change()
        )
        self.class_option = pilha.select(
            t("training.field.class"),
            [t("training.option.no_class")],
            width=FIELD_WIDTH,
            command=lambda _v: self.reload_training_lists(),
        )
        self.level_option = pilha.select(
            t("training.field.level"), [t("training.option.no_level")], width=FIELD_WIDTH
        )
        self.list_option = pilha.select(
            t("training.field.training_list"), [t("training.option.no_list")], width=FIELD_WIDTH
        )
        pilha.submit(self._save_session)
        acoes = [
            (t("training.action.new"), self.clear_form),
            (t("training.action.save"), self._save_session),
        ]
        host._grid_form_buttons(form, acoes, pilha.row)

    def _build_right(self, body: ctk.CTkFrame) -> None:
        host = self.host
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=2)
        right.grid_rowconfigure(3, weight=2)

        controls = WrapRow(right)
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.search_entry = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("training.filter.search")), width=240, grow=True
        )
        self.start_filter = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("training.filter.start"), width=120), width=120
        )
        self.end_filter = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("training.filter.end"), width=120), width=120
        )
        controls.add(
            secondary_button(controls.frame, t("training.action.filter"), self.reload_sessions, width=100),
            width=100,
        )
        controls.bind_to(host.content)

        self.sessions_tree = self._tree(right, 1, session_columns(), pady=(0, 12))

        attendance_panel = host._make_panel(right)
        attendance_panel.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        attendance_panel.grid_columnconfigure(0, weight=1)
        campos = WrapRow(attendance_panel)
        campos.grid(row=0, column=0, padx=12, pady=(10, 4), sticky="ew")
        self.attendance_status_option = campos.add_field(
            t("training.attendance.field.status"),
            lambda parent: ctk.CTkOptionMenu(parent, values=list(ATTENDANCE_STATUS_VALUES), width=150),
            width=150,
        )
        self.attendance_notes_entry = campos.add_field(
            t("training.attendance.field.notes"),
            lambda parent: ctk.CTkEntry(parent, width=240),
            width=240,
            grow=True,
        )
        campos.bind_to(host.content)
        acoes = WrapRow(attendance_panel)
        acoes.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")
        acoes.add(
            secondary_button(acoes.frame, t("training.attendance.action.mark"), self._mark_selected, width=180),
            width=180,
        )
        acoes.add(
            secondary_button(acoes.frame, t("training.attendance.action.all_present"), self._mark_all, width=160),
            width=160,
        )
        acoes.bind_to(host.content)

        self.attendance_tree = self._tree(right, 3, attendance_columns())

        self.sessions_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_session_select())
        self.attendance_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_attendance_select())
        for filtro in (self.search_entry, self.start_filter, self.end_filter):
            filtro.bind("<KeyRelease>", debounce(filtro, self.reload_sessions))

    def _tree(
        self, area: ctk.CTkFrame, row: int, columns: tuple[tuple[str, str, int], ...], pady: Any = 0
    ) -> Any:
        holder = self.host._make_panel(area)
        holder.grid(row=row, column=0, sticky="nsew", pady=pady)
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        return self.host._make_tree(
            holder,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
        )

    # ---- Menus ------------------------------------------------------------ #

    @staticmethod
    def _fill_menu(menu: Any, state: OptionMenuState, values: list[str], selected_id: Any) -> None:
        menu.configure(values=values)
        menu.set(state.label_for(selected_id))

    def reload_clubs(self, selected_id: int | None = None) -> None:
        valores = self.clubs.load(self.controller.clubs(), lambda c: club_label(c, CLUB_KIND_LABELS))
        self._fill_menu(self.club_option, self.clubs, valores, selected_id)

    def reload_classes(self, selected_id: int | None = None) -> None:
        valores = self.classes.load(self.controller.classes(self.current_club_id()), id_name_label)
        self._fill_menu(self.class_option, self.classes, valores, selected_id)

    def reload_levels(self, selected_id: int | None = None) -> None:
        valores = self.levels.load(self.controller.levels(), id_name_label)
        self._fill_menu(self.level_option, self.levels, valores, selected_id)

    def reload_training_lists(self, selected_id: int | None = None) -> None:
        itens = self.controller.training_lists(self.current_club_id(), self.classes.id_for(self.class_option.get()))
        valores = self.lists.load(itens, id_name_label)
        self._fill_menu(self.list_option, self.lists, valores, selected_id)

    def current_club_id(self) -> int:
        return self.clubs.id_for(self.club_option.get()) or DEFAULT_CLUB_ID

    def _on_club_change(self) -> None:
        self.reload_classes()
        self.reload_training_lists()

    # ---- Ponte com o estado ----------------------------------------------- #

    def current_form(self) -> SessionForm:
        self.host._refuse_invalid_dates(self.entries)
        return SessionForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            session_type=TRAINING_TYPE_VALUES[self.type_option.get()],
            status=TRAINING_STATUS_VALUES[self.status_option.get()],
            club_id=self.current_club_id(),
            class_id=self.classes.id_for(self.class_option.get()),
            learning_level_id=self.levels.id_for(self.level_option.get()),
            training_list_id=self.lists.id_for(self.list_option.get()),
        )

    def clear_form(self) -> None:
        self.state.select_session(None)
        for entrada in self.entries.values():
            entrada.delete(0, "end")
        self.type_option.set(TRAINING_SESSION_TYPES[DEFAULT_TYPE])
        self.status_option.set(TRAINING_SESSION_STATUSES[DEFAULT_STATUS])
        self.attendance_notes_entry.delete(0, "end")
        self.attendance_status_option.set(ATTENDANCE_STATUSES[DEFAULT_ATTENDANCE])
        self.reload_clubs()
        self.reload_classes()
        self.reload_levels()
        self.reload_training_lists()
        self.sessions_tree.selection_remove(*self.sessions_tree.selection())
        self.reload_attendance()

    def reload_sessions(self) -> None:
        self.sessions_tree.delete(*self.sessions_tree.get_children())
        for valores in self.controller.session_rows(
            self.search_entry.get(), self.start_filter.get(), self.end_filter.get()
        ):
            self.sessions_tree.insert("", "end", values=valores)

    def reload_attendance(self) -> None:
        self.attendance_tree.delete(*self.attendance_tree.get_children())
        self.state.attendance_members = {}
        for membro in self.controller.attendance(self.state.session_id):
            linha = self.attendance_tree.insert("", "end", values=attendance_row(membro))
            self.state.attendance_members[linha] = int(membro["id"])

    def _select_in_tree(self, session_id: int) -> None:
        for item in self.sessions_tree.get_children():
            valores = self.sessions_tree.item(item, "values")
            if valores and int(valores[0]) == session_id:
                self.sessions_tree.selection_set(item)
                self.sessions_tree.see(item)
                self._on_session_select()
                return

    def _refresh_after_save(self, session_id: int) -> None:
        self.reload_sessions()
        self._select_in_tree(session_id)

    # ---- Seleção ---------------------------------------------------------- #

    def _on_session_select(self) -> None:
        selecionado = self.sessions_tree.selection()
        if not selecionado:
            return
        sessao = self.controller.session(int(self.sessions_tree.item(selecionado[0], "values")[0]))
        if not sessao:
            return
        self.state.select_session(int(sessao["id"]))
        for chave, entrada in self.entries.items():
            entrada.delete(0, "end")
            entrada.insert(0, str(sessao.get(chave) or ""))
        self.type_option.set(
            TRAINING_SESSION_TYPES.get(str(sessao.get("session_type")), TRAINING_SESSION_TYPES[DEFAULT_TYPE])
        )
        self.status_option.set(
            TRAINING_SESSION_STATUSES.get(str(sessao.get("status")), TRAINING_SESSION_STATUSES[DEFAULT_STATUS])
        )
        self.reload_clubs(int(sessao.get("club_id") or DEFAULT_CLUB_ID))
        self.reload_classes(sessao.get("class_id"))
        self.reload_levels(sessao.get("learning_level_id"))
        self.reload_training_lists(sessao.get("training_list_id"))
        self.reload_attendance()

    def _on_attendance_select(self) -> None:
        selecionado = self.attendance_tree.selection()
        if not selecionado:
            return
        valores = self.attendance_tree.item(selecionado[0], "values")
        status = str(valores[4] or "")
        if status in ATTENDANCE_STATUS_VALUES:
            self.attendance_status_option.set(status)
        self.attendance_notes_entry.delete(0, "end")
        self.attendance_notes_entry.insert(0, str(valores[5] or ""))

    # ---- Ações ------------------------------------------------------------ #

    def _save_session(self) -> None:
        try:
            session_id = self.controller.save_session(self.current_form().payload(), self.state.session_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        self._refresh_after_save(session_id)

    def _mark_selected(self) -> None:
        selecionado = self.attendance_tree.selection()
        member_id = self.state.attendance_members.get(selecionado[0]) if selecionado else None
        try:
            session_id = self.controller.mark_attendance(
                self.state.session_id,
                member_id,
                ATTENDANCE_STATUS_VALUES[self.attendance_status_option.get()],
                self.attendance_notes_entry.get(),
            )
        except Exception as exc:
            self.host._show_error(exc)
            return
        self.attendance_notes_entry.delete(0, "end")
        self._refresh_after_save(session_id)

    def _mark_all(self) -> None:
        try:
            session_id = self.controller.mark_all_present(
                self.state.session_id, list(self.state.attendance_members.values())
            )
        except Exception as exc:
            self.host._show_error(exc)
            return
        self._refresh_after_save(session_id)
