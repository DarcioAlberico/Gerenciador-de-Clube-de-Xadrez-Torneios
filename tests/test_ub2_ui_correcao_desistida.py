"""Desistir de "Reverter esta correção…" e escolher outro resultado grava o escolhido.

O diálogo lembrava da reversão depois do clique no outro botão: o banco voltava
ao resultado antigo e o aviso dizia que a mesa tinha ido para o escolhido.
"""
from __future__ import annotations

from typing import Any

import pytest

from src.core.services import PairingService
from src.ui.screens.pairing_results.correction import CorrectionDialog
from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class DesistirDaReversaoTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        servico = PairingService(self.db)
        torneio = self.app.tournament_service.create_tournament({"name": "T", "rounds_count": "5", "bye_points": "1"})
        for indice in range(4):
            self.db.create_player(torneio, name=f"Jogador {indice + 1}", rating=2000 - indice * 40)
        rodada = servico.generate_next_round(torneio)["id"]
        mesas = [int(m["id"]) for m in self.db.get_pairings_for_round(rodada)]
        for mesa in mesas:
            servico.update_result(torneio, mesa, "1-0")
        servico.close_round(torneio, rodada)
        self.mesa = mesas[0]
        self.app._set_current_tournament(torneio)
        self.app.pairing_service.correct_result(torneio, self.mesa, "0-1", "Súmula diverge do lançado")

    def _no_dialogo(self, acao: Any) -> None:
        """Abre "Corrigir resultado…" na mesa e roda ``acao`` com ele aberto."""
        falhas: list[BaseException] = []

        def agir() -> None:
            dialogo = next(
                (w for w in self.app.winfo_children() if isinstance(w, CorrectionDialog) and w.winfo_viewable()),
                None,
            )
            if dialogo is None:  # máquina lenta: ainda montando
                self.app.after(100, agir)
                return
            try:
                acao(dialogo)
            except BaseException as exc:  # noqa: BLE001 - relançada abaixo, fora do laço do Tk
                falhas.append(exc)
                dialogo.close()

        self.app.after(300, agir)
        self.app._result_corrections().open(self.mesa)
        if falhas:
            raise falhas[0]
        self.assertEqual([], self.erros)

    def test_o_resultado_escolhido_depois_vale(self) -> None:
        titulos: list[str] = []

        def acao(dialogo: CorrectionDialog) -> None:
            antes = dialogo.title_label.cget("text")
            dialogo.revert_buttons[0].invoke()
            dialogo.result_buttons["1/2-1/2"].invoke()
            titulos.extend([antes, dialogo.title_label.cget("text")])
            self.escreve(dialogo.reason_entry, "A súmula diz empate")
            dialogo.submit()

        self._no_dialogo(acao)
        self.assertEqual("1/2-1/2", self.db.get_pairing(self.mesa)["result"])
        self.assertEqual(titulos[0], titulos[1], "o título não pode continuar falando em reverter")
        self.assertIn("corrigida", self.avisos[-1])

    def test_reverter_continua_revertendo(self) -> None:
        def acao(dialogo: CorrectionDialog) -> None:
            dialogo.result_buttons["1/2-1/2"].invoke()
            dialogo.revert_buttons[0].invoke()
            self.escreve(dialogo.reason_entry, "Árbitro conferiu a súmula")
            dialogo.submit()

        self._no_dialogo(acao)
        self.assertEqual("1-0", self.db.get_pairing(self.mesa)["result"])
        self.assertIn("revertida", self.avisos[-1])
