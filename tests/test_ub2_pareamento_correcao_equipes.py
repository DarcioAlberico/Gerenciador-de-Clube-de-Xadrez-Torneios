"""Corrigir tabuleiro de rodada de equipes fechada refaz o placar do confronto.

O resumo (``team_matches``) só era gravado ao fechar. Corrigidos os tabuleiros,
o relatório, o JSON público e o TRF25 continuavam com o placar antigo.
"""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from tests.support.core_service_base import CoreServiceTestCase


class _RodadaDeEquipesFechada(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tid, self.equipes = self._create_team_tournament(teams_count=2, boards_count=2)
        rodada = self.service.generate_next_round(self.tid)
        self.rid = int(rodada["id"])
        self.tabuleiros = [int(b["id"]) for b in self.db.list_team_boards(int(self._confronto()["id"]))]
        # Cores alternadas por tabuleiro: a equipe de brancas do confronto vence os dois.
        self.service.update_result(self.tid, self.tabuleiros[0], "1-0")
        self.service.update_result(self.tid, self.tabuleiros[1], "0-1")
        self.service.close_round(self.tid, self.rid)

    def _confronto(self) -> dict:
        return self.db.list_team_matches_for_round(self.rid)[0]

    def _placar(self) -> tuple:
        c = self._confronto()
        return (
            c["result"], c["white_match_points"], c["black_match_points"],
            c["white_game_points"], c["black_game_points"],
        )

    def _inverter(self) -> None:
        self.service.correct_result(self.tid, self.tabuleiros[0], "0-1", "planilha invertida")
        self.service.correct_result(self.tid, self.tabuleiros[1], "1-0", "planilha invertida")


class CorrecaoDeEquipesTest(_RodadaDeEquipesFechada):
    def test_o_placar_gravado_acompanha_a_correcao(self) -> None:
        self.assertEqual(("1-0", 2.0, 0.0, 2.0, 0.0), self._placar())
        self.service.correct_result(self.tid, self.tabuleiros[0], "0-1", "planilha invertida")
        self.assertEqual(("1/2-1/2", 1.0, 1.0, 1.0, 1.0), self._placar())
        self.service.correct_result(self.tid, self.tabuleiros[1], "1-0", "planilha invertida")
        self.assertEqual(("0-1", 0.0, 2.0, 0.0, 2.0), self._placar())

    def test_classificacao_retrato_e_relatorio_dizem_o_mesmo(self) -> None:
        vencedora = int(self._confronto()["black_team_id"])
        self._inverter()
        self.service.reconcile_pending_snapshots()
        primeira = self.service.team_standings(self.tid)[0]
        self.assertEqual((vencedora, 2.0, 2.0), (primeira["team_id"], primeira["match_points"], primeira["game_points"]))
        arquivo = Path(self.temp_dir.name) / "rodadas.csv"
        self.export_service.export_all_rounds(self.tid, arquivo)
        texto = arquivo.read_text(encoding="utf-8-sig")
        self.assertIn("0 x 2", texto)
        self.assertNotIn("2 x 0", texto)

    def test_falha_ao_gravar_o_placar_desfaz_a_correcao(self) -> None:
        with mock.patch.object(self.db, "update_team_match_summary", side_effect=RuntimeError("falha injetada")):
            with self.assertRaises(RuntimeError):
                self.service.correct_result(self.tid, self.tabuleiros[0], "0-1", "planilha invertida")
        self.assertEqual("1-0", self.db.get_team_board(self.tabuleiros[0])["result"])
        self.assertEqual([], self.db.list_audit_events(self.tid, action="team_result_corrected"))


class CorrecaoAntigaTest(_RodadaDeEquipesFechada):
    """Torneio corrigido antes do conserto: a reconciliação da abertura acerta."""

    def test_a_reconciliacao_acerta_o_placar_antigo_uma_vez(self) -> None:
        self._inverter()
        self.service.reconcile_pending_snapshots()
        c = self._confronto()
        self.db.update_team_match_summary(int(c["id"]), "1-0", 2.0, 0.0, 2.0, 0.0)

        self.service.reconcile_pending_snapshots()
        self.assertEqual(("0-1", 0.0, 2.0, 0.0, 2.0), self._placar())
        eventos = self.db.list_audit_events(self.tid, action="team_match_summary_repaired")
        self.assertEqual(1, len(eventos))
        self.assertEqual(0, self.service.reconcile_pending_snapshots())
        self.assertEqual(1, len(self.db.list_audit_events(self.tid, action="team_match_summary_repaired")))

    def test_elenco_mudado_desde_entao_nao_e_adivinhado(self) -> None:
        self._inverter()
        c = self._confronto()
        self.db.update_team_match_summary(int(c["id"]), "1-0", 2.0, 0.0, 2.0, 0.0)
        titular = self.db.list_team_players(int(c["white_team_id"]))[0]
        self.db.remove_player_from_team(int(titular["id"]))  # a versão antiga deixava

        self.service.reconcile_pending_snapshots()
        self.assertEqual(("1-0", 2.0, 0.0, 2.0, 0.0), self._placar())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
