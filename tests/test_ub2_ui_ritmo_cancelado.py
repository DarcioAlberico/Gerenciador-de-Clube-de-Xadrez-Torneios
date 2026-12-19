"""Cancelar o "Personalizado..." devolve o ritmo que estava escolhido.

Voltava sempre para "10 min": quem só abria o construtor para olhar e depois
salvava a configuração trocava o ritmo do torneio sem perceber.
"""
from __future__ import annotations

import pytest

from src.ui.screens.tournaments.time_control_state import DEFAULT_PRESET, custom_option
from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class RitmoCanceladoTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.resposta: str | None = None
        self.app._open_time_control_builder = lambda: self.resposta
        self.menu = self.app._make_time_control_menu(self.app.content)

    def _escolhe(self, opcao: str) -> None:
        self.menu._dropdown_callback(opcao)  # é o que o clique na lista chama

    def test_cancelar_devolve_o_ritmo_salvo(self) -> None:
        self.menu.insert(0, "90 min + 30 s")
        self._escolhe(custom_option())
        self.assertEqual("90 min + 30 s", self.menu.get())

    def test_cancelar_devolve_a_ultima_escolha(self) -> None:
        outro = next(v for v in self.menu.cget("values") if v not in (DEFAULT_PRESET, custom_option()))
        self._escolhe(outro)
        self._escolhe(custom_option())
        self.assertEqual(outro, self.menu.get())

    def test_confirmar_usa_o_ritmo_montado_e_cancelar_depois_o_mantem(self) -> None:
        self.resposta = "75 min + 10 s"
        self._escolhe(custom_option())
        self.assertEqual("75 min + 10 s", self.menu.get())
        self.resposta = None
        self._escolhe(custom_option())
        self.assertEqual("75 min + 10 s", self.menu.get())

    def test_torneio_mantem_o_ritmo_depois_de_cancelar_e_salvar(self) -> None:
        torneio = self.app.tournament_service.create_tournament(
            {"name": "T", "rounds_count": "5", "bye_points": "1", "time_control": "90 min + 30 s"}
        )
        self.app._set_current_tournament(torneio)
        self.app.show_tournament_settings()
        self.menu = self.app._tournament_settings_view.general.entries["time_control"]
        self._escolhe(custom_option())
        self.app._tournament_settings_view.save()
        self.assertEqual([], self.erros)
        self.assertEqual("90 min + 30 s", self.db.get_tournament(torneio)["time_control"])
