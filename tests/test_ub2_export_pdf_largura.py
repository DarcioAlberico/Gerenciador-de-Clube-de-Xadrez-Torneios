"""Tabela larga cabe na página do PDF, com todas as colunas legíveis.

As colunas saíam na largura natural e, com nomes comuns, a tabela passava da
folha dos dois lados: a classificação perdia a posição, a lista de jogadores
perdia ID e nome. O PDF era entregue sem aviso.
"""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

import fitz

from src.services.export_writers import ReportWritersMixin
from src.services.pdf_tables import column_widths
from tests.support.core_service_base import CoreServiceTestCase


def _texto(documento: fitz.Document) -> str:
    return " ".join(" ".join(pagina.get_text().split()) for pagina in documento)


class LarguraDasColunasTest(unittest.TestCase):
    def test_o_que_cabe_fica_na_largura_natural(self) -> None:
        self.assertEqual(column_widths([50, 100], [20, 30], 400), [50, 100])

    def test_o_que_nao_cabe_soma_a_largura_disponivel(self) -> None:
        larguras = column_widths([30, 600, 300], [30, 60, 60], 500)
        self.assertAlmostEqual(sum(larguras), 500)
        self.assertEqual(larguras[0], 30)
        self.assertGreater(larguras[1], larguras[2])
        self.assertGreaterEqual(larguras[2], 60)

    def test_nem_os_minimos_cabem(self) -> None:
        larguras = column_widths([300, 300, 300], [200, 100, 300], 300)
        self.assertEqual([round(largura, 6) for largura in larguras], [100, 50, 150])


class PdfLargoTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        for indice in range(6):
            self.db.create_player(
                self.tournament_id,
                name=f"Maria Eduarda {indice}",
                surname="Albuquerque Cavalcanti de Vasconcelos",
                rating=1500 + indice,
                international_rating=1600 + indice,
                club="Clube de Xadrez de Teresina",
                category="Sub-14",
                fide_id=f"212345{indice}",
                birth_date="2012-05-10",
                sex="F",
            )
        self.service.generate_next_round(self.tournament_id)
        primeira = self.db.list_rounds(self.tournament_id)[0]["id"]
        for mesa in self.db.get_pairings_for_round(primeira):
            self.service.update_result(self.tournament_id, mesa["id"], "1-0")
        self.service.close_round(self.tournament_id, primeira)
        self.service.generate_next_round(self.tournament_id)
        self.aberta = max(self.db.list_rounds(self.tournament_id), key=lambda r: r["number"])["id"]

    def _abrir(self, caminho: Path) -> str:
        """Texto do PDF, depois de conferir que nada passou da folha."""
        with fitz.open(stream=caminho.read_bytes(), filetype="pdf") as documento:
            for numero, pagina in enumerate(documento, start=1):
                for palavra in pagina.get_text("words", clip=fitz.Rect(-9000, -9000, 9000, 9000)):
                    dentro = palavra[0] >= 0 and palavra[2] <= pagina.rect.width and palavra[3] <= pagina.rect.height
                    self.assertTrue(dentro, f"{caminho.name}, página {numero}: {palavra[4]!r} fora da folha")
            return _texto(documento)

    def test_relatorios_do_torneio_cabem_na_folha(self) -> None:
        exportar = self.export_service
        relatorios = {
            "jogadores": exportar.export_players,
            "classificacao": exportar.export_standings,
            "cruzada": exportar.export_crosstable,
            "desempates": exportar.export_tiebreak_report,
            "ata": exportar.export_tournament_minutes,
            "auditoria": exportar.export_tournament_audit,
            "rodadas": exportar.export_all_rounds,
        }
        for nome, funcao in relatorios.items():
            with self.subTest(relatorio=nome):
                caminho = Path(self.temp_dir.name) / f"{nome}.pdf"
                funcao(self.tournament_id, caminho)
                self._abrir(caminho)

    def test_todas_as_colunas_dos_jogadores_aparecem(self) -> None:
        caminho = Path(self.temp_dir.name) / "jogadores.pdf"
        self.export_service.export_players(self.tournament_id, caminho)
        texto = self._abrir(caminho)
        for esperado in ("ID", "Nome", "Nascimento", "Status", "Teresina", "Vasconcelos", "2123450", "2012-05-10"):
            self.assertIn(esperado, texto)

    def test_link_do_qr_fica_na_planilha_e_sai_do_pdf(self) -> None:
        pdf, planilha = (Path(self.temp_dir.name) / f"boletim.{ext}" for ext in ("pdf", "csv"))
        self.export_service.export_round_bulletin(self.aberta, pdf)
        self.export_service.export_round_bulletin(self.aberta, planilha)
        texto = self._abrir(pdf)
        self.assertNotIn("token=", texto)
        self.assertNotIn("Link resultado QR", texto)
        self.assertIn("token=", planilha.read_text(encoding="utf-8-sig"))


class EscritorDePdfTest(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def _escrever(self, titulo: str, cabecalhos: list[str], linhas: list[list]) -> dict[str, str]:
        um, varios = self.pasta / "um.pdf", self.pasta / "varios.pdf"
        ReportWritersMixin._write_pdf(um, titulo, cabecalhos, linhas)
        ReportWritersMixin._write_multi_pdf(varios, [(titulo, cabecalhos, linhas)])
        textos = {}
        for caminho in (um, varios):
            with fitz.open(stream=caminho.read_bytes(), filetype="pdf") as documento:
                textos[caminho.stem] = _texto(documento)
        return textos

    def test_texto_com_sinais_de_marcacao_sai_como_foi_escrito(self) -> None:
        longo = "Sub-10 <b>A & B</i> " + "palavra " * 60
        textos = self._escrever("Copa <Sub-10> <b>", ["Nome", "Obs"], [["<Ana> & Cia", longo], ["B", "<1800"]])
        for escritor, texto in textos.items():
            with self.subTest(escritor=escritor):
                self.assertIn("Copa <Sub-10> <b>", texto)
                self.assertIn("<Ana> & Cia", texto)
                self.assertIn("<b>A & B</i>", texto)
                self.assertIn("<1800", texto)

    def test_celula_mais_alta_que_a_pagina_continua_na_seguinte(self) -> None:
        for escritor, texto in self._escrever("T", ["A", "B"], [["x", "palavra " * 6000 + "FIM"]]).items():
            with self.subTest(escritor=escritor):
                self.assertIn("FIM", texto)

    def test_tabela_grande_nao_trava(self) -> None:
        nome = "Maria Eduarda Albuquerque Cavalcanti de Vasconcelos " * 2
        linhas = [[indice, nome, "Clube " * 12, "x" * 40] for indice in range(2000)]
        inicio = time.perf_counter()
        ReportWritersMixin._write_pdf(self.pasta / "grande.pdf", "T", ["N", "Nome", "Clube", "Hash"], linhas)
        self.assertLess(time.perf_counter() - inicio, 30)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
