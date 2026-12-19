"""Os passos da ficha individual: ordem, rótulos e acumulado."""
from __future__ import annotations

from src.services.pairing.point_adjustments import AdjustmentEntry
from src.services.player_card import CardStep, card_steps


def _ajuste(rodada: int, pontos: float, motivo: str) -> AdjustmentEntry:
    return AdjustmentEntry(round_number=rodada, aat_type="", match_points=0.0, game_points=pontos, reason=motivo)


def test_partidas_e_ajustes_em_ordem_com_o_acumulado() -> None:
    partidas = [
        {"round": 2, "earned": 0.5, "color": "black", "opponent_name": "Rui", "result": "1/2-1/2"},
        {"round": 1, "earned": 1.0, "color": "white", "opponent_name": "Ana", "result": "1-0"},
        {"round": 3, "earned": 1.0, "color": "bye", "opponent_name": None, "result": "BYE"},
    ]
    ajustes = [_ajuste(1, -0.25, "Celular"), _ajuste(0, 1.0, "Entrada tardia"), _ajuste(2, 0.0, "Só aviso")]
    assert card_steps(0.5, partidas, ajustes) == [
        CardStep(0, "Ajuste", "Entrada tardia", "+1", 1.5),
        CardStep(1, "Brancas", "Ana", "1-0", 2.5),
        CardStep(1, "Ajuste", "Celular", "-0,25", 2.25),
        CardStep(2, "Pretas", "Rui", "1/2-1/2", 2.75),
        CardStep(3, "Bye", "BYE", "BYE", 3.75),
    ]


def test_partida_sem_dados_nao_inventa_rodada_nem_ponto() -> None:
    assert card_steps(0.0, [{}]) == [CardStep(0, "", "BYE", "", 0.0)]
