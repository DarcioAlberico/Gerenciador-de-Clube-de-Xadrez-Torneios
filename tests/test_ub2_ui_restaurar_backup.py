"""Restaurar um backup solta o torneio aberto: ele é do banco que foi substituído.

O cabeçalho seguia com o nome antigo e as telas usavam o id antigo, que no
banco restaurado não existe ou é de outro torneio.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.janela import JanelaTestCase, descendentes


@pytest.mark.gui
class RestaurarBackupTest(JanelaTestCase):
    def test_restaurar_solta_o_torneio_aberto(self) -> None:
        dados = {"rounds_count": "5", "bye_points": "1"}
        self.app.tournament_service.create_tournament({"name": "Aberto A", **dados})
        backup = Path(self.app.security_service.create_backup("manual")["path"]).name
        self.app._set_current_tournament(
            self.app.tournament_service.create_tournament({"name": "Copa B", **dados})
        )
        self.app.current_round_id = 99
        self.app.show_app_settings()
        for tabela in descendentes(self.app.content):
            if tabela.winfo_class() != "Treeview":
                continue
            for linha in tabela.get_children():
                if backup in map(str, tabela.item(linha, "values")):
                    tabela.selection_set(linha)
        self.clica("Restaurar selecionado")

        self.assertEqual([], self.erros)
        self.assertEqual(["Aberto A"], [t["name"] for t in self.db.list_tournaments()])
        self.assertIsNone(self.app.current_tournament_id)
        self.assertIsNone(self.app.current_round_id)
        self.assertEqual("Nenhum torneio selecionado", self.app.tournament_label.cget("text"))
