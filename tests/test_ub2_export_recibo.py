"""Recibo: nome completo, dinheiro e data em pt-BR, clube de verdade e isenção.

Saía "Recebemos de: Ana", "R$ 1,250.00", data ISO e a assinatura fixa "Clube de
Xadrez Albericus"; o do isento dizia que o clube recebeu o dinheiro.
"""
from __future__ import annotations

import csv
import unittest
from pathlib import Path

import fitz
from openpyxl import load_workbook

from tests.support.core_service_base import CoreServiceTestCase


class ReciboTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        clube = self.club_service.save_profile(
            {"name": "Escola Monte Castelo", "kind": "school", "active": 1}, club_id=None
        )
        self.membro = self.member_service.create_member({"name": "Ana", "surname": "Silva", "club_id": clube})

    def _lancar(self, **campos: object) -> int:
        dados = {
            "member_id": self.membro,
            "description": "Mensalidade",
            "amount": "1.250,00",
            "status": "paid",
            "payment_date": "2026-03-05",
            "reference_period": "03/2026",
        }
        return int(self.finance_service.save_payment({**dados, **campos}))

    def _pdf(self, payment_id: int) -> fitz.Page:
        caminho = Path(self.temp_dir.name) / f"recibo{payment_id}.pdf"
        self.export_service.export_payment_receipt(payment_id, caminho)
        self.documento = fitz.open(stream=caminho.read_bytes(), filetype="pdf")
        self.addCleanup(self.documento.close)
        return self.documento[0]

    def _texto(self, payment_id: int) -> str:
        return " ".join(self._pdf(payment_id).get_text().split())

    def test_recibo_pago(self) -> None:
        texto = self._texto(self._lancar())
        self.assertIn("RECIBO DE PAGAMENTO", texto)
        self.assertIn("Recebemos de: Ana Silva", texto)
        self.assertIn("R$ 1.250,00", texto)
        self.assertIn("05/03/2026", texto)
        self.assertIn("Escola Monte Castelo", texto)
        self.assertNotIn("Albericus", texto)

    def test_isento_nao_diz_que_recebeu(self) -> None:
        texto = self._texto(self._lancar(status="exempt", payment_date="", amount="80,00"))
        self.assertIn("DECLARAÇÃO DE ISENÇÃO", texto)
        self.assertIn("Ana Silva", texto)
        self.assertIn("R$ 80,00", texto)
        for proibido in ("Recebemos", "RECIBO", "recibo", "Data do pagamento"):
            self.assertNotIn(proibido, texto)

    def test_descricao_longa_quebra_dentro_da_pagina(self) -> None:
        descricao = "Mensalidade com desconto de irmão e material didático incluído " * 4 + "FIM"
        pagina = self._pdf(self._lancar(description=descricao))
        palavras = pagina.get_text("words", clip=fitz.Rect(-5000, -5000, 5000, 5000))
        self.assertIn("FIM", [palavra[4] for palavra in palavras])
        self.assertLessEqual(max(palavra[2] for palavra in palavras), pagina.rect.width)
        assinatura = min(palavra[1] for palavra in palavras if palavra[4].startswith("Assinatura"))
        self.assertGreater(assinatura, max(palavra[3] for palavra in palavras if palavra[4] == "FIM"))

    def test_planilha_traz_os_mesmos_dados(self) -> None:
        caminho = Path(self.temp_dir.name) / "recibo.csv"
        self.export_service.export_payment_receipt(self._lancar(status="exempt", payment_date=""), caminho)
        with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
            linhas = dict(csv.reader(arquivo, delimiter=";"))
        self.assertEqual(linhas["Documento"], "Declaração de isenção")
        self.assertEqual(linhas["Membro"], "Ana Silva")
        self.assertEqual(linhas["Clube/Escola"], "Escola Monte Castelo")
        self.assertEqual(linhas["Valor"], "R$ 1.250,00")


class TaxasDeRatingTest(CoreServiceTestCase):
    def test_inscritos_por_base_saem_com_sobrenome(self) -> None:
        for sobrenome in ("Silva", "Souza"):
            self.db.create_player(self.tournament_id, name="Ana", surname=sobrenome, rating=1500, fide_id="1")
        caminho = Path(self.temp_dir.name) / "taxas.xlsx"
        self.export_service.export_rating_fee_report(self.tournament_id, caminho)
        livro = load_workbook(caminho)
        nomes = [linha[0] for linha in livro["Inscritos por base"].iter_rows(min_row=2, values_only=True)]
        livro.close()
        self.assertEqual(sorted(nomes), ["Ana Silva", "Ana Souza"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
