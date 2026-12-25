"""As telas do clube, etapa 3, operadas como o usuário opera."""
from __future__ import annotations

import customtkinter as ctk
import pytest

from tests.support.janela import JanelaTestCase
from tests.support.ui_input import inner_entry


@pytest.mark.gui
class FiltroDePeriodoTest(JanelaTestCase):
    """Os filtros eram texto livre: a data brasileira não filtrava ou abria um erro."""

    def _digita(self, campo: ctk.CTkEntry, digitos: str) -> None:
        interno = inner_entry(campo)
        self.app.update()  # campo que ainda não apareceu na tela não recebe o foco
        interno.focus_force()
        self.app.update()
        for digito in digitos:
            interno.event_generate("<KeyPress>", keysym=digito, when="now")

    def test_aulas_filtram_pela_data_digitada_em_portugues(self) -> None:
        for dia in ("2026-11-05", "2026-12-05"):
            self.app.training_service.save_session({"title": f"Aula {dia}", "session_date": dia, "club_id": 1})
        self.app.show_training()
        tela = self.app._training_view

        def aulas() -> list[str]:
            tela.reload_sessions()
            return sorted(str(tela.sessions_tree.item(i, "values")[2]) for i in tela.sessions_tree.get_children())

        self.assertEqual("Início", tela.start_filter.cget("placeholder_text"))
        self._digita(tela.start_filter, "0112")
        self.assertEqual(["2026-11-05", "2026-12-05"], aulas(), "data incompleta ainda não filtra")
        self._digita(tela.start_filter, "2026")
        self.assertEqual("2026-12-01", tela.start_filter.get())
        self.assertEqual(["2026-12-05"], aulas())

    def test_financeiro_nao_abre_erro_no_meio_da_data(self) -> None:
        membro = self.app.member_service.create_member({"name": "Ana"})
        for vencimento in ("2026-11-05", "2026-12-05"):
            self.app.finance_service.save_payment(
                {"member_id": membro, "amount": "50", "due_date": vencimento, "status": "pending"}
            )
        self.app.show_finance()
        tela = self.app._finance_view.memberships
        for digito in "01122026":
            self._digita(tela.start_filter, digito)
            tela.reload_payments()
        self.assertEqual([], self.erros)
        self.assertEqual(1, len(tela.payments_tree.get_children()))
