"""O placar de UM confronto de equipes, a partir dos tabuleiros — puro.

A mesma conta vale para fechar a rodada e para corrigir um tabuleiro depois de
fechada. Só o fechamento a fazia: corrigidos os tabuleiros, o confronto guardava
o placar antigo e o relatório, o JSON público e o TRF25 o publicavam.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from src.domain.numbers import setting_number
from src.services.constants import RESULT_POINTS
from src.services.pairing.team_swiss import team_bye_summary, team_match_summary


def boards_without_result(boards: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [board for board in boards if str(board.get("result") or "") not in RESULT_POINTS]


def match_summary(
    match: dict[str, Any],
    boards: list[dict[str, Any]],
    white_team_player_ids: set[int],
    black_team_player_ids: set[int],
    settings: Mapping[str, Any],
) -> dict[str, Any]:
    """O resumo a gravar em ``team_matches``, com os pontos configurados no torneio."""
    win_points = setting_number(settings, "team_match_win_points", 2.0)
    draw_points = setting_number(settings, "team_match_draw_points", 1.0)
    loss_points = float(settings.get("team_match_loss_points", 0.0) or 0.0)
    if match["is_bye"]:
        return team_bye_summary(
            match,
            win_points=win_points,
            boards_count=int(settings.get("team_boards_count", 4) or 4),
            draw_points=draw_points,
            loss_points=loss_points,
        )
    return team_match_summary(
        match,
        boards,
        white_team_player_ids,
        black_team_player_ids,
        RESULT_POINTS,
        win_points=win_points,
        loss_points=loss_points,
        draw_points=draw_points,
    )


def sides_are_known(
    boards: Sequence[Mapping[str, Any]],
    white_team_player_ids: Collection[int],
    black_team_player_ids: Collection[int],
) -> bool:
    """Todo jogador de tabuleiro está no elenco de um lado, e os dois em lados opostos.

    Falso quando o elenco mudou depois da rodada: aí o placar não se refaz sem
    adivinhar de quem era o ponto.
    """
    for board in boards:
        lados = []
        for chave in ("white_player_id", "black_player_id"):
            jogador = board.get(chave)
            if not jogador:
                continue
            if jogador in white_team_player_ids:
                lados.append("white")
            elif jogador in black_team_player_ids:
                lados.append("black")
            else:
                return False
        if len(lados) == 2 and lados[0] == lados[1]:
            return False
    return True


def score_changed(match: Mapping[str, Any], summary: Mapping[str, Any]) -> bool:
    """O placar gravado difere do calculado? Só vencedor e pontos de partida.

    Match point fica de fora: ele muda com a configuração do torneio, e isso não
    é placar desatualizado.
    """
    return str(match.get("result") or "") != str(summary["result"]) or any(
        abs(float(match.get(campo) or 0.0) - float(summary[campo])) > 1e-9
        for campo in ("white_game_points", "black_game_points")
    )
