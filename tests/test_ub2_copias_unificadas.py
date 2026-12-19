"""Regras que tinham duas ou três cópias e agora moram num lugar só."""
from __future__ import annotations

import unittest
from typing import Any

from src.services.certificate_service import CertificateService
from src.ui.app import AlbericusApp
from src.ui.screens.shared.tables import reload_id_options


class _Menu:
    """O que ``reload_id_options`` usa de um ``CTkOptionMenu``."""

    def __init__(self, atual: str) -> None:
        self.atual, self.values = atual, []

    def get(self) -> str:
        return self.atual

    def set(self, valor: str) -> None:
        self.atual = valor

    def configure(self, *, values: list[str]) -> None:
        self.values = values


class FiltroPorIdTest(unittest.TestCase):
    LINHAS: list[dict[str, Any]] = [{"id": 7, "name": "Manhã"}, {"id": 9, "name": "Manhã"}]

    def _recarrega(self, atual: str) -> tuple[_Menu, dict[str, int | None]]:
        menu, ids = _Menu(atual), {"3 - Velha": 3}
        reload_id_options(menu, ids, self.LINHAS, "Todas")
        return menu, ids

    def test_mantem_a_escolha_que_ainda_existe(self) -> None:
        menu, ids = self._recarrega("9 - Manhã")
        self.assertEqual("9 - Manhã", menu.atual)
        self.assertEqual(["Todas", "7 - Manhã", "9 - Manhã"], menu.values)
        self.assertEqual({"Todas": None, "7 - Manhã": 7, "9 - Manhã": 9}, ids)

    def test_a_escolha_que_sumiu_volta_para_todas(self) -> None:
        self.assertEqual("Todas", self._recarrega("3 - Velha")[0].atual)


class NomeDoMembroTest(unittest.TestCase):
    def test_sobrenome_ja_escrito_no_nome_nao_se_repete(self) -> None:
        membro = {"name": "Ana dos Santos", "surname": "dos Santos"}
        self.assertEqual("dos Santos, Ana", AlbericusApp._member_display_name(membro))
        self.assertEqual("Ana dos Santos", CertificateService._member_display_name(membro))


if __name__ == "__main__":
    unittest.main()
