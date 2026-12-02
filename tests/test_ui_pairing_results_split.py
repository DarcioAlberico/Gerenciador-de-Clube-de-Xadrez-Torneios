"""A view de Rodadas dividida por área (B-6): nada mudou para quem chama o app.

A ``view.py`` tinha 1.682 linhas; virou ``PairingResultsMixin`` herdando
cinco sub-mixins. Os testes de tela chamam os métodos direto no app
(``_save_selected_result``, ``_generate_round``...), e um deles troca
``popup_menu`` no módulo ``view`` — então o menu da mesa tem de procurá-lo lá.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from src.ui.screens.pairing_results import view as rodadas_view
from src.ui.screens.pairing_results.delegates import RoundDelegatesMixin
from src.ui.screens.pairing_results.generation import RoundGenerationMixin
from src.ui.screens.pairing_results.results import ResultEntryMixin
from src.ui.screens.pairing_results.round_flow import RoundFlowMixin
from src.ui.screens.pairing_results.table import RoundTableMixin

PACOTE = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens" / "pairing_results"
SUB_MIXINS = (RoundTableMixin, ResultEntryMixin, RoundGenerationMixin, RoundFlowMixin, RoundDelegatesMixin)
MODULOS = ("view", "table", "results", "generation", "round_flow", "delegates")


def _membros(cls_node: ast.ClassDef) -> list[str]:
    nomes = []
    for no in cls_node.body:
        if isinstance(no, ast.FunctionDef):
            nomes.append(no.name)
        elif isinstance(no, ast.Assign):
            nomes.append(no.targets[0].id)  # type: ignore[attr-defined]
    return nomes


class DivisaoTest(unittest.TestCase):
    def test_o_mixin_herda_as_cinco_areas(self) -> None:
        self.assertEqual(SUB_MIXINS, rodadas_view.PairingResultsMixin.__bases__)

    def test_nenhum_metodo_em_dois_lugares(self) -> None:
        vistos: dict[str, str] = {}
        for modulo in MODULOS:
            arvore = ast.parse((PACOTE / f"{modulo}.py").read_text(encoding="utf-8"))
            for classe in (n for n in arvore.body if isinstance(n, ast.ClassDef) and n.name.endswith("Mixin")):
                for nome in _membros(classe):
                    with self.subTest(metodo=nome):
                        self.assertNotIn(nome, vistos, f"{nome} em {vistos.get(nome)} e {modulo}")
                    vistos[nome] = modulo

    def test_metodos_que_os_testes_chamam_continuam_no_app(self) -> None:
        for nome in (
            "show_pairings", "_save_selected_result", "_generate_round", "_undo_last_result",
            "_confirm_round_closing", "_load_selected_round_pairings", "_open_pairing_menu",
            "_open_projector_mode", "_quick_save_result", "_delete_current_round",
        ):
            with self.subTest(metodo=nome):
                self.assertTrue(callable(getattr(rodadas_view.PairingResultsMixin, nome)))

    def test_menu_da_mesa_procura_popup_menu_no_modulo_view(self) -> None:
        """``test_ui_rg2_36_arbitro_pratico`` troca ``view.popup_menu``: a chamada tem de ficar aqui."""
        self.assertTrue(hasattr(rodadas_view, "popup_menu"))
        arvore = ast.parse((PACOTE / "view.py").read_text(encoding="utf-8"))
        chamadas = {getattr(no.func, "id", "") for no in ast.walk(arvore) if isinstance(no, ast.Call)}
        self.assertIn("popup_menu", chamadas)

    def test_areas_novas_sem_import_estrela_e_de_tamanho_legivel(self) -> None:
        for modulo in MODULOS[1:]:
            texto = (PACOTE / f"{modulo}.py").read_text(encoding="utf-8")
            with self.subTest(modulo=modulo):
                self.assertNotIn("import *", texto)
                self.assertLess(texto.count("\n"), 500)


if __name__ == "__main__":
    unittest.main()
