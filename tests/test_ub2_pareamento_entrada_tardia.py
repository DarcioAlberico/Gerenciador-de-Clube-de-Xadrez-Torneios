"""Excluir a rodada aberta devolve ao entrante tardio a rodada que ele vai jogar.

Inscrito com a R3 aberta, ele recebe os pontos de R1 a R3 e entra na R4. Excluída
e gerada de novo, a R3 o inclui: ele jogava a R3 e guardava o ponto por perdê-la.
"""
from __future__ import annotations

import json
import unittest

import pytest

from tests.support.core_service_base import CoreServiceTestCase


class EntradaTardiaRodadaExcluidaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.db.save_tournament_settings(self.tournament_id, {"late_entry_points": 0.5})
        self._create_players(7)

    def _empatar_e_fechar(self, rodada: int) -> None:
        for mesa in self.db.get_pairings_for_round(rodada):
            if not mesa["is_bye"]:
                self.service.update_result(self.tournament_id, int(mesa["id"]), "1/2-1/2")
        self.service.close_round(self.tournament_id, rodada)

    def _gerar(self) -> int:
        return int(self.service.generate_next_round(self.tournament_id)["id"])

    def _ate_r3_aberta(self) -> int:
        self._empatar_e_fechar(self._gerar())
        self._empatar_e_fechar(self._gerar())
        return self._gerar()

    def _inscrever(self, **extra) -> int:
        dados = {"name": "Atrasado", "rating": 1500}
        return int(self.service.register_late_entry(self.tournament_id, dados, **extra)["player_id"])

    def _entrada(self, jogador: int) -> tuple[int, float]:
        linha = self.db.get_player(jogador)
        return int(linha["entry_round"]), float(linha["starting_points"])

    def _pontos(self, jogador: int) -> float:
        return next(i["points"] for i in self.service.standings(self.tournament_id) if i["player_id"] == jogador)

    def _joga_a_r3_regerada(self) -> None:
        r3 = self._ate_r3_aberta()
        jogador = self._inscrever()
        self.assertEqual((4, 1.5), self._entrada(jogador))
        self.service.delete_generated_round(r3)
        self.assertEqual((3, 1.0), self._entrada(jogador))
        self._empatar_e_fechar(self._gerar())
        self.assertEqual(1.5, self._pontos(jogador))

    def test_nao_soma_o_ponto_da_rodada_que_vai_jogar(self) -> None:
        self._joga_a_r3_regerada()
        evento = self.db.list_audit_events(self.tournament_id, action="late_entry_replanned")[0]
        depois = json.loads(evento["after_json"])
        self.assertEqual((3, 1.0), (depois["entry_round"], depois["starting_points"]))

    @pytest.mark.gacrux
    def test_com_o_motor_padrao(self) -> None:
        self.db.save_tournament_settings(
            self.tournament_id, {"pairing_system": "gacrux_swiss", "tiebreak_engine": "gacrux"}
        )
        self._joga_a_r3_regerada()

    def test_o_valor_por_rodada_e_o_da_inscricao(self) -> None:
        r3 = self._ate_r3_aberta()
        jogador = self._inscrever(per_round_points=1.0)
        self.service.delete_generated_round(r3)
        self.assertEqual((3, 2.0), self._entrada(jogador))

    def test_inscricao_pela_lista_de_jogadores_tambem(self) -> None:
        r3 = self._ate_r3_aberta()
        jogador = self.db.create_player(self.tournament_id, name="Atrasado", rating=1500)
        self.assertEqual((4, 1.5), self._entrada(jogador))
        self.service.delete_generated_round(r3)
        self.assertEqual((3, 1.0), self._entrada(jogador))

    def test_pontos_digitados_pelo_arbitro_ficam(self) -> None:
        r3 = self._ate_r3_aberta()
        jogador = self.db.create_player(self.tournament_id, name="Atrasado", rating=1500, starting_points=0.75)
        self.service.delete_generated_round(r3)
        self.assertEqual((3, 0.75), self._entrada(jogador))

    def test_quem_entrou_antes_nao_muda(self) -> None:
        self._empatar_e_fechar(self._gerar())
        jogador = self._inscrever()
        r2 = self._gerar()
        self.service.delete_generated_round(r2)
        self.assertEqual((2, 0.5), self._entrada(jogador))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
