"""A ordem que o usuário pediu no cabeçalho sobrevive à recarga da tabela.

Com Rodadas ordenada por "Pretas", lançar um resultado recarregava a tabela na
ordem das mesas (a seta continuava no cabeçalho) e o cursor ia para a posição
seguinte da lista ANTIGA: o resultado da súmula de baixo caía em outra mesa, às
vezes por cima de um já lançado.
"""
from __future__ import annotations

from typing import Any

import pytest

from src.core.services import PairingService
from src.domain.numbers import format_brl
from src.ui.components import tree as tabela
from tests.support.janela import JanelaTestCase


def test_ordem_numerica_texto_e_vazias_ao_fim() -> None:
    linhas = [("10", "a"), ("", "b"), ("9", "c")]
    assert ["c", "a", "b"] == tabela.sorted_rows(linhas, reverse=False)
    assert ["a", "c", "b"] == tabela.sorted_rows(linhas, reverse=True)
    assert ["y", "x"] == tabela.sorted_rows([("bia", "x"), ("Ana", "y")], reverse=False)
    assert [] == tabela.sorted_rows([], reverse=False)


def test_porcentagem_ordena_por_valor() -> None:
    linhas = [("100.0%", "cem"), ("9.5%", "nove"), ("62,5%", "sessenta"), ("0.0%", "zero")]
    assert ["zero", "nove", "sessenta", "cem"] == tabela.sorted_rows(linhas, reverse=False)


def test_dinheiro_ordena_por_valor() -> None:
    valores = [90, 1500, -45.5, 120, 0]
    linhas = [(format_brl(valor), str(valor)) for valor in valores]
    assert ["-45.5", "0", "90", "120", "1500"] == tabela.sorted_rows(linhas, reverse=False)
    # Coluna com um texto no meio continua por texto, sem perder linha.
    assert 6 == len(tabela.sorted_rows([*linhas, ("R$ a combinar", "x")], reverse=False))


@pytest.mark.gui
class OrdemNaRecargaTest(JanelaTestCase):
    def _tabela(self) -> Any:
        tree = self.app._make_tree(self.app.content, ["nome", "rating"], {"nome": "Nome", "rating": "Rating"}, {})
        self._preenche(tree, [("Bia", 2), ("Ana", 10), ("Caio", 9)])
        return tree

    @staticmethod
    def _preenche(tree: Any, linhas: list[tuple[str, int]]) -> None:
        tree.delete(*tree.get_children())
        for linha in linhas:
            tree.insert("", "end", values=linha)

    @staticmethod
    def _nomes(tree: Any, itens: Any = None) -> list[str]:
        return [tree.set(i, "nome") for i in (tree.get_children() if itens is None else itens)]

    def test_recarregar_mantem_a_ordem_e_a_seta(self) -> None:
        tree = self._tabela()
        tree.sort_by("nome")
        self._preenche(tree, [("Davi", 1), ("Bia", 2), ("Ana", 10)])
        self.assertEqual(["Ana", "Bia", "Davi"], self._nomes(tree))
        self.assertEqual("Nome ▲", tree.heading("nome", "text"))

    def test_a_tela_mostra_a_ordem_mesmo_que_ninguem_leia_as_linhas(self) -> None:
        tree = self._tabela()
        tree.sort_by("rating")
        tree.sort_by("rating")
        self._preenche(tree, [("Ana", 9), ("Bia", 10)])
        self.app.update_idletasks()
        desenhadas = tree.tk.splitlist(tree.tk.call(str(tree), "children", ""))
        self.assertEqual(["Bia", "Ana"], self._nomes(tree, desenhadas))

    def test_sem_ordenacao_vale_a_ordem_em_que_a_tela_inseriu(self) -> None:
        self.assertEqual(["Bia", "Ana", "Caio"], self._nomes(self._tabela()))

    def test_trocar_o_titulo_da_coluna_conserva_a_ordenacao(self) -> None:
        """Diplomas troca os títulos conforme o contexto; ordenar devolvia os antigos."""
        tree = self._tabela()
        tree.sort_by("nome")
        tree.rename_headings({"nome": "Aluno", "rating": "Pontos"})
        self.assertEqual("Aluno ▲", tree.heading("nome", "text"))
        tree.sort_by("rating")
        self.assertEqual(("Aluno", "Pontos ▲"), (tree.heading("nome", "text"), tree.heading("rating", "text")))


@pytest.mark.gui
class LancarComTabelaOrdenadaTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.torneio = self.app.tournament_service.create_tournament(
            {"name": "Ordenado", "rounds_count": "5", "bye_points": "1", "initial_color": "W"}
        )
        for indice, nome in enumerate(["Zeca", "Bia", "Yuri", "Caio", "Xavier", "Davi", "Vitor", "Ana"]):
            self.db.create_player(self.torneio, name=nome, rating=2000 - indice * 40)
        self.rodada = PairingService(self.db).generate_next_round(self.torneio)["id"]
        self.app._set_current_tournament(self.torneio)
        self.app.show_pairings()
        self.app.update()
        self.tree = self.app.pairing_tree

    def _resultados(self) -> dict[int, str]:
        return {int(m["board_number"]): str(m["result"] or "") for m in self.db.get_pairings_for_round(self.rodada)}

    def _mesas_na_tela(self) -> list[int]:
        return [int(self.tree.set(i, "board")) for i in self.tree.get_children()]

    def _lanca_nas_duas_primeiras(self, coluna: str) -> list[int]:
        self.tree.sort_by(coluna)
        mesas = self._mesas_na_tela()
        primeira = self.tree.get_children()[0]
        self.tree.selection_set(primeira)
        self.tree.focus(primeira)
        self.tecla(self.tree, "1")
        self.tecla(self.tree, "0")
        self.assertEqual([], self.erros)
        return mesas

    def test_a_segunda_sumula_cai_na_linha_seguinte_da_tela(self) -> None:
        mesas = self._lanca_nas_duas_primeiras("black")
        self.assertNotEqual(sorted(mesas), mesas, "o cenário precisa de uma ordem diferente da das mesas")
        self.assertEqual({mesas[0]: "1-0", mesas[1]: "0-1", mesas[2]: "", mesas[3]: ""}, self._resultados())
        self.assertEqual(mesas, self._mesas_na_tela())

    def test_ordenada_pelo_resultado_a_linha_lancada_muda_de_lugar_e_o_cursor_nao_se_perde(self) -> None:
        mesas = self._lanca_nas_duas_primeiras("result")
        self.assertEqual({mesas[0]: "1-0", mesas[1]: "0-1", mesas[2]: "", mesas[3]: ""}, self._resultados())


if __name__ == "__main__":
    import unittest

    unittest.main()
