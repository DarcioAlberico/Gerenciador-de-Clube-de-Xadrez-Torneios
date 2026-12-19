"""Texto da faixa de uma categoria ("até 12 ano(s)", "1400 a 1799 de rating").

Caracterização antes de mexer em `_range_text` (ub-mode). Os testes chamam
`CategoryDefinition.describe()` — o texto que o árbitro confere contra o
edital — montando a categoria como o banco a devolve (`from_row`). Idade tem
máximo inclusivo; rating tem máximo exclusivo, então o texto mostra o último
rating que entra.
"""
from __future__ import annotations

import pytest

from src.services.categories.definition import from_row


def _texto(kind: str, minimo, maximo) -> str:
    return from_row({"name": "Cat", "kind": kind, "min_value": minimo, "max_value": maximo}).describe()


@pytest.mark.parametrize(
    ("minimo", "maximo", "esperado"),
    [
        (10, 12, "10 a 12 ano(s)"),
        (12, 12, "12 a 12 ano(s)"),
        (0, 12, "até 12 ano(s)"),
        (None, 8, "até 8 ano(s)"),
        (50, 0, "50 ano(s) ou mais"),
        (65, None, "65 ano(s) ou mais"),
        (0, 0, "sem limite de ano(s)"),
        (None, None, "sem limite de ano(s)"),
    ],
)
def test_faixa_etaria_maximo_inclusivo(minimo, maximo, esperado):
    assert _texto("age", minimo, maximo) == esperado


@pytest.mark.parametrize(
    ("minimo", "maximo", "esperado"),
    [
        (1400, 1800, "1400 a 1799 de rating"),
        (0, 1400, "até 1399 de rating"),
        (2200, 0, "2200 de rating ou mais"),
        (1, 2, "1 a 1 de rating"),
    ],
)
def test_faixa_de_rating_maximo_exclusivo(minimo, maximo, esperado):
    assert _texto("rating", minimo, maximo) == esperado


def test_rating_sem_limite_nao_repete_o_de():
    # Era "sem limite de de rating": a unidade "de rating" colava no "sem limite de".
    assert _texto("rating", 0, 0) == "sem limite de rating"


def test_valor_negativo_vira_sem_limite_pela_normalizacao():
    assert _texto("age", -5, -3) == "sem limite de ano(s)"


def test_outros_tipos_nao_usam_faixa():
    assert from_row({"name": "F", "kind": "sex", "sex": "f"}).describe() == "Feminino"
    assert from_row({"name": "Sócio", "kind": "tag", "tag": "sócio"}).describe() == "Marca: sócio"
    assert from_row({"name": "Absoluto", "kind": "open", "min_value": 10, "max_value": 12}).describe() == (
        "Todos os inscritos"
    )
