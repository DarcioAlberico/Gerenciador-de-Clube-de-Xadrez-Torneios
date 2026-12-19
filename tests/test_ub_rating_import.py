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


def _xlsx(tmp_path: Path, linhas: list[list[object]], nome: str = "lista.xlsx") -> Path:
    import openpyxl

    livro = openpyxl.Workbook()
    folha = livro.active
    for linha in linhas:
        folha.append(linha)
    caminho = tmp_path / nome
    livro.save(caminho)
    return caminho


class TestImportacaoPlanilha:
    """``import_official_excel`` (CRAP 51,9): o que ``test_rg2_42`` ainda não fixava."""

    def test_grava_data_e_nome_do_arquivo_no_retrato(self, tmp_path: Path, db: Database, servico) -> None:
        caminho = _xlsx(tmp_path, [["name", "fideid", "rating"], ["Magnus", 1503014, 2830.0]], "fide.xlsx")

        resultado = servico.import_official_excel(caminho, "fide", "2026-12-01")

        assert resultado["source"] == "FIDE"
        magnus = _unico(db, "Magnus")
        assert magnus["fide_id"] == "1503014"
        assert magnus["international_rating"] == 2830
        assert magnus["list_date"] == "2026-12-01"
        assert magnus["file_name"] == "fide.xlsx"
        assert magnus["snapshot_id"] == resultado["snapshot_id"]

    def test_linha_sem_nome_ou_sem_id_vira_erro_com_a_linha_da_planilha(
        self, tmp_path: Path, db: Database, servico
    ) -> None:
        """Como no CSV e no XML: a linha recusada aparece em ``errors``, com o número que o Excel mostra.

        A linha toda vazia (comum no fim da planilha) não é jogador nem erro.
        """
        caminho = _xlsx(
            tmp_path,
            [["Nome", "CBX_ID"], ["Ana", 1], [None, 2], ["Sem Id", None], [None, None], ["Bia", 3]],
        )

        resultado = servico.import_official_excel(caminho, "CBX")

        assert resultado["imported"] == 2
        assert resultado["errors"] == ["Linha 3: nome vazio.", "Linha 4: ID CBX vazio."]
        assert db.search_official_players("Sem Id") == []

    def test_xls_html_com_celula_vazia_na_coluna_le_o_id_sem_ponto_zero(
        self, tmp_path: Path, db: Database, servico
    ) -> None:
        """Célula vazia faz o pandas ler a coluna como float: 77 vira 77.0, e o ID tem de voltar a ser 77."""
        caminho = tmp_path / "lista.xls"
        caminho.write_text(
            "<table><tr><th>Nome</th><th>CBX_ID</th><th>Rating</th></tr>"
            "<tr><td>Caio Reis</td><td>77</td><td>1500</td></tr>"
            "<tr><td>Dora</td><td></td><td></td></tr></table>",
            encoding="utf-8",
        )

        resultado = servico.import_official_excel(caminho, "CBX")

        assert resultado["imported"] == 1
        caio = _unico(db, "Caio Reis")
        assert caio["external_id"] == "77"
        assert caio["national_rating"] == 1500

    def test_celula_com_formula_nunca_entra_como_o_texto_da_formula(
        self, tmp_path: Path, db: Database, servico
    ) -> None:
        """A planilha é lida pelos valores calculados; sem valor calculado guardado, a célula é vazia."""
        caminho = _xlsx(tmp_path, [["Nome", "CBX_ID"], ["Ana", "=100+23"]])

        resultado = servico.import_official_excel(caminho, "CBX")

        assert resultado["imported"] == 0
        assert resultado["errors"] == ["Linha 2: ID CBX vazio."]
        assert db.search_official_players("=100") == []

    def test_xls_de_verdade_e_lido_pelo_xlrd(self, tmp_path: Path, db: Database, servico) -> None:
        """O ``.xls`` binário (BIFF8) do Excel antigo: o xlrd guarda todo número como float."""
        caminho = _xls_biff8(
            tmp_path / "lista.xls",
            [["Nome", "CBX_ID", "Rating"], ["Ana Souza", 123.0, 1850.0], ["Bia Lima", 7.0, None]],
        )

        resultado = servico.import_official_excel(caminho, "CBX", "2026-12-01")

        assert resultado["imported"] == 2
        assert resultado["errors"] == []
        ana = _unico(db, "Ana Souza")
        assert ana["external_id"] == "123"
        assert ana["national_rating"] == 1850
        assert _unico(db, "Bia Lima")["external_id"] == "7"


def _xls_biff8(caminho: Path, linhas: list[list[object]]) -> Path:
    """Escreve um ``.xls`` mínimo (fluxo BIFF8 sem o contêiner OLE, que o xlrd aceita).

    Não há biblioteca de escrita de ``.xls`` no ambiente (o xlwt saiu de linha);
    os registros são poucos: BOF, BOUNDSHEET e EOF do livro; BOF, DIMENSIONS,
    LABEL/NUMBER e EOF da folha.
    """
    import struct

    def registro(tipo: int, dados: bytes) -> bytes:
        return struct.pack("<HH", tipo, len(dados)) + dados

    def bof(tipo_de_fluxo: int) -> bytes:
        return registro(0x0809, struct.pack("<HHHHII", 0x0600, tipo_de_fluxo, 0, 1997, 0, 6))

    fim = registro(0x000A, b"")
    celulas = b""
    for linha, valores in enumerate(linhas):
        for coluna, valor in enumerate(valores):
            if isinstance(valor, float):
                celulas += registro(0x0203, struct.pack("<HHHd", linha, coluna, 0, valor))
            elif valor is not None:
                texto = str(valor).encode("latin-1")
                celulas += registro(0x0204, struct.pack("<HHHHB", linha, coluna, 0, len(texto), 0) + texto)
    largura = max(len(valores) for valores in linhas)
    folha = bof(0x10) + registro(0x0200, struct.pack("<IIHHH", 0, len(linhas), 0, largura, 0)) + celulas + fim

    def livro(posicao_da_folha: int) -> bytes:
        nome = b"Folha1"
        return bof(0x05) + registro(0x0085, struct.pack("<IBBBB", posicao_da_folha, 0, 0, len(nome), 0) + nome) + fim

    caminho.write_bytes(livro(len(livro(0))) + folha)
    return caminho
