"""Listagens da biblioteca de exercícios e das listas de treino (``Database``).

Caracterização antes de mexer em ``list_exercises`` e ``list_training_lists``
(ub-mode): as telas de exercícios e de aulas chamam o banco direto, com os
filtros abaixo; cada teste confere quais linhas voltam, em que ordem e com que
colunas calculadas.
"""
from __future__ import annotations

import pytest

from tests.support.educacao import Escola, montar_escola


@pytest.fixture
def escola(tmp_path) -> Escola:
    return montar_escola(tmp_path)


# --- Biblioteca de exercícios -------------------------------------------------


@pytest.fixture
def biblioteca(escola: Escola) -> dict[str, int]:
    """Exercícios com um texto único por coluna pesquisável."""
    ids = {
        "garfo": escola.exercicio(
            title="Garfo de cavalo", theme="Garfo", difficulty="easy",
            learning_level_id=escola.nivel_id, source="Livro Azul", fen="8/8/8/3N4/8/8/8/8 w - - 0 1",
            pgn="1. Nc7+", solution="Cavalo dá xeque duplo", objective="Ver o garfo",
            tags="tatica,cavalo", notes="Clássico",
        ),
        "cravada": escola.exercicio(title="cravada absoluta", theme="cravada", difficulty="basic"),
        "mate": escola.exercicio(title="Mate do corredor", theme="Mate", difficulty="basic"),
        "inativo": escola.exercicio(title="Abertura velha", theme="Abertura", active=0),
        "alheio": escola.exercicio(
            club_id=escola.outra_escola_id, title="Mate de outra escola", theme="Mate", difficulty="advanced",
        ),
    }
    lista_id = escola.lista()
    escola.exercicios.set_training_list_exercises(lista_id, [ids["garfo"]])
    aluno_id = escola.aluno()
    for _ in range(2):
        escola.exercicios.record_attempt({"exercise_id": ids["garfo"], "member_id": aluno_id})
    return ids


def _ids(linhas: list[dict]) -> list[int]:
    return [int(linha["id"]) for linha in linhas]


def test_sem_filtro_ativos_primeiro_por_tema_e_titulo(escola: Escola, biblioteca: dict[str, int]):
    # tema sem distinguir maiúsculas: cravada < Garfo < Mate; no mesmo tema, o título
    # ("Mate de outra escola" < "Mate do corredor"); o inativo vai para o fim
    assert _ids(escola.db.list_exercises()) == [
        biblioteca["cravada"], biblioteca["garfo"], biblioteca["alheio"], biblioteca["mate"], biblioteca["inativo"],
    ]


def test_mesmo_tema_e_titulo_o_mais_novo_vem_antes(escola: Escola):
    primeiro = escola.exercicio(title="Repetido", theme="Igual")
    segundo = escola.exercicio(title="repetido", theme="igual")

    assert _ids(escola.db.list_exercises()) == [segundo, primeiro]


def test_colunas_calculadas_da_linha(escola: Escola, biblioteca: dict[str, int]):
    linhas = {linha["id"]: linha for linha in escola.db.list_exercises()}
    garfo, mate = linhas[biblioteca["garfo"]], linhas[biblioteca["mate"]]

    assert (garfo["club_name"], garfo["learning_level_name"]) == ("Escola Tática", "Tática Básica")
    assert (garfo["list_usage_count"], garfo["attempt_count"]) == (1, 2)
    assert (mate["learning_level_name"], mate["list_usage_count"], mate["attempt_count"]) == (None, 0, 0)


@pytest.mark.parametrize(
    "termo",
    ["garfo de", "Garfo", "Livro Azul", "3N4", "Nc7", "xeque duplo", "Ver o", "cavalo", "Clássico"],
)
def test_busca_acha_em_qualquer_coluna_de_texto(escola: Escola, biblioteca: dict[str, int], termo: str):
    assert _ids(escola.db.list_exercises(search=termo)) == [biblioteca["garfo"]]


def test_busca_ignora_espacos_nas_pontas_e_caixa(escola: Escola, biblioteca: dict[str, int]):
    assert _ids(escola.db.list_exercises(search="  MATE DO  ")) == [biblioteca["mate"]]


def test_busca_sem_resultado(escola: Escola, biblioteca: dict[str, int]):
    assert escola.db.list_exercises(search="xadrez960") == []


def test_filtro_por_escola_e_por_nivel(escola: Escola, biblioteca: dict[str, int]):
    assert _ids(escola.db.list_exercises(club_id=escola.outra_escola_id)) == [biblioteca["alheio"]]
    assert _ids(escola.db.list_exercises(learning_level_id=escola.nivel_id)) == [biblioteca["garfo"]]


def test_filtro_por_tema_e_exato_e_sem_espacos_nas_pontas(escola: Escola, biblioteca: dict[str, int]):
    assert _ids(escola.db.list_exercises(theme=" Mate ")) == [biblioteca["alheio"], biblioteca["mate"]]
    assert escola.db.list_exercises(theme="Mat") == []


def test_filtro_por_dificuldade(escola: Escola, biblioteca: dict[str, int]):
    # "basic" é a dificuldade padrão: o inativo, salvo sem dificuldade, também entra
    assert _ids(escola.db.list_exercises(difficulty=" basic")) == [
        biblioteca["cravada"], biblioteca["mate"], biblioteca["inativo"],
    ]


def test_so_ativos(escola: Escola, biblioteca: dict[str, int]):
    assert biblioteca["inativo"] not in _ids(escola.db.list_exercises(active_only=True))
    assert len(escola.db.list_exercises(active_only=True)) == 4


def test_filtros_somam_com_e(escola: Escola, biblioteca: dict[str, int]):
    linhas = escola.db.list_exercises(search="mate", club_id=escola.escola_id, difficulty="basic", active_only=True)

    assert _ids(linhas) == [biblioteca["mate"]]


# --- Listas de treino ---------------------------------------------------------


@pytest.fixture
def listas(escola: Escola) -> dict[str, int]:
    ids = {
        "pronta_velha": escola.lista(name="Pronta velha", status="ready", target_date="2026-01-10"),
        "pronta_nova": escola.lista(
            name="Pronta nova", status="ready", target_date="2026-03-10",
            class_id=escola.turma_id, learning_level_id=escola.nivel_id,
        ),
        "rascunho_b": escola.lista(name="beta", status="draft"),
        "rascunho_a": escola.lista(name="Alfa", status="draft", class_id=escola.outra_turma_id),
        "aplicada": escola.lista(name="Aplicada", status="used"),
        "arquivada": escola.lista(name="Arquivada", status="archived"),
        "alheia": escola.lista(club_id=escola.outra_escola_id, name="Alheia", status="ready", target_date="2025-01-01"),
    }
    exercicios = [escola.exercicio(title=f"Exercício {n}") for n in range(3)]
    escola.exercicios.set_training_list_exercises(ids["pronta_nova"], exercicios)
    aluno_id = escola.aluno()
    escola.exercicios.record_attempt(
        {"exercise_id": exercicios[0], "member_id": aluno_id, "list_id": ids["pronta_nova"]}
    )
    return ids


def test_listas_por_status_depois_data_alvo_mais_nova_depois_nome(escola: Escola, listas: dict[str, int]):
    assert _ids(escola.db.list_training_lists()) == [
        listas["pronta_nova"], listas["pronta_velha"], listas["alheia"],
        listas["rascunho_a"], listas["rascunho_b"],
        listas["aplicada"],
        listas["arquivada"],
    ]


def test_colunas_calculadas_da_lista(escola: Escola, listas: dict[str, int]):
    linhas = {linha["id"]: linha for linha in escola.db.list_training_lists()}
    nova, velha = linhas[listas["pronta_nova"]], linhas[listas["pronta_velha"]]

    assert (nova["club_name"], nova["class_name"], nova["learning_level_name"]) == (
        "Escola Tática", "Turma A", "Tática Básica",
    )
    assert (nova["exercise_count"], nova["attempt_count"]) == (3, 1)
    assert (velha["class_name"], velha["learning_level_name"], velha["exercise_count"], velha["attempt_count"]) == (
        None, None, 0, 0,
    )


def test_filtro_por_escola(escola: Escola, listas: dict[str, int]):
    assert _ids(escola.db.list_training_lists(club_id=escola.outra_escola_id)) == [listas["alheia"]]


def test_filtro_por_turma_inclui_as_listas_sem_turma(escola: Escola, listas: dict[str, int]):
    linhas = escola.db.list_training_lists(club_id=escola.escola_id, class_id=escola.turma_id)

    assert _ids(linhas) == [
        listas["pronta_nova"], listas["pronta_velha"], listas["rascunho_b"], listas["aplicada"], listas["arquivada"],
    ]


def test_filtro_por_nivel(escola: Escola, listas: dict[str, int]):
    assert _ids(escola.db.list_training_lists(learning_level_id=escola.nivel_id)) == [listas["pronta_nova"]]


def test_filtro_por_status_sem_espacos_nas_pontas(escola: Escola, listas: dict[str, int]):
    assert _ids(escola.db.list_training_lists(status=" draft ")) == [listas["rascunho_a"], listas["rascunho_b"]]


def test_sem_arquivadas_como_a_tela_de_aulas_pede(escola: Escola, listas: dict[str, int]):
    linhas = escola.db.list_training_lists(club_id=escola.escola_id, class_id=escola.turma_id, include_archived=False)

    assert _ids(linhas) == [listas["pronta_nova"], listas["pronta_velha"], listas["rascunho_b"], listas["aplicada"]]
