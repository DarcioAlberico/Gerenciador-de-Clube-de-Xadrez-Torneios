"""Excluir a R1 desfaz o sorteio do rodízio e do Scheveningen.

Os números ficavam gravados: quem se inscrevia entre excluir e gerar de novo
ficava fora do torneio inteiro, embora o aviso prometesse refazer o calendário.
"""
from __future__ import annotations

import unittest

from tests.support.core_service_base import CoreServiceTestCase


class SorteioDesfeitoTest(CoreServiceTestCase):
    def _gerar(self) -> int:
        return int(self.service.generate_next_round(self.tournament_id)["id"])

    def _nas_mesas(self, rodada: int) -> set[int]:
        return {
            int(mesa[lado])
            for mesa in self.db.get_pairings_for_round(rodada)
            for lado in ("white_player_id", "black_player_id")
            if mesa[lado]
        }

    def _novo(self, nome: str) -> int:
        return self.db.create_player(self.tournament_id, name=nome, rating=1400)

    def _grupos(self) -> dict[int, str]:
        return {
            int(p["id"]): str(p["scheveningen_group"] or "")
            for p in self.db.list_players(self.tournament_id, active_only=False)
        }

    def test_rodizio_inclui_quem_chegou_antes_de_gerar_de_novo(self) -> None:
        self._set_individual_pairing_method("round_robin")
        ids = self._create_players(4)
        self.service.delete_generated_round(self._gerar())
        self.assertEqual({}, self.service.round_robin_numbers(self.tournament_id))
        ids += [self._novo("Quinto"), self._novo("Sexto")]
        self.assertEqual(set(ids), self._nas_mesas(self._gerar()))

    def test_rodizio_em_andamento_guarda_o_sorteio(self) -> None:
        self._set_individual_pairing_method("round_robin")
        self._create_players(4)
        r1 = self._gerar()
        self._fill_decisive_results(r1)
        self.service.close_round(self.tournament_id, r1)
        numeros = self.service.round_robin_numbers(self.tournament_id)
        self.service.delete_generated_round(self._gerar())
        self.assertEqual(numeros, self.service.round_robin_numbers(self.tournament_id))

    def test_scheveningen_automatico_reparte_todo_mundo(self) -> None:
        self._set_individual_pairing_method("scheveningen")
        ids = self._create_players(4)
        self.service.delete_generated_round(self._gerar())
        self.assertEqual({""}, set(self._grupos().values()))
        ids += [self._novo("Quinto"), self._novo("Sexto")]
        self.assertEqual(set(ids), self._nas_mesas(self._gerar()))

    def test_scheveningen_guarda_o_grupo_dado_a_mao(self) -> None:
        self._set_individual_pairing_method("scheveningen")
        ids = self._create_players(4)
        manual = dict(zip(ids, "BABA"))
        for jogador, grupo in manual.items():
            self.service.set_player_scheveningen_group(jogador, grupo)
        self.service.delete_generated_round(self._gerar())
        self.assertEqual(manual, self._grupos())

    def test_scheveningen_guarda_o_grupo_trocado_depois_do_sorteio(self) -> None:
        self._set_individual_pairing_method("scheveningen")
        ids = self._create_players(4)
        r1 = self._gerar()
        self.service.set_player_scheveningen_group(ids[0], "B")  # o sorteio deu A
        self.service.delete_generated_round(r1)
        self.assertEqual({ids[0]: "B", ids[1]: "", ids[2]: "", ids[3]: ""}, self._grupos())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
