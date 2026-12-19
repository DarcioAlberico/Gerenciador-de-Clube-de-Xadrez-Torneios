"""Clube/escola e turma de cada linha da importação de membros.

``_resolve_club_id`` (CRAP 36,6) e ``_resolve_class_id`` (CRAP 50,5) decidem,
para cada linha da planilha de membros, em que clube e turma o membro entra:
pelo ID, pelo nome (sem caixa nem acento) ou criando o que falta. Aqui elas são
exercitadas como o usuário as usa — ``import_members`` com um CSV escrito no
teste — e o que se confere é o que ficou no banco e a lista de erros.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.core.database import Database
from src.services.import_service import ImportService


@pytest.fixture
def db(tmp_path: Path) -> Database:
    return Database(tmp_path / "albericus.db", backup_dir=tmp_path / "backups")


@pytest.fixture
def importar(tmp_path: Path, db: Database):
    def _importar(*linhas: str) -> dict:
        caminho = tmp_path / "membros.csv"
        caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        return ImportService(db).import_members(caminho)

    return _importar


def _membro(db: Database, nome: str) -> dict:
    (membro,) = [m for m in db.list_members(active_only=False) if m["name"] == nome]
    return membro


def _clube(db: Database, nome: str, kind: str = "club") -> int:
    return db.save_club(name=nome, kind=kind, active=1, club_id=None)


def _clubes_chamados(db: Database, nome: str) -> list[dict]:
    return [c for c in db.list_clubs(active_only=False) if c["name"] == nome]


def _turmas_chamadas(db: Database, nome: str) -> list[dict]:
    return [t for t in db.list_classes(active_only=False) if t["name"] == nome]


class TestClubeDaLinha:
    def test_sem_clube_na_linha_o_membro_fica_no_clube_principal(self, db, importar) -> None:
        resultado = importar("nome", "Ana")

        assert resultado == {"imported": 1, "skipped": 0, "errors": []}
        assert _membro(db, "Ana")["club_id"] == 1

    def test_id_do_clube_existente_e_usado_mesmo_com_nome_de_outro(self, db, importar) -> None:
        escola = _clube(db, "Escola Azul", "school")

        resultado = importar("nome;id_clube;escola", f"Ana;{escola};Escola Verde")

        assert resultado["imported"] == 1
        assert _membro(db, "Ana")["club_id"] == escola
        assert _clubes_chamados(db, "Escola Verde") == []

    def test_id_do_clube_ilegivel_ou_inexistente_recusa_a_linha(self, db, importar) -> None:
        resultado = importar("nome;id_clube", "Ana;abc", "Bia;999", "Caio;1")

        assert resultado["imported"] == 1
        assert resultado["skipped"] == 2
        assert resultado["errors"] == [
            "Linha 2: id do clube/escola inválido",
            "Linha 3: clube/escola não encontrado",
        ]
        assert [m["name"] for m in db.list_members(active_only=False)] == ["Caio"]

    def test_nome_do_clube_acha_o_existente_sem_caixa_nem_acento(self, db, importar) -> None:
        escola = _clube(db, "Escola São José", "school")

        importar("nome;escola", "Ana; ESCOLA SAO JOSE ")

        assert _membro(db, "Ana")["club_id"] == escola
        assert len(db.list_clubs(active_only=False)) == 2

    def test_nome_de_clube_novo_cria_uma_escola_so_uma_vez(self, db, importar) -> None:
        resultado = importar("nome;escola", "Ana;Escola Nova", "Bia;escola nova")

        assert resultado["imported"] == 2
        (criada,) = _clubes_chamados(db, "Escola Nova")
        assert criada["kind"] == "school"
        assert criada["active"] == 1
        assert _membro(db, "Ana")["club_id"] == criada["id"]
        assert _membro(db, "Bia")["club_id"] == criada["id"]


class TestTurmaDaLinha:
    def test_sem_turma_na_linha_o_membro_fica_sem_turma(self, db, importar) -> None:
        importar("nome", "Ana")

        assert _membro(db, "Ana")["active_class_id"] is None

    def test_id_da_turma_do_mesmo_clube_e_usado(self, db, importar) -> None:
        escola = _clube(db, "Escola Azul", "school")
        turma = db.create_class(club_id=escola, name="Manhã", active=1)

        resultado = importar("nome;id_clube;id_turma;turma", f"Ana;{escola};{turma};Outra")

        assert resultado["errors"] == []
        assert _membro(db, "Ana")["active_class_id"] == turma
        assert _turmas_chamadas(db, "Outra") == []

    def test_id_da_turma_ilegivel_inexistente_ou_de_outro_clube_recusa_a_linha(self, db, importar) -> None:
        escola = _clube(db, "Escola Azul", "school")
        turma_da_escola = db.create_class(club_id=escola, name="Manhã", active=1)

        resultado = importar("nome;id_turma", "Ana;x", "Bia;999", f"Caio;{turma_da_escola}")

        assert resultado["imported"] == 0
        assert resultado["errors"] == [
            "Linha 2: id da turma inválido",
            "Linha 3: turma não encontrada",
            "Linha 4: turma não pertence ao clube/escola informado",
        ]

    def test_nome_da_turma_acha_a_existente_do_proprio_clube(self, db, importar) -> None:
        escola = _clube(db, "Escola Azul", "school")
        db.create_class(club_id=1, name="Manhã", active=1)
        turma = db.create_class(club_id=escola, name="Manhã", active=1)

        importar("nome;id_clube;turma", f"Ana;{escola};MANHA")

        assert _membro(db, "Ana")["active_class_id"] == turma
        assert len(_turmas_chamadas(db, "Manhã")) == 2

    def test_nome_de_turma_nova_cria_a_turma_no_clube_da_linha(self, db, importar) -> None:
        escola = _clube(db, "Escola Azul", "school")

        resultado = importar("nome;id_clube;turma", f"Ana;{escola};Tarde", f"Bia;{escola};tarde")

        assert resultado["imported"] == 2
        (criada,) = _turmas_chamadas(db, "Tarde")
        assert criada["club_id"] == escola
        assert criada["active"] == 1
        assert _membro(db, "Ana")["active_class_id"] == criada["id"]
        assert _membro(db, "Bia")["active_class_id"] == criada["id"]

    def test_linha_com_clube_recusado_nao_cria_turma_no_clube_principal(self, db, importar) -> None:
        """Sem clube válido não há onde pôr a turma: a linha é recusada sem deixar turma órfã no clube 1."""
        resultado = importar("nome;id_clube;turma", "Ana;999;Turma Nova")

        assert resultado["imported"] == 0
        assert resultado["errors"] == ["Linha 2: clube/escola não encontrado"]
        assert _turmas_chamadas(db, "Turma Nova") == []


class TestNivelDaLinha:
    """O nível de aprendizagem usa as mesmas regras de ID e de nome (``test_rg2_32`` fixa os avisos)."""

    def test_nivel_pelo_id_ou_pelo_nome_sem_caixa_nem_acento(self, db, importar) -> None:
        basico = db.create_learning_level("Nível Ônix")
        avancado = db.create_learning_level("Nível Ágata")

        resultado = importar("nome;nivel_id;nivel", f"Ana;{basico};Nível Ágata", "Bia;;NIVEL AGATA")

        assert resultado == {"imported": 2, "skipped": 0, "errors": []}
        assert _membro(db, "Ana")["learning_level_id"] == basico
        assert _membro(db, "Bia")["learning_level_id"] == avancado

    def test_id_de_nivel_ilegivel_importa_sem_nivel_e_avisa(self, db, importar) -> None:
        resultado = importar("nome;nivel_id", "Ana;x")

        assert resultado["imported"] == 1
        assert resultado["errors"] == ["Linha 2: nível de aprendizagem “x” ilegível; membro importado sem nível."]
        assert _membro(db, "Ana")["learning_level_id"] is None


def test_nome_de_clube_turma_ou_nivel_inativo_reusa_o_cadastro_sem_duplicar(db, importar) -> None:
    """Inativo continua sendo o mesmo cadastro: o nome acha o registro em vez de criar um gêmeo."""
    escola = db.save_club(name="Escola Fechada", kind="school", active=0, club_id=None)
    turma = db.create_class(club_id=escola, name="Turma Antiga", active=0)
    nivel = db.create_learning_level("Nível Aposentado", active=0)

    resultado = importar("nome;escola;turma;nivel", "Ana;Escola Fechada;Turma Antiga;Nível Aposentado")

    assert resultado == {"imported": 1, "skipped": 0, "errors": []}
    ana = _membro(db, "Ana")
    assert (ana["club_id"], ana["active_class_id"], ana["learning_level_id"]) == (escola, turma, nivel)
    assert len(_clubes_chamados(db, "Escola Fechada")) == 1
    assert len(_turmas_chamadas(db, "Turma Antiga")) == 1


class TestLinhaRecusada:
    """A escola e a turma que a linha criaria não ficam no cadastro se ela não entra."""

    def test_erro_em_outro_campo_desfaz_a_escola_e_a_turma_novas(self, db, importar) -> None:
        resultado = importar("nome;escola;turma;nascimento", "Ana;Escola Nova;Tarde;31/02/2010")

        assert (resultado["imported"], resultado["skipped"]) == (0, 1)
        assert resultado["errors"][0].startswith("Linha 2: ")
        assert _clubes_chamados(db, "Escola Nova") == []
        assert _turmas_chamadas(db, "Tarde") == []

    def test_membro_repetido_desfaz_a_turma_nova_e_as_outras_linhas_entram(self, db, importar) -> None:
        resultado = importar(
            "nome;email;turma", "Ana;ana@exemplo.org;Manhã", "Ana;ana@exemplo.org;Tarde", "Bia;;Noite"
        )

        assert resultado == {"imported": 2, "skipped": 1, "errors": ["Linha 3: membro duplicado ignorado."]}
        assert _turmas_chamadas(db, "Tarde") == []
        assert len(_turmas_chamadas(db, "Noite")) == 1
