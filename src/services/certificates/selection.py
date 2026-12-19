"""Quem recebe o diploma do torneio, a partir da classificação (puro)."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from src.services.categories import category_standings


def category_positions(standings: Sequence[Mapping[str, Any]], category: str) -> dict[int, int]:
    """``{jogador: posição}`` na categoria pedida ou, sem ela, na principal de cada um.

    A categoria pedida vem do motor de categorias (ORG-01): quem joga no Sub-12
    e no Feminino concorre nas duas, com posição própria em cada.
    """
    if category:
        return {int(item["player_id"]): int(item["position"]) for item in category_standings(standings, category)}
    counters: dict[str, int] = {}
    positions = {}
    for standing in standings:
        main = str(standing.get("category") or "").strip() or "Sem categoria"
        counters[main] = counters.get(main, 0) + 1
        positions[int(standing["player_id"])] = counters[main]
    return positions


def awarded(
    standings: Sequence[Mapping[str, Any]],
    positions: Mapping[int, int],
    *,
    top_limit: int,
    by_category: bool,
) -> list[Mapping[str, Any]]:
    """Os da categoria até ``top_limit`` (zero = todos), pela posição nela ou pela geral."""
    chosen = []
    for standing in standings:
        player_id = int(standing["player_id"])
        if player_id not in positions:
            continue
        position = positions[player_id] if by_category else int(standing.get("position") or 0)
        if not top_limit or position <= top_limit:
            chosen.append(standing)
    return chosen


def only(standings: Sequence[Mapping[str, Any]], player_ids: Collection[int]) -> list[Mapping[str, Any]]:
    """Os marcados na tela: a escolha à mão vale sobre os filtros."""
    return [standing for standing in standings if int(standing["player_id"]) in player_ids]
