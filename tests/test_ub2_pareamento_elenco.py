"""Quem já jogou não sai do elenco da equipe.

Os pontos do tabuleiro são atribuídos pelo elenco: tirado o vencedor com a
rodada aberta, o ponto dele não somava para ninguém e o confronto mudava de dono.
"""
from __future__ import annotations

import unittest

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class RemoverDoElencoTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tid, self.equipes = self._create_team_tournament(teams_count=2, boards_count=2)
        self.titular = self.db.list_team_players(self.equipes[0])[0]

    def test_antes_da_rodada_o_jogador_sai(self) -> None:
        self.team_service.remove_player(int(self.titular["id"]))
        self.assertEqual(1, len(self.db.list_team_players(self.equipes[0])))

    def test_com_tabuleiro_em_rodada_a_remocao_e_recusada_e_o_ponto_fica(self) -> None:
        rodada = int(self.service.generate_next_round(self.tid)["id"])
        confronto = self.db.list_team_matches_for_round(rodada)[0]
        for tabuleiro in self.db.list_team_boards(int(confronto["id"])):
            self.service.update_result(self.tid, int(tabuleiro["id"]), "1-0")  # 1 x 1

        with self.assertRaises(AppError) as erro:
            self.team_service.remove_player(int(self.titular["id"]))
        self.assertIn("reserva", erro.exception.suggestion)

        self.service.close_round(self.tid, rodada)
        self.assertEqual("1/2-1/2", self.db.list_team_matches_for_round(rodada)[0]["result"])
        # O caminho que a mensagem indica funciona.
        self.team_service.update_player_assignment(int(self.titular["id"]), None, "reserve")

    def test_elenco_ja_desfalcado_para_o_fechamento_em_vez_de_perder_o_ponto(self) -> None:
        """Removido por uma versão antiga, que deixava: fechar diz o que fazer."""
        rodada = int(self.service.generate_next_round(self.tid)["id"])
        confronto = self.db.list_team_matches_for_round(rodada)[0]
        for tabuleiro in self.db.list_team_boards(int(confronto["id"])):
            self.service.update_result(self.tid, int(tabuleiro["id"]), "1-0")
        self.db.remove_player_from_team(int(self.titular["id"]))
        with self.assertRaises(AppError) as erro:
            self.service.close_round(self.tid, rodada)
        self.assertIn("elenco", str(erro.exception))

        self.team_service.add_player(self.equipes[0], int(self.titular["player_id"]), role="reserve")
        self.service.close_round(self.tid, rodada)
        self.assertEqual("1/2-1/2", self.db.list_team_matches_for_round(rodada)[0]["result"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
