"""RG2-42 — ``import_official_excel`` testado pela porta de entrada.

O crapper dava a ela CRAP 1211 (complexidade 35, cobertura 1 %): é a leitura das
listas oficiais em planilha — inclusive o ``.xls`` que na verdade é HTML, como o
da CBX — e nenhum teste passava por ela. Os arquivos aqui são escritos pelo
próprio teste; a lista real da CBX é dado pessoal e não entra.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import openpyxl

from src.core.database import Database
from src.services.constants import AppError
from src.services.rating_service import OfficialRatingService


class ImportarPlanilhaOficialTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.base = Path(self.pasta.name)
        self.db = Database(self.base / "albericus.db", backup_dir=self.base / "backups")
        self.servico = OfficialRatingService(self.db)

    def tearDown(self) -> None:
        self.pasta.cleanup()

    def _xlsx(self, linhas: list[list[object]], nome: str = "lista.xlsx") -> Path:
        livro = openpyxl.Workbook()
        folha = livro.active
        for linha in linhas:
            folha.append(linha)
        caminho = self.base / nome
        livro.save(caminho)
        return caminho

    def _achado(self, termo: str) -> dict:
        (jogador,) = self.db.search_official_players(termo)
        return jogador

    def test_xlsx_le_cabecalho_sem_caixa_nem_espaco_e_pula_linha_sem_nome_ou_id(self) -> None:
        caminho = self._xlsx(
            [
                [" Nome ", "CBX_ID", "Rating", None],
                ["Ana Souza", 123.0, "1.850", "sobra"],
                [None, 456, 1500, None],
                ["Sem ID", None, 1400, None],
                ["Bia Lima", 789, None],
            ]
        )
        resultado = self.servico.import_official_excel(caminho, " cbx ", "2026-11-01")
        self.assertEqual("CBX", resultado["source"])
        self.assertEqual(2, resultado["imported"])
        self.assertIsNotNone(resultado["snapshot_id"])
        ana = self._achado("Ana Souza")
        self.assertEqual("123", ana["external_id"], "123.0 do Excel vira 123")
        self.assertEqual(1850, ana["national_rating"], '"1.850" é 1850 (RG2-14); na CBX é o rating nacional')
        self.assertEqual(0, ana["international_rating"])
        self.assertEqual("789", self._achado("Bia Lima")["external_id"])
        self.assertEqual([], self.db.search_official_players("Sem ID"))

    def test_xlsx_sem_nenhuma_linha_valida_nao_cria_retrato(self) -> None:
        caminho = self._xlsx([["Nome", "CBX_ID"], ["Ana", None]])
        resultado = self.servico.import_official_excel(caminho, "CBX")
        self.assertEqual(0, resultado["imported"])
        self.assertIsNone(resultado["snapshot_id"])

    def test_planilha_vazia_e_recusada(self) -> None:
        caminho = self.base / "vazia.xlsx"
        openpyxl.Workbook().save(caminho)
        with self.assertRaisesRegex(AppError, "Planilha vazia"):
            self.servico.import_official_excel(caminho, "CBX")

    def test_fonte_desconhecida_e_recusada(self) -> None:
        with self.assertRaisesRegex(AppError, "Fonte inválida"):
            self.servico.import_official_excel(self._xlsx([["Nome"]]), "XYZ")

    def test_arquivo_corrompido_vira_erro_claro(self) -> None:
        caminho = self.base / "quebrado.xlsx"
        caminho.write_bytes(b"isto nao e uma planilha")
        with self.assertRaisesRegex(AppError, "inválido ou corrompido"):
            self.servico.import_official_excel(caminho, "CBX")

    def test_xls_que_e_html_e_lido_como_tabela(self) -> None:
        """O ``.xls`` de sistema web (como o da CBX) é uma tabela HTML: o xlrd recusa e o pandas lê."""
        caminho = self.base / "lista.xls"
        caminho.write_text(
            "<html><body><table>"
            "<tr><th>Nome</th><th>CBX_ID</th><th>Rating</th></tr>"
            "<tr><td>Caio Reis</td><td>77</td><td>1500</td></tr>"
            "<tr><td></td><td>78</td><td>1400</td></tr>"
            "</table></body></html>",
            encoding="utf-8",
        )
        resultado = self.servico.import_official_excel(caminho, "CBX")
        self.assertEqual(1, resultado["imported"])
        self.assertEqual("77", self._achado("Caio Reis")["external_id"])

    def test_xls_que_nao_e_planilha_nem_html_diz_os_dois_erros(self) -> None:
        caminho = self.base / "lixo.xls"
        caminho.write_bytes(b"\x00\x01 nada aqui")
        with self.assertRaises(AppError) as erro:
            self.servico.import_official_excel(caminho, "CBX")
        self.assertIn("inválido ou corrompido", str(erro.exception))
        self.assertIn("Erro xlrd", str(erro.exception))
        self.assertIn("Erro HTML", str(erro.exception))


class LinhasDaListaEstrangeiraTest(unittest.TestCase):
    """``_tabular_rows`` (CRAP 138, cobertura 22 %): CSV e XLSX viram dicts com os cabeçalhos originais."""

    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.base = Path(self.pasta.name)

    def tearDown(self) -> None:
        self.pasta.cleanup()

    def test_csv_em_cp1252_com_ponto_e_virgula(self) -> None:
        caminho = self.base / "lista.csv"
        caminho.write_bytes("Nome;Rating\nJoão;1700\nMaria;\n".encode("cp1252"))
        self.assertEqual(
            [{"Nome": "João", "Rating": "1700"}, {"Nome": "Maria", "Rating": ""}],
            OfficialRatingService._tabular_rows(caminho),
        )

    def test_xlsx_mantem_o_cabecalho_original_sem_espaco_e_troca_vazio_por_texto_vazio(self) -> None:
        livro = openpyxl.Workbook()
        folha = livro.active
        folha.append([" Nome ", "Rating", None])
        folha.append(["Ana", 1500, "sobra"])
        folha.append(["Bia", None])
        caminho = self.base / "lista.xlsx"
        livro.save(caminho)
        linhas = OfficialRatingService._tabular_rows(caminho)
        self.assertEqual({"Nome": "Ana", "Rating": 1500, "": "sobra"}, linhas[0])
        # O openpyxl completa a linha curta até a coluna mais larga: a célula que falta vem vazia.
        self.assertEqual({"Nome": "Bia", "Rating": "", "": ""}, linhas[1])

    def test_xlsx_vazio_e_recusado(self) -> None:
        caminho = self.base / "vazia.xlsx"
        openpyxl.Workbook().save(caminho)
        with self.assertRaisesRegex(AppError, "Planilha vazia"):
            OfficialRatingService._tabular_rows(caminho)

    def test_formato_desconhecido_e_recusado(self) -> None:
        caminho = self.base / "lista.ods"
        caminho.write_bytes(b"x")
        with self.assertRaisesRegex(AppError, "Formato não suportado"):
            OfficialRatingService._tabular_rows(caminho)


if __name__ == "__main__":
    unittest.main()
