"""Configurações: trocar o tema pinta a tela toda, e excluir usuário pergunta antes.

O tema era aplicado antes de tirar o retrato que diz quem seguia o anterior:
os botões ficavam na cor velha. E a comparação usava as configurações de quando
a tela abriu: voltar ao tema original não repintava nada.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.services.official_records import official_import_text
from src.ui import theme
from src.ui.screens.settings import theme_changed
from tests.support.janela import JanelaTestCase, descendentes
from tests.support.modal import open_dialogs


def test_tema_mudou_so_quando_uma_das_cores_muda() -> None:
    assert not theme_changed({}, {"accent_preset": "blue", "bg_preset": "slate", "ui_scale_percent": "90"})
    assert theme_changed({"accent_preset": "blue"}, {"accent_preset": "red"})
    assert theme_changed({"appearance_mode": "Dark"}, {"appearance_mode": "Light"})


def test_resumo_da_importacao_lista_as_recusadas() -> None:
    assert "3 jogadores da CBX importados." == official_import_text("CBX", {"imported": 3, "errors": []})
    assert "1 jogadores da FIDE importados.\n\nLinhas ignoradas:\nLinha 3: nome vazio.\nLinha 4: ID vazio." == (
        official_import_text("FIDE", {"imported": 1, "errors": ["Linha 3: nome vazio.", "Linha 4: ID vazio."]})
    )


@pytest.mark.gui
class ConfiguracoesTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(theme.apply_bg_preset, "slate")
        self.addCleanup(theme.apply_accent_preset, "blue")

    def _menu(self, rotulos: dict[str, str]) -> Any:
        return next(
            w for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkOptionMenu) and list(w.cget("values")) == list(rotulos.values())
        )

    def _botao(self, texto: str) -> Any:
        return next(
            w for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkButton) and w.cget("text") == texto
        )

    def _salva_tema(self, destaque: str, fundo: str) -> None:
        self._menu(theme.ACCENT_PRESET_LABELS).set(theme.ACCENT_PRESET_LABELS[destaque])
        self._menu(theme.BG_COLOR_PRESET_LABELS).set(theme.BG_COLOR_PRESET_LABELS[fundo])
        self.clica("Salvar configurações")
        self.assertEqual([], self.erros)

    def _na_tela(self) -> tuple[Any, tuple[str, ...]]:
        return self._botao("Salvar configurações").cget("fg_color"), tuple(theme.THEME_APP_BG)

    def test_ida_e_volta_do_tema_na_mesma_tela(self) -> None:
        self.app.show_app_settings()
        original = self._na_tela()
        self._salva_tema("red", "sepia")
        botao, fundo = self._na_tela()
        self.assertIn(theme.ACCENT_PRESETS["red"]["l"], botao)
        self.assertEqual(tuple(theme.BG_COLOR_PRESETS["sepia"]["app"]), fundo)
        self._salva_tema("blue", "slate")
        self.assertEqual(list(original[0]), list(self._na_tela()[0]))
        self.assertEqual(original[1], self._na_tela()[1])

    def test_salvar_sem_mudar_o_tema_nao_repinta(self) -> None:
        self.app.show_app_settings()
        with mock.patch.object(self.app, "_rebuild_ui_after_theme_change") as repinta:
            self.clica("Salvar configurações")
        repinta.assert_not_called()

    def test_lista_cbx_mostra_as_linhas_recusadas(self) -> None:
        arquivo = Path(self.temp_dir.name) / "cbx.csv"
        arquivo.write_text("cbx_id;name;rating\n1;Um;1500\n;Sem ID;1600\n3;;1700\n", encoding="utf-8")
        self.app.show_app_settings()
        with mock.patch("tkinter.filedialog.askopenfilename", return_value=str(arquivo)):
            self.clica("Importar Lista CBX (Excel / CSV / XML)")
        self.assertIn("1 jogadores da CBX importados.", self.avisos[-1])
        self.assertIn("ID CBX vazio", self.avisos[-1])
        self.assertIn("nome vazio", self.avisos[-1])

    def test_excluir_usuario_pergunta_com_o_nome(self) -> None:
        self.app.security_service.create_user(username="arbitro01", password_raw="Senha#Teste1", role="teacher")
        self.app._show_users_manager()
        self.app.update()
        dialogo = open_dialogs(self.app)[-1]
        self.addCleanup(dialogo.destroy)
        tabela = next(w for w in descendentes(dialogo) if w.winfo_class() == "Treeview")
        tabela.selection_set(
            next(i for i in tabela.get_children() if tabela.item(i, "values")[0] == "arbitro01")
        )
        usuarios = lambda: [u["username"] for u in self.app.security_service.list_users()]  # noqa: E731
        for resposta in (False, True):
            with mock.patch.object(self.app, "_confirm_action", return_value=resposta) as pergunta:
                self.clica("Excluir", dialogo)
            self.assertIn("arbitro01", pergunta.call_args.args[1])
            self.assertTrue(pergunta.call_args.kwargs["danger"])
            self.assertEqual(resposta, "arbitro01" not in usuarios())
        self.assertEqual([], self.erros)
