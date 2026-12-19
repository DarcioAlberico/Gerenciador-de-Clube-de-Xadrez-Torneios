"""Fronteiras que a suíte não distinguia (achadas pelo mutador)."""
from __future__ import annotations

from src.services.import_headers import suggest_mapping
from src.services.pairing.team_match_closing import score_changed
from src.services.payment_receipt import build_receipt


def test_isento_com_data_gravada_nao_declara_pagamento() -> None:
    lancamento = {"id": 7, "effective_status": "exempt", "member_name": "Ana", "amount": 80, "payment_date": "2026-03-10"}
    assert not any("Data do pagamento" in linha for linha in build_receipt(lancamento).lines)
    pago = build_receipt({**lancamento, "effective_status": "paid"})
    assert pago.lines[-1] == "Data do pagamento: 10/03/2026"


def test_sinonimo_de_tres_letras_vale_dentro_do_cabecalho_e_o_de_duas_nao() -> None:
    campos = [{"key": "rating", "synonyms": ["elo"]}, {"key": "federation", "synonyms": ["uf"]}]
    assert suggest_mapping(["Elo atual", "UF do clube"], campos) == {"rating": "Elo atual", "federation": ""}


def test_placar_so_mudou_se_o_vencedor_ou_os_pontos_mudaram() -> None:
    gravado = {"result": "white", "white_game_points": 2.5, "black_game_points": 1.5}
    assert not score_changed(gravado, dict(gravado))
    assert score_changed(gravado, {**gravado, "white_game_points": 2.0, "black_game_points": 2.0})
    assert score_changed(gravado, {**gravado, "black_game_points": 1.0})
