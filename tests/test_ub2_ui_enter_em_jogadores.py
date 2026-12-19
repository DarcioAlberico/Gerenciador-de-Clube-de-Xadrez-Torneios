"""Enter na tela de Jogadores faz o que a tela mostra.

Com um jogador selecionado, Enter num campo do cadastro criava um segundo com o
mesmo nome em vez de salvar a correção, e Enter na busca inscrevia de novo quem
estava no formulário. Sem seleção continua inscrevendo: é o gesto de quem
digita uma lista inteira (F5.10).
"""
from __future__ import annotations

import pytest

from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class EnterEmJogadoresTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.torneio = self.app.tournament_service.create_tournament(
            {"name": "T", "rounds_count": "5", "bye_points": "1"}
        )
        self.ana = self.db.create_player(self.torneio, name="Ana Lima", rating=1800)
        self.db.create_player(self.torneio, name="Bruno Sá", rating=1700)
        self.app._set_current_tournament(self.torneio)
        self.app.show_players()
        self.app.update()
        self.tela = self.app._tournament_players_view

    def _jogadores(self) -> list[tuple[str, int]]:
        return sorted((j["name"], int(j["rating"])) for j in self.db.list_players(self.torneio, active_only=False))

    def test_com_jogador_selecionado_salva_a_correcao_dele(self) -> None:
        self.seleciona(self.tela.tree, self.ana)
        self.escreve(self.tela.entries["rating"], "1850")
        self.tecla(self.tela.entries["rating"], "<Return>")
        self.assertEqual([], self.erros)
        self.assertEqual([("Ana Lima", 1850), ("Bruno Sá", 1700)], self._jogadores())

    def test_depois_de_corrigir_o_proximo_enter_inscreve(self) -> None:
        """O formulário volta vazio: digitar o próximo nome não pode renomear quem foi corrigido."""
        self.seleciona(self.tela.tree, self.ana)
        self.tecla(self.tela.entries["rating"], "<Return>")
        self.assertEqual("", self.tela.entries["name"].get())
        self.escreve(self.tela.entries["name"], "Carla Dias")
        self.tecla(self.tela.entries["name"], "<Return>")
        self.assertEqual(["Ana Lima", "Bruno Sá", "Carla Dias"], [nome for nome, _ in self._jogadores()])

    def test_correcao_recusada_nao_apaga_o_que_foi_digitado(self) -> None:
        self.seleciona(self.tela.tree, self.ana)
        self.escreve(self.tela.entries["name"], "")
        self.tecla(self.tela.entries["rating"], "<Return>")
        self.assertEqual(1, len(self.erros))
        self.assertEqual(self.ana, self.tela.selected_player_id)
        self.assertEqual([("Ana Lima", 1800), ("Bruno Sá", 1700)], self._jogadores())

    def test_enter_na_busca_nao_inscreve_ninguem(self) -> None:
        antes = self._jogadores()
        self.escreve(self.tela.entries["name"], "Nome pela metade")
        for busca in ("", "ana"):
            with self.subTest(busca=busca):
                self.escreve(self.tela.search_entry, busca)
                self.tecla(self.tela.search_entry, "<Return>")
                self.assertEqual(antes, self._jogadores())

    def test_sem_selecao_inscreve(self) -> None:
        self.escreve(self.tela.entries["name"], "Carla Dias")
        self.tecla(self.tela.entries["name"], "<Return>")
        self.assertEqual(3, len(self._jogadores()))
