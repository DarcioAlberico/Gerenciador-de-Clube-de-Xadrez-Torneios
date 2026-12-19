"""Dois empréstimos (ou duas manutenções) seguidos do mesmo item são dois registros.

O formulário ficava preso ao que acabara de ser salvo: o segundo empréstimo
trocava o membro e a quantidade do primeiro, e o primeiro sumia do histórico.
"""
from __future__ import annotations

import pytest

from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class InventarioEmSequenciaTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        for nome in ("Ana", "Beto"):
            self.app.member_service.create_member({"name": nome})
        self.item = self.app.inventory_service.save_item({"name": "Relógio", "quantity_total": "5"})
        self.app.show_inventory()
        self.seleciona(self.app._inventory_view.items_tree, self.item)
        self.detalhes = self.app._inventory_view.details

    def _emprestimos(self) -> list[tuple[str, int]]:
        return sorted((e["member_name"], e["quantity"]) for e in self.db.list_inventory_loans(item_id=self.item))

    def _empresta(self, membro: str, quantidade: str) -> None:
        self.detalhes.member_option.set(next(r for r in self.detalhes.member_map if r.endswith(membro)))
        self.escreve(self.detalhes.loan_quantity, quantidade)
        self.detalhes._save_loan()
        self.app.update()

    def test_dois_emprestimos(self) -> None:
        self._empresta("Ana", "1")
        self._empresta("Beto", "2")
        self.assertEqual([], self.erros)
        self.assertEqual([("Ana", 1), ("Beto", 2)], self._emprestimos())

    def test_duas_manutencoes(self) -> None:
        for descricao in ("Trocar pilha", "Trocar visor"):
            self.escreve(self.detalhes.maintenance_description, descricao)
            self.detalhes._save_maintenance()
            self.app.update()
        self.assertEqual([], self.erros)
        self.assertEqual(
            ["Trocar pilha", "Trocar visor"],
            sorted(m["description"] for m in self.db.list_inventory_maintenance(item_id=self.item)),
        )

    def test_editar_o_emprestimo_escolhido_na_tabela_continua_editando(self) -> None:
        self._empresta("Ana", "1")
        emprestimo = self.db.list_inventory_loans(item_id=self.item)[0]["id"]
        self.seleciona(self.app._inventory_view.loans_tree, emprestimo)
        self._empresta("Ana", "3")
        self.assertEqual([("Ana", 3)], self._emprestimos())

    def test_recusa_mantem_o_que_foi_digitado(self) -> None:
        self._empresta("Beto", "9")
        self.assertEqual(1, len(self.erros))
        self.assertEqual("9", self.detalhes.loan_quantity.get())
