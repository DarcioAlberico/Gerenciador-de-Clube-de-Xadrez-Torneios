"""Demais telas do domínio Torneio, ainda no formato antigo (B-6).

Central do torneio, Equipes, árbitros do torneio e o construtor de ritmo.
Vieram inteiras do `screens/tournaments.py` original, **sem alteração de
comportamento**: a B-6 migrou a tela de *lista* para as três camadas e deixou
estas registradas como as próximas — migrar quatro telas no mesmo passo seria
trocar um diff revisável por um irrevisável.
"""
from __future__ import annotations

import logging
from ...support import *
from ...components import Dialog, FormStack, actions_bar, danger_button, select_field, text_area

from src.services import friendly_mode
from src.services.pairing.acceleration import acceleration_spec
from src.services.pairing.pairing_check import tpn_correction_reason_error
from src.services.pairing import (
    DEFAULT_PLAYER_TIEBREAKS,
    DEFAULT_TEAM_TIEBREAKS,
    PLAYER_TIEBREAKS,
    TEAM_TIEBREAKS,
    parse_player_tiebreak_sequence,
    parse_team_tiebreak_sequence,
    serialize_tiebreak_sequence,
)
from src.services.prizes import PRIZE_POLICIES
from src.services.list_layouts import DEFAULT_STANDINGS_COLUMNS, STANDINGS_COLUMNS
from src.services.chess_results import normalize_results_url

logger = logging.getLogger(__name__)



def _time_control_number(texto: str, campo: str, *, obrigatorio: bool = False) -> str:
    valor = str(texto or "").strip()
    if not valor:
        if obrigatorio:
            raise AppError(f"Informe {campo}.")
        return "0"
    if not valor.isdigit():
        raise AppError(f"{campo[0].upper()}{campo[1:]} precisa ser um número inteiro de minutos ou segundos: “{valor}”.")
    return str(int(valor))


def compose_time_control(
    base: str,
    increment: str,
    *,
    multiple: bool = False,
    moves_1: str = "",
    time_2: str = "",
) -> str:
    """O texto do ritmo montado pelo construtor ("90 min / 40 lances + 30 min + 30 s").

    Recusa com ``AppError`` o campo que não é inteiro não negativo — antes,
    "abc" virava "abc min" no ritmo do torneio (RG2-32).
    """
    minutos = _time_control_number(base, "o tempo base", obrigatorio=True)
    incremento = _time_control_number(increment, "o incremento")
    if multiple:
        lances = _time_control_number(moves_1, "os lances do 1º período", obrigatorio=True)
        segundo = _time_control_number(time_2, "o tempo do 2º período", obrigatorio=True)
        texto = f"{minutos} min / {lances} lances + {segundo} min"
    else:
        texto = f"{minutos} min"
    if incremento != "0":
        texto += f" + {incremento} s"
    return texto


class TournamentOtherPagesMixin:
    def show_tournament_dashboard(self) -> None:
        if not self._require_tournament():
            return

        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            self._show_error(AppError("Selecione um torneio válido."))
            return

        rounds = self.db.list_rounds(self.current_tournament_id)
        players = self.db.list_players(self.current_tournament_id, active_only=False)
        settings = self.db.get_tournament_settings(self.current_tournament_id) or {}
        competition_type = str(tournament.get("competition_type") or "individual")
        is_team_tournament = competition_type == "team"

        self._clear_content()
        self._page_title(
            "Central do Torneio",
            f"{tournament['name']} - {self._tournament_scope_text(tournament)}",
        )
        self._build_tournament_nav("central")

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        summary_panel = self._make_panel(body)
        summary_panel.grid(row=0, column=0, sticky="new")
        summary_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            summary_panel,
            text="Resumo",
            font=font_section(),
        ).grid(row=0, column=0, padx=16, pady=(16, 8), sticky="w")

        summary_rows = [
            ("Formato", COMPETITION_TYPES.get(competition_type, "Individual")),
            ("Status", str(tournament.get("status") or "")),
            ("Local", str(tournament.get("location") or "Não informado")),
            ("Período", self._tournament_period_text(tournament)),
            ("Rodadas", f"{len(rounds)} geradas de {tournament['rounds_count']}"),
            ("Jogadores", str(len(players))),
            ("Perfil", TOURNAMENT_PROFILES.get(str(settings.get("tournament_profile") or "free"), "Livre")),
            # MA-12: o perfil padrão de todo torneio é "Livre/Escolar"; o modo é outra coisa.
            ("Modo", friendly_mode.mode_label(friendly_mode.is_friendly(settings))),
        ]
        if is_team_tournament:
            summary_rows.append(("Equipes", str(len(self.db.list_teams(self.current_tournament_id)))))

        for index, (label, value) in enumerate(summary_rows, start=1):
            row = ctk.CTkFrame(summary_panel, fg_color="transparent")
            row.grid(row=index, column=0, padx=16, pady=(2, 8), sticky="ew")
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=label, text_color=THEME_TEXT_SUB, width=84, anchor="w").grid(
                row=0,
                column=0,
                sticky="w",
            )
            ctk.CTkLabel(row, text=value, text_color=THEME_TEXT_MAIN, anchor="w", wraplength=260).grid(
                row=0,
                column=1,
                sticky="ew",
            )

        ctk.CTkButton(
            summary_panel,
            text="Voltar para lista de torneios",
            command=self.show_tournaments,
            fg_color="transparent",
            border_width=1,
            text_color=THEME_TEXT_MAIN,
        ).grid(row=len(summary_rows) + 1, column=0, padx=16, pady=(10, 16), sticky="ew")

    @staticmethod
    def _tournament_period_text(tournament: dict[str, Any]) -> str:
        start_date = str(tournament.get("start_date") or "").strip()
        end_date = str(tournament.get("end_date") or "").strip()
        if start_date and end_date:
            return f"{start_date} a {end_date}"
        if start_date:
            return start_date
        if end_date:
            return end_date
        return "Não informado"

    def show_teams(self) -> None:
        if not self._require_tournament():
            return

        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            self._show_error(AppError("Selecione um torneio válido."))
            return

        self._clear_content()
        self._page_title(
            "Equipes",
            f"Torneio: {tournament['name']} - {COMPETITION_TYPES.get(tournament.get('competition_type', 'individual'), 'Individual')}",
        )
        self._build_tournament_nav("teams")

        if tournament.get("competition_type") != "team":
            body = ctk.CTkFrame(self.content, fg_color="transparent")
            body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
            panel = self._make_panel(body)
            panel.grid(row=0, column=0, sticky="nw")
            ctk.CTkLabel(
                panel,
                text="Este torneio está no formato Individual.",
                font=font_section(),
            ).grid(row=0, column=0, padx=16, pady=(16, 6), sticky="w")
            ctk.CTkLabel(
                panel,
                text="Altere o formato para Equipes na configuração do torneio para cadastrar equipes.",
                text_color=THEME_TEXT_SUB,
                wraplength=420,
                justify="left",
            ).grid(row=1, column=0, padx=16, pady=(0, 12), sticky="w")
            ctk.CTkButton(
                panel,
                text="Abrir configuração do torneio",
                command=self.show_tournament_settings,
            ).grid(row=2, column=0, padx=16, pady=(0, 16), sticky="w")
            return

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        form = self._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))

        team_entries: dict[str, ctk.CTkEntry] = {}
        team_fields = [
            ("name", "Nome da equipe"),
            ("club", "Clube/Cidade"),
            ("captain", "Capitão"),
            ("notes", "Observações"),
        ]
        for index, (key, label) in enumerate(team_fields):
            ctk.CTkLabel(form, text=label).grid(row=index * 2, column=0, padx=16, pady=(12, 0), sticky="w")
            entry = ctk.CTkEntry(form, width=252)
            entry.grid(row=index * 2 + 1, column=0, padx=16, pady=(4, 2), sticky="ew")
            team_entries[key] = entry

        active_check = ctk.CTkCheckBox(form, text="Equipe ativa")
        active_check.grid(row=len(team_fields) * 2, column=0, padx=16, pady=(12, 4), sticky="w")
        active_check.select()

        assignment_row = len(team_fields) * 2 + 1
        ctk.CTkLabel(
            form,
            text="Jogador da equipe",
            font=font_section(),
        ).grid(row=assignment_row, column=0, padx=16, pady=(18, 4), sticky="w")

        ctk.CTkLabel(form, text="Jogador inscrito").grid(
            row=assignment_row + 1,
            column=0,
            padx=16,
            pady=(8, 0),
            sticky="w",
        )
        player_option_map: dict[str, int] = {}
        player_option = ctk.CTkOptionMenu(form, values=["Sem jogadores disponíveis"], width=252)
        player_option.grid(row=assignment_row + 2, column=0, padx=16, pady=(4, 2), sticky="ew")

        ctk.CTkLabel(form, text="Função").grid(
            row=assignment_row + 3,
            column=0,
            padx=16,
            pady=(8, 0),
            sticky="w",
        )
        role_option = ctk.CTkOptionMenu(form, values=list(TEAM_PLAYER_ROLE_VALUES.keys()), width=252)
        role_option.grid(row=assignment_row + 4, column=0, padx=16, pady=(4, 2), sticky="ew")
        role_option.set(TEAM_PLAYER_ROLES["starter"])

        ctk.CTkLabel(form, text="Tabuleiro").grid(
            row=assignment_row + 5,
            column=0,
            padx=16,
            pady=(8, 0),
            sticky="w",
        )
        board_entry = ctk.CTkEntry(form, width=252)
        board_entry.grid(row=assignment_row + 6, column=0, padx=16, pady=(4, 2), sticky="ew")

        selected_team_id: dict[str, int | None] = {"value": None}
        selected_team_player_id: dict[str, int | None] = {"value": None}

        table_area = ctk.CTkFrame(body, fg_color="transparent")
        table_area.grid(row=0, column=1, sticky="nsew")
        table_area.grid_columnconfigure(0, weight=1)
        table_area.grid_rowconfigure(0, weight=1)
        table_area.grid_rowconfigure(1, weight=1)

        teams_panel = self._make_panel(table_area)
        teams_panel.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        teams_panel.grid_columnconfigure(0, weight=1)
        teams_panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            teams_panel,
            text="Equipes cadastradas",
            font=font_section(),
        ).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")
        team_tree = self._make_tree(
            teams_panel,
            ["id", "tpn", "name", "club", "captain", "starters", "players", "status"],
            {
                "id": "ID",
                "tpn": "TPN",
                "name": "Equipe",
                "club": "Clube/Cidade",
                "captain": "Capitão",
                "starters": "Titulares",
                "players": "Jogadores",
                "status": "Status",
            },
            {
                "id": 60,
                "tpn": 50,
                "name": 220,
                "club": 160,
                "captain": 150,
                "starters": 80,
                "players": 85,
                "status": 85,
            },
            visible_rows=7,
        )
        self.team_tree = team_tree

        roster_panel = self._make_panel(table_area)
        roster_panel.grid(row=1, column=0, sticky="nsew")
        roster_panel.grid_columnconfigure(0, weight=1)
        roster_panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            roster_panel,
            text="Escalação da equipe",
            font=font_section(),
        ).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")
        roster_tree = self._make_tree(
            roster_panel,
            ["id", "board", "role", "player", "rating", "club", "status"],
            {
                "id": "ID",
                "board": "Tab.",
                "role": "Função",
                "player": "Jogador",
                "rating": "Rating",
                "club": "Clube",
                "status": "Status",
            },
            {
                "id": 60,
                "board": 60,
                "role": 90,
                "player": 240,
                "rating": 80,
                "club": 150,
                "status": 90,
            },
            visible_rows=8,
        )
        self.team_player_tree = roster_tree

        def team_payload() -> dict[str, Any]:
            return {
                "name": team_entries["name"].get(),
                "club": team_entries["club"].get(),
                "captain": team_entries["captain"].get(),
                "notes": team_entries["notes"].get(),
                "active": active_check.get(),
            }

        def all_assigned_player_ids(current_player_id: int | None = None) -> set[int]:
            assigned: set[int] = set()
            for team in self.db.list_teams(self.current_tournament_id, active_only=False):
                for item in self.db.list_team_players(int(team["id"]), active_only=False):
                    player_id = int(item["player_id"])
                    if current_player_id and player_id == current_player_id:
                        continue
                    assigned.add(player_id)
            return assigned

        def load_player_options(current_player_id: int | None = None) -> None:
            player_option_map.clear()
            assigned = all_assigned_player_ids(current_player_id)
            values = []
            for player in self.db.list_players(self.current_tournament_id, active_only=False):
                player_id = int(player["id"])
                if player_id in assigned:
                    continue
                if player.get("player_status") != "active" and player_id != current_player_id:
                    continue
                label = (
                    f"{player_id} - {player_full_name(player)} "
                    f"({player.get('rating') or 0}) - {player.get('club') or 'Sem clube'}"
                )
                values.append(label)
                player_option_map[label] = player_id
            if not values:
                values = ["Sem jogadores disponíveis"]
            player_option.configure(values=values)
            player_option.set(values[0])

        def clear_team_form() -> None:
            selected_team_id["value"] = None
            for entry in team_entries.values():
                entry.delete(0, "end")
            active_check.select()
            team_tree.selection_remove(*team_tree.selection())
            clear_assignment()
            load_team_players()

        def clear_assignment() -> None:
            selected_team_player_id["value"] = None
            board_entry.delete(0, "end")
            role_option.set(TEAM_PLAYER_ROLES["starter"])
            roster_tree.selection_remove(*roster_tree.selection())
            load_player_options()

        def load_teams() -> None:
            team_tree.delete(*team_tree.get_children())
            for team in self.db.list_teams(self.current_tournament_id, active_only=False):
                team_tree.insert(
                    "",
                    "end",
                    values=(
                        team["id"],
                        team.get("pairing_number") or "",
                        team["name"],
                        team.get("club", ""),
                        team.get("captain", ""),
                        team.get("starters_count", 0),
                        team.get("players_count", 0),
                        "Ativa" if team.get("active") else "Inativa",
                    ),
                )

        def load_team_players() -> None:
            roster_tree.delete(*roster_tree.get_children())
            team_id = selected_team_id["value"]
            if not team_id:
                load_player_options()
                return
            for item in self.db.list_team_players(team_id, active_only=False):
                roster_tree.insert(
                    "",
                    "end",
                    values=(
                        item["id"],
                        item.get("board_number") or "",
                        TEAM_PLAYER_ROLES.get(item.get("role", "starter"), item.get("role", "")),
                        player_full_name(
                            {
                                "name": item.get("player_name"),
                                "surname": item.get("player_surname"),
                                "given_name": item.get("player_given_name"),
                            }
                        ),
                        item.get("player_rating", 0),
                        item.get("player_club", ""),
                        PLAYER_STATUSES.get(item.get("player_status", "active"), item.get("player_status", "")),
                    ),
                )
            load_player_options()

        def selected_team() -> dict[str, Any] | None:
            selected = team_tree.selection()
            if not selected:
                return None
            return self.db.get_team(int(team_tree.item(selected[0], "values")[0]))

        def selected_assignment() -> dict[str, Any] | None:
            selected = roster_tree.selection()
            if not selected:
                return None
            return self.db.get_team_player(int(roster_tree.item(selected[0], "values")[0]))

        def on_team_select(_event: Any = None) -> None:
            team = selected_team()
            if not team:
                return
            selected_team_id["value"] = int(team["id"])
            for key in ("name", "club", "captain", "notes"):
                team_entries[key].delete(0, "end")
                team_entries[key].insert(0, str(team.get(key) or ""))
            if team.get("active"):
                active_check.select()
            else:
                active_check.deselect()
            selected_team_player_id["value"] = None
            board_entry.delete(0, "end")
            role_option.set(TEAM_PLAYER_ROLES["starter"])
            load_team_players()

        def on_roster_select(_event: Any = None) -> None:
            assignment = selected_assignment()
            if not assignment:
                return
            selected_team_player_id["value"] = int(assignment["id"])
            role_option.set(TEAM_PLAYER_ROLES.get(assignment.get("role", "starter"), TEAM_PLAYER_ROLES["starter"]))
            board_entry.delete(0, "end")
            if assignment.get("board_number"):
                board_entry.insert(0, str(assignment["board_number"]))
            load_player_options(int(assignment["player_id"]))
            current_label = next(
                (
                    label
                    for label, player_id in player_option_map.items()
                    if player_id == int(assignment["player_id"])
                ),
                None,
            )
            if current_label:
                player_option.set(current_label)

        def create_team() -> None:
            try:
                team_id = self.team_service.create_team(self.current_tournament_id, team_payload())
                selected_team_id["value"] = team_id
                load_teams()
                load_team_players()
                self._show_toast("Equipe criada.", kind="success")
            except Exception as exc:
                self._show_error(exc)

        def update_team() -> None:
            try:
                team_id = selected_team_id["value"]
                if not team_id:
                    raise AppError("Selecione uma equipe.")
                self.team_service.update_team(team_id, team_payload())
                load_teams()
                self._show_toast("Equipe atualizada.", kind="success")
            except Exception as exc:
                self._show_error(exc)

        def delete_team() -> None:
            try:
                team_id = selected_team_id["value"]
                if not team_id:
                    raise AppError("Selecione uma equipe.")
                if not self._confirm_action(
                    "Excluir equipe",
                    "Excluir esta equipe e sua escalação? Equipes usadas em rodadas devem ser inativadas.",
                    danger=True,
                ):
                    return
                self.team_service.delete_team(team_id)
                clear_team_form()
                load_teams()
                self._show_toast("Equipe excluída.", kind="success")
            except Exception as exc:
                self._show_error(exc)

        def add_player_to_team() -> None:
            try:
                team_id = selected_team_id["value"]
                if not team_id:
                    raise AppError("Selecione uma equipe.")
                player_id = player_option_map.get(player_option.get())
                if not player_id:
                    raise AppError("Não há jogador disponível para adicionar.")
                self.team_service.add_player(
                    team_id,
                    player_id,
                    board_entry.get(),
                    TEAM_PLAYER_ROLE_VALUES[role_option.get()],
                )
                clear_assignment()
                load_teams()
                load_team_players()
            except Exception as exc:
                self._show_error(exc)

        def update_assignment() -> None:
            try:
                team_player_id = selected_team_player_id["value"]
                if not team_player_id:
                    raise AppError("Selecione um jogador da equipe.")
                self.team_service.update_player_assignment(
                    team_player_id,
                    board_entry.get(),
                    TEAM_PLAYER_ROLE_VALUES[role_option.get()],
                )
                clear_assignment()
                load_teams()
                load_team_players()
            except Exception as exc:
                self._show_error(exc)

        def remove_assignment() -> None:
            try:
                team_player_id = selected_team_player_id["value"]
                if not team_player_id:
                    raise AppError("Selecione um jogador da equipe.")
                self.team_service.remove_player(team_player_id)
                clear_assignment()
                load_teams()
                load_team_players()
            except Exception as exc:
                self._show_error(exc)

        def swap_team_tpn() -> None:
            try:
                team_id = selected_team_id["value"]
                if not team_id:
                    raise AppError("Selecione uma equipe.")
                self._open_team_tpn_swap(int(team_id), on_done=load_teams)
            except Exception as exc:
                self._show_error(exc)

        team_tree.bind("<<TreeviewSelect>>", on_team_select)
        roster_tree.bind("<<TreeviewSelect>>", on_roster_select)

        button_specs = [
            ("Criar equipe", create_team),
            ("Atualizar equipe", update_team),
            ("Excluir equipe", delete_team),
            ("Limpar equipe", clear_team_form),
            ("Trocar TPN", swap_team_tpn),
            ("Adicionar jogador", add_player_to_team),
            ("Atualizar escalação", update_assignment),
            ("Remover jogador", remove_assignment),
        ]
        self._grid_form_buttons(form, button_specs, assignment_row + 7, required_action="tournament_write")

        load_teams()
        load_player_options()

    def _open_team_tpn_swap(self, team_id: int, *, on_done: Any = None) -> None:
        """Corrige o TPN trocando o número desta equipe com o de outra (EQ-01.5).

        A regra mora no serviço (`TeamService.swap_pairing_numbers`): motivo
        obrigatório, só entre rodadas, nunca no todos-contra-todos. A tela usa a
        mesma checagem de motivo antes do clique e mostra o recado no próprio
        diálogo, sem fechá-lo — fechar apagaria o que já foi digitado.
        """
        team = self.db.get_team(team_id)
        if not team or not team.get("pairing_number"):
            raise AppError(
                "O TPN é atribuído na geração da 1ª rodada; antes dela, a ordem "
                "segue a semente e não há número a corrigir."
            )
        outras = {
            f"TPN {int(item['pairing_number'])} - {item['name']}": int(item["id"])
            for item in sorted(
                self.db.list_teams(int(team["tournament_id"]), active_only=False),
                key=lambda item: int(item.get("pairing_number") or 0),
            )
            if item.get("pairing_number") and int(item["id"]) != int(team_id)
        }
        if not outras:
            raise AppError("Não há outra equipe com TPN para a troca.")

        dialog = Dialog(self, "Trocar TPN", size=(520, 420), resizable=False)
        pilha = FormStack(dialog)
        pilha.section(
            f"{team['name']} (TPN {int(team['pairing_number'])})",
            help_text=(
                "O TPN só muda por decisão do árbitro-chefe (FIDE C.04.6): as duas "
                "equipes trocam de número e a troca fica na auditoria."
            ),
        )
        outra = pilha.select("Trocar com", list(outras))
        motivo = pilha.field("Motivo da correção", lambda box: text_area(box, height=80))
        aviso = pilha.note("")
        aviso.configure(text_color=THEME_DANGER)

        def confirmar() -> None:
            texto = " ".join(motivo.get("1.0", "end").split())
            erro = tpn_correction_reason_error(texto)
            if erro:
                aviso.configure(text=erro)
                return
            try:
                self.team_service.swap_pairing_numbers(team_id, outras[outra.get()], reason=texto)
            except AppError as exc:
                aviso.configure(text=str(exc))
                return
            dialog.close()
            if on_done is not None:
                on_done()
            self._show_toast("TPN trocado.", kind="success")

        actions_bar(dialog, primary=("Trocar TPN", confirmar), close_text="Cancelar")

    def show_tournament_referees_dialog(self) -> None:
        if not self._require_tournament():
            return
            
        dialog = Dialog(self, "Equipe de Arbitragem", size=(900, 550), stretch_rows=(0,))

        main_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        main_frame.grid(row=0, column=0, padx=SPACE_XL, pady=SPACE_XL, sticky="nsew")
        
        main_frame.grid_columnconfigure(0, weight=1, minsize=380)
        main_frame.grid_columnconfigure(1, weight=1, minsize=420)
        main_frame.grid_rowconfigure(0, weight=1)
        
        # Coluna Esquerda: Formulários (Painel Rolável)
        left_column = ctk.CTkScrollableFrame(main_frame, fg_color=THEME_PANEL_BG, corner_radius=8)
        left_column.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_column.grid_columnconfigure(0, weight=1)
        
        # Coluna Direita: Listagem e Ações
        right_column = ctk.CTkFrame(main_frame, fg_color="transparent")
        right_column.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right_column.grid_columnconfigure(0, weight=1)
        right_column.grid_rowconfigure(1, weight=1)
        
        # SEÇÃO 1: Vincular Árbitro Existente
        ctk.CTkLabel(left_column, text="Vincular Árbitro Existente", font=font_section()).grid(row=0, column=0, padx=16, pady=(12, 6), sticky="w")
        
        form_assign = ctk.CTkFrame(left_column, fg_color="transparent")
        form_assign.grid(row=1, column=0, padx=16, pady=4, sticky="ew")
        form_assign.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(form_assign, text="Selecione o Árbitro:").grid(row=0, column=0, sticky="w", pady=(4, 0))
        
        ref_option = ctk.CTkOptionMenu(form_assign, values=["Carregando..."], width=300)
        ref_option.grid(row=1, column=0, sticky="ew", pady=(2, 6))
        
        ctk.CTkLabel(form_assign, text="Papel / Função no Torneio:").grid(row=2, column=0, sticky="w", pady=(4, 0))
        
        role_option = ctk.CTkOptionMenu(form_assign, values=["Árbitro Principal", "Árbitro Auxiliar", "Diretor"], width=300)
        role_option.grid(row=3, column=0, sticky="ew", pady=(2, 10))
        
        # SEÇÃO 2: Cadastrar Novo Árbitro
        ctk.CTkLabel(left_column, text="Cadastrar Novo Árbitro", font=font_section()).grid(row=2, column=0, padx=16, pady=(20, 6), sticky="w")
        
        form_register = ctk.CTkFrame(left_column, fg_color="transparent")
        form_register.grid(row=3, column=0, padx=16, pady=4, sticky="ew")
        form_register.grid_columnconfigure(1, weight=1)
        
        reg_fields = [
            ("name", "Nome *"),
            ("fide_id", "FIDE ID"),
            ("cbx_id", "CBX ID"),
            ("federation_id", "ID Federação"),
            ("phone", "Telefone"),
            ("email", "E-mail"),
            ("notes", "Observações")
        ]
        
        reg_entries = {}
        for index, (key, label) in enumerate(reg_fields):
            ctk.CTkLabel(form_register, text=label).grid(row=index, column=0, padx=(0, 10), pady=4, sticky="w")
            entry = ctk.CTkEntry(form_register, width=220)
            entry.grid(row=index, column=1, padx=0, pady=4, sticky="ew")
            reg_entries[key] = entry
            
        # Campo Categoria
        cat_index = len(reg_fields)
        ctk.CTkLabel(form_register, text="Categoria:").grid(row=cat_index, column=0, padx=(0, 10), pady=4, sticky="w")
        cat_option = ctk.CTkOptionMenu(form_register, values=["AN", "AR", "AF", "AI", "Outro"], width=220)
        cat_option.grid(row=cat_index, column=1, padx=0, pady=4, sticky="ew")
        cat_option.set("AN")
        
        # Campo Função no Torneio para o Novo Árbitro
        role_new_index = cat_index + 1
        ctk.CTkLabel(form_register, text="Papel Torneio:").grid(row=role_new_index, column=0, padx=(0, 10), pady=4, sticky="w")
        role_new_option = ctk.CTkOptionMenu(form_register, values=["Árbitro Principal", "Árbitro Auxiliar", "Diretor"], width=220)
        role_new_option.grid(row=role_new_index, column=1, padx=0, pady=4, sticky="ew")
        role_new_option.set("Árbitro Auxiliar")
        
        # Coluna Direita: Tabela de Árbitros Vinculados
        ctk.CTkLabel(right_column, text="Árbitros Vinculados ao Torneio", font=font_section()).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")
        
        list_frame = ctk.CTkFrame(right_column)
        list_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)
        
        tree = self._make_tree(
            list_frame,
            ["id", "name", "role", "category"],
            {"id": "ID", "name": "Nome", "role": "Papel", "category": "Cat."},
            {"id": 40, "name": 200, "role": 150, "category": 60}
        )
        tree.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        ref_map = {}
        
        def refresh_referee_options():
            nonlocal ref_map
            all_referees = self.referee_service.list_referees(active_only=True)
            ref_map = {f"{r['name']} ({r['category']})": r["id"] for r in all_referees}
            values = list(ref_map.keys()) if ref_map else ["Nenhum árbitro ativo"]
            ref_option.configure(values=values)
            if values:
                ref_option.set(values[0])
                
        def load_tournament_refs():
            tree.delete(*tree.get_children())
            refs = self.referee_service.list_tournament_referees(self.current_tournament_id)
            for r in refs:
                tree.insert("", "end", values=(r["referee_id"], r["name"], r["role"], r["category"]))
                
        def add_referee():
            if not ref_map:
                return
            selected_val = ref_option.get()
            ref_id = ref_map.get(selected_val)
            if not ref_id:
                return
            self.referee_service.assign_tournament_referee(self.current_tournament_id, ref_id, role_option.get())
            load_tournament_refs()
            self._show_toast("Árbitro vinculado com sucesso.", kind="success")
            
        def remove_referee():
            selected = tree.selection()
            if not selected:
                return
            ref_id = int(tree.item(selected[0], "values")[0])
            self.referee_service.remove_tournament_referee(self.current_tournament_id, ref_id)
            load_tournament_refs()
            self._show_toast("Árbitro removido do torneio.", kind="success")
            
        def register_and_add_referee():
            name = reg_entries["name"].get().strip()
            if not name:
                self._show_toast("Nome do árbitro é obrigatório.", kind="error")
                return
                
            payload = {
                "name": name,
                "phone": reg_entries["phone"].get().strip(),
                "email": reg_entries["email"].get().strip(),
                "federation_id": reg_entries["federation_id"].get().strip(),
                "fide_id": reg_entries["fide_id"].get().strip(),
                "cbx_id": reg_entries["cbx_id"].get().strip(),
                "category": cat_option.get(),
                "active": 1,
                "notes": reg_entries["notes"].get().strip()
            }
            
            try:
                # 1. Cadastra o árbitro globalmente no banco de dados
                new_ref_id = self.referee_service.create_referee(payload)
                
                # 2. Vincula o árbitro ao torneio atual com a função selecionada
                role = role_new_option.get()
                self.referee_service.assign_tournament_referee(self.current_tournament_id, new_ref_id, role)
                
                # 3. Atualiza as listas na tela
                refresh_referee_options()
                load_tournament_refs()
                
                # 4. Limpa os campos do formulário
                for entry in reg_entries.values():
                    entry.delete(0, "end")
                cat_option.set("AN")
                role_new_option.set("Árbitro Auxiliar")
                
                self._show_toast("Árbitro cadastrado e vinculado com sucesso.", kind="success")
            except Exception as exc:
                self._show_error(exc)
                
        # Botão de Ação para vincular árbitro existente
        btn_add = ctk.CTkButton(form_assign, text="Vincular ao Torneio", command=add_referee)
        btn_add.grid(row=4, column=0, sticky="ew", pady=(10, 5))
        
        # Botão de Ação para cadastrar e vincular novo árbitro
        btn_register = ctk.CTkButton(form_register, text="Cadastrar e Vincular", command=register_and_add_referee)
        btn_register.grid(row=role_new_index + 1, column=0, columnspan=2, sticky="ew", pady=(15, 10))
        
        # Botões de Ação na coluna da direita (abaixo da tabela)
        btn_frame = ctk.CTkFrame(right_column, fg_color="transparent")
        btn_frame.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        
        btn_remove = danger_button(btn_frame, "Remover Selecionado", remove_referee)
        btn_remove.pack(side="right")
        
        # Carregamentos iniciais
        refresh_referee_options()
        load_tournament_refs()

    def _make_time_control_menu(self, parent: ctk.CTkFrame, width: int = 230) -> ctk.CTkOptionMenu:
        preset_options = [
            "10 min",
            "15 min + 10 s",
            "3 min + 2 s",
            "90 min + 30 s",
            "Personalizado..."
        ]
        
        var = ctk.StringVar(value="10 min")
        menu = select_field(parent, values=preset_options, variable=var)
        
        def on_change(choice: str) -> None:
            if choice == "Personalizado...":
                custom_val = self._open_time_control_builder()
                if custom_val:
                    current_values = list(menu.cget("values"))
                    if custom_val not in current_values:
                        current_values.insert(0, custom_val)
                        menu.configure(values=current_values)
                    var.set(custom_val)
                else:
                    var.set("10 min")
                    
        menu.configure(command=on_change)
        
        def insert_hack(index: int, text: str) -> None:
            if text:
                current_values = list(menu.cget("values"))
                if text not in current_values and text != "Personalizado...":
                    current_values.insert(0, text)
                    menu.configure(values=current_values)
                var.set(text)
        
        menu.insert = insert_hack  # type: ignore
        return menu

    def _open_time_control_builder(self) -> str | None:
        dialog = Dialog(self, "Construtor de Ritmo", size=(470, 460))

        result: list[str | None] = [None]

        ctk.CTkLabel(dialog, text="Tempo inicial (minutos):").grid(row=0, column=0, padx=16, pady=(16, 4), sticky="w")
        base_time = ctk.CTkEntry(dialog, width=100)
        base_time.grid(row=0, column=1, padx=16, pady=(16, 4), sticky="w")

        ctk.CTkLabel(dialog, text="Incremento por lance (s):").grid(row=1, column=0, padx=16, pady=4, sticky="w")
        inc_time = ctk.CTkEntry(dialog, width=100)
        inc_time.grid(row=1, column=1, padx=16, pady=4, sticky="w")

        adv_var = ctk.IntVar(value=0)
        
        def toggle_adv() -> None:
            state = "normal" if adv_var.get() else "disabled"
            moves_period_1.configure(state=state)
            time_period_2.configure(state=state)
            
        adv_check = ctk.CTkCheckBox(dialog, text="Múltiplos Períodos (Xadrez Clássico)", variable=adv_var, command=toggle_adv)
        adv_check.grid(row=2, column=0, columnspan=2, padx=16, pady=(16, 4), sticky="w")

        ctk.CTkLabel(dialog, text="Lances do 1º período:").grid(row=3, column=0, padx=16, pady=4, sticky="w")
        moves_period_1 = ctk.CTkEntry(dialog, width=100, state="disabled")
        moves_period_1.grid(row=3, column=1, padx=16, pady=4, sticky="w")

        ctk.CTkLabel(dialog, text="Tempo 2º período (minutos):").grid(row=4, column=0, padx=16, pady=4, sticky="w")
        time_period_2 = ctk.CTkEntry(dialog, width=100, state="disabled")
        time_period_2.grid(row=4, column=1, padx=16, pady=4, sticky="w")
        
        help_text = (
            "Exemplos comuns gerados:\n"
            "• 3 min + 2 s (Blitz)\n"
            "• 10 min (Rápido s/ inc)\n"
            "• 15 min + 10 s (Rápido)\n"
            "• 90 min + 30 s (Clássico)\n"
            "• 90 min / 40 lances + 30 min + 30 s"
        )
        help_label = ctk.CTkLabel(dialog, text=help_text, justify="left", text_color=THEME_TEXT_SUB, font=ctk.CTkFont(size=SIZE_BODY))
        help_label.grid(row=5, column=0, columnspan=2, padx=16, pady=(15, 0), sticky="w")

        def save() -> None:
            try:
                result[0] = compose_time_control(
                    base_time.get(),
                    inc_time.get(),
                    multiple=bool(adv_var.get()),
                    moves_1=moves_period_1.get(),
                    time_2=time_period_2.get(),
                )
            except AppError as exc:
                # RG2-32: antes, `except Exception: logger.debug` — o Confirmar
                # não fazia nada e não dizia por quê.
                self._show_error(exc)
                return
            dialog.close()

        actions_bar(dialog, row=6, primary=("Confirmar", save), close_text="Cancelar")

        dialog.wait_window()
        return result[0]
