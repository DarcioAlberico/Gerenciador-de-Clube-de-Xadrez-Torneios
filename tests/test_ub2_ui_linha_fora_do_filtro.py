"""Registro que sai do filtro ao ser salvo não fica preso no formulário.

Com o filtro "Pendente", marcar um lançamento como pago o tira da tabela. O
formulário continuava nele, ainda dizendo "Pendente", e o próximo "Salvar"
desfazia o pagamento. O mesmo acontecia com o membro desligado, que voltava a
ativo, e com qualquer tela que filtra e salva.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk
import pytest

from src.ui.screens.shared.tables import select_row
from src.ui.support import EVENT_STATUS_VALUES
from tests.support.janela import JanelaTestCase, descendentes


class _Tabela:
    """O mínimo de uma tabela: ids na primeira coluna."""

    def __init__(self, *ids: int) -> None:
        self.ids = ids
        self.selecionada: str | None = None

    def get_children(self) -> list[str]:
        return [f"linha{i}" for i in self.ids]

    def item(self, linha: str, _opcao: str) -> tuple[str, ...]:
        return (linha.removeprefix("linha"), "nome")

    def selection_set(self, linha: str) -> None:
        self.selecionada = linha

    def see(self, _linha: str) -> None:
        """A tabela de mentira não rola."""


def test_select_row_repete_o_clique_ou_avisa_que_a_linha_sumiu() -> None:
    chamadas: list[str] = []
    tabela = _Tabela(3, 7)
    for registro in (7, 9):
        select_row(tabela, registro, lambda: chamadas.append("clique"), lambda: chamadas.append("sumiu"))
    assert ["clique", "sumiu"] == chamadas
    assert "linha7" == tabela.selecionada


@pytest.mark.gui
class LinhaForaDoFiltroTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.membro = self.app.member_service.create_member({"name": "Ana"})

    def _financeiro(self) -> Any:
        self.plano = self.db.create_membership_plan("Mensal", 50.0)
        self.cobranca = self.db.create_payment(
            self.membro, self.plano, "Mensalidade", "2099-03", "2099-03-10", amount=50.0
        )
        self.app.show_finance()
        return self.app._finance_view.memberships

    def test_marcar_pago_com_filtro_de_pendentes(self) -> None:
        aba = self._financeiro()
        aba.status_filter.set("Pendente")
        aba.reload_payments()
        self.seleciona(aba.payments_tree, self.cobranca)
        self.clica("Marcar pago")
        self.assertEqual("paid", self.db.get_payment(self.cobranca)["status"])
        self.assertIsNone(aba.state.payment_id)

        aba._save_payment()
        self.assertEqual("paid", self.db.get_payment(self.cobranca)["status"])

    def test_marcar_pago_sem_filtro_continua_no_lancamento(self) -> None:
        aba = self._financeiro()
        self.seleciona(aba.payments_tree, self.cobranca)
        self.clica("Marcar pago")
        self.assertEqual((self.cobranca, "Pago"), (aba.state.payment_id, aba.payment_status_option.get()))

    def test_salvar_um_plano_nao_tira_o_plano_do_lancamento_aberto(self) -> None:
        aba = self._financeiro()
        self.seleciona(aba.payments_tree, self.cobranca)
        self.seleciona(aba.plans_tree, self.plano)
        self.clica("Salvar plano")
        self.clica("Salvar lançamento")
        self.assertEqual([], self.erros)
        self.assertEqual(self.plano, self.db.get_payment(self.cobranca)["plan_id"])

    def test_inativar_o_plano_nao_tira_o_plano_do_lancamento_aberto(self) -> None:
        aba = self._financeiro()
        self.seleciona(aba.payments_tree, self.cobranca)
        self.seleciona(aba.plans_tree, self.plano)
        aba._toggle_plan()
        self.clica("Salvar lançamento")
        self.assertEqual(self.plano, self.db.get_payment(self.cobranca)["plan_id"])

    def test_desligar_membro_com_filtro_de_ativos(self) -> None:
        self.app.show_members()
        tela = self.app._members_view
        tela.status_filter.set("Ativo")
        tela.reload_members()
        self.seleciona(tela.tree, self.membro)
        tela.tabs[2]._deactivate()
        self.app.update()
        self.assertIsNone(tela.state.member_id)
        self.clica("Atualizar")
        self.assertEqual("inactive", self.db.get_member(self.membro)["status"])

    def test_evento_que_saiu_do_filtro_do_calendario(self) -> None:
        evento = self.app.event_service.save_event({"title": "Simultânea", "event_date": "2026-03-10"})
        self.app.show_calendar()
        campos = list(descendentes(self.app.content))
        titulo = next(w for w in campos if isinstance(w, ctk.CTkEntry))
        menus = [w for w in campos if isinstance(w, ctk.CTkOptionMenu)]
        status = next(m for m in menus if list(m.cget("values")) == list(EVENT_STATUS_VALUES))
        filtro = next(m for m in menus if list(m.cget("values")) == ["Todos", *EVENT_STATUS_VALUES])
        filtro.set("Planejado")
        self.clica("Filtrar")
        self.seleciona(next(w for w in campos if w.winfo_class() == "Treeview"), evento)
        status.set("Cancelado")
        self.clica("Salvar evento")
        self.assertEqual(("", "Planejado"), (titulo.get(), status.get()))

        self.clica("Salvar evento")  # formulário vazio: recusa, em vez de replanejar o cancelado
        self.assertEqual(1, len(self.erros))
        self.assertEqual("canceled", self.db.get_club_event(evento)["status"])
