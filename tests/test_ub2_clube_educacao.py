"""Educação: a chamada reaberta mostra quem foi marcado, e espaço em branco é campo vazio."""
from __future__ import annotations

import pytest

from src.ui.screens.training.controller import TrainingController
from tests.support.educacao import Escola, montar_escola


@pytest.fixture
def escola(tmp_path) -> Escola:
    return montar_escola(tmp_path)


def _mudar_de_turma(escola: Escola, membro: int, nome: str, turma: int) -> None:
    escola.membros.update_member(membro, {"name": nome, "club_id": escola.escola_id, "class_id": turma})


def _aluno(escola: Escola, nome: str) -> int:
    membro = escola.aluno(nome)
    _mudar_de_turma(escola, membro, nome, escola.turma_id)
    return membro


def _chamada(escola: Escola, aula: int) -> dict[str, str | None]:
    linhas = TrainingController(escola.db, escola.aulas).attendance(aula)
    return {linha["name"]: linha["attendance_status"] for linha in linhas}


def test_chamada_reaberta_mostra_todos_os_marcados(escola: Escola):
    aula = escola.aula(class_id=escola.turma_id, session_date="2026-05-10")
    alunos = {nome: _aluno(escola, nome) for nome in ("Ana", "Bia", "Caio")}
    escola.aulas.record_attendance(aula, [{"member_id": m, "status": "present"} for m in alunos.values()])

    _mudar_de_turma(escola, alunos["Bia"], "Bia", escola.outra_turma_id)
    escola.membros.deactivate_member(alunos["Caio"], "mudou de cidade", "2026-06-01")

    assert _chamada(escola, aula) == {"Ana": "present", "Bia": "present", "Caio": "present"}
    assert escola.db.list_training_sessions()[0]["present_count"] == 3


def test_quem_saiu_sem_marcacao_nao_entra_na_chamada(escola: Escola):
    aula = escola.aula(class_id=escola.turma_id)
    _aluno(escola, "Ana")
    _mudar_de_turma(escola, _aluno(escola, "Bia"), "Bia", escola.outra_turma_id)
    escola.membros.deactivate_member(_aluno(escola, "Caio"), "mudou", "2026-06-01")
    assert _chamada(escola, aula) == {"Ana": None}


@pytest.mark.parametrize("filtro", ["search", "theme", "difficulty"])
def test_filtro_de_exercicio_so_com_espacos_e_sem_filtro(escola: Escola, filtro: str):
    exercicio = escola.exercicio(title="Garfo", theme="Tática")
    assert [linha["id"] for linha in escola.db.list_exercises(**{filtro: "  "})] == [exercicio]


def test_filtro_de_lista_so_com_espacos_e_sem_filtro(escola: Escola):
    lista = escola.lista()
    assert [linha["id"] for linha in escola.db.list_training_lists(status="  ")] == [lista]
