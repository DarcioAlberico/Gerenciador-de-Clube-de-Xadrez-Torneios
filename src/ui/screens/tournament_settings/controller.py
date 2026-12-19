"""Configuração do torneio — controlador (B-6): lê o banco e fala com os serviços. Sem Tk.

O plano de confirmações e a gravação única (RGS-08/09) continuam no
``TournamentService``; aqui só se encaminha. Quem pergunta "confirma?" é a view.
"""
from __future__ import annotations

from typing import Any

from src.services.pairing.initial_color import resolve_initial_color
from src.services.tournament_configuration import Confirmacao, PerfilTorneio


class TournamentSettingsController:
    def __init__(self, host: Any, tournament_id: int) -> None:
        self.db = host.db
        self.tournament_service = host.tournament_service
        self.list_layout_service = host.list_layout_service
        self.tournament_id = int(tournament_id)

    # ---- Leitura ---------------------------------------------------------- #

    def tournament(self) -> dict[str, Any] | None:
        return self.db.get_tournament(self.tournament_id)

    def settings(self) -> dict[str, Any]:
        return dict(self.db.get_tournament_settings(self.tournament_id) or {})

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=True))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def class_info(self, class_id: int) -> dict[str, Any] | None:
        return self.db.get_class(class_id)

    def classes(self, club_id: int | None) -> list[dict[str, Any]]:
        if not club_id:
            return []
        return list(self.db.list_classes(club_id=club_id, active_only=True))

    def initial_color(self, settings: dict[str, Any]) -> str:
        return str(resolve_initial_color(self.db, self.tournament_id, settings))

    def categories(self) -> list[dict[str, Any]]:
        return list(self.db.list_tournament_categories(self.tournament_id))

    def prizes(self) -> list[dict[str, Any]]:
        return list(self.db.list_tournament_prizes(self.tournament_id))

    def category_reference_warning(self) -> str:
        return str(self.tournament_service.category_reference_warning(self.tournament_id) or "")

    def standings_columns(self) -> list[Any]:
        return list(self.list_layout_service.get_columns(self.tournament_id, "standings")["selected"])

    def schedule(self) -> list[dict[str, Any]]:
        return list(self.db.list_round_schedule(self.tournament_id))

    def active_players(self) -> int:
        return len(self.db.list_players(self.tournament_id, active_only=True))

    # ---- Agenda ----------------------------------------------------------- #

    def generate_schedule(self, **parametros: Any) -> list[dict[str, Any]]:
        return list(self.tournament_service.generate_round_schedule(**parametros))

    # ---- Gravação --------------------------------------------------------- #

    def plan(
        self, perfil: PerfilTorneio, premios: list[Any], categorias: list[Any], colunas: list[Any]
    ) -> list[Confirmacao]:
        return list(self.tournament_service.plan_configuration(self.tournament_id, perfil, premios, categorias, colunas))

    def save(
        self,
        perfil: PerfilTorneio,
        premios: list[Any],
        categorias: list[Any],
        colunas: list[Any],
        confirmacoes: list[Confirmacao],
        motivo: str,
    ) -> None:
        self.tournament_service.save_tournament_configuration(
            self.tournament_id,
            perfil,
            premios,
            categorias,
            colunas,
            confirmadas=[item.tipo for item in confirmacoes],
            motivo=motivo,
        )

    def create_from_profile(
        self, tournament: dict[str, Any], settings: dict[str, Any], schedule: list[dict[str, Any]]
    ) -> int:
        return int(self.tournament_service.create_tournament_from_profile(tournament, settings, schedule))

    def plan_dangerous(self, ligar: bool) -> list[Confirmacao]:
        return list(self.tournament_service.plan_dangerous_changes(self.tournament_id, ligar))

    def save_dangerous(self, ligar: bool, confirmacoes: list[Confirmacao], motivo: str) -> None:
        self.tournament_service.save_dangerous_changes(
            self.tournament_id, ligar, confirmadas=[item.tipo for item in confirmacoes], motivo=motivo
        )
