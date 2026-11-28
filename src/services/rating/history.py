"""Texto do histórico de rating interno de um membro (puro).

As telas do clube e do ranking mostravam o mesmo histórico, cada uma com a sua
cópia do formato (dryer 0,98, RG2-42). O formato mora aqui.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


def rating_history_lines(history: Iterable[Mapping[str, Any]]) -> list[str]:
    """Uma linha por torneio: data, torneio, de → para (variação), performance, partidas e pontos."""
    lines = []
    for item in history:
        old_rating = int(item["old_rating"] or 0)
        new_rating = int(item["new_rating"] or 0)
        delta = new_rating - old_rating
        sign = "+" if delta >= 0 else ""
        tournament_name = item.get("tournament_name") or "Torneio removido"
        lines.append(
            "{created_at} - {tournament}: {old} -> {new} ({sign}{delta}), "
            "perf. {performance}, {games} partidas, {points:g} pts".format(
                created_at=item["created_at"],
                tournament=tournament_name,
                old=old_rating,
                new=new_rating,
                sign=sign,
                delta=delta,
                performance=item["performance"],
                games=item["games"],
                points=float(item["points"] or 0.0),
            )
        )
    return lines
