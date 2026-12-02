"""Equipes — dado puro (B-6): formulários, linhas das tabelas e jogadores disponíveis.

Sem Tk, sem banco. Antes, a seleção vivia em ``{"value": None}`` dentro de
closures e a regra "quem pode entrar nesta equipe" era um laço que lia o banco
e o menu ao mesmo tempo; agora ela é ``available_players``, testável com listas.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from src.services.constants import PLAYER_STATUSES, TEAM_PLAYER_ROLES, player_full_name

from ....i18n import t

DEFAULT_ROLE = "starter"


def team_fields() -> tuple[tuple[str, str], ...]:
    """Campos de texto da equipe, na ordem da tela: chave e rótulo.

    Função, e não tupla de chaves: o teste do catálogo só enxerga ``t("literal")``,
    e o rótulo resolvido a cada montagem acompanha a troca de catálogo.
    """
    return (
        ("name", t("teams.field.name")),
        ("club", t("teams.field.club")),
        ("captain", t("teams.field.captain")),
        ("notes", t("teams.field.notes")),
    )


def team_columns() -> tuple[tuple[str, str, int], ...]:
    """Colunas da tabela de equipes: código, título e largura."""
    return (
        ("id", t("teams.column.id"), 60),
        ("tpn", t("teams.column.tpn"), 50),
        ("name", t("teams.column.name"), 220),
        ("club", t("teams.column.club"), 160),
        ("captain", t("teams.column.captain"), 150),
        ("starters", t("teams.column.starters"), 80),
        ("players", t("teams.column.players"), 85),
        ("status", t("teams.column.status"), 85),
    )


def roster_columns() -> tuple[tuple[str, str, int], ...]:
    """Colunas da escalação: código, título e largura."""
    return (
        ("id", t("teams.roster.column.id"), 60),
        ("board", t("teams.roster.column.board"), 60),
        ("role", t("teams.roster.column.role"), 90),
        ("player", t("teams.roster.column.player"), 240),
        ("rating", t("teams.roster.column.rating"), 80),
        ("club", t("teams.roster.column.club"), 150),
        ("status", t("teams.roster.column.status"), 90),
    )


@dataclass(frozen=True)
class TeamForm:
    name: str = ""
    club: str = ""
    captain: str = ""
    notes: str = ""
    active: bool = True

    def payload(self) -> dict[str, Any]:
        """O que vai para ``TeamService.create_team``/``update_team`` (o serviço valida o nome)."""
        return {
            "name": self.name,
            "club": self.club,
            "captain": self.captain,
            "notes": self.notes,
            "active": 1 if self.active else 0,
        }

    @classmethod
    def from_team(cls, team: Mapping[str, Any]) -> TeamForm:
        return cls(
            name=str(team.get("name") or ""),
            club=str(team.get("club") or ""),
            captain=str(team.get("captain") or ""),
            notes=str(team.get("notes") or ""),
            active=bool(team.get("active")),
        )


@dataclass(frozen=True)
class AssignmentForm:
    """O jogador escolhido para a equipe, com tabuleiro e função (``starter``/``reserve``)."""

    player_id: int | None = None
    board: str = ""
    role: str = DEFAULT_ROLE


@dataclass
class TeamsState:
    """Estado vivo: a equipe e a escalação selecionadas."""

    team_id: int | None = None
    assignment_id: int | None = None

    def select_team(self, team_id: int | None) -> None:
        """Trocar de equipe desfaz a seleção da escalação — ela era da equipe anterior."""
        self.team_id = team_id
        self.assignment_id = None


def team_row(team: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        team["id"],
        team.get("pairing_number") or "",
        team["name"],
        team.get("club", ""),
        team.get("captain", ""),
        team.get("starters_count", 0),
        team.get("players_count", 0),
        t("teams.status.active") if team.get("active") else t("teams.status.inactive"),
    )


def roster_row(item: Mapping[str, Any]) -> tuple[Any, ...]:
    role = str(item.get("role") or DEFAULT_ROLE)
    status = str(item.get("player_status") or "active")
    return (
        item["id"],
        item.get("board_number") or "",
        TEAM_PLAYER_ROLES.get(role, role),
        player_full_name(
            {
                "name": item.get("player_name"),
                "surname": item.get("player_surname"),
                "given_name": item.get("player_given_name"),
            }
        ),
        item.get("player_rating", 0),
        item.get("player_club", ""),
        PLAYER_STATUSES.get(status, status),
    )


def player_label(player: Mapping[str, Any]) -> str:
    return t(
        "teams.player_option",
        id=int(player["id"]),
        name=player_full_name(player),
        rating=player.get("rating") or 0,
        club=player.get("club") or t("teams.no_club"),
    )


def available_players(
    players: Iterable[Mapping[str, Any]],
    assigned_ids: Collection[int],
    current_player_id: int | None = None,
) -> dict[str, int]:
    """Rótulo → id de quem pode entrar na equipe.

    Fica de fora quem já está em alguma equipe e quem não está ativo — exceto o
    jogador da escalação que está sendo editada, que precisa aparecer selecionado.
    """
    opcoes: dict[str, int] = {}
    for player in players:
        player_id = int(player["id"])
        if player_id != current_player_id and (
            player_id in assigned_ids or player.get("player_status") != "active"
        ):
            continue
        opcoes[player_label(player)] = player_id
    return opcoes
