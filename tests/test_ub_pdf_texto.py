"""Texto que não cabe na coluna do PDF é encurtado com reticências — uma regra só."""
from __future__ import annotations

import unittest

from reportlab.pdfbase.pdfmetrics import stringWidth

from src.services.pdf_fonts import fit_text, install_pdf_fonts


class FitTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        install_pdf_fonts()

    def test_o_que_cabe_volta_igual(self) -> None:
        self.assertEqual("Ana", fit_text("Ana", 200))

    def test_vazio_e_none_viram_texto_vazio(self) -> None:
        self.assertEqual("", fit_text(None, 50))
        self.assertEqual("", fit_text("", 50))

    def test_numero_vira_texto(self) -> None:
        self.assertEqual("1850", fit_text(1850, 200))

    def test_o_que_nao_cabe_perde_o_fim_e_ganha_reticencias(self) -> None:
        nome = "Maximiliano Bartolomeu de Albuquerque"
        largura = 60.0
        for fonte, tamanho in (("Helvetica", 9), ("Helvetica-Bold", 14), ("Helvetica", 7)):
            with self.subTest(fonte=fonte, tamanho=tamanho):
                curto = fit_text(nome, largura, fonte, tamanho)
                self.assertTrue(curto.endswith("..."))
                corpo = curto[:-3]
                self.assertTrue(nome.startswith(corpo))
                self.assertLessEqual(stringWidth(curto, fonte, tamanho), largura)
                # O maior prefixo que cabe: uma letra a mais já estoura.
                mais_um = nome[: len(corpo) + 1] + "..."
                self.assertGreater(stringWidth(mais_um, fonte, tamanho), largura)

    def test_tamanho_padrao_e_nove(self) -> None:
        nome = "Maximiliano Bartolomeu de Albuquerque"
        self.assertEqual(fit_text(nome, 60, "Helvetica", 9), fit_text(nome, 60))

    def test_largura_exata_cabe(self) -> None:
        self.assertEqual("Ana Lima", fit_text("Ana Lima", stringWidth("Ana Lima", "Helvetica", 9)))
        exato = stringWidth("Maxi...", "Helvetica", 9)
        self.assertEqual("Maxi...", fit_text("Maximiliano", exato))

    def test_coluna_menor_que_as_reticencias_fica_so_com_elas(self) -> None:
        self.assertEqual("...", fit_text("Ana", 1))


class RotuloDeIdsOficiaisTest(unittest.TestCase):
    """Na súmula, os IDs oficiais do jogador — individual e de equipe — saem igual."""

    def test_individual_e_equipe_mostram_os_ids_presentes_na_ordem(self) -> None:
        from src.services.export_renderers import ReportRenderersMixin as R

        pareamento = {"white_fide_id": "123", "white_cbx_id": "", "white_lbx_id": "9", "black_fide_id": None}
        tabuleiro = {"black_player_fide_id": "77", "black_player_cbx_id": "5", "black_player_lbx_id": None}
        self.assertEqual("FIDE: 123 | LBX: 9", R._official_ids_label(pareamento, "white_"))
        self.assertEqual("", R._official_ids_label(pareamento, "black_"))
        self.assertEqual("FIDE: 77 | CBX: 5", R._official_ids_label(tabuleiro, "black_player_"))
