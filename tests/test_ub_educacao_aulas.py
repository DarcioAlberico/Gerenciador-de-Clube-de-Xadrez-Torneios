"""Aula/treino salva pela tela de treinos (``TrainingService.save_session``).

Caracterização antes de dividir ``_validated_session_payload`` (ub-mode): cada
teste salva a aula como a tela salva e confere o que volta do banco ou a frase
de recusa que o instrutor lê.
"""
from __future__ import annotations

import re

import pytest

from src.services.constants import AppError
from tests.support.educacao import Escola, montar_escola


@pytest.fixture
def escola(tmp_path) -> Escola:
    return montar_escola(tmp_path)


def _recusa(escola: Escola, mensagem: str, **campos: object) -> None:
    with pytest.raises(AppError, match=f"^{re.escape(mensagem)}$"):
        escola.aula(**campos)


def test_aula_completa_volta_do_banco_como_foi_planejada(escola: Escola):
    lista_id = escola.lista(class_id=escola.turma_id)
    aula_id = escola.aula(
        title="  Garfos de cavalo  ",
        class_id=str(escola.turma_id),
        learning_level_id=escola.nivel_id,
        training_list_id=lista_id,
        session_type="treino",
        status="done",
        session_date=" 2026-05-22 ",
        start_time="14:00",
        end_time="15:30",
        instructor="Instrutora",
        location="Sala 3",
        objective="Achar garfos.",
        content="Diagramas.",
        homework="10 diagramas.",
        notes="Mural.",
    )

    aula = escola.db.get_training_session(aula_id)

    assert aula is not None
    assert {chave: aula[chave] for chave in (
        "club_id", "class_id", "training_list_id", "learning_level_id", "title",
        "session_type", "status", "session_date", "start_time", "end_time",
        "instructor", "location", "objective", "content", "homework", "notes",
    )} == {
        "club_id": escola.escola_id,
        "class_id": escola.turma_id,
        "training_list_id": lista_id,
        "learning_level_id": escola.nivel_id,
        "title": "Garfos de cavalo",
        "session_type": "treino",
        "status": "done",
        "session_date": "2026-05-22",
        "start_time": "14:00",
        "end_time": "15:30",
        "instructor": "Instrutora",
        "location": "Sala 3",
        "objective": "Achar garfos.",
        "content": "Diagramas.",
        "homework": "10 diagramas.",
        "notes": "Mural.",
    }


def test_so_o_titulo_vira_aula_planejada_do_clube_padrao(escola: Escola):
    aula_id = escola.aulas.save_session({"title": "Simultânea"})

    aula = escola.db.get_training_session(aula_id)

    assert aula is not None
    assert (aula["club_id"], aula["class_id"], aula["training_list_id"], aula["learning_level_id"]) == (
        1, None, None, None,
    )
    assert (aula["session_type"], aula["status"], aula["session_date"]) == ("aula", "planned", "")
    assert aula["start_time"] == aula["notes"] == ""


def test_tipo_e_status_em_branco_voltam_ao_padrao(escola: Escola):
    aula = escola.db.get_training_session(escola.aula(session_type="  ", status=""))

    assert aula is not None
    assert (aula["session_type"], aula["status"]) == ("aula", "planned")


def test_ids_vazios_ou_zero_contam_como_sem_vinculo(escola: Escola):
    aula = escola.db.get_training_session(
        escola.aula(class_id="", learning_level_id=0, training_list_id=None)
    )

    assert aula is not None
    assert (aula["class_id"], aula["learning_level_id"], aula["training_list_id"]) == (None, None, None)


def test_lista_sem_turma_serve_a_qualquer_turma_da_escola(escola: Escola):
    lista_id = escola.lista()

    aula = escola.db.get_training_session(
        escola.aula(class_id=escola.outra_turma_id, training_list_id=str(lista_id))
    )

    assert aula is not None
    assert aula["training_list_id"] == lista_id


@pytest.mark.parametrize("titulo", ["", "   "])
def test_titulo_obrigatorio(escola: Escola, titulo: str):
    _recusa(escola, "Informe o título da aula/treino.", title=titulo)


def test_clube_que_nao_e_numero(escola: Escola):
    _recusa(escola, "Clube/escola da aula inválido.", club_id="abc")


@pytest.mark.parametrize("clube", [999, "0"])
def test_clube_inexistente(escola: Escola, clube: object):
    _recusa(escola, "Clube/escola da aula não encontrado.", club_id=clube)


def test_turma_que_nao_e_numero(escola: Escola):
    _recusa(escola, "Turma da aula inválida.", class_id="T1")


def test_turma_inexistente_ou_de_outra_escola(escola: Escola):
    _recusa(escola, "Turma não pertence ao clube/escola selecionado.", class_id=999)
    _recusa(
        escola,
        "Turma não pertence ao clube/escola selecionado.",
        class_id=escola.turma_da_outra_escola_id,
    )


def test_nivel_que_nao_e_numero(escola: Escola):
    _recusa(escola, "Nível pedagógico da aula inválido.", learning_level_id="básico")


def test_nivel_inexistente(escola: Escola):
    _recusa(escola, "Nível pedagógico da aula não encontrado.", learning_level_id=999)


def test_lista_que_nao_e_numero(escola: Escola):
    _recusa(escola, "Lista de treino da aula inválida.", training_list_id="L1")


def test_lista_inexistente(escola: Escola):
    _recusa(escola, "Lista de treino da aula não encontrada.", training_list_id=999)


def test_lista_de_outra_escola(escola: Escola):
    lista_id = escola.lista(club_id=escola.outra_escola_id)
    _recusa(escola, "Lista de treino não pertence ao clube/escola selecionado.", training_list_id=lista_id)


def test_lista_de_uma_turma_nao_serve_a_outra_nem_a_aula_sem_turma(escola: Escola):
    lista_id = escola.lista(class_id=escola.turma_id)
    mensagem = "Lista de treino não pertence a turma selecionada."
    _recusa(escola, mensagem, class_id=escola.outra_turma_id, training_list_id=lista_id)
    _recusa(escola, mensagem, training_list_id=lista_id)


def test_tipo_fora_da_lista(escola: Escola):
    _recusa(escola, "Tipo de aula/treino inválido.", session_type="palestra")


def test_status_fora_da_lista(escola: Escola):
    _recusa(escola, "Status de aula/treino inválido.", status="adiada")


def test_data_fora_do_formato_iso(escola: Escola):
    _recusa(escola, "Data da aula inválida.", session_date="22/05/2026")


def test_editar_aula_grava_as_mudancas_validadas(escola: Escola):
    aula_id = escola.aula(status="planned")

    escola.aulas.save_session(
        {"club_id": escola.escola_id, "title": "Aula dada", "status": "done"}, session_id=aula_id
    )

    aula = escola.db.get_training_session(aula_id)
    assert aula is not None
    assert (aula["title"], aula["status"]) == ("Aula dada", "done")


def test_lista_cuja_escola_foi_apagada_conta_como_do_clube_padrao(escola: Escola):
    # Apagar a escola deixa club_id da lista em NULL (ON DELETE SET NULL).
    lista_id = escola.lista()
    with escola.db.connect() as conexao:
        conexao.execute("UPDATE training_lists SET club_id = NULL WHERE id = ?", (lista_id,))

    aula = escola.db.get_training_session(escola.aula(club_id=1, training_list_id=lista_id))

    assert aula is not None
    assert aula["training_list_id"] == lista_id
    _recusa(escola, "Lista de treino não pertence ao clube/escola selecionado.", training_list_id=lista_id)
