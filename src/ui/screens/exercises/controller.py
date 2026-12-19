"""Exercícios e listas — controlador (B-6): lê o banco e fala com o serviço de exercícios. Sem Tk."""
from __future__ import annotations

from typing import Any

from src.services.constants import AppError

from ...i18n import t
from .state import ExerciseForm, TrainingListForm, exercise_row, item_row, list_matches, list_row


class ExercisesController:
    def __init__(self, db: Any, exercise_service: Any) -> None:
        self.db = db
        self.exercise_service = exercise_service

    # ---- Menus ------------------------------------------------------------ #

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=True))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def class_info(self, class_id: int) -> dict[str, Any] | None:
        return self.db.get_class(class_id)

    def level(self, level_id: int) -> dict[str, Any] | None:
        return self.db.get_learning_level(level_id)

    def classes(self, club_id: int | None) -> list[dict[str, Any]]:
        if not club_id:
            return []
        return list(self.db.list_classes(club_id=club_id, active_only=True))

    def levels(self) -> list[dict[str, Any]]:
        return list(self.db.list_learning_levels(active_only=True))

    # ---- Tabelas ---------------------------------------------------------- #

    def exercise_rows(self, query: str, difficulty: str, active_only: bool) -> list[tuple[Any, ...]]:
        exercicios = self.db.list_exercises(search=query.strip(), difficulty=difficulty, active_only=active_only)
        return [exercise_row(item) for item in exercicios]

    def list_rows(self, query: str) -> list[tuple[Any, ...]]:
        return [list_row(item) for item in self.db.list_training_lists() if list_matches(item, query)]

    def item_rows(self, list_id: int | None) -> list[tuple[Any, ...]]:
        if not list_id:
            return []
        return [item_row(item) for item in self.db.list_training_list_exercises(list_id)]

    def exercise(self, exercise_id: int) -> dict[str, Any] | None:
        return self.db.get_exercise(exercise_id)

    def training_list(self, list_id: int) -> dict[str, Any] | None:
        return self.db.get_training_list(list_id)

    # ---- Ações ------------------------------------------------------------ #

    def save_exercise(self, form: ExerciseForm, exercise_id: int | None) -> int:
        return int(self.exercise_service.save_exercise(form.payload(), exercise_id))

    def toggle_exercise(self, exercise_id: int | None) -> int:
        if not exercise_id:
            raise AppError(t("exercises.error.select_exercise"))
        self.exercise_service.toggle_exercise_active(exercise_id)
        return int(exercise_id)

    def save_list(self, form: TrainingListForm, list_id: int | None) -> int:
        return int(self.exercise_service.save_training_list(form.payload(), list_id))

    def add_to_list(self, list_id: int | None, exercise_id: int | None) -> int:
        if not list_id or not exercise_id:
            raise AppError(t("exercises.error.select_list_and_exercise"))
        self.exercise_service.add_exercise_to_training_list(list_id, exercise_id)
        return int(list_id)

    def remove_from_list(self, list_id: int | None, exercise_id: int | None) -> int:
        if not list_id or not exercise_id:
            raise AppError(t("exercises.error.select_list_item"))
        self.exercise_service.remove_exercise_from_training_list(list_id, exercise_id)
        return int(list_id)
