"""Inventário: o que o formulário não mostra fica como está, e devolver sempre dá.

- Editar um empréstimo ou uma manutenção pela tela trocava as datas gravadas
  por hoje, porque o formulário não manda essas datas.
- Desmarcar "ativo" no formulário do item furava a trava do botão de inativar;
  depois a devolução era recusada, porque o item estava inativo.
"""
from __future__ import annotations

from src.services.constants import AppError
from src.ui.screens.inventory.state import ItemForm, LoanForm, MaintenanceForm
from tests.support.core_service_base import CoreServiceTestCase


class _Inventario(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.membro = self.member_service.create_member({"name": "Ana"})
        self.item = self.inventory_service.save_item({"name": "Relógio", "quantity_total": "5"})

    def _emprestimo(self) -> int:
        return self.inventory_service.save_loan(
            {"item_id": self.item, "member_id": self.membro, "quantity": "2", "loan_date": "2026-05-10"}
        )

    def _formulario(self, **campos: str) -> dict:
        return LoanForm(item_id=self.item, member_id=self.membro, quantity="2", **campos).payload()


class DatasGravadasTest(_Inventario):
    def test_prorrogar_o_prazo_mantem_a_data_do_emprestimo(self) -> None:
        emprestimo = self._emprestimo()
        self.inventory_service.save_loan(self._formulario(due_date="2026-06-20"), emprestimo)
        linha = self.db.get_inventory_loan(emprestimo)
        self.assertEqual(("2026-05-10", "2026-06-20"), (linha["loan_date"], linha["due_date"]))

    def test_anotar_um_devolvido_mantem_a_data_da_devolucao(self) -> None:
        emprestimo = self._emprestimo()
        self.inventory_service.return_loan(emprestimo, "2026-06-15")
        self.inventory_service.save_loan(self._formulario(status="returned", notes="riscado"), emprestimo)
        linha = self.db.get_inventory_loan(emprestimo)
        self.assertEqual(("2026-06-15", "riscado"), (linha["return_date"], linha["notes"]))

    def test_reabrir_limpa_a_devolucao(self) -> None:
        emprestimo = self._emprestimo()
        self.inventory_service.return_loan(emprestimo, "2026-06-15")
        self.inventory_service.save_loan(self._formulario(status="open"), emprestimo)
        self.assertEqual("", self.db.get_inventory_loan(emprestimo)["return_date"])

    def test_devolvido_por_engano_que_se_perdeu_nao_guarda_a_devolucao(self) -> None:
        emprestimo = self._emprestimo()
        self.inventory_service.return_loan(emprestimo, "2026-06-15")
        self.inventory_service.save_loan(self._formulario(status="lost"), emprestimo)
        self.assertEqual("", self.db.get_inventory_loan(emprestimo)["return_date"])

    def test_corrigir_o_custo_mantem_as_datas_da_manutencao(self) -> None:
        manutencao = self.inventory_service.save_maintenance(
            {"item_id": self.item, "opened_date": "2026-03-01", "description": "Pilha", "cost": "10"}
        )
        self.inventory_service.close_maintenance(manutencao, "2026-03-05")
        self.inventory_service.save_maintenance(
            MaintenanceForm(item_id=self.item, description="Pilha", cost="12,50", status="done").payload(), manutencao
        )
        linha = self.db.get_inventory_maintenance(manutencao)
        self.assertEqual(
            ("2026-03-01", "2026-03-05", 12.5), (linha["opened_date"], linha["resolved_date"], linha["cost"])
        )


class ItemInativoTest(_Inventario):
    def _inativar_pelo_formulario(self) -> None:
        self.inventory_service.save_item(
            ItemForm({"name": "Relógio", "quantity_total": "5"}, active=False).payload(), self.item
        )

    def test_formulario_tem_a_mesma_trava_do_botao(self) -> None:
        self._emprestimo()
        with self.assertRaisesRegex(AppError, "empréstimos em aberto"):
            self._inativar_pelo_formulario()
        self.assertEqual(1, self.db.get_inventory_item(self.item)["active"])

    def test_sem_emprestimo_aberto_o_formulario_inativa(self) -> None:
        self.inventory_service.return_loan(self._emprestimo())
        self._inativar_pelo_formulario()
        self.assertEqual(0, self.db.get_inventory_item(self.item)["active"])

    def test_item_que_ja_ficou_inativo_com_emprestimo_aceita_a_devolucao(self) -> None:
        """Banco que passou pelo furo: só o empréstimo novo é recusado."""
        emprestimo = self._emprestimo()
        self.db.set_inventory_item_active(self.item, 0)
        self.inventory_service.return_loan(emprestimo, "2026-06-15")
        self.assertEqual("returned", self.db.get_inventory_loan(emprestimo)["status"])
        with self.assertRaisesRegex(AppError, "Item inativo"):
            self._emprestimo()
