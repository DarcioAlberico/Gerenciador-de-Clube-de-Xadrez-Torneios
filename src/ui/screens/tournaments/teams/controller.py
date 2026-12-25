"""Equipes — controlador (B-6): lê o banco e fala com o ``TeamService``. Sem Tk.

O que **não** está aqui: confirmar exclusão, mostrar toast, abrir diálogo. O
controlador responde e executa; quem pergunta "tem certeza?" é a view.
"""
from __future__ import annotations

from typing import Any

from src.services.constants import AppError
from src.services.pairing.pairing_check import tpn_correction_reason_error
from src.services.team_numbers import teams_with_current_numbers

from ....i18n import t
from .state import AssignmentForm, TeamForm, available_players, roster_row, team_row


class TeamsController:
    def __init__(self, db: Any, team_service: Any, tournament_id: int) -> None:
        self.db = db
        self.team_service = team_service
        self.tournament_id = tournament_id

    # ---- Leitura ---------------------------------------------------------- #

    def team_rows(self) -> list[tuple[Any, ...]]:
        return [team_row(team) for team in teams_with_current_numbers(self.db, self.tournament_id)]

    def roster_rows(self, team_id: int | None) -> list[tuple[Any, ...]]:
        if not team_id:
            return []
        return [roster_row(item) for item in self.db.list_team_players(team_id, active_only=False)]

    def assigned_player_ids(self) -> set[int]:
        """Quem já está em alguma equipe do torneio (ativa ou não)."""
        return {
            int(item["player_id"])
            for team in self.db.list_teams(self.tournament_id, active_only=False)
            for item in self.db.list_team_players(int(team["id"]), active_only=False)
        }

    def player_options(self, current_player_id: int | None = None) -> dict[str, int]:
        return available_players(
            self.db.list_players(self.tournament_id, active_only=False),
            self.assigned_player_ids(),
            current_player_id,
        )

    def team(self, team_id: int) -> dict[str, Any] | None:
        return self.db.get_team(team_id)

    def assignment(self, team_player_id: int) -> dict[str, Any] | None:
        return self.db.get_team_player(team_player_id)

    # ---- Equipe ----------------------------------------------------------- #

    def create_team(self, form: TeamForm) -> int:
        return int(self.team_service.create_team(self.tournament_id, form.payload()))

    def update_team(self, team_id: int | None, form: TeamForm) -> None:
        self.team_service.update_team(self.require_team(team_id), form.payload())

    def delete_team(self, team_id: int | None) -> None:
        self.team_service.delete_team(self.require_team(team_id))

    # ---- Escalação -------------------------------------------------------- #

    def add_player(self, team_id: int | None, form: AssignmentForm) -> None:
        equipe = self.require_team(team_id)
        if not form.player_id:
            raise AppError(t("teams.error.no_player_available"))
        self.team_service.add_player(equipe, form.player_id, form.board, form.role)

    def update_assignment(self, team_player_id: int | None, form: AssignmentForm) -> None:
        self.team_service.update_player_assignment(self.require_assignment(team_player_id), form.board, form.role)

    def remove_assignment(self, team_player_id: int | None) -> None:
        self.team_service.remove_player(self.require_assignment(team_player_id))

    # ---- TPN (EQ-01.5) ---------------------------------------------------- #

    def tpn_swap_options(self, team_id: int) -> tuple[dict[str, Any], dict[str, int]]:
        """A equipe e as outras com TPN, como "TPN n - Nome" → id, em ordem de TPN.

        Levanta ``AppError`` quando não há o que trocar: antes da 1ª rodada não
        existe TPN, e sozinha a equipe não tem com quem trocar.
        """
        equipes = teams_with_current_numbers(self.db, self.tournament_id)
        equipe = next((item for item in equipes if int(item["id"]) == int(team_id)), None)
        if not equipe or not equipe.get("pairing_number"):
            raise AppError(t("teams.tpn.error.not_assigned"))
        outras = {
            t("teams.tpn.option", tpn=int(item["pairing_number"]), name=item["name"]): int(item["id"])
            for item in sorted(
                equipes,
                key=lambda item: int(item.get("pairing_number") or 0),
            )
            if item.get("pairing_number") and int(item["id"]) != int(team_id)
        }
        if not outras:
            raise AppError(t("teams.tpn.error.no_other"))
        return equipe, outras

    @staticmethod
    def tpn_reason_error(reason: str) -> str:
        """Mesma checagem de motivo do serviço, para avisar antes do clique."""
        return tpn_correction_reason_error(reason)

    def swap_tpn(self, team_id: int, other_team_id: int, reason: str) -> None:
        self.team_service.swap_pairing_numbers(team_id, other_team_id, reason=reason)

    # ---- Apoio ------------------------------------------------------------ #

    @staticmethod
    def require_team(team_id: int | None) -> int:
        if not team_id:
            raise AppError(t("teams.error.select_team"))
        return int(team_id)

    @staticmethod
    def require_assignment(team_player_id: int | None) -> int:
        if not team_player_id:
            raise AppError(t("teams.error.select_assignment"))
        return int(team_player_id)
