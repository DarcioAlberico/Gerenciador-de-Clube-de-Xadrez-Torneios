"""Editar um registro não pode trocar o vínculo dele só porque o outro lado foi inativado.

Os menus das telas de cadastro listam clube, turma, nível, plano e lista
ATIVOS. Quem abria um membro de uma turma já encerrada via "Sem turma" (ou,
no clube, a primeira unidade da lista), e qualquer "Salvar", mesmo para
acertar um telefone, gravava essa troca sem aviso.

Aqui a tela é dirigida como o usuário faz: seleciona a linha, clica em salvar,
e o que se confere é o banco.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from tkinter import TclError
from typing import Any

import customtkinter as ctk
import pytest

from src.core.database import Database
from src.ui.app import AlbericusApp
from src.ui.screens.shared.options import OptionMenuState
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows
from tests.support.login import entrar_como_admin


def _rotulo(item: dict[str, Any]) -> str:
    return f"{item['id']} - {item['name']}"


class MenuComVinculoInativoTest(unittest.TestCase):
    ATIVOS = [{"id": 4, "name": "A"}]
    TODOS = {4: {"id": 4, "name": "A"}, 9: {"id": 9, "name": "B"}}

    def test_o_vinculo_atual_entra_marcado_como_inativo(self) -> None:
        menu = OptionMenuState(none_label="Sem turma")
        valores = menu.load(self.ATIVOS, _rotulo, 9, self.TODOS.get)

        self.assertEqual(["Sem turma", "4 - A", "9 - B (inativo)"], valores)
        self.assertEqual("9 - B (inativo)", menu.label_for(9))
        self.assertEqual(9, menu.id_for("9 - B (inativo)"))

    def test_vinculo_ativo_ou_vazio_nao_acrescenta_nada(self) -> None:
        menu = OptionMenuState(none_label="Sem turma")
        for atual in (4, "4", None, ""):
            with self.subTest(atual=atual):
                self.assertEqual(["Sem turma", "4 - A"], menu.load(self.ATIVOS, _rotulo, atual, self.TODOS.get))

    def test_vinculo_apagado_do_banco_cai_na_primeira_opcao(self) -> None:
        menu = OptionMenuState(none_label="Sem turma")
        self.assertEqual(["Sem turma", "4 - A"], menu.load(self.ATIVOS, _rotulo, 77, self.TODOS.get))
        self.assertEqual("Sem turma", menu.label_for(77))

    def test_unico_clube_inativo_nao_vira_o_clube_de_reserva(self) -> None:
        menu = OptionMenuState(fallback=("1 - Clube padrão (Clube)", 1))
        self.assertEqual(["9 - B (inativo)"], menu.load([], _rotulo, 9, self.TODOS.get))


@pytest.mark.gui
class SalvarMantemOVinculoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.db = Database(base / "albericus.db", backup_dir=base / "backups")
        self.clube = self.db.save_club("Escola Norte", kind="school", club_id=None)
        self.turma = self.db.create_class(self.clube, "Turma da tarde")
        self.nivel = self.db.create_learning_level("Nível encerrado")
        self.plano = self.db.create_membership_plan("Mensal antigo", 50.0)
        try:
            self.app = create_tk_window(lambda: AlbericusApp(db=self.db))
        except TclError as exc:
            self.temp_dir.cleanup()
            self.skipTest(f"Tk indisponível: {exc}")
        entrar_como_admin(self.app.security_service)
        self.app.login_frame.destroy()
        self.app._build_menu()
        self.app._build_statusbar()
        self.app._build_content()
        self.app._show_error = self._falha
        self.app._show_info = lambda *a, **k: None
        self.app._show_toast = lambda *a, **k: None

    def tearDown(self) -> None:
        if hasattr(self, "app"):
            cancel_pending_callbacks(self.app)
            self.app.destroy()
            release_dead_ctk_windows()
        self.temp_dir.cleanup()

    # ---- Apoio ------------------------------------------------------------ #

    @staticmethod
    def _falha(exc: BaseException) -> None:
        raise AssertionError(f"a tela recusou o salvar: {exc}") from exc

    def _inativa_tudo(self) -> None:
        with self.db.connect() as conexao:
            for tabela, item in (
                ("clubs", self.clube), ("classes", self.turma),
                ("learning_levels", self.nivel), ("membership_plans", self.plano),
            ):
                conexao.execute(f"UPDATE {tabela} SET active = 0 WHERE id = ?", (item,))

    def _seleciona(self, tree: Any, record_id: int) -> None:
        linha = next(i for i in tree.get_children() if int(tree.item(i, "values")[0]) == record_id)
        tree.selection_set(linha)
        self.app.update()

    def _clica(self, texto: str) -> None:
        pilha = [self.app.content]
        while pilha:
            widget = pilha.pop()
            if isinstance(widget, ctk.CTkButton) and widget.cget("text") == texto:
                widget.invoke()
                self.app.update()
                return
            pilha.extend(widget.winfo_children())
        raise AssertionError(f"botão {texto!r} não está na tela")

    def _confere(self, registro: dict[str, Any] | None, **esperado: Any) -> None:
        assert registro is not None
        self.assertEqual(esperado, {chave: registro.get(chave) for chave in esperado})

    # ---- Telas ------------------------------------------------------------ #

    def test_membro(self) -> None:
        membro = self.app.member_service.create_member({
            "name": "Ana", "club_id": self.clube, "class_id": self.turma, "learning_level_id": self.nivel,
        })
        self._inativa_tudo()
        self.app.show_members()
        self._seleciona(self.app._members_view.tree, membro)
        self._clica("Atualizar")

        self._confere(
            self.db.get_member(membro),
            club_id=self.clube, active_class_id=self.turma, learning_level_id=self.nivel,
        )

    def test_cobranca(self) -> None:
        membro = self.app.member_service.create_member({"name": "Ana"})
        cobranca = self.db.create_payment(
            membro, self.plano, "Mensalidade", "2026-03", "2026-03-10", amount=50.0
        )
        self._inativa_tudo()
        self.app.show_finance()
        self._seleciona(self.app._finance_view.memberships.payments_tree, cobranca)
        self._clica("Salvar lançamento")

        self._confere(self.db.get_payment(cobranca), plan_id=self.plano)

    def test_aula(self) -> None:
        lista = self.app.exercise_service.save_training_list({
            "name": "Lista 1", "club_id": self.clube, "class_id": self.turma, "learning_level_id": self.nivel,
        })
        aula = self.app.training_service.save_session({
            "title": "Finais", "session_date": "2026-03-10", "club_id": self.clube, "class_id": self.turma,
            "learning_level_id": self.nivel, "training_list_id": lista,
        })
        self._inativa_tudo()
        with self.db.connect() as conexao:
            conexao.execute("UPDATE training_lists SET status = 'archived' WHERE id = ?", (lista,))
        self.app.show_training()
        self._seleciona(self.app._training_view.sessions_tree, aula)
        self._clica("Salvar alterações de Finais")

        self._confere(
            self.db.get_training_session(aula),
            club_id=self.clube, class_id=self.turma, learning_level_id=self.nivel, training_list_id=lista,
        )

    def test_exercicio_e_lista(self) -> None:
        exercicio = self.app.exercise_service.save_exercise({
            "title": "Mate em 2", "fen": "8/8/8/8/8/8/8/K1k5 w - - 0 1", "club_id": self.clube,
            "learning_level_id": self.nivel,
        })
        lista = self.app.exercise_service.save_training_list({
            "name": "Lista 1", "club_id": self.clube, "class_id": self.turma, "learning_level_id": self.nivel,
        })
        self._inativa_tudo()
        self.app.show_exercises()
        view = self.app._exercises_view
        self._seleciona(view.exercises_tree, exercicio)
        self._clica("Salvar alterações de Mate em 2")
        self._seleciona(view.lists_tree, lista)
        self._clica("Salvar alterações de Lista 1")

        self._confere(self.db.get_exercise(exercicio), club_id=self.clube, learning_level_id=self.nivel)
        self._confere(
            self.db.get_training_list(lista),
            club_id=self.clube, class_id=self.turma, learning_level_id=self.nivel,
        )

    def test_item_do_inventario(self) -> None:
        item = self.app.inventory_service.save_item({"name": "Relógio", "quantity": "3", "club_id": self.clube})
        self._inativa_tudo()
        self.app.show_inventory()
        self._seleciona(self.app._inventory_view.items_tree, item)
        self._clica("Salvar alterações de Relógio")

        self._confere(self.db.get_inventory_item(item), club_id=self.clube)

    def test_torneio(self) -> None:
        torneio = self.app.tournament_service.create_tournament({
            "name": "Interno da turma", "rounds_count": "3", "bye_points": "1",
            "scope": "class", "club_id": self.clube, "class_id": self.turma,
        })
        self._inativa_tudo()
        self.app.current_tournament_id = torneio
        self.app.show_tournament_settings()
        self.app.update()
        self.app._tournament_settings_view.save()

        self._confere(self.db.get_tournament(torneio), club_id=self.clube, class_id=self.turma)

    def test_evento_do_calendario(self) -> None:
        evento = self.app.event_service.save_event({
            "title": "Simultânea", "event_date": "2026-03-10", "club_id": self.clube,
        })
        self._inativa_tudo()
        self.app.show_calendar()
        self._seleciona(self._tree_da_tela(), evento)
        self._clica("Salvar evento")

        self._confere(self.db.get_club_event(evento), club_id=self.clube)

    def _tree_da_tela(self) -> Any:
        pilha = [self.app.content]
        while pilha:
            widget = pilha.pop()
            if widget.winfo_class() == "Treeview":
                return widget
            pilha.extend(widget.winfo_children())
        raise AssertionError("a tela não tem tabela")


if __name__ == "__main__":
    unittest.main()
