"""Exercícios e listas de treino — dado puro (B-6): campos, colunas, linhas, filtros e formulários.

Sem Tk, sem banco. Dificuldade e status da lista são rótulos de ``constants``
(o que vai ao banco é a chave); os filtros "Todas"/"Ativos"/"Todos" e o par
"Ativo"/"Inativo" eram texto comparado no código — agora vêm do catálogo e a
volta para o valor é uma função daqui.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.services.constants import EXERCISE_DIFFICULTIES, TRAINING_LIST_STATUSES

from ...i18n import t

DEFAULT_DIFFICULTY = "basic"
DEFAULT_LIST_STATUS = "draft"
DEFAULT_CLUB_ID = 1

LIST_SEARCH_KEYS: tuple[str, ...] = ("name", "description", "club_name", "class_name", "learning_level_name")


def exercise_fields() -> tuple[tuple[str, str], ...]:
    """Campos de texto do exercício, na ordem da tela: chave e rótulo."""
    return (
        ("title", t("exercises.field.title")),
        ("theme", t("exercises.field.theme")),
        ("source", t("exercises.field.source")),
        ("fen", t("exercises.field.fen")),
        ("pgn", t("exercises.field.pgn")),
        ("solution", t("exercises.field.solution")),
        ("objective", t("exercises.field.objective")),
        ("tags", t("exercises.field.tags")),
        ("notes", t("exercises.field.notes")),
    )


def exercise_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("exercises.column.id"), 55),
        ("title", t("exercises.column.title"), 230),
        ("theme", t("exercises.column.theme"), 130),
        ("difficulty", t("exercises.column.difficulty"), 105),
        ("level", t("exercises.column.level"), 120),
        ("active", t("exercises.column.active"), 65),
        ("lists", t("exercises.column.lists"), 60),
        ("attempts", t("exercises.column.attempts"), 60),
    )


def list_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("exercises.list.column.id"), 55),
        ("name", t("exercises.list.column.name"), 190),
        ("club", t("exercises.list.column.club"), 130),
        ("class", t("exercises.list.column.class"), 120),
        ("level", t("exercises.list.column.level"), 110),
        ("date", t("exercises.list.column.date"), 95),
        ("status", t("exercises.list.column.status"), 95),
        ("items", t("exercises.list.column.items"), 55),
        ("attempts", t("exercises.list.column.attempts"), 60),
    )


def item_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("order", t("exercises.item.column.order"), 45),
        ("exercise_id", t("exercises.item.column.exercise_id"), 55),
        ("title", t("exercises.item.column.title"), 240),
        ("theme", t("exercises.item.column.theme"), 140),
        ("difficulty", t("exercises.item.column.difficulty"), 110),
        ("level", t("exercises.item.column.level"), 130),
    )


# ---- Ativo / filtros ------------------------------------------------------- #


def active_labels() -> tuple[str, str]:
    """Rótulos do menu de status do exercício: (ativo, inativo)."""
    return (t("exercises.status.active"), t("exercises.status.inactive"))


def active_label(active: Any) -> str:
    ativo, inativo = active_labels()
    return ativo if active else inativo


def is_active(label: str) -> bool:
    return label == active_labels()[0]


def difficulty_filter_values() -> list[str]:
    return [t("exercises.filter.all_difficulties"), *EXERCISE_DIFFICULTIES.values()]


def difficulty_filter_key(label: str) -> str:
    """Rótulo do filtro → chave de dificuldade; "Todas" (ou desconhecido) → ``""``."""
    for chave, rotulo in EXERCISE_DIFFICULTIES.items():
        if rotulo == label:
            return chave
    return ""


def scope_filter_values() -> list[str]:
    return [t("exercises.filter.active_only"), t("exercises.filter.all")]


def scope_is_active_only(label: str) -> bool:
    return label == t("exercises.filter.active_only")


def yes_no(valor: Any) -> str:
    return t("exercises.yes") if valor else t("exercises.no")


# ---- Linhas ---------------------------------------------------------------- #


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def _difficulty(valor: Any) -> str:
    return EXERCISE_DIFFICULTIES.get(_texto(valor), _texto(valor))


def exercise_row(exercise: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        exercise["id"],
        exercise.get("title") or "",
        exercise.get("theme") or "",
        _difficulty(exercise.get("difficulty")),
        exercise.get("learning_level_name") or "",
        yes_no(exercise.get("active")),
        exercise.get("list_usage_count") or 0,
        exercise.get("attempt_count") or 0,
    )


def list_matches(training_list: Mapping[str, Any], query: str) -> bool:
    alvo = query.strip().casefold()
    if not alvo:
        return True
    return alvo in " ".join(_texto(training_list.get(chave)) for chave in LIST_SEARCH_KEYS).casefold()


def list_row(training_list: Mapping[str, Any]) -> tuple[Any, ...]:
    status = _texto(training_list.get("status"))
    return (
        training_list["id"],
        training_list.get("name") or "",
        training_list.get("club_name") or "",
        training_list.get("class_name") or "",
        training_list.get("learning_level_name") or "",
        training_list.get("target_date") or "",
        TRAINING_LIST_STATUSES.get(status, status),
        training_list.get("exercise_count") or 0,
        training_list.get("attempt_count") or 0,
    )


def item_row(item: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        item.get("position_order") or "",
        item["exercise_id"],
        item.get("title") or "",
        item.get("theme") or "",
        _difficulty(item.get("difficulty")),
        item.get("learning_level_name") or "",
    )


# ---- Formulários ----------------------------------------------------------- #


@dataclass(frozen=True)
class ExerciseForm:
    texts: Mapping[str, str]
    difficulty: str = DEFAULT_DIFFICULTY
    active: bool = True
    club_id: int | None = DEFAULT_CLUB_ID
    learning_level_id: int | None = None

    def payload(self) -> dict[str, Any]:
        """O que vai para ``EducationService.save_exercise`` (o serviço valida)."""
        dados: dict[str, Any] = {chave: self.texts.get(chave, "") for chave, _ in exercise_fields()}
        dados.update(
            difficulty=self.difficulty,
            active=1 if self.active else 0,
            club_id=self.club_id or DEFAULT_CLUB_ID,
            learning_level_id=self.learning_level_id,
        )
        return dados


@dataclass(frozen=True)
class TrainingListForm:
    name: str = ""
    description: str = ""
    target_date: str = ""
    status: str = DEFAULT_LIST_STATUS
    club_id: int | None = DEFAULT_CLUB_ID
    class_id: int | None = None
    learning_level_id: int | None = None

    def payload(self) -> dict[str, Any]:
        """O que vai para ``EducationService.save_training_list``."""
        return {
            "name": self.name,
            "description": self.description,
            "target_date": self.target_date,
            "status": self.status,
            "club_id": self.club_id or DEFAULT_CLUB_ID,
            "class_id": self.class_id,
            "learning_level_id": self.learning_level_id,
        }


@dataclass
class ExercisesState:
    """O que a tela lembra entre um clique e outro."""

    exercise_id: int | None = None
    list_id: int | None = None
