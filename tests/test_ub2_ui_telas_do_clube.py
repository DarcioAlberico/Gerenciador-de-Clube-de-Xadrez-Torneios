"""As telas do clube operadas como o usuário opera: clicar na linha, editar, salvar."""
from __future__ import annotations

import pytest

from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class TelasDoClubeTest(JanelaTestCase):
    def _linhas(self, tree: object) -> list[tuple]:
        return [tree.item(i, "values") for i in tree.get_children()]

    def test_editar_um_nivel_muda_o_nivel_clicado(self) -> None:
        self.app.show_learning_levels()
        tela = self.app._levels_view
        alvo = int(self._linhas(tela.tree)[1][0])
        self.seleciona(tela.tree, alvo)
        original = self.db.get_learning_level(alvo)
        self.assertEqual(original["name"], tela.entries["name"].get())
        self.escreve(tela.entries["description"], "Torres e peões")
        self.clica("Salvar nível")
        salvo = self.db.get_learning_level(alvo)
        self.assertEqual((original["name"], "Torres e peões"), (salvo["name"], salvo["description"]))
        self.assertEqual("", tela.entries["name"].get())

    def test_inativar_um_nivel_e_reativar(self) -> None:
        self.app.show_learning_levels()
        tela = self.app._levels_view
        alvo = int(self._linhas(tela.tree)[0][0])
        self.seleciona(tela.tree, alvo)
        for ativo in (0, 1):
            self.clica("Ativar/Inativar")
            self.assertEqual(ativo, self.db.get_learning_level(alvo)["active"])
            self.assertEqual(ativo, tela.active_check.get())

    def test_turma_nova_fica_no_clube_selecionado_e_a_edicao_nao_duplica(self) -> None:
        escola = self.db.save_club(name="Escola Azul", kind="school", active=1, club_id=None)
        self.app.show_club()
        tela = self.app._club_view
        self.seleciona(tela.club_tree, escola)
        self.escreve(tela.class_entries["name"], "Manhã")
        self.clica("Salvar turma")
        (turma,) = self.db.list_classes(club_id=escola, active_only=False)
        self.assertEqual("Manhã", turma["name"])
        self.assertEqual(escola, tela.club_id)

        self.seleciona(tela.class_tree, int(turma["id"]))
        self.escreve(tela.class_entries["name"], "Tarde")
        self.clica("Salvar turma")
        self.assertEqual(
            ["Tarde"], [t["name"] for t in self.db.list_classes(club_id=escola, active_only=False)]
        )
        self.assertEqual([], self.erros)

    def test_desvincular_responsavel(self) -> None:
        membro = self.app.member_service.create_member({"name": "Ana", "birth_date": "2015-05-01"})
        responsavel = self.app.guardian_service.create_guardian({"name": "Rosa"})
        self.app.guardian_service.link_guardian_to_member({"member_id": membro, "guardian_id": responsavel})
        self.app.show_guardians()
        tela = self.app._guardians_view
        self.seleciona(tela.guardian_tree, responsavel)
        tela._unlink()
        self.assertEqual(1, len(self.db.list_member_guardians(membro)), "sem linha marcada, nada muda")
        tela.linked_tree.selection_set(tela.linked_tree.get_children()[0])
        tela._unlink()
        self.assertEqual([], self.db.list_member_guardians(membro))

    def test_gerar_mensalidades_cria_um_lancamento_por_membro_e_so_uma_vez(self) -> None:
        plano = self.app.finance_service.save_plan({"name": "Mensal", "amount": "80"})
        for nome in ("Ana", "Rui"):
            self.app.member_service.create_member({"name": nome})
        self.app.show_finance()
        tela = self.app._finance_view.memberships
        self.seleciona(tela.plans_tree, plano)
        for campo, valor in (("reference_period", "2026-03"), ("due_date", "2026-03-10")):
            self.escreve(tela.payment_entries[campo], valor)
        for _ in range(2):
            tela._generate_recurring()
        self.assertEqual([], self.erros)
        lancados = self.db.list_payments()
        self.assertEqual(
            [("2026-03", 80.0)] * 2, [(p["reference_period"], p["amount"]) for p in lancados]
        )
