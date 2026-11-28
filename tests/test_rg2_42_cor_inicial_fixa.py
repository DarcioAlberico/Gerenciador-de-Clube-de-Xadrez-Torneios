"""RG2-42 — a cor inicial é fixa nos testes, e o pareamento é reprodutível.

``create_tournament`` sorteia a cor inicial (RGS-14, C.04.3). Em produção é o
certo; nos testes, um sorteio por torneio faria o mesmo teste parear diferente
de uma rodada para outra da suíte. ``tests/conftest.py`` fixa
``ALBERICUS_INITIAL_COLOR=W`` antes de qualquer torneio ser criado. Este teste
segura essa garantia: tirar a linha do ``conftest`` o reprova.
"""
from __future__ import annotations

import os

from tests.support.core_service_base import CoreServiceTestCase


class CorInicialFixaTest(CoreServiceTestCase):
    def _primeira_rodada(self, tournament_id: int) -> list[tuple[str, str]]:
        for indice in range(6):
            self.db.create_player(
                tournament_id, name=f"Jogador {indice + 1}", rating=2000 - indice * 50, club="Clube", category="Absoluto"
            )
        rodada = self.service.generate_next_round(tournament_id)
        nomes = {int(p["id"]): str(p["name"]) for p in self.db.list_players(tournament_id)}
        return [
            (nomes[int(mesa["white_player_id"])], nomes.get(int(mesa["black_player_id"] or 0), "bye"))
            for mesa in self.db.get_pairings_for_round(int(rodada["id"]))
        ]

    def test_conftest_fixa_brancas(self) -> None:
        self.assertEqual("W", os.environ.get("ALBERICUS_INITIAL_COLOR"))
        self.assertEqual("W", self.db.get_tournament_settings(self.tournament_id)["initial_color"])

    def test_dois_torneios_iguais_pareiam_igual(self) -> None:
        outro = self.db.create_tournament("Outro", rounds_count=5)
        primeira = self._primeira_rodada(self.tournament_id)
        segunda = self._primeira_rodada(outro)
        self.assertEqual(primeira, segunda)
        self.assertEqual(("Jogador 1", "Jogador 4"), primeira[0])
