"""Dividir o torneio leva as categorias do edital para os filhos.

Os prêmios iam e as categorias não: "Melhor Iniciante" existia nos dois filhos
e ninguém podia ganhar.
"""
from __future__ import annotations

import unittest

from tests.support.core_service_base import CoreServiceTestCase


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


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
