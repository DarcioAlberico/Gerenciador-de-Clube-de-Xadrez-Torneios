"""O aviso deixado na fila do banco chega à tela depois do login, sem tocar o Tk de outra thread."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from tkinter import TclError

import customtkinter as ctk
import pytest

from src.core.database import Database
from src.ui.app import AlbericusApp
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows


def _andar(widget):
    for filho in widget.winfo_children():
        yield filho
        yield from _andar(filho)


@pytest.mark.gui
class AvisoDepoisDoLoginTest(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        raiz = Path(pasta.name)
        self.db = Database(raiz / "albericus.db", backup_dir=raiz / "padrao")
        (raiz / "pendrive").write_text("ocupa o lugar da unidade", encoding="utf-8")
        self.fora = raiz / "pendrive" / "backups"
        self.db.save_app_settings({"backup_dir": str(self.fora)})
        try:
            self.app = create_tk_window(lambda: AlbericusApp(db=self.db))
        except TclError as exc:  # pragma: no cover - ambiente sem display
            self.skipTest(f"Tk indisponível: {exc}")
        self.addCleanup(self._fechar)

    def _fechar(self) -> None:
        cancel_pending_callbacks(self.app)
        try:
            self.app.destroy()
        except TclError:  # pragma: no cover
            pass
        release_dead_ctk_windows()

    def _entrar(self) -> None:
        self.app.security_service.set_first_password("admin", "admin")
        self.app.username_entry.insert(0, "admin")
        self.app.password_entry.insert(0, "admin")
        next(
            w
            for w in _andar(self.app.login_frame)
            if isinstance(w, ctk.CTkButton) and "Entrar" in str(w.cget("text"))
        ).invoke()

    def _avisos(self) -> str:
        return "\n".join(
            str(w.cget("text")) for toast in self.app.toasts.active for w in _andar(toast) if isinstance(w, ctk.CTkLabel)
        )

    def test_pasta_de_backups_fora_do_lugar_aparece_para_o_operador(self) -> None:
        self._entrar()
        limite = time.monotonic() + 15
        while str(self.fora) not in self._avisos() and time.monotonic() < limite:
            self.app.update()
            time.sleep(0.02)
        self.assertIn(str(self.fora), self._avisos())
        self.app.show_app_settings()  # lê a lista de backups ao montar
        self.app.update()


if __name__ == "__main__":
    unittest.main()
