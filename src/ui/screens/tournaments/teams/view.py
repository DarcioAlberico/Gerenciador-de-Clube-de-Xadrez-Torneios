"""Equipes — a tela (B-6): monta widgets e faz a ponte com o controlador.

Antes: 450 linhas num método, com a seleção em ``{"value": None}`` e a regra de
"quem pode entrar na equipe" lendo banco e menu no mesmo laço. Agora a regra é
``state.available_players`` e a conversa com o serviço é o ``TeamsController``;
aqui sobra montar, ler campo, perguntar e redesenhar.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import AppError, COMPETITION_TYPES, TEAM_PLAYER_ROLES

from ....components import DangerAction, FormStack, primary_button
from ....i18n import t
from ....support import TEAM_PLAYER_ROLE_VALUES, THEME_TEXT_SUB, font_section
from .controller import TeamsController
from .state import DEFAULT_ROLE, AssignmentForm, TeamForm, TeamsState, roster_columns, team_columns, team_fields
from .tpn import open_tpn_swap

class TeamsMixin:
    def show_teams(self) -> None:
        if not self._require_tournament():
            return
        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            self._show_error(AppError(t("tournament.error.select_valid")))
            return
        self._teams_view = TeamsView(self, tournament)
        self._teams_view.build()

    def _open_team_tpn_swap(self, team_id: int, *, on_done: Any = None) -> None:
        controller = TeamsController(self.db, self.team_service, int(self.current_tournament_id))
        open_tpn_swap(self, controller, team_id, on_done=on_done)


class TeamsView:
    def __init__(self, host: Any, tournament: dict[str, Any]) -> None:
        self.host = host
        self.tournament = tournament
        self.state = TeamsState()
        self.controller = TeamsController(host.db, host.team_service, int(tournament["id"]))
        self.player_map: dict[str, int] = {}

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        competition = str(self.tournament.get("competition_type") or "individual")
        host._page_title(
            t("teams.title"),
            t(
                "teams.subtitle",
                name=self.tournament["name"],
                format=COMPETITION_TYPES.get(competition, COMPETITION_TYPES["individual"]),
            ),
        )
        host._build_tournament_nav("teams")
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")

        if competition != "team":
            self._build_individual_notice(body)
            return

        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_tables(body)
        self.reload_teams()
        self.reload_player_options()

    def _build_individual_notice(self, body: ctk.CTkFrame) -> None:
        panel = self.host._make_panel(body)
        panel.grid(row=0, column=0, sticky="nw")
        ctk.CTkLabel(panel, text=t("teams.individual.title"), font=font_section()).grid(
            row=0, column=0, padx=16, pady=(16, 6), sticky="w"
        )
        ctk.CTkLabel(
            panel, text=t("teams.individual.help"), text_color=THEME_TEXT_SUB, wraplength=420, justify="left"
        ).grid(row=1, column=0, padx=16, pady=(0, 12), sticky="w")
        primary_button(panel, t("teams.individual.open_settings"), self.host.show_tournament_settings).grid(
            row=2, column=0, padx=16, pady=(0, 16), sticky="w"
        )

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)

        self.team_entries: dict[str, Any] = {}
        for chave, rotulo in team_fields():
            self.team_entries[chave] = pilha.text(rotulo, width=252)
        self.active_check = pilha.widget(ctk.CTkCheckBox(form, text=t("teams.field.active")))
        self.active_check.select()

        pilha.section(t("teams.section.assignment"))
        self.player_option = pilha.select(t("teams.field.player"), [t("teams.no_players_available")], width=252)
        self.role_option = pilha.select(t("teams.field.role"), list(TEAM_PLAYER_ROLE_VALUES), width=252)
        self.role_option.set(TEAM_PLAYER_ROLES[DEFAULT_ROLE])
        self.board_entry = pilha.text(t("teams.field.board"), width=252)

        acoes = [
            (t("teams.action.create"), self._create_team),
            (t("teams.action.update"), self._update_team),
            DangerAction(t("teams.action.delete"), self._delete_team),
            (t("teams.action.clear"), self.clear_team_form),
            (t("teams.action.swap_tpn"), self._swap_tpn),
            (t("teams.action.add_player"), self._add_player),
            (t("teams.action.update_assignment"), self._update_assignment),
            (t("teams.action.remove_player"), self._remove_assignment),
        ]
        host._grid_form_buttons(form, acoes, pilha.row, required_action="tournament_write")

    def _build_tables(self, body: ctk.CTkFrame) -> None:
        host = self.host
        area = ctk.CTkFrame(body, fg_color="transparent")
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(0, weight=1)
        area.grid_rowconfigure(1, weight=1)
        self.team_tree = self._table(area, 0, t("teams.section.registered"), team_columns(), visible_rows=7)
        self.roster_tree = self._table(area, 1, t("teams.section.roster"), roster_columns(), visible_rows=8)
        # Os testes de tela e outras partes do app chegam às tabelas pelo host.
        host.team_tree = self.team_tree
        host.team_player_tree = self.roster_tree
        self.team_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_team_select())
        self.roster_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_roster_select())

    def _table(
        self, area: ctk.CTkFrame, row: int, title: str, columns: tuple[tuple[str, str, int], ...], visible_rows: int
    ) -> Any:
        panel = self.host._make_panel(area)
        panel.grid(row=row, column=0, sticky="nsew", pady=(0, 10) if row == 0 else 0)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(panel, text=title, font=font_section()).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")
        return self.host._make_tree(
            panel,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
            visible_rows=visible_rows,
        )

    # ---- Ponte com o estado ----------------------------------------------- #

    def current_team_form(self) -> TeamForm:
        return TeamForm(
            **{chave: entrada.get() for chave, entrada in self.team_entries.items()},
            active=bool(self.active_check.get()),
        )

    def current_assignment_form(self) -> AssignmentForm:
        return AssignmentForm(
            player_id=self.player_map.get(self.player_option.get()),
            board=self.board_entry.get(),
            role=TEAM_PLAYER_ROLE_VALUES[self.role_option.get()],
        )

    def reload_teams(self) -> None:
        self.team_tree.delete(*self.team_tree.get_children())
        for valores in self.controller.team_rows():
            self.team_tree.insert("", "end", values=valores)

    def reload_roster(self) -> None:
        self.roster_tree.delete(*self.roster_tree.get_children())
        for valores in self.controller.roster_rows(self.state.team_id):
            self.roster_tree.insert("", "end", values=valores)
        self.reload_player_options()

    def reload_player_options(self, current_player_id: int | None = None) -> None:
        self.player_map = self.controller.player_options(current_player_id)
        valores = list(self.player_map) or [t("teams.no_players_available")]
        self.player_option.configure(values=valores)
        escolhido = next(
            (rotulo for rotulo, pid in self.player_map.items() if pid == current_player_id), valores[0]
        )
        self.player_option.set(escolhido)

    def _fill_team_form(self, form: TeamForm) -> None:
        for chave, entrada in self.team_entries.items():
            entrada.delete(0, "end")
            valor = getattr(form, chave)
            if valor:
                entrada.insert(0, valor)
        if form.active:
            self.active_check.select()
        else:
            self.active_check.deselect()

    def _reset_assignment_fields(self) -> None:
        self.state.assignment_id = None
        self.board_entry.delete(0, "end")
        self.role_option.set(TEAM_PLAYER_ROLES[DEFAULT_ROLE])

    def clear_assignment(self) -> None:
        self._reset_assignment_fields()
        self.roster_tree.selection_remove(*self.roster_tree.selection())
        self.reload_player_options()

    def clear_team_form(self) -> None:
        self.state.select_team(None)
        self._fill_team_form(TeamForm())
        self.team_tree.selection_remove(*self.team_tree.selection())
        self.clear_assignment()
        self.reload_roster()

    # ---- Seleção ---------------------------------------------------------- #

    def _on_team_select(self) -> None:
        selecionado = self.team_tree.selection()
        if not selecionado:
            return
        team = self.controller.team(int(self.team_tree.item(selecionado[0], "values")[0]))
        if not team:
            return
        self.state.select_team(int(team["id"]))
        self._fill_team_form(TeamForm.from_team(team))
        self._reset_assignment_fields()
        self.reload_roster()

    def _on_roster_select(self) -> None:
        selecionado = self.roster_tree.selection()
        if not selecionado:
            return
        assignment = self.controller.assignment(int(self.roster_tree.item(selecionado[0], "values")[0]))
        if not assignment:
            return
        self.state.assignment_id = int(assignment["id"])
        role = str(assignment.get("role") or DEFAULT_ROLE)
        self.role_option.set(TEAM_PLAYER_ROLES.get(role, TEAM_PLAYER_ROLES[DEFAULT_ROLE]))
        self.board_entry.delete(0, "end")
        if assignment.get("board_number"):
            self.board_entry.insert(0, str(assignment["board_number"]))
        self.reload_player_options(int(assignment["player_id"]))

    # ---- Ações ------------------------------------------------------------ #

    def _run(self, acao: Any) -> bool:
        try:
            acao()
            return True
        except Exception as exc:
            self.host._show_error(exc)
            return False

    def _create_team(self) -> None:
        def criar() -> None:
            self.state.select_team(self.controller.create_team(self.current_team_form()))

        if self._run(criar):
            self.reload_teams()
            self.reload_roster()
            self.host._show_toast(t("teams.toast.created"), kind="success")

    def _update_team(self) -> None:
        if self._run(lambda: self.controller.update_team(self.state.team_id, self.current_team_form())):
            self.reload_teams()
            self.host._show_toast(t("teams.toast.updated"), kind="success")

    def _delete_team(self) -> None:
        try:
            team_id = self.controller.require_team(self.state.team_id)
        except AppError as exc:
            self.host._show_error(exc)
            return
        if not self.host._confirm_action(t("teams.delete.title"), t("teams.delete.message"), danger=True):
            return
        if self._run(lambda: self.controller.delete_team(team_id)):
            self.clear_team_form()
            self.reload_teams()
            self.host._show_toast(t("teams.toast.deleted"), kind="success")

    def _after_roster_change(self) -> None:
        self.clear_assignment()
        self.reload_teams()
        self.reload_roster()

    def _add_player(self) -> None:
        if self._run(lambda: self.controller.add_player(self.state.team_id, self.current_assignment_form())):
            self._after_roster_change()

    def _update_assignment(self) -> None:
        if self._run(
            lambda: self.controller.update_assignment(self.state.assignment_id, self.current_assignment_form())
        ):
            self._after_roster_change()

    def _remove_assignment(self) -> None:
        if self._run(lambda: self.controller.remove_assignment(self.state.assignment_id)):
            self._after_roster_change()

    def _swap_tpn(self) -> None:
        self._run(
            lambda: open_tpn_swap(
                self.host, self.controller, self.controller.require_team(self.state.team_id), on_done=self.reload_teams
            )
        )
