"""A mudança de participação mais recente vale sobre as anteriores.

Retirado com a R3 aberta (vale da R4) e reintegrado depois de ela ser excluída
(vale da R3), o jogador estava ativo e com mesa na R4, mas o retrato da R4 e a
ata o davam como desistente: o histórico era lido pela rodada, não pela ordem.
"""
from __future__ import annotations

import unittest

from src.services.pairing.participation import status_at_round, summarize
from tests.support.core_service_base import CoreServiceTestCase


class OrdemDoHistoricoTest(CoreServiceTestCase):
    def test_reintegrado_depois_de_excluir_a_rodada(self) -> None:
        ids = self._create_players(12)
        for _ in range(2):
            self._jogar()
        r3 = int(self.service.generate_next_round(self.tournament_id)["id"])
        self.service.set_player_participation(self.tournament_id, ids[0], "withdrawn", reason="foi embora")
        self.service.delete_generated_round(r3)
        self.service.set_player_participation(self.tournament_id, ids[0], "active", reason="engano")
        self._jogar()
        self._jogar()

        eventos = self.db.list_player_status_events(self.tournament_id, ids[0])
        self.assertEqual(["active"] * 5, [status_at_round(eventos, n) for n in range(1, 6)])
        self.assertEqual("R4 — Desistente: foi embora; R3 — Ativo: engano", summarize(eventos, 5))
        resumo = self.service.participation_summary(self.tournament_id)[0]
        self.assertEqual(([], "active"), (resumo["absence_rounds"], resumo["final_status"]))

    def _jogar(self) -> None:
        rodada = int(self.service.generate_next_round(self.tournament_id)["id"])
        self._fill_decisive_results(rodada)
        self.service.close_round(self.tournament_id, rodada)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
