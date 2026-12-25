"""Entrada tardia: a identidade oficial gravada é a do ID que está no campo.

O jogador achado numa busca ficava guardado no diálogo. Trocar o ID, apagá-lo
ou buscar outro sem sucesso gravava o entrante com o ID FIDE, o título e a data
de nascimento da pessoa anterior.
"""
from __future__ import annotations

import pytest

from src.ui.screens.player_actions.controller import PlayerActionsController
from src.ui.screens.player_actions.late_entry import LateEntryDialog
from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class IdentidadeDaEntradaTardiaTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.db.create_official_rating_snapshot_with_players(
            source="FIDE",
            list_date="2026-12-01",
            file_name="lista.txt",
            players=[{"external_id": "2100001", "fide_id": "2100001", "name": "Lima, Ana",
                      "standard_rating": 2105, "federation": "BRA", "title": "WFM"}],
        )
        torneio = self.app.tournament_service.create_tournament(
            {"name": "Aberto", "rounds_count": "3", "bye_points": "1"}
        )
        controlador = PlayerActionsController(self.db, self.app.pairing_service)
        self.dialogo = LateEntryDialog(self.app, controlador, torneio)
        self.addCleanup(self.dialogo.window.close)
        self._busca("2100001")

    def _busca(self, identificador: str) -> None:
        self.escreve(self.dialogo.official_id, identificador)
        self.dialogo.lookup()

    def _outra_pessoa(self) -> None:
        self.escreve(self.dialogo.name, "Zuleica Zanetti")
        self.escreve(self.dialogo.rating, "1400")

    def _assert_sem_identidade_oficial(self) -> None:
        self.assertEqual({"name": "Zuleica Zanetti", "rating": 1400}, self.dialogo.payload())

    def test_busca_sem_resultado_esquece_o_anterior(self) -> None:
        self._busca("9999999")
        self._outra_pessoa()
        self._assert_sem_identidade_oficial()
        # Nem redigitar o ID antigo sem buscar de novo o traz de volta.
        self.escreve(self.dialogo.official_id, "2100001")
        self._assert_sem_identidade_oficial()

    def test_id_apagado_ou_trocado_sem_buscar_nao_grava_o_anterior(self) -> None:
        self._outra_pessoa()
        for texto in ("", "9999999"):
            with self.subTest(id=texto):
                self.escreve(self.dialogo.official_id, texto)
                self._assert_sem_identidade_oficial()

    def test_corrigir_a_grafia_do_nome_mantem_a_identidade(self) -> None:
        self.escreve(self.dialogo.official_id, " 2100001 ")
        self.escreve(self.dialogo.name, "Ana Lima de Souza")
        dados = self.dialogo.payload()
        self.assertEqual(("Ana Lima de Souza", "2100001", "WFM"), (dados["name"], dados["fide_id"], dados["title"]))
