"""Mesa de bye na tela de Rodadas: o que ela não aceita não é oferecido.

Banco antigo tem derrota e empate gravados em mesa de bye. Corrigir é o certo, e
"Desfazer" e "Reverter esta correção…" trariam de volta o que a mesa recusa: a
tela os oferecia, e o clique terminava em erro.
"""
from __future__ import annotations

from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.core.services import PairingService
from src.ui.screens.pairing_results.correction import CorrectionDialog
from tests.support.janela import JanelaTestCase, descendentes

pytestmark = pytest.mark.gui


class _MesaDeByeTestCase(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.servico = PairingService(self.db)
        self.tid = self.app.tournament_service.create_tournament(
            {"name": "T", "rounds_count": "5", "bye_points": "1"}
        )
        for indice in range(3):
            self.db.create_player(self.tid, name=f"Jogador {indice + 1}", rating=2000 - indice * 40)
        self.rodada = int(self.servico.generate_next_round(self.tid)["id"])
        mesas = self.db.get_pairings_for_round(self.rodada)
        self.bye = next(int(m["id"]) for m in mesas if m["is_bye"])
        self.jogo = next(int(m["id"]) for m in mesas if not m["is_bye"])
        self.app._set_current_tournament(self.tid)

    def _lanca(self, mesa: int, resultado: str) -> None:
        self.app._select_entry(mesa)
        self.app.update()
        self.app.result_option.set(resultado)
        self.app._save_selected_result()
        self.app.update()


class ResultadoAntigoTest(_MesaDeByeTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.db.update_pairing_result(self.bye, "0-1")

    def test_lancamento_que_nao_se_desfaz_nao_oferece_desfazer(self) -> None:
        acoes: list[Any] = []
        self.app._show_toast = lambda texto, **k: (self.avisos.append(texto), acoes.append(k.get("action")))
        self.app.show_pairings()
        self._lanca(self.jogo, "1-0")
        self.assertIsNotNone(acoes[-1], "mesa comum continua com Desfazer")
        self._lanca(self.bye, "BYE")
        self.assertEqual([], self.erros)
        self.assertEqual("BYE", self.db.get_pairing(self.bye)["result"])
        self.assertIsNone(acoes[-1])
        self.assertIn("Não dá para voltar ao resultado anterior (0-1)", self.avisos[-1])
        # O Ctrl+Z não pode cair no lançamento anterior, de outra mesa.
        self.app._undo_last_result()
        self.assertEqual("1-0", self.db.get_pairing(self.jogo)["result"])

    def test_correcao_que_nao_se_reverte_diz_por_que_no_lugar_do_botao(self) -> None:
        self.servico.update_result(self.tid, self.jogo, "1-0")
        self.servico.close_round(self.tid, self.rodada)
        self.servico.correct_result(self.tid, self.bye, "BYE", "engano na planilha da mesa")
        self.app.show_pairings()
        contexto = self.app._result_corrections().build_context(self.bye)
        dialogo = CorrectionDialog(self.app, contexto, mock.Mock())
        self.addCleanup(dialogo.destroy)
        self.assertEqual([], dialogo.revert_buttons)
        textos = [w.cget("text") for w in descendentes(dialogo) if isinstance(w, ctk.CTkLabel)]
        self.assertTrue(any("não cabe em mesa de bye" in str(texto) for texto in textos), textos)


class ResultadoRecusadoTest(_MesaDeByeTestCase):
    def test_recusa_antes_de_perguntar_e_devolve_o_campo(self) -> None:
        self.app.show_pairings()
        with mock.patch.object(self.app, "_prompt_bye_edit_warning", return_value="edit") as pergunta:
            for resultado in ("0-1", "1/2-1/2", "0F-0F", "0F-1F"):
                self._lanca(self.bye, resultado)
                self.assertIn("mesa é de bye", self.erros[-1])
                self.assertEqual("BYE", self.app.result_option.get())
            pergunta.assert_not_called()
            self.assertEqual("BYE", self.db.get_pairing(self.bye)["result"])
            # O que a mesa aceita continua perguntando.
            self._lanca(self.bye, "1-0")
            pergunta.assert_called_once_with("BYE", "1-0")
        self.assertEqual("1-0", self.db.get_pairing(self.bye)["result"])
