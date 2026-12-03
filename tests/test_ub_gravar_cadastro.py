"""Gravar cadastro (criar ou editar) e ativar/inativar — a regra que nove serviços repetiam.

Caracterização antes de juntar os ``save_X`` e ``toggle_X_active`` num lugar só
(ub-mode, dryer 1,00). Cada caso chama o serviço como a tela chama.
"""
from __future__ import annotations

from typing import Any, Callable

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class GravarCadastroTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.clube = self.club_service.save_profile({"name": "Clube Gravar", "kind": "club"}, club_id=None)
        self.membro = self.member_service.create_member(
            {"name": "Aluno Gravar", "club_id": self.clube, "member_type": "aluno", "status": "active"}
        )
        self.item = self.inventory_service.save_item(
            {"club_id": self.clube, "code": "REL-1", "name": "Relógio", "item_type": "clocks", "quantity_total": "3"}
        )
        self.plano = self.finance_service.save_plan({"name": "Mensal", "amount": "100", "billing_cycle": "monthly"})

    def _casos(self) -> dict[str, tuple[Callable[..., int], Callable[[int], Any], dict[str, Any], str, str]]:
        """nome → (gravar, ler, dados válidos, campo conferido, recusa do id inexistente)."""
        return {
            "aula": (
                self.training_service.save_session,
                self.db.get_training_session,
                {"club_id": self.clube, "title": "Aula 1"},
                "title",
                "Aula/treino não encontrado.",
            ),
            "exercício": (
                self.exercise_service.save_exercise,
                self.db.get_exercise,
                {"club_id": self.clube, "title": "Mate em 1"},
                "title",
                "Exercício não encontrado.",
            ),
            "lista": (
                self.exercise_service.save_training_list,
                self.db.get_training_list,
                {"club_id": self.clube, "name": "Garfos", "status": "ready"},
                "name",
                "Lista de treino não encontrada.",
            ),
            "evento": (
                self.event_service.save_event,
                self.db.get_club_event,
                {"club_id": self.clube, "title": "Reunião", "event_type": "meeting", "event_date": "2999-01-05"},
                "title",
                "Evento não encontrado.",
            ),
            "plano": (
                self.finance_service.save_plan,
                self.db.get_membership_plan,
                {"name": "Anual", "amount": "900", "billing_cycle": "monthly"},
                "name",
                "Plano não encontrado.",
            ),
            "pagamento": (
                self.finance_service.save_payment,
                self.db.get_payment,
                {"member_id": self.membro, "plan_id": self.plano, "reference_period": "2026-01",
                 "due_date": "2026-01-10", "status": "pending"},
                "reference_period",
                "Pagamento não encontrado.",
            ),
            "item": (
                self.inventory_service.save_item,
                self.db.get_inventory_item,
                {"club_id": self.clube, "code": "TAB-1", "name": "Tabuleiro", "item_type": "boards",
                 "quantity_total": "2"},
                "name",
                "Item de inventário não encontrado.",
            ),
            "empréstimo": (
                self.inventory_service.save_loan,
                self.db.get_inventory_loan,
                {"item_id": self.item, "member_id": self.membro, "quantity": "1", "loan_date": "2026-05-10",
                 "due_date": "2026-05-20", "status": "open", "notes": "Treino"},
                "notes",
                "Empréstimo não encontrado.",
            ),
            "manutenção": (
                self.inventory_service.save_maintenance,
                self.db.get_inventory_maintenance,
                {"item_id": self.item, "opened_date": "2026-05-19", "description": "Trocar pilha", "status": "open"},
                "description",
                "Manutenção não encontrada.",
            ),
        }

    def test_criar_devolve_o_id_novo_e_grava(self) -> None:
        for nome, (gravar, ler, dados, campo, _recusa) in self._casos().items():
            with self.subTest(cadastro=nome):
                novo = gravar(dict(dados))
                self.assertEqual(dados[campo], ler(novo)[campo])

    def test_editar_devolve_o_mesmo_id_e_grava_a_mudanca(self) -> None:
        for nome, (gravar, ler, dados, campo, _recusa) in self._casos().items():
            with self.subTest(cadastro=nome):
                novo = gravar(dict(dados))
                self.assertEqual(novo, gravar({**dados, campo: f"{dados[campo]} (editado)"}, novo))
                self.assertEqual(f"{dados[campo]} (editado)", ler(novo)[campo])

    def test_editar_id_que_nao_existe_recusa_e_nao_cria(self) -> None:
        for nome, (gravar, ler, dados, _campo, recusa) in self._casos().items():
            with self.subTest(cadastro=nome):
                with self.assertRaises(AppError) as erro:
                    gravar(dict(dados), 99999)
                self.assertEqual(recusa, str(erro.exception))
                self.assertIsNone(ler(99999))


class AtivarInativarRecusasTest(CoreServiceTestCase):
    def test_id_que_nao_existe_recusa_com_o_nome_do_cadastro(self) -> None:
        casos = {
            "plano": (self.finance_service.toggle_plan_active, "Plano não encontrado."),
            "responsável": (self.guardian_service.toggle_guardian_active, "Responsável não encontrado."),
            "item": (self.inventory_service.toggle_item_active, "Item de inventário não encontrado."),
            "nível": (self.learning_level_service.toggle_level_active, "Nível de aprendizagem não encontrado."),
            "exercício": (self.exercise_service.toggle_exercise_active, "Exercício não encontrado."),
        }
        for nome, (alternar, recusa) in casos.items():
            with self.subTest(cadastro=nome):
                with self.assertRaises(AppError) as erro:
                    alternar(99999)
                self.assertEqual(recusa, str(erro.exception))

    def test_item_com_emprestimo_aberto_nao_inativa_mas_reativa(self) -> None:
        clube = self.club_service.save_profile({"name": "Clube Inv", "kind": "club"}, club_id=None)
        membro = self.member_service.create_member(
            {"name": "Aluno Inv", "club_id": clube, "member_type": "aluno", "status": "active"}
        )
        item = self.inventory_service.save_item(
            {"club_id": clube, "code": "REL-2", "name": "Relógio", "item_type": "clocks", "quantity_total": "2"}
        )
        self.inventory_service.save_loan(
            {"item_id": item, "member_id": membro, "quantity": "1", "loan_date": "2026-05-10", "status": "open"}
        )
        with self.assertRaises(AppError) as erro:
            self.inventory_service.toggle_item_active(item)
        self.assertEqual("Não inative item com empréstimos em aberto.", str(erro.exception))
        self.assertEqual(1, self.db.get_inventory_item(item)["active"])
        # Inativo com empréstimo (estado que o banco permite) pode voltar a ativo.
        self.db.set_inventory_item_active(item, 0)
        self.assertEqual(1, self.inventory_service.toggle_item_active(item))
