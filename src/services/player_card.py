"""Ficha individual: o caminho do jogador até o total, passo a passo.

Módulo puro. Cada partida e cada ajuste do árbitro é um passo com o acumulado
depois dele; o último acumulado é, por construção, o total da classificação.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from src.services.pairing.point_adjustments import AdjustmentEntry, format_signed

COLOR_LABELS = {"white": "Brancas", "black": "Pretas", "bye": "Bye"}


@dataclass(frozen=True)
class CardStep:
    round_number: int  # 0 = ajuste geral, sem rodada
    kind: str  # cor da partida, ou "Ajuste"
    detail: str  # adversário, ou o motivo do ajuste
    result: str  # código do resultado, ou os pontos do ajuste com sinal
    running_points: float


def card_steps(
    starting_points: float,
    games: Iterable[Mapping[str, Any]],
    adjustments: Sequence[AdjustmentEntry] = (),
) -> list[CardStep]:
    """Passos em ordem de rodada; na mesma rodada, a partida vem antes do ajuste."""
    passos: list[tuple[int, int, float, str, str, str]] = [
        (
            int(game.get("round") or 0),
            0,
            float(game.get("earned") or 0.0),
            COLOR_LABELS.get(str(game.get("color")), ""),
            str(game.get("opponent_name") or "") or "BYE",
            str(game.get("result") or ""),
        )
        for game in games
    ]
    passos += [
        (entry.round_number, 1, entry.game_points, "Ajuste", entry.reason, format_signed(entry.game_points))
        for entry in adjustments
        if entry.game_points
    ]
    passos.sort(key=lambda passo: passo[:2])

    acumulado = float(starting_points or 0.0)
    ficha = []
    for rodada, _ordem, pontos, tipo, detalhe, resultado in passos:
        acumulado = round(acumulado + pontos, 2)
        ficha.append(CardStep(rodada, tipo, detalhe, resultado, acumulado))
    return ficha
