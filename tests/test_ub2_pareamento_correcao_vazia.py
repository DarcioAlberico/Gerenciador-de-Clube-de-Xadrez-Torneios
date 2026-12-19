"""Rodada fechada não fica com mesa sem resultado."""
from __future__ import annotations

import unittest

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class CorrecaoVaziaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(4)
        self.rodada = int(self.service.generate_next_round(self.tournament_id)["id"])
        self.mesa = int(self.db.get_pairings_for_round(self.rodada)[0]["id"])
        self._fill_decisive_results(self.rodada)

    def test_fechada_recusa_resultado_vazio(self) -> None:
        self.service.close_round(self.tournament_id, self.rodada)
        with self.assertRaises(AppError) as erro:
            self.service.correct_result(self.tournament_id, self.mesa, "", "limpar a mesa errada")
        self.assertIn("fechada", str(erro.exception))
        self.assertEqual("1-0", self.db.get_pairing(self.mesa)["result"])

    def test_aberta_continua_podendo_limpar(self) -> None:
        self.service.correct_result(self.tournament_id, self.mesa, "", "")
        self.assertEqual("", self.db.get_pairing(self.mesa)["result"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
