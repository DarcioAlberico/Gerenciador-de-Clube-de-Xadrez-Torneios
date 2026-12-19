"""Tarefa longa que termina depois de o usuário trocar de tela ainda entrega o resultado.

O backup ficava pronto e, no lugar do caminho dele, aparecia um erro do Tk: a
rotina de fim tentava recarregar a tabela da tela que já não existia. Aqui a
troca de tela acontece durante a tarefa, como faz quem não quer esperar.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest import mock

import pytest

from src.ui.components import while_alive
from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class ResultadoForaDaTelaTest(JanelaTestCase):
    def _roda_agora(self, work: Callable[[], Any], on_success: Any = None, *_a: Any, **_k: Any) -> None:
        resultado = work()
        self.app.show_club()  # o usuário saiu antes de terminar
        on_success(resultado)

    def test_while_alive_so_age_com_a_tela_aberta(self) -> None:
        import customtkinter as ctk

        feito: list[int] = []
        quadro = ctk.CTkFrame(self.app.content)
        acao = while_alive(quadro, feito.append)
        acao(1)
        quadro.destroy()
        acao(2)
        self.assertEqual([1], feito)

    def test_backup_entrega_o_caminho(self) -> None:
        self.app.show_app_settings()
        self.clica("Criar backup agora")
        self.assertEqual([], self.erros)
        self.assertIn("Backup criado", self.avisos[-1])

    def test_importacao_de_membros_mostra_o_resumo(self) -> None:
        self.app.show_members()
        arquivos = self.app._members_view.files
        with (
            mock.patch("src.ui.screens.members.files.filedialog.askopenfilename", return_value="m.csv"),
            mock.patch.object(arquivos.controller, "import_members", return_value={"imported": 2}),
            mock.patch("src.ui.screens.members.files.import_summary", return_value="2 importados"),
        ):
            arquivos.import_members()
        self.assertEqual(([], "2 importados"), (self.erros, self.avisos[-1]))

    def test_importacao_de_jogadores_mostra_o_resumo(self) -> None:
        torneio = self.app.tournament_service.create_tournament(
            {"name": "T", "rounds_count": "5", "bye_points": "1"}
        )
        self.app._set_current_tournament(torneio)
        self.app.show_players()
        acoes = self.app._tournament_players_view.imports
        acoes.background(lambda: 3, lambda n: (acoes.changed(), self.app._show_info(f"{n} inscritos")), "")
        self.assertEqual(([], "3 inscritos"), (self.erros, self.avisos[-1]))
