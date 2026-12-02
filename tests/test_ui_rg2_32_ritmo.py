"""RG2-32 na tela: o "Confirmar" do construtor de ritmo não engole mais o erro.

Antes, o ``save`` do diálogo tinha ``except Exception: logger.debug(...)``: o
árbitro clicava em Confirmar, nada acontecia e não havia mensagem. E o que se
digitava não era conferido — "abc min" virava o ritmo do torneio.
"""
from __future__ import annotations

import unittest
from tkinter import TclError
from unittest import mock

import customtkinter as ctk
import pytest

from src.services.constants import AppError
from src.ui.screens.tournaments import TournamentOtherPagesMixin
from src.ui.screens.tournaments import time_control as pages  # o construtor saiu de pages.py na B-6
from src.ui.screens.tournaments.time_control_state import compose_time_control
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows


class ComporRitmoTest(unittest.TestCase):
    def test_ritmos_comuns(self) -> None:
        self.assertEqual("3 min + 2 s", compose_time_control("3", "2"))
        self.assertEqual("10 min", compose_time_control("10", ""))
        self.assertEqual(
            "90 min / 40 lances + 30 min + 30 s",
            compose_time_control("90", "30", multiple=True, moves_1="40", time_2="30"),
        )

    def test_numero_ilegivel_ou_negativo_e_recusado(self) -> None:
        for base, inc in (("abc", "2"), ("10", "-1"), ("", "")):
            with self.subTest(base=base, inc=inc), self.assertRaises(AppError):
                compose_time_control(base, inc)
        with self.assertRaises(AppError):
            compose_time_control("90", "30", multiple=True, moves_1="x", time_2="30")


class _Tela(TournamentOtherPagesMixin, ctk.CTkFrame):
    pass


@pytest.mark.gui
class ConfirmarRitmoTest(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.raiz = create_tk_window(ctk.CTk)
        except TclError as exc:  # pragma: no cover - ambiente sem display
            self.skipTest(f"Tk indisponivel: {exc}")
        self.tela = _Tela(self.raiz)
        self.tela._show_error = mock.Mock()  # type: ignore[method-assign]

    def tearDown(self) -> None:
        cancel_pending_callbacks(self.raiz)
        try:
            self.raiz.destroy()
        except TclError:  # pragma: no cover - janela já fechada pelo próprio teste
            pass
        release_dead_ctk_windows()

    def _abrir_e_confirmar(self, base: str) -> str | None:
        capturado: dict[str, object] = {}
        original = pages.actions_bar

        def capturar(dialogo, **kwargs):
            capturado["dialogo"] = dialogo
            capturado["confirmar"] = kwargs["primary"][1]
            return original(dialogo, **kwargs)

        def digitar_e_confirmar(_self) -> None:
            dialogo = capturado["dialogo"]
            entradas = [w for w in dialogo.winfo_children() if isinstance(w, ctk.CTkEntry)]
            entradas[0].insert(0, base)
            capturado["confirmar"]()  # type: ignore[operator]

        with mock.patch.object(pages, "actions_bar", side_effect=capturar), mock.patch.object(
            pages.Dialog, "wait_window", digitar_e_confirmar
        ):
            return self.tela._open_time_control_builder()

    def test_ritmo_ilegivel_mostra_o_erro_e_nao_fecha(self) -> None:
        self.assertIsNone(self._abrir_e_confirmar("abc"))
        self.tela._show_error.assert_called_once()
        self.assertIsInstance(self.tela._show_error.call_args.args[0], AppError)

    def test_ritmo_valido_volta_sem_erro(self) -> None:
        self.assertEqual("15 min", self._abrir_e_confirmar("15"))
        self.tela._show_error.assert_not_called()


if __name__ == "__main__":
    unittest.main()
