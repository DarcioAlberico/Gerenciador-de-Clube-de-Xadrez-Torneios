"""Tentativa de exercício registrada (``ExerciseService.record_attempt``).

Caracterização antes de dividir ``_validated_attempt_payload`` (ub-mode): cada
teste registra a tentativa como o serviço público registra e confere a linha
que o histórico do aluno mostra, ou a frase de recusa.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

import pytest

from src.services.constants import AppError
from tests.support.educacao import Escola, montar_escola


@pytest.fixture
def escola(tmp_path) -> Escola:
    return montar_escola(tmp_path)


@pytest.fixture
def base(escola: Escola) -> dict[str, Any]:
    """Os dois campos obrigatórios: exercício e aluno que existem."""
    return {"exercise_id": escola.exercicio(), "member_id": escola.aluno()}


def _registrada(escola: Escola, dados: dict[str, Any]) -> dict[str, Any]:
    tentativa_id = escola.exercicios.record_attempt(dados)
    linhas = escola.db.list_exercise_attempts(member_id=int(dados["member_id"]))
    return next(linha for linha in linhas if linha["id"] == tentativa_id)


def _recusa(escola: Escola, mensagem: str, dados: dict[str, Any]) -> None:
    with pytest.raises(AppError, match=f"^{re.escape(mensagem)}$"):
        escola.exercicios.record_attempt(dados)


def test_tentativa_completa_vai_para_o_historico_do_aluno(escola: Escola, base: dict[str, Any]):
    lista_id = escola.lista()
    aula_id = escola.aula()

    linha = _registrada(
        escola,
        {
            **base,
            "exercise_id": str(base["exercise_id"]),
            "list_id": lista_id,
            "session_id": str(aula_id),
            "attempt_date": " 2026-05-22 ",
            "result": "partial",
            "score": "0,75",
            "time_seconds": "90",
            "notes": "Achou o garfo.",
        },
    )

    assert {chave: linha[chave] for chave in (
        "exercise_id", "member_id", "list_id", "session_id", "attempt_date",
        "result", "score", "time_seconds", "notes", "exercise_title", "list_name", "session_title",
    )} == {
        "exercise_id": base["exercise_id"],
        "member_id": base["member_id"],
        "list_id": lista_id,
        "session_id": aula_id,
        "attempt_date": "2026-05-22",
        "result": "partial",
        "score": 0.75,
        "time_seconds": 90,
        "notes": "Achou o garfo.",
        "exercise_title": "Mate em 1",
        "list_name": "Lista de garfos",
        "session_title": "Aula de táticas",
    }


def test_so_exercicio_e_aluno_vira_tentativa_errada_de_hoje(escola: Escola, base: dict[str, Any]):
    linha = _registrada(escola, base)

    assert (linha["list_id"], linha["session_id"]) == (None, None)
    assert (linha["attempt_date"], linha["result"], linha["score"], linha["time_seconds"]) == (
        date.today().isoformat(), "incorrect", 0.0, 0,
    )


def test_data_e_resultado_em_branco_voltam_ao_padrao(escola: Escola, base: dict[str, Any]):
    linha = _registrada(escola, {**base, "attempt_date": "   ", "result": " "})

    assert (linha["attempt_date"], linha["result"]) == (date.today().isoformat(), "incorrect")


@pytest.mark.parametrize(
    ("resultado", "pontos"),
    [("correct", 1.0), ("partial", 0.5), ("incorrect", 0.0), ("skipped", 0.0)],
)
def test_sem_pontuacao_o_resultado_decide_os_pontos(
    escola: Escola, base: dict[str, Any], resultado: str, pontos: float
):
    assert _registrada(escola, {**base, "result": resultado, "score": ""})["score"] == pontos
    assert _registrada(escola, {**base, "result": resultado, "score": None})["score"] == pontos


@pytest.mark.parametrize(("digitado", "pontos"), [("0", 0.0), ("1", 1.0), (0.25, 0.25)])
def test_pontuacao_digitada_vale_mesmo_contra_o_resultado(
    escola: Escola, base: dict[str, Any], digitado: object, pontos: float
):
    assert _registrada(escola, {**base, "result": "correct", "score": digitado})["score"] == pontos


@pytest.mark.parametrize("digitado", ["-0,1", "1.01", 2])
def test_pontuacao_fora_de_0_a_1(escola: Escola, base: dict[str, Any], digitado: object):
    _recusa(escola, "Pontuação da tentativa deve ficar entre 0 e 1.", {**base, "score": digitado})


def test_pontuacao_que_nao_e_numero(escola: Escola, base: dict[str, Any]):
    with pytest.raises(AppError, match=r"^Pontuação da tentativa inválida: "):
        escola.exercicios.record_attempt({**base, "score": "metade"})


def test_tempo_zero_e_aceito_e_negativo_nao(escola: Escola, base: dict[str, Any]):
    assert _registrada(escola, {**base, "time_seconds": "0"})["time_seconds"] == 0
    _recusa(escola, "Tempo da tentativa não pode ser negativo.", {**base, "time_seconds": "-1"})


@pytest.mark.parametrize("tempo", ["um minuto", "1.5"])
def test_tempo_que_nao_e_inteiro(escola: Escola, base: dict[str, Any], tempo: str):
    _recusa(escola, "Tempo da tentativa inválido.", {**base, "time_seconds": tempo})


@pytest.mark.parametrize(
    ("campo", "invalido", "inexistente"),
    [
        ("exercise_id", "Exercício da tentativa inválido.", "Exercício da tentativa não encontrado."),
        ("member_id", "Aluno da tentativa inválido.", "Aluno da tentativa não encontrado."),
    ],
)
def test_exercicio_e_aluno_sao_obrigatorios_e_precisam_existir(
    escola: Escola, base: dict[str, Any], campo: str, invalido: str, inexistente: str
):
    _recusa(escola, invalido, {**base, campo: "abc"})
    _recusa(escola, inexistente, {**base, campo: 999})
    _recusa(escola, inexistente, {**base, campo: ""})
    sem_campo = {chave: valor for chave, valor in base.items() if chave != campo}
    _recusa(escola, inexistente, sem_campo)


@pytest.mark.parametrize(
    ("campo", "invalido", "inexistente"),
    [
        ("list_id", "Lista da tentativa inválida.", "Lista da tentativa não encontrada."),
        ("session_id", "Aula da tentativa inválida.", "Aula da tentativa não encontrada."),
    ],
)
def test_lista_e_aula_sao_opcionais_mas_precisam_existir(
    escola: Escola, base: dict[str, Any], campo: str, invalido: str, inexistente: str
):
    _recusa(escola, invalido, {**base, campo: "L1"})
    _recusa(escola, inexistente, {**base, campo: 999})
    assert _registrada(escola, {**base, campo: 0})[campo] is None


def test_resultado_fora_da_lista(escola: Escola, base: dict[str, Any]):
    _recusa(escola, "Resultado da tentativa inválido.", {**base, "result": "acertou"})


def test_data_fora_do_formato_iso(escola: Escola, base: dict[str, Any]):
    _recusa(escola, "Data da tentativa inválida.", {**base, "attempt_date": "22/05/2026"})


def test_pontuacao_so_com_espacos_vale_zero_mesmo_se_correta(escola: Escola, base: dict[str, Any]):
    # Comportamento atual, fixado e relatado como duvidoso: só "" e None caem na
    # pontuação do resultado; espaços passam pela leitura de número, que lê vazio = 0.
    assert _registrada(escola, {**base, "result": "correct", "score": "  "})["score"] == 0.0
