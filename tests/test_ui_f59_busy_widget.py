"""F5.9 zerada: todo trabalho em segundo plano trava o controle que o disparou.

Três garantias, com a janela real:

- o fim da tarefa devolve o estado que o botão **tinha** — um botão
  desabilitado por falta de permissão não é liberado por ela;
- ``_grid_form_buttons`` registra o controle clicado (o botão, ou o gatilho do
  menu para um item de menu) só enquanto a ação roda;
- as telas passam esse controle: a importação de Jogadores trava o gatilho
  "Importar ▾", e a exportação da rodada trava o "Exportar ▾".
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from tkinter import TclError
from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.core.database import Database
from src.core.services import TournamentService
from src.ui.app import AlbericusApp
from src.ui.components import ActionGroup
from src.ui.i18n import t
from tests.support.ctk_cleanup import release_dead_ctk_windows
from tests.support.login import entrar_como_admin

pytestmark = pytest.mark.gui


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.db = Database(base / "a.db", backup_dir=base / "b")
        self.tournament_id = TournamentService(self.db).create_tournament(
            {"name": "F59", "rounds_count": "3", "bye_points": "1"}
        )
        try:
            self.app = AlbericusApp(db=self.db)
        except TclError as exc:
            self.temp_dir.cleanup()
            self.skipTest(f"Tk indisponível: {exc}")
        self.app.current_tournament_id = self.tournament_id
        self.app._show_error = lambda exc, *a, **k: self.fail(f"erro inesperado: {exc}")
        self.app._show_info = lambda *a, **k: None
        entrar_como_admin(self.app.security_service)
        if hasattr(self.app, "login_frame"):
            self.app.login_frame.destroy()
            self.app._build_menu()
            self.app._build_statusbar()
            self.app._build_content()

    def tearDown(self) -> None:
        if hasattr(self, "app"):
            self.app.destroy()
            release_dead_ctk_windows()
        self.temp_dir.cleanup()

    def _esperar(self, condicao: Any, limite: int = 200) -> None:
        for _ in range(limite):
            self.app.update()
            if condicao():
                return
            self.app.after(10)
        self.fail("a tarefa em segundo plano não terminou")


class _ThreadNaHora:
    """``threading.Thread`` que roda o alvo na mesma thread.

    O ``_run_background`` de verdade volta para a UI com ``after``, que o Tk
    recusa vindo de outra thread fora do ``mainloop`` (os testes não rodam o
    ``mainloop``). Rodando na mesma thread, o ``after`` agenda normalmente e o
    ``update()`` do teste o executa — é o ``_run_background`` real que se testa.
    """

    def __init__(self, target: Any, daemon: bool = False) -> None:
        self.target = target

    def start(self) -> None:
        self.target()


class EstadoDevolvidoTest(_Base):
    def setUp(self) -> None:
        super().setUp()
        patcher = mock.patch("src.ui.app.threading.Thread", _ThreadNaHora)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_botao_desabilitado_continua_desabilitado_depois_da_tarefa(self) -> None:
        botao = ctk.CTkButton(self.app.content, text="x")
        botao.configure(state="disabled")  # como faz _disable_if_unauthorized
        feito: list[int] = []
        self.app._run_background(lambda: 1, feito.append, "teste", busy_widget=botao)
        self._esperar(lambda: feito)
        self.assertEqual("disabled", botao.cget("state"))

    def test_botao_habilitado_trava_durante_e_volta_depois(self) -> None:
        botao = ctk.CTkButton(self.app.content, text="x")
        estados: list[str] = []
        feito: list[int] = []
        self.app._run_background(lambda: 1, feito.append, "teste", busy_widget=botao)
        estados.append(botao.cget("state"))
        self._esperar(lambda: feito)
        self.assertEqual(["disabled"], estados)
        self.assertEqual("normal", botao.cget("state"))


class GatilhoDaAcaoTest(_Base):
    def test_botao_e_gatilho_de_menu_registrados_so_durante_a_acao(self) -> None:
        vistos: dict[str, Any] = {}
        painel = ctk.CTkFrame(self.app.content)
        self.app._grid_form_buttons(
            painel,
            [
                ("Direto", lambda: vistos.setdefault("direto", self.app._current_action_trigger())),
                ActionGroup("Grupo", [("Item", lambda: vistos.setdefault("item", self.app._current_action_trigger()))]),
            ],
            0,
        )
        botao = next(w for w in painel.winfo_children() if isinstance(w, ctk.CTkButton) and w.cget("text") == "Direto")
        menu = next(w for w in painel.winfo_children() if getattr(w, "_menu_items", None))
        botao.invoke()
        menu._menu_items[0][1]()
        self.assertIs(botao, vistos["direto"])
        self.assertIs(menu, vistos["item"])
        self.assertIsNone(self.app._current_action_trigger(), "o registro some quando a ação volta")


class TelasPassamOGatilhoTest(_Base):
    def _capturar(self) -> list[Any]:
        capturados: list[Any] = []
        self.app._run_background = lambda *a, busy_widget=None, **k: capturados.append(busy_widget)
        return capturados

    def test_importacao_de_jogadores_trava_o_menu_importar(self) -> None:
        import src.ui.screens.tournament_players.imports as modulo

        self.app.show_players()
        self.app.update()
        rotulo = t("players.action.import_spreadsheet")
        menu = next(
            w for w in self._walk(self.app.content)
            if any(item and item[0] == rotulo for item in (getattr(w, "_menu_items", None) or []))
        )
        item = next(i for i in menu._menu_items if i and i[0] == rotulo)
        capturados = self._capturar()
        original = modulo.filedialog.askopenfilename
        modulo.filedialog.askopenfilename = lambda **k: str(Path(self.temp_dir.name) / "x.csv")
        try:
            item[1]()  # o mesmo comando que o clique no item dispara
        finally:
            modulo.filedialog.askopenfilename = original
        self.assertTrue(capturados, "a importação não foi para o segundo plano")
        self.assertIs(menu, capturados[-1])

    def test_exportacao_da_rodada_trava_o_menu_exportar(self) -> None:
        for indice in range(4):
            self.db.create_player(self.tournament_id, name=f"J{indice}", rating=1500 + indice)
        self.app.pairing_service.generate_next_round(self.tournament_id)
        self.app.show_pairings()
        self.app.update()
        capturados = self._capturar()
        self.app._round_exports().print_pairings()
        self.assertIs(self.app._round_export_menu, capturados[-1])

    @classmethod
    def _walk(cls, widget: Any):
        yield widget
        for filho in widget.winfo_children():
            yield from cls._walk(filho)


if __name__ == "__main__":
    unittest.main()
