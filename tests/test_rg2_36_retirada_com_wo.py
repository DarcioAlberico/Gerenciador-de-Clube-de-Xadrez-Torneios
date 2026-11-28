"""RG2-36.1 no serviço: W.O. na mesa aberta e retirada entram juntos, ou nenhum."""
from __future__ import annotations

import unittest

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class RetiradaComWoTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(4)
        rodada = self.service.generate_next_round(self.tournament_id)
        self.mesa = self.db.get_pairings_for_round(int(rodada["id"]))[0]
        self.jogador = int(self.mesa["white_player_id"])

    def test_wo_e_desistencia_juntos(self) -> None:
        feito = self.service.withdraw_after_walkover(
            self.tournament_id, self.jogador, 1, "withdrawn", "foi embora"
        )
        self.assertEqual("0F-1F", self.db.get_pairing(int(self.mesa["id"]))["result"])
        self.assertEqual("withdrawn", self.db.get_player(self.jogador)["player_status"])
        self.assertEqual(int(self.mesa["board_number"]), feito["board_number"])

    def test_desistencia_recusada_desfaz_o_wo(self) -> None:
        with self.assertRaises(AppError):
            self.service.withdraw_after_walkover(self.tournament_id, self.jogador, 1, "withdrawn", "")
        self.assertEqual("", self.db.get_pairing(int(self.mesa["id"]))["result"] or "")
        self.assertEqual("active", self.db.get_player(self.jogador)["player_status"])
        self.assertEqual([], self.db.list_audit_events(self.tournament_id, action="absence_walkover", limit=10))

    def test_so_a_proxima_rodada_lanca_o_wo_e_o_bye_z(self) -> None:
        feito = self.service.withdraw_after_walkover(
            self.tournament_id, self.jogador, 1, "round", "consulta médica", next_round_only=True
        )
        self.assertEqual(2, feito["effective_round"])
        self.assertEqual("active", self.db.get_player(self.jogador)["player_status"])
        byes = [b for b in self.db.list_requested_byes(self.tournament_id) if int(b["player_id"]) == self.jogador]
        self.assertEqual([("Z", 2)], [(b["bye_type"], int(b["round_number"])) for b in byes])


if __name__ == "__main__":
    unittest.main()
