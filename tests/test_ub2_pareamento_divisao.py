"""Dividir o torneio leva o edital, o Modo Livre e as decisões do árbitro aos filhos.

Os prêmios iam e as categorias não: "Melhor Iniciante" existia nos dois filhos
e ninguém podia ganhar.
"""
from __future__ import annotations

import unittest

from tests.support.core_service_base import CoreServiceTestCase

PROPRIOS_DO_FILHO = {"tournament_id", "created_at", "updated_at"}


class DivisaoComCategoriasTest(CoreServiceTestCase):
    def test_filho_tem_o_edital_e_o_premio_acha_ganhador(self) -> None:
        self.tournament_service.replace_categories(
            self.tournament_id,
            [
                {"name": "Iniciante", "kind": "rating", "min_value": 0, "max_value": 1799, "awards": 1},
                {"name": "Forte", "kind": "rating", "min_value": 1800, "max_value": 3000, "awards": 1},
            ],
        )
        self._create_players(8)  # 2000 a 1650
        self.prize_service.replace_prizes(
            self.tournament_id,
            [{"label": "Melhor Iniciante", "kind": "category", "category": "Iniciante", "amount": 100}],
        )
        filhos = self.tournament_service.split_tournament(self.tournament_id, 2)
        for filho in filhos:
            self.assertEqual(
                ["Iniciante", "Forte"], [c["name"] for c in self.tournament_service.list_categories(filho)]
            )
        fraco = filhos[1]
        self.assertEqual({"Iniciante", "Forte"}, {p["categories"] for p in self.db.list_players(fraco)})

        rodada = int(self.service.generate_next_round(fraco)["id"])
        self._fill_decisive_results(rodada)
        self.service.close_round(fraco, rodada)
        premiacao = self.prize_service.allocate(fraco)
        self.assertEqual(1, premiacao["winners"])
        self.assertEqual(0, premiacao["total_undistributed"])


class DivisaoComDecisoesDoArbitroTest(CoreServiceTestCase):
    def _nomes(self, tournament_id: int) -> dict[int, str]:
        return {int(p["id"]): p["name"] for p in self.db.list_players(tournament_id, active_only=False)}

    def test_proibicoes_e_byes_pedidos_seguem_o_jogador(self) -> None:
        jogadores = self._create_players(8)
        self.db.add_prohibited_pairing(
            self.tournament_id, jogadores[0], jogadores[2], first_round=1, last_round=2, reason="irmãos"
        )
        self.db.add_prohibited_pairing(self.tournament_id, jogadores[5], jogadores[7], reason="mesmo clube")
        self.db.add_prohibited_pairing(self.tournament_id, jogadores[1], jogadores[6], reason="grupos diferentes")
        self.db.add_requested_bye(self.tournament_id, jogadores[3], 2, "H", reason="prova")
        self.db.add_requested_bye(self.tournament_id, jogadores[4], 1, "Z", reason="viagem")
        origem = self._nomes(self.tournament_id)

        forte, fraco = self.tournament_service.split_tournament(self.tournament_id, 2)

        def proibicoes(tid: int) -> list[tuple]:
            nomes = self._nomes(tid)
            return [
                ({nomes[p["player_a_id"]], nomes[p["player_b_id"]]}, p["first_round"], p["last_round"], p["reason"])
                for p in self.db.list_prohibited_pairings(tid)
            ]

        def byes(tid: int) -> list[tuple]:
            nomes = self._nomes(tid)
            return [
                (nomes[b["player_id"]], b["round_number"], b["bye_type"], b["reason"])
                for b in self.db.list_requested_byes(tid)
            ]

        self.assertEqual([({origem[jogadores[0]], origem[jogadores[2]]}, 1, 2, "irmãos")], proibicoes(forte))
        self.assertEqual([({origem[jogadores[5]], origem[jogadores[7]]}, 1, 0, "mesmo clube")], proibicoes(fraco))
        self.assertEqual([(origem[jogadores[3]], 2, "H", "prova")], byes(forte))
        self.assertEqual([(origem[jogadores[4]], 1, "Z", "viagem")], byes(fraco))

    def test_filho_tem_todos_os_ajustes_da_mae_inclusive_o_modo_livre(self) -> None:
        self._create_players(4)
        self.db.set_free_mode(self.tournament_id, True)
        self.db.save_tournament_settings(self.tournament_id, {"tiebreak_strict": 1, "late_entry_points": 0.5})
        for filho in self.tournament_service.split_tournament(self.tournament_id, 2):
            mae = self.db.get_tournament_settings(self.tournament_id)
            ajustes = self.db.get_tournament_settings(filho)
            self.assertEqual(1, ajustes["free_mode"])
            self.assertEqual([], [c for c in mae if ajustes[c] != mae[c] and c not in PROPRIOS_DO_FILHO])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
