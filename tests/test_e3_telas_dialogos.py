"""Diálogos: Esc não escolhe, remover árbitro pergunta, e fechar a doação não dá erro."""
from __future__ import annotations

import tkinter as tk
from types import SimpleNamespace
from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.ui.components.donation import show_donation_modal
from src.ui.screens.pairing_results import qr
from src.ui.screens.tournaments.referees import TournamentRefereesDialog
from tests.support.janela import JanelaTestCase, descendentes
from tests.support.modal import when_modal_opens


@pytest.mark.gui
class DialogosTest(JanelaTestCase):
    def test_esc_no_endereco_de_rede_nao_escolhe_a_primeira(self) -> None:
        servidor: Any = SimpleNamespace(advertised_host="")
        falhas: list[BaseException] = []
        agendados: list[str] = []
        self.addCleanup(lambda: [self.app.after_cancel(job) for job in agendados])

        def aperta_esc(dialogo: Any) -> None:
            dialogo.focus_force()
            dialogo.event_generate("<Escape>")

        # Espera o diálogo ficar pronto: a tecla enviada antes disso se perde, e
        # o teste ficava preso nele para sempre.
        when_modal_opens(self.app, aperta_esc, jobs=agendados, on_error=falhas.append)
        with mock.patch.object(qr, "lan_addresses", return_value=["192.168.0.10", "10.8.0.2"]):
            aceitou = qr.choose_network_address(self.app, servidor)
        self.assertEqual([], falhas)
        self.assertFalse(aceitou)
        self.assertEqual("", servidor.advertised_host)

    def test_fechar_a_doacao_logo_depois_de_copiar(self) -> None:
        falhas: list[Any] = []
        self.app.report_callback_exception = lambda *erro: falhas.append(erro[1])
        # A área de transferência é a do dono do computador: aqui ela é de mentira.
        with (
            mock.patch.object(tk.Misc, "clipboard_clear"),
            mock.patch.object(tk.Misc, "clipboard_append") as copia,
            mock.patch.object(self.app, "after", wraps=lambda _ms, acao: agendadas.append(acao)),
        ):
            agendadas: list[Any] = []
            janela = show_donation_modal(self.app)
            self.clica("Copiar Chave PIX", janela)
        copia.assert_called_once()
        botao = next(w for w in descendentes(janela) if isinstance(w, ctk.CTkButton))
        self.assertEqual("Copiado!", botao.cget("text"))
        agendadas[-1]()
        self.assertEqual("Copiar Chave PIX", botao.cget("text"), "aberta, o botão volta ao texto normal")
        janela.destroy()
        agendadas[-1]()  # fechada antes dos 2 s
        self.assertEqual([], falhas)

    def test_remover_arbitro_do_torneio_pergunta_com_o_nome(self) -> None:
        torneio = self.app.tournament_service.create_tournament(
            {"name": "Aberto", "rounds_count": "3", "bye_points": "1"}
        )
        arbitro = self.app.referee_service.create_referee({"name": "Rui Árbitro"})
        self.app.referee_service.assign_tournament_referee(torneio, arbitro, "Árbitro Principal")
        self.app._set_current_tournament(torneio)
        tela = TournamentRefereesDialog(self.app)
        tela.build()
        self.addCleanup(tela.dialog.destroy)
        self.seleciona(tela.tree, arbitro)
        vinculados = lambda: len(self.app.referee_service.list_tournament_referees(torneio))  # noqa: E731
        for resposta, restam in ((False, 1), (True, 0)):
            with mock.patch.object(self.app, "_confirm_action", return_value=resposta) as pergunta:
                tela.remove()
            self.assertIn("Rui Árbitro", pergunta.call_args.args[1])
            self.assertTrue(pergunta.call_args.kwargs["danger"])
            self.assertEqual(restam, vinculados())
        self.assertEqual([], self.erros)
