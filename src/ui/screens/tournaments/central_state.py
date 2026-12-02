"""Central do torneio — dado puro (B-6): o resumo que a tela mostra.

Sem Tk, sem banco: recebe o que a tela leu e devolve as linhas ``(rótulo,
valor)`` prontas, na ordem de leitura.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.services import friendly_mode
from src.services.constants import COMPETITION_TYPES, TOURNAMENT_PROFILES

from ...i18n import t


def period_text(tournament: Mapping[str, Any]) -> str:
    """"início a fim", ou a data que houver, ou "Não informado"."""
    inicio = str(tournament.get("start_date") or "").strip()
    fim = str(tournament.get("end_date") or "").strip()
    if inicio and fim:
        return t("central.period.range", start=inicio, end=fim)
    return inicio or fim or t("central.not_informed")


def summary_rows(
    tournament: Mapping[str, Any],
    *,
    rounds_generated: int,
    players: int,
    settings: Mapping[str, Any],
    teams: int | None = None,
) -> list[tuple[str, str]]:
    """Linhas do resumo. ``teams`` só para torneio por equipes (``None`` omite a linha)."""
    competition = str(tournament.get("competition_type") or "individual")
    rows = [
        (t("central.row.format"), COMPETITION_TYPES.get(competition, COMPETITION_TYPES["individual"])),
        (t("central.row.status"), str(tournament.get("status") or "")),
        (t("central.row.location"), str(tournament.get("location") or t("central.not_informed"))),
        (t("central.row.period"), period_text(tournament)),
        (
            t("central.row.rounds"),
            t("central.rounds_value", generated=rounds_generated, total=tournament.get("rounds_count") or 0),
        ),
        (t("central.row.players"), str(players)),
        (
            t("central.row.profile"),
            TOURNAMENT_PROFILES.get(str(settings.get("tournament_profile") or "free"), TOURNAMENT_PROFILES["free"]),
        ),
        # MA-12: o perfil padrão de todo torneio é "Livre/Escolar"; o modo é outra coisa.
        (t("central.row.mode"), friendly_mode.mode_label(friendly_mode.is_friendly(settings))),
    ]
    if teams is not None:
        rows.append((t("central.row.teams"), str(teams)))
    return rows
