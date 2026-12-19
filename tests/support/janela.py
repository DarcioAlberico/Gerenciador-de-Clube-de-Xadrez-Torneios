"""O app inteiro aberto num banco temporário, para testes que dirigem a tela.

O que a tela diz fica em ``self.erros`` e ``self.avisos`` em vez de virar
janela: assim o teste confere a recusa e nunca fica preso num diálogo. Tarefa
em segundo plano roda na hora, porque o teste confere o banco logo depois.
"""
from __future__ import annotations

import tempfile
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from tkinter import TclError
from typing import Any

import customtkinter as ctk

from src.core.database import Database
from src.ui.app import AlbericusApp
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows
from tests.support.login import entrar_como_admin
from tests.support.ui_input import inner_entry


def descendentes(widget: Any) -> Iterator[Any]:
    for filho in widget.winfo_children():
        yield filho
        yield from descendentes(filho)


class JanelaTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        base = Path(self.temp_dir.name)
        self.db = Database(base / "albericus.db", backup_dir=base / "backups")
        try:
            self.app = create_tk_window(lambda: AlbericusApp(db=self.db))
        except TclError as exc:
            self.skipTest(f"Tk indisponível: {exc}")
        self.addCleanup(self._fecha_app)
        entrar_como_admin(self.app.security_service)
        self.app.login_frame.destroy()
        self.app._build_menu()
        self.app._build_statusbar()
        self.app._build_content()
        self.erros: list[str] = []
        self.avisos: list[str] = []
        self.app._show_error = lambda exc, *a, **k: self.erros.append(str(exc))
        for canal in ("_show_info", "_show_toast", "_show_report"):
            setattr(self.app, canal, lambda *textos, **k: self.avisos.append(" ".join(map(str, textos))))
        self.app._confirm_action = lambda *a, **k: True
        self.app._run_background = self._roda_agora

    def _fecha_app(self) -> None:
        cancel_pending_callbacks(self.app)
        self.app.destroy()
        release_dead_ctk_windows()

    def _roda_agora(self, work: Callable[[], Any], on_success: Any = None, *_a: Any, **_k: Any) -> None:
        resultado = work()
        if on_success is not None:
            on_success(resultado)

    def seleciona(self, tree: Any, record_id: int) -> None:
        """Clica na linha cujo primeiro valor é ``record_id``."""
        linha = next(i for i in tree.get_children() if int(tree.item(i, "values")[0]) == record_id)
        tree.selection_set(linha)
        self.app.update()

    def clica(self, texto: str, dentro: Any = None) -> None:
        for widget in descendentes(dentro or self.app.content):
            if isinstance(widget, ctk.CTkButton) and widget.cget("text") == texto:
                widget.invoke()
                self.app.update()
                return
        raise AssertionError(f"botão {texto!r} não está na tela")

    def escreve(self, campo: Any, texto: str) -> None:
        campo.delete(0, "end")
        campo.insert(0, texto)

    def tecla(self, widget: Any, sequencia: str) -> None:
        """Aperta a tecla com o foco em ``widget``, como quem está digitando nele."""
        alvo = inner_entry(widget)
        self.app.focus_force()
        alvo.focus_force()
        self.app.update()
        alvo.event_generate(sequencia, when="now")
        self.app.update()
