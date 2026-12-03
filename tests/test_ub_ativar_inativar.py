"""Ativar/inativar cadastro (plano, responsável, item, nível, exercício) e ler por id.

Caracterização antes de trocar as cinco cópias de "UPDATE … SET active" e as
cópias de "SELECT * … WHERE id = ?" pelas ferramentas de `_DatabaseInfra`
(ub-mode, dryer 1,00). Chama o serviço como a tela chama.
"""
from __future__ import annotations

from tests.support.core_service_base import CoreServiceTestCase


class AtivarInativarTest(CoreServiceTestCase):
    def _alvos(self):
        clube = self.club_service.save_profile({"name": "Clube Ativo", "kind": "club"}, club_id=None)
        item = self.inventory_service.save_item(
            {"club_id": clube, "code": "REL-9", "name": "Relógio", "item_type": "clocks", "quantity_total": "1"}
        )
        exercicio = self.exercise_service.save_exercise({"club_id": clube, "title": "Mate em 2"})
        return {
            "plano": (
                self.db.create_membership_plan("Mensal"),
                self.finance_service.toggle_plan_active,
                self.db.get_membership_plan,
            ),
            "responsável": (
                self.db.create_guardian("Maria"),
                self.guardian_service.toggle_guardian_active,
                self.db.get_guardian,
            ),
            "item": (item, self.inventory_service.toggle_item_active, self.db.get_inventory_item),
            "nível": (
                self.db.create_learning_level("Nível de teste UB"),
                self.learning_level_service.toggle_level_active,
                self.db.get_learning_level,
            ),
            "exercício": (exercicio, self.exercise_service.toggle_exercise_active, self.db.get_exercise),
        }

    def test_alternar_inativa_e_reativa_e_carimba_a_alteracao(self) -> None:
        for nome, (ident, alternar, ler) in self._alvos().items():
            with self.subTest(cadastro=nome):
                self.assertEqual(1, ler(ident)["active"])
                self.assertEqual(0, alternar(ident))
                depois = ler(ident)
                self.assertEqual(0, depois["active"])
                self.assertTrue(depois["updated_at"])
                self.assertEqual(1, alternar(ident))
                self.assertEqual(1, ler(ident)["active"])

    def test_alternar_um_nao_mexe_no_outro(self) -> None:
        alvos = self._alvos()
        segundo_plano = self.db.create_membership_plan("Anual")
        self.finance_service.toggle_plan_active(alvos["plano"][0])
        self.assertEqual(1, self.db.get_membership_plan(segundo_plano)["active"])


class LerPorIdTest(CoreServiceTestCase):
    def test_le_o_registro_ou_none(self) -> None:
        plano = self.db.create_membership_plan("Trimestral", amount=90.0)
        self.assertEqual(("Trimestral", 90.0), tuple(self.db.get_membership_plan(plano)[k] for k in ("name", "amount")))
        self.assertIsNone(self.db.get_membership_plan(plano + 999))

        # get_round já é conferido em dezenas de testes de arbitragem (arb02, arb03…).
        self.assertIsNone(self.db.get_round(999))

        arbitro = self.db.insert_referee({"name": "Árbitro Um"})
        self.assertEqual("Árbitro Um", self.db.get_referee(arbitro)["name"])
        self.assertIsNone(self.db.get_referee(arbitro + 999))

        self.assertEqual(1, self.db.get_club()["id"])
        self.assertIsNone(self.db.get_club(999))

        self.assertIsNone(self.db.get_certificate_template(999))
        modelos = self.db.list_certificate_templates()
        self.assertEqual(modelos[0]["name"], self.db.get_certificate_template(modelos[0]["id"])["name"])
