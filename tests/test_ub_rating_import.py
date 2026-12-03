"""Importação das listas oficiais por arquivo (XML e planilha), pela porta de entrada.

``import_official_xml`` tinha CRAP 81,6 (cobertura 4 %): a tela de
Configurações chama-a para o ``.xml`` da CBX e nenhum teste passava por ela.
Aqui o arquivo é escrito pelo próprio teste em ``tmp_path`` e o resultado
conferido é o que ficou gravado no banco: o retrato da lista e os jogadores.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.core.database import Database
from src.services.constants import AppError
from src.services.rating_service import OfficialRatingService


@pytest.fixture
def db(tmp_path: Path) -> Database:
    return Database(tmp_path / "albericus.db", backup_dir=tmp_path / "backups")


@pytest.fixture
def servico(db: Database) -> OfficialRatingService:
    return OfficialRatingService(db)


def _xml(tmp_path: Path, corpo: str, nome: str = "lista.xml") -> Path:
    caminho = tmp_path / nome
    caminho.write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<lista>{corpo}</lista>', encoding="utf-8")
    return caminho


def _unico(db: Database, termo: str) -> dict:
    (jogador,) = db.search_official_players(termo)
    return jogador


class TestImportacaoXml:
    def test_grava_cada_registro_com_as_tags_como_colunas(self, tmp_path: Path, db: Database, servico) -> None:
        caminho = _xml(
            tmp_path,
            "<jogador><NOME>Ana Souza</NOME><CBX_ID> 123 </CBX_ID><Rating>1.850</Rating>"
            "<Clube>Xeque</Clube></jogador>"
            "<jogador><nome>Bia Lima</nome><cbx_id>456</cbx_id></jogador>",
        )

        resultado = servico.import_official_xml(caminho, " cbx ", "2026-11-01")

        assert resultado["source"] == "CBX"
        assert resultado["imported"] == 2
        assert resultado["errors"] == []
        assert resultado["snapshot_id"] is not None
        ana = _unico(db, "Ana Souza")
        assert ana["external_id"] == "123"
        assert ana["cbx_id"] == "123"
        assert ana["national_rating"] == 1850
        assert ana["club"] == "Xeque"
        assert ana["snapshot_id"] == resultado["snapshot_id"]
        assert ana["list_date"] == "2026-11-01"
        assert ana["file_name"] == "lista.xml"
        assert _unico(db, "Bia Lima")["national_rating"] == 0

    def test_registro_sem_nome_ou_sem_id_vira_erro_numerado_e_nao_e_gravado(
        self, tmp_path: Path, db: Database, servico
    ) -> None:
        caminho = _xml(
            tmp_path,
            "<j><nome></nome><cbx_id>1</cbx_id></j>"
            "<j><nome>Sem Id</nome></j>"
            "<j><nome>Caio Reis</nome><cbx_id>3</cbx_id></j>",
        )

        resultado = servico.import_official_xml(caminho, "CBX")

        assert resultado["imported"] == 1
        assert resultado["errors"] == ["Registro 0: nome vazio.", "Registro 1: ID CBX vazio."]
        assert db.search_official_players("Sem Id") == []
        assert _unico(db, "Caio Reis")["external_id"] == "3"

    def test_fonte_fide_usa_o_id_fide_e_o_rating_internacional(self, tmp_path: Path, db: Database, servico) -> None:
        caminho = _xml(tmp_path, "<p><name>Magnus</name><fideid>1503014</fideid><rating>2830</rating></p>")

        resultado = servico.import_official_xml(caminho, "FIDE")

        assert resultado["imported"] == 1
        magnus = _unico(db, "Magnus")
        assert magnus["source"] == "FIDE"
        assert magnus["fide_id"] == "1503014"
        assert magnus["international_rating"] == 2830

    def test_sem_registro_valido_nao_cria_retrato(self, tmp_path: Path, db: Database, servico) -> None:
        caminho = _xml(tmp_path, "<j><nome>Sem Id</nome></j>")

        resultado = servico.import_official_xml(caminho, "CBX")

        assert resultado == {
            "snapshot_id": None,
            "source": "CBX",
            "imported": 0,
            "errors": ["Registro 0: ID CBX vazio."],
        }
        assert db.search_official_players("Sem Id") == []

    def test_xml_malformado_e_recusado(self, tmp_path: Path, servico) -> None:
        caminho = tmp_path / "quebrado.xml"
        caminho.write_text("<lista><j><nome>Ana</j>", encoding="utf-8")

        with pytest.raises(AppError, match="XML inválido"):
            servico.import_official_xml(caminho, "CBX")

    def test_fonte_desconhecida_e_recusada_antes_de_ler_o_arquivo(self, tmp_path: Path, servico) -> None:
        with pytest.raises(AppError, match="Fonte inválida"):
            servico.import_official_xml(tmp_path / "nem_existe.xml", "XYZ")
