"""Painel do árbitro em torneio por equipes: a mesa certa, e não a individual de mesmo id.

A lista de pendências traz o id do tabuleiro (``team_boards``), e o painel o
procurava em ``pairings``. Com um torneio individual no mesmo banco, a rodada
aberta das equipes era recusada como fechada, e o Desfazer devolvia o
resultado de uma mesa do outro torneio.
"""
from __future__ import annotations

from unittest import mock

import customtkinter as ctk
import pytest

from tests.support.janela import JanelaTestCase, descendentes
from tests.support.rodada_aberta import rodada_individual, rodada_por_equipes


@pytest.mark.gui
class PainelPorEquipesTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.individual = rodada_individual(self.app)
        self.equipes = rodada_por_equipes(self.app)
        self.app._set_current_tournament(self.equipes)
        rodada = self.db.list_rounds(self.equipes)[0]
        confronto = self.db.list_team_matches_for_round(int(rodada["id"]))[0]
        self.tabuleiro = int(self.db.list_team_boards(int(confronto["id"]))[0]["id"])
        # O defeito só aparece quando existe mesa individual com o mesmo id.
        self.assertIsNotNone(self.db.get_pairing(self.tabuleiro))

    def _abre_o_painel_no_tabuleiro(self) -> None:
        self.app.show_arbitration_panel()
        self.app.update()
        mapa = self.app.arbitration_pending_row_map
        linha = next(i for i, alvo in mapa.items() if alvo == self.tabuleiro)
        self.app.arbitration_pending_tree.selection_set(linha)

    def _botoes(self) -> set[str]:
        return {w.cget("text") for w in descendentes(self.app.content) if isinstance(w, ctk.CTkButton)}

    def test_lanca_mesmo_com_a_mesa_individual_de_mesmo_id_fechada(self) -> None:
        with self.db.connect() as conexao:
            conexao.execute("UPDATE rounds SET status = 'closed' WHERE tournament_id = ?", (self.individual,))
        self._abre_o_painel_no_tabuleiro()
        self.app._save_arbitration_panel_result("1-0")
        self.assertEqual([], self.erros)
        self.assertEqual("1-0", self.db.get_team_board(self.tabuleiro)["result"])

    def test_desfazer_volta_ao_resultado_do_tabuleiro(self) -> None:
        self.app.pairing_service.update_result(self.individual, self.tabuleiro, "1/2-1/2")
        self._abre_o_painel_no_tabuleiro()
        self.app._save_arbitration_panel_result("1-0")
        self.app._undo_last_result()
        self.assertEqual([], self.erros)
        self.assertEqual("", self.db.get_team_board(self.tabuleiro)["result"] or "")
        self.assertEqual("1/2-1/2", self.db.get_pairing(self.tabuleiro)["result"])

    def test_duplo_clique_leva_ao_tabuleiro_na_rodada_dele(self) -> None:
        self._abre_o_painel_no_tabuleiro()
        rodada = int(self.db.get_team_board(self.tabuleiro)["round_id"])
        with mock.patch.object(self.app, "_show_round", wraps=self.app._show_round) as mostra:
            self.app._arbitration_panel_view().pending.open_in_rounds(self.app.arbitration_pending_tree)
        mostra.assert_called_once_with(rodada)
        self.assertEqual(self.tabuleiro, self.app._selected_pairing_id())

    def test_adiar_e_retomar_so_no_individual(self) -> None:
        """Tabuleiro de equipe não tem adiamento: o botão só podia falhar."""
        self._abre_o_painel_no_tabuleiro()
        self.assertFalse({"Adiar", "Retomar"} & self._botoes())
        self.app._set_current_tournament(self.individual)
        self.app.show_arbitration_panel()
        self.assertLessEqual({"Adiar", "Retomar"}, self._botoes())
