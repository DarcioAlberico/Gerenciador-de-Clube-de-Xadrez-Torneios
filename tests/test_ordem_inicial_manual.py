"""Ordem inicial "Manual": o programa não tem onde gravá-la, e diz isso.

A numeração segue o rating principal. Sem aviso, o árbitro acha que a ordem dele
foi usada (o aviso existia no PR #140 e não tinha voltado).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.services.constants import INITIAL_ORDER_OPTIONS
from src.services.federation_exporters import TRF16Exporter, TRF25Exporter
from tests.support.core_service_base import CoreServiceTestCase
from tests.support.janela import JanelaTestCase


class AvisoNoTrfTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        for nome, rating in (("Ana", 1500), ("Rui", 1900)):
            self.db.create_player(self.tournament_id, name=nome, rating=rating)

    def _avisos(self, ordem: str) -> list[list[str]]:
        self.db.save_tournament_settings(self.tournament_id, {"initial_order": ordem})
        listas = [
            exportador(self.export_service).validate(self.tournament_id)
            for exportador in (TRF16Exporter, TRF25Exporter)
        ]
        return [[aviso for aviso in lista if "Ordem inicial" in aviso] for lista in listas]

    def test_manual_avisa_nos_dois_formatos_que_vale_o_rating(self) -> None:
        for avisos in self._avisos("manual"):
            self.assertEqual(1, len(avisos))
            self.assertIn("rating principal", avisos[0])

    def test_o_aviso_diz_a_verdade_sobre_a_numeracao(self) -> None:
        self.db.save_tournament_settings(self.tournament_id, {"initial_order": "manual"})
        arquivo = Path(self.temp_dir.name) / "t.trf"
        self.export_service.export_chess_results_trf(self.tournament_id, arquivo)
        primeiro = next(x for x in arquivo.read_text(encoding="utf-8").splitlines() if x.startswith("001"))
        self.assertIn("Rui", primeiro)

    def test_as_ordens_que_o_programa_obedece_nao_avisam(self) -> None:
        for ordem in set(INITIAL_ORDER_OPTIONS) - {"manual"}:
            with self.subTest(ordem=ordem):
                self.assertEqual([[], []], self._avisos(ordem))


@pytest.mark.gui
class AvisoNaTelaTest(JanelaTestCase):
    def test_a_tela_explica_a_ordem_manual_junto_do_campo(self) -> None:
        torneio = self.app.tournament_service.create_tournament({"name": "Aberto", "rounds_count": "3"})
        self.app._set_current_tournament(torneio)
        self.app.show_tournament_settings()
        textos = []
        fila = [self.app.content]
        while fila:
            widget = fila.pop()
            fila.extend(widget.winfo_children())
            if "text" in widget.keys():
                textos.append(str(widget.cget("text")))
        self.assertTrue(any("“Manual”" in texto and "rating principal" in texto for texto in textos))
