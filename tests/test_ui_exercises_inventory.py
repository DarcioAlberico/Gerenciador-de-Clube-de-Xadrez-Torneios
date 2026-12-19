"""Exercícios e Inventário migradas pela B-6 — estado e controladores, sem janela.

Defeitos que a migração corrigiu e que têm teste aqui:

- "Ativar/Inativar" tirava o registro da tabela (filtro "Ativos") e o
  formulário seguia dizendo "Ativo": salvar de novo reativava calado;
- a data prevista de devolução era texto livre e o serviço só aceita ISO;
- custo e valor apareciam como float cru ("35.9");
- o resumo calculava "empréstimos atrasados" e a tela nunca mostrava.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Any

from src.services.constants import AppError
from src.ui.screens.exercises.controller import ExercisesController
from src.ui.screens.exercises.state import (
    ExerciseForm,
    TrainingListForm,
    active_label,
    difficulty_filter_key,
    difficulty_filter_values,
    exercise_row,
    is_active,
    item_row,
    list_matches,
    list_row,
    scope_filter_values,
    scope_is_active_only,
)
from src.ui.screens.inventory.controller import InventoryController
from src.ui.screens.inventory.state import (
    InventoryState,
    ItemForm,
    LoanForm,
    MaintenanceForm,
    item_texts,
    loan_row,
    maintenance_row,
    money_text,
    summary_items,
    summary_texts,
    type_filter_key,
    type_filter_values,
)
from src.ui.screens.inventory.state import (
    item_row as inventory_item_row,
)

TELAS = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens"


# ---- Exercícios ------------------------------------------------------------- #


class ExercisesStateTest(unittest.TestCase):
    def test_linha_traduz_dificuldade_e_ativo(self) -> None:
        linha = exercise_row(
            {"id": 1, "title": "Mate em 2", "difficulty": "advanced", "active": 0, "list_usage_count": 2}
        )
        self.assertEqual((1, "Mate em 2", "", "Avançado", "", "Não", 2, 0), linha)

    def test_ativo_vai_e_volta(self) -> None:
        self.assertEqual("Ativo", active_label(1))
        self.assertEqual("Inativo", active_label(0))
        self.assertTrue(is_active("Ativo"))
        self.assertFalse(is_active("Inativo"))

    def test_filtros(self) -> None:
        self.assertEqual("Todas", difficulty_filter_values()[0])
        self.assertEqual("", difficulty_filter_key("Todas"))
        self.assertEqual("competition", difficulty_filter_key("Competitivo"))
        ativos, todos = scope_filter_values()
        self.assertTrue(scope_is_active_only(ativos))
        self.assertFalse(scope_is_active_only(todos))

    def test_busca_de_listas(self) -> None:
        lista = {"id": 3, "name": "Táticas", "class_name": "Turma B", "status": "ready"}
        self.assertTrue(list_matches(lista, " turma b "))
        self.assertFalse(list_matches(lista, "finais"))
        self.assertEqual("Pronta", list_row(lista)[6])

    def test_item_da_lista(self) -> None:
        linha = item_row({"position_order": 2, "exercise_id": 9, "title": "X", "difficulty": "easy"})
        self.assertEqual((2, 9, "X", "", "Fácil", ""), linha)

    def test_payloads(self) -> None:
        exercicio = ExerciseForm({"title": "X"}, active=False, club_id=None).payload()
        self.assertEqual((0, 1, "", "basic"), (
            exercicio["active"], exercicio["club_id"], exercicio["fen"], exercicio["difficulty"]
        ))
        lista = TrainingListForm(name="L", class_id=4, club_id=None).payload()
        self.assertEqual(("L", 4, 1, "draft"), (lista["name"], lista["class_id"], lista["club_id"], lista["status"]))


class _ExerciseService:
    def __init__(self) -> None:
        self.feito: list[tuple[str, Any]] = []

    def toggle_exercise_active(self, exercise_id: int) -> None:
        self.feito.append(("toggle", exercise_id))

    def add_exercise_to_training_list(self, list_id: int, exercise_id: int) -> None:
        self.feito.append(("add", (list_id, exercise_id)))

    def remove_exercise_from_training_list(self, list_id: int, exercise_id: int) -> None:
        self.feito.append(("remove", (list_id, exercise_id)))


class _ExerciseDb:
    def list_training_lists(self) -> list[dict[str, Any]]:
        return [{"id": 1, "name": "Abertura", "status": "draft"}, {"id": 2, "name": "Finais", "status": "used"}]

    def list_exercises(self, search: str, difficulty: str, active_only: bool) -> list[dict[str, Any]]:
        self.filtro = (search, difficulty, active_only)
        return []


class ExercisesControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.db = _ExerciseDb()
        self.service = _ExerciseService()
        self.controller = ExercisesController(self.db, self.service)

    def test_exigencias(self) -> None:
        with self.assertRaises(AppError):
            self.controller.toggle_exercise(None)
        with self.assertRaises(AppError):
            self.controller.add_to_list(1, None)
        with self.assertRaises(AppError):
            self.controller.add_to_list(None, 3)
        with self.assertRaises(AppError):
            self.controller.remove_from_list(1, None)
        self.assertEqual([], self.service.feito)

    def test_acoes(self) -> None:
        self.assertEqual(5, self.controller.toggle_exercise(5))
        self.assertEqual(1, self.controller.add_to_list(1, 3))
        self.assertEqual(1, self.controller.remove_from_list(1, 3))
        self.assertEqual([("toggle", 5), ("add", (1, 3)), ("remove", (1, 3))], self.service.feito)

    def test_linhas(self) -> None:
        self.assertEqual([2], [linha[0] for linha in self.controller.list_rows("fin")])
        self.controller.exercise_rows("  mate ", "easy", True)
        self.assertEqual(("mate", "easy", True), self.db.filtro)
        self.assertEqual([], self.controller.classes(None))
        self.assertEqual([], self.controller.item_rows(None))


# ---- Inventário ------------------------------------------------------------- #


class InventoryStateTest(unittest.TestCase):
    def test_resumo_mostra_atrasados(self) -> None:
        self.assertIn("overdue_loans", [chave for chave, _ in summary_items()])
        textos = summary_texts({"total_quantity": 3, "overdue_loans": 1})
        self.assertEqual(("3", "1", "0"), (textos["total_quantity"], textos["overdue_loans"], textos["open_loans"]))

    def test_linhas_traduzidas_e_custo_em_reais(self) -> None:
        item = inventory_item_row({"id": 1, "name": "Relógio", "item_type": "clocks", "condition_status": "worn"})
        self.assertEqual(("Relógios", "Uso intenso"), (item[3], item[6]))
        self.assertEqual("Devolvido", loan_row({"id": 1, "status": "returned"})[6])
        manutencao = maintenance_row({"id": 1, "description": "Bateria", "cost": 35.9, "status": "in_progress"})
        self.assertEqual(("R$ 35,90", "Em andamento"), manutencao[4:])

    def test_dinheiro_volta_ao_campo_em_formato_brasileiro(self) -> None:
        self.assertEqual("1.250,50", money_text(1250.5))
        self.assertEqual("", money_text(None))
        self.assertEqual("1.250,50", item_texts({"acquisition_value": 1250.5})["acquisition_value"])
        self.assertEqual("", item_texts({"acquisition_value": None})["acquisition_value"])

    def test_filtro_de_tipo(self) -> None:
        self.assertEqual("Todos", type_filter_values()[0])
        self.assertEqual("", type_filter_key("Todos"))
        self.assertEqual("books", type_filter_key("Livros"))

    def test_payloads(self) -> None:
        item = ItemForm({"name": "Kit"}, active=False, club_id=None).payload()
        self.assertEqual((0, 1, "other", "good"), (item["active"], item["club_id"], item["item_type"], item["condition_status"]))
        self.assertEqual("2026-03-10", LoanForm(item_id=1, member_id=2, due_date="2026-03-10").payload()["due_date"])
        self.assertEqual("35,90", MaintenanceForm(item_id=1, cost="35,90").payload()["cost"])

    def test_trocar_de_item_esquece_emprestimo_e_manutencao(self) -> None:
        estado = InventoryState(item_id=1, loan_id=2, maintenance_id=3)
        estado.select_item(9)
        self.assertEqual((9, None, None), (estado.item_id, estado.loan_id, estado.maintenance_id))


class _InventoryService:
    def __init__(self) -> None:
        self.feito: list[tuple[str, Any]] = []

    def save_loan(self, payload: dict[str, Any], loan_id: int | None) -> int:
        self.feito.append(("loan", payload["item_id"]))
        return 7

    def return_loan(self, loan_id: int) -> None:
        self.feito.append(("return", loan_id))

    def close_maintenance(self, maintenance_id: int) -> None:
        self.feito.append(("close", maintenance_id))

    def toggle_item_active(self, item_id: int) -> None:
        self.feito.append(("toggle", item_id))


class InventoryControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = _InventoryService()
        self.controller = InventoryController(db=None, inventory_service=self.service)

    def test_exigencias(self) -> None:
        for acao in (
            lambda: self.controller.toggle_item(None),
            lambda: self.controller.save_loan(LoanForm(), None),
            lambda: self.controller.return_loan(None),
            lambda: self.controller.save_maintenance(MaintenanceForm(), None),
            lambda: self.controller.close_maintenance(None),
        ):
            with self.assertRaises(AppError):
                acao()
        self.assertEqual([], self.service.feito)

    def test_acoes(self) -> None:
        self.assertEqual(7, self.controller.save_loan(LoanForm(item_id=4), None))
        self.controller.return_loan(7)
        self.controller.close_maintenance(2)
        self.assertEqual(4, self.controller.toggle_item(4))
        self.assertEqual([("loan", 4), ("return", 7), ("close", 2), ("toggle", 4)], self.service.feito)
        self.assertEqual([], self.controller.loan_rows(None))
        self.assertEqual([], self.controller.maintenance_rows(None))


# ---- Estrutura -------------------------------------------------------------- #


def _chamadas(arquivo: Path) -> set[str]:
    return {
        getattr(no.func, "attr", getattr(no.func, "id", ""))
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8")))
        if isinstance(no, ast.Call)
    }


class EstruturaTest(unittest.TestCase):
    def test_fachada_continua_compondo_as_duas_telas(self) -> None:
        from src.ui.screens.admin_exercises_inventory import ExercisesInventoryMixin

        self.assertTrue(callable(ExercisesInventoryMixin.show_exercises))
        self.assertTrue(callable(ExercisesInventoryMixin.show_inventory))

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for pacote in ("exercises", "inventory", "shared"):
            for arquivo in (TELAS / pacote).glob("*.py"):
                if arquivo.name not in ("state.py", "controller.py", "options.py"):
                    continue
                with self.subTest(arquivo=f"{pacote}/{arquivo.name}"):
                    self.assertNotIn("tkinter", arquivo.read_text(encoding="utf-8"))

    def test_devolucao_usa_campo_de_data_e_recusa_data_invalida(self) -> None:
        chamadas = _chamadas(TELAS / "inventory" / "details.py")
        self.assertIn("_make_date_entry", chamadas)
        self.assertIn("_refuse_invalid_dates", chamadas)

    def test_alternar_rele_o_formulario_do_banco(self) -> None:
        """Depois de inativar, o registro some da tabela; o formulário tem de ser relido."""
        for arquivo, metodo in (
            (TELAS / "exercises" / "view.py", "_show_exercise"),
            (TELAS / "inventory" / "view.py", "_show_item"),
        ):
            arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
            alternar = next(
                no for no in ast.walk(arvore)
                if isinstance(no, ast.FunctionDef) and no.name.startswith("_toggle_")
            )
            chamadas = {getattr(no.func, "attr", "") for no in ast.walk(alternar) if isinstance(no, ast.Call)}
            with self.subTest(arquivo=arquivo.parent.name):
                self.assertIn(metodo, chamadas)


if __name__ == "__main__":
    unittest.main()
