"""As telas do clube, etapa 3, operadas como o usuário opera."""
from __future__ import annotations

from tkinter import ttk

import customtkinter as ctk
import pytest

from src.ui.components.dialogs import Dialog
from tests.support.janela import JanelaTestCase, descendentes
from tests.support.modal import open_dialogs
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


@pytest.mark.gui
class SenhaComoFoiDigitadaTest(JanelaTestCase):
    """A tela tirava o espaço da ponta e o login não: a senha criada nunca entrava."""

    def _dialogo(self, botao: str) -> Dialog:
        self.clica(botao, dentro=open_dialogs(self.app)[-1])
        return open_dialogs(self.app)[-1]

    @staticmethod
    def _campos(dialogo: Dialog) -> list[ctk.CTkEntry]:
        return [w for w in descendentes(dialogo) if isinstance(w, ctk.CTkEntry)]

    def test_senha_com_espaco_na_ponta_entra(self) -> None:
        self.app._show_users_manager()
        novo = self._dialogo("Novo")
        usuario, senha = self._campos(novo)
        self.escreve(usuario, "arbitro01")
        self.escreve(senha, "xeque mate ")
        self.clica("Salvar", dentro=novo)
        self.assertTrue(self.app.security_service.login("arbitro01", "xeque mate "))
        self.assertFalse(self.app.security_service.login("arbitro01", "xeque mate"))

        self.db.set_operator(None)
        (gerente,) = open_dialogs(self.app)
        (usuarios,) = [w for w in descendentes(gerente) if isinstance(w, ttk.Treeview)]
        usuarios.selection_set(next(i for i in usuarios.get_children() if usuarios.item(i, "values")[0] == "arbitro01"))
        troca = self._dialogo("Redefinir Senha")
        self.escreve(self._campos(troca)[0], " roque")
        self.clica("Salvar", dentro=troca)
        self.assertEqual([], self.erros)
        self.assertTrue(self.app.security_service.login("arbitro01", " roque"))
