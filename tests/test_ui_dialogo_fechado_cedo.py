"""Fechar um diálogo assim que ele abre não pode mostrar um erro ao usuário.

No CustomTkinter 5.2.2, ``_windows_set_titlebar_color`` esconde a janela, roda
``update()`` e agenda a reexibição. Se a tecla que fecha o diálogo é atendida
dentro desse ``update()``, a reexibição acha a janela destruída e o
``TclError`` sobe para ``report_callback_exception``, que no Albericus abre o
diálogo "Erro".
"""
from __future__ import annotations

import sys
import unittest

import customtkinter as ctk
import pytest

from src.ui.ctk_patches import aplicar_patches_ctk
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows


@pytest.mark.gui
@unittest.skipUnless(sys.platform.startswith("win"), "a barra de título só é pintada no Windows")
class DialogoFechadoCedoTest(unittest.TestCase):
    def setUp(self) -> None:
        aplicar_patches_ctk()
        self.root = create_tk_window(ctk.CTk)
        self.erros: list[str] = []
        self.root.report_callback_exception = lambda _tipo, erro, _tb: self.erros.append(str(erro))

    def tearDown(self) -> None:
        cancel_pending_callbacks(self.root)
        self.root.destroy()
        release_dead_ctk_windows()

    def test_fechar_durante_a_pintura_da_barra_nao_da_erro(self) -> None:
        janela = ctk.CTkToplevel(self.root)
        self.root.update()
        janela.after_idle(janela.destroy)
        janela._windows_set_titlebar_color("dark")
        self._esperar(60)
        self.assertFalse(janela.winfo_exists())
        self.assertEqual([], self.erros)

    def test_dialogo_aberto_continua_reaparecendo_depois_da_pintura(self) -> None:
        janela = ctk.CTkToplevel(self.root)
        self._esperar(60)  # a pintura da própria abertura
        janela._windows_set_titlebar_color("dark")
        self._esperar(60)
        self.assertEqual("normal", janela.state())
        janela.destroy()

    def _esperar(self, ms: int) -> None:
        pronto = ctk.BooleanVar(self.root, False)
        self.root.after(ms, lambda: pronto.set(True))
        self.root.wait_variable(pronto)


if __name__ == "__main__":
    unittest.main()
