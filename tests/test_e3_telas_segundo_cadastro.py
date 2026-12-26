"""Dois cadastros seguidos são dois registros, e o que está aberto diz que está.

Depois de salvar, a tela reabria o registro recém-criado. Quem digitava o
próximo por cima e salvava de novo trocava o primeiro, sem aviso. Agora criar
limpa o formulário; editar continua reabrindo. Onde o registro criado precisa
ficar aberto (chamada da aula, exercícios da lista, empréstimos do item), o
botão passa a dizer "Salvar alterações de ...".
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import customtkinter as ctk
import pytest

from src.ui.screens.shared.record_form import NAME_LIMIT, after_save, save_button_text
from tests.support.janela import JanelaTestCase, descendentes


class _Tabela:
    def __init__(self, *ids: int) -> None:
        self.ids = ids
        self.eventos: list[str] = []

    def get_children(self) -> list[str]:
        return [str(i) for i in self.ids]

    def item(self, linha: str, _opcao: str) -> tuple[str, ...]:
        return (linha, "nome")

    def selection_set(self, linha: str) -> None:
        self.eventos.append(f"seleciona {linha}")

    def see(self, linha: str) -> None:
        self.eventos.append(f"mostra {linha}")


def test_criar_limpa_e_editar_reabre() -> None:
    for editando, esperado in (
        (None, ["limpa", "mostra 7"]),
        (7, ["seleciona 7", "mostra 7", "reabre"]),
    ):
        tabela = _Tabela(3, 7)
        after_save(
            tabela, 7, editing=editando,
            reopen=lambda t=tabela: t.eventos.append("reabre"), clear=lambda t=tabela: t.eventos.append("limpa"),
        )
        assert esperado == tabela.eventos


def test_criado_fora_do_filtro_so_limpa() -> None:
    tabela = _Tabela(3)
    after_save(tabela, 9, editing=None, reopen=lambda: tabela.eventos.append("reabre"),
               clear=lambda: tabela.eventos.append("limpa"))
    assert ["limpa"] == tabela.eventos


def test_texto_do_botao() -> None:
    assert "Salvar aula" == save_button_text("Salvar aula", None)
    assert "Salvar alterações de Finais" == save_button_text("Salvar aula", " Finais ")
    longo = save_button_text("Salvar aula", "x" * 200)
    assert longo == "Salvar alterações de " + "x" * (NAME_LIMIT - 1) + "…"
    # Registro sem nome ainda é edição: não pode voltar a dizer "Salvar aula".
    assert "Salvar alterações" == save_button_text("Salvar aula", "")


@pytest.mark.gui
class SegundoCadastroTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ana = self.app.member_service.create_member({"name": "Ana"})

    def _preenche(self, campos: dict[str, Any], **textos: str) -> None:
        for chave, texto in textos.items():
            self.escreve(campos[chave], texto)

    def _nomes(self, tabela: str, campo: str) -> list[str]:
        with self.db.connect() as conexao:
            return [linha[0] for linha in conexao.execute(f"SELECT {campo} FROM {tabela} ORDER BY id")]

    def _dois(self, salvar: Callable[[], None], campos: dict[str, Any], chave: str, **resto: str) -> None:
        for nome in ("Primeiro", "Segundo"):
            self._preenche(campos, **{chave: nome}, **resto)
            salvar()
            self.app.update()
        self.assertEqual([], self.erros)

    # ---- Criar limpa ------------------------------------------------------- #

    def test_financeiro(self) -> None:
        self.app.show_finance()
        tela = self.app._finance_view
        aba = tela.memberships
        for tabela, campo, salvar, campos, chave, resto in (
            ("payments", "description", aba._save_payment, aba.payment_entries, "description",
             {"amount": "100,00", "due_date": "2026-12-10"}),
            ("membership_plans", "name", aba._save_plan, aba.plan_entries, "name", {"amount": "50,00"}),
            ("financial_transactions", "description", tela.cashflow._save, tela.cashflow.entries, "description",
             {"amount": "70,00"}),
            ("sponsors", "name", tela.sponsors._save, tela.sponsors.entries, "name", {}),
        ):
            with self.subTest(tabela=tabela):
                self._dois(salvar, campos, chave, **resto)
                self.assertEqual(["Primeiro", "Segundo"], self._nomes(tabela, campo))
                self.assertEqual("", campos[chave].get())

    def test_gerar_mensalidades_nao_deixa_cobranca_aberta(self) -> None:
        plano = self.db.create_membership_plan("Mensal", 50.0)
        self.app.member_service.create_member({"name": "Beto"})
        self.app.show_finance()
        aba = self.app._finance_view.memberships
        aba.reload_plan_options(plano)
        self._preenche(aba.payment_entries, reference_period="2026-12", due_date="2026-12-10")
        self.clica("Gerar mensalidades")
        geradas = self.db.list_payments()
        self.assertEqual(2, len(geradas))
        self.assertIsNone(aba.state.payment_id)
        self._preenche(aba.payment_entries, description="Avulsa", amount="30,00", due_date="2026-12-20")
        aba._save_payment()
        self.assertEqual([], self.erros)
        self.assertEqual(3, len(self.db.list_payments()))

    def _calendario(self) -> tuple[Any, dict[str, Any]]:
        self.app.show_calendar()
        titulo, data, *_ = [w for w in descendentes(self.app.content) if isinstance(w, ctk.CTkEntry)]
        return titulo, {"title": titulo, "date": data}

    def test_calendario(self) -> None:
        _titulo, campos = self._calendario()
        self._dois(lambda: self.clica("Salvar evento"), campos, "title", date="2026-12-28")
        self.assertEqual(["Primeiro", "Segundo"], self._nomes("club_events", "title"))

    def test_sincronizar_torneio_nao_deixa_o_evento_dele_aberto(self) -> None:
        self.app.tournament_service.create_tournament(
            {"name": "Aberto", "rounds_count": "3", "bye_points": "1", "start_date": "2026-12-20"}
        )
        titulo, campos = self._calendario()
        menu = next(
            w for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkOptionMenu) and any("Aberto" in v for v in w.cget("values"))
        )
        menu.set(next(v for v in menu.cget("values") if "Aberto" in v))
        self.clica("Sincronizar torneio")
        self.assertEqual([], self.erros)
        self.assertEqual("", titulo.get())
        self._preenche(campos, title="Aula aberta", date="2026-12-29")
        self.clica("Salvar evento")
        nomes = self._nomes("club_events", "title")
        self.assertEqual(2, len(nomes))
        self.assertIn("Aberto", nomes[0])
        self.assertEqual("Aula aberta", nomes[1])

    # ---- Editar reabre ----------------------------------------------------- #

    def test_editar_continua_no_registro(self) -> None:
        self.app.show_finance()
        abas = self.app._finance_view
        self._dois(abas.sponsors._save, abas.sponsors.entries, "name")
        primeiro = int(abas.sponsors.tree.item(abas.sponsors.tree.get_children()[0], "values")[0])
        self.seleciona(abas.sponsors.tree, primeiro)
        self._preenche(abas.sponsors.entries, name="Corrigido")
        abas.sponsors._save()
        self.assertEqual((primeiro, "Corrigido"), (abas.sponsors.selected, abas.sponsors.entries["name"].get()))
        self.assertEqual(2, len(self._nomes("sponsors", "name")))

        plano = self.db.create_membership_plan("Mensal", 50.0)
        abas.memberships.reload_plans()
        self.seleciona(abas.memberships.plans_tree, plano)
        self.clica("Salvar plano")
        self.assertEqual(plano, abas.memberships.state.plan_id)

    # ---- O criado fica aberto, e o botão diz ------------------------------- #

    def _confere_rotulos(self, novo: str, botao_novo: str, preenche: Callable[[str], None]) -> None:
        preenche("Alfa")
        self.clica(novo)
        self.assertEqual([], self.erros)
        preenche("Beta")
        self.clica("Salvar alterações de Alfa")  # segue em Alfa, e avisou
        self.clica(botao_novo)
        preenche("Gama")
        self.clica(novo)
        self.assertEqual([], self.erros)
        self.clica("Salvar alterações de Gama")

    def test_aula(self) -> None:
        self.app.show_training()
        campos = self.app._training_view.entries
        self._confere_rotulos(
            "Salvar aula", "Nova aula",
            lambda nome: self._preenche(campos, title=nome, session_date="2026-12-28"),
        )
        self.assertEqual(["Beta", "Gama"], self._nomes("training_sessions", "title"))

    def test_exercicio_e_lista(self) -> None:
        self.app.show_exercises()
        tela = self.app._exercises_view
        self._confere_rotulos(
            "Salvar exercício", "Novo exercício", lambda nome: self._preenche(tela.entries, title=nome)
        )
        self._confere_rotulos("Salvar", "Nova", lambda nome: self.escreve(tela.list_name_entry, nome))
        self.assertEqual(["Beta", "Gama"], self._nomes("training_lists", "name"))

    def test_item_do_estoque(self) -> None:
        self.app.show_inventory()
        campos = self.app._inventory_view.entries
        self._confere_rotulos("Salvar item", "Novo item", lambda nome: self._preenche(campos, name=nome))
        self.assertEqual(["Beta", "Gama"], self._nomes("inventory_items", "name"))

    def test_unidade_ja_nasce_dizendo_qual_esta_aberta(self) -> None:
        primeira = self.db.list_clubs()[0]
        self.app.show_club()
        self.app.update()
        tela = self.app._club_view
        self.assertEqual(
            save_button_text("Salvar unidade", primeira["name"]), tela.save_label.button.cget("text")
        )
        self.clica("Nova unidade")
        self._preenche(tela.entries, name="Escola Nova")
        self.clica("Salvar unidade")
        self.assertEqual([], self.erros)
        self.assertEqual([primeira["name"], "Escola Nova"], self._nomes("clubs", "name"))
        self.clica("Salvar alterações de Escola Nova")

    def test_o_rotulo_cabe_no_botao(self) -> None:
        """O CTkButton corta o texto pelos dois lados quando ele não cabe."""
        for abrir, tela in (("show_club", "_club_view"), ("show_exercises", "_exercises_view")):
            getattr(self.app, abrir)()
            self.app.update()
            view = getattr(self.app, tela)
            for rotulo in [v for v in vars(view).values() if type(v).__name__ == "SaveLabel"]:
                rotulo.show("Ágora " * 30)
                self.app.update()
                botao = rotulo.button
                self.assertLessEqual(botao._text_label.winfo_reqwidth(), botao.winfo_width(), botao.cget("text"))
