"""Aulas e presenças — controlador (B-6): lê o banco e fala com o ``TrainingService``. Sem Tk.

Quem pergunta e quem mostra erro é a view; aqui só se responde e executa.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from src.services.constants import AppError

from ...i18n import t
from .state import session_matches, session_row


class TrainingController:
    def __init__(self, db: Any, training_service: Any) -> None:
        self.db = db
        self.training_service = training_service

    # ---- Menus ------------------------------------------------------------ #

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=True))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def class_info(self, class_id: int) -> dict[str, Any] | None:
        return self.db.get_class(class_id)

    def level(self, level_id: int) -> dict[str, Any] | None:
        return self.db.get_learning_level(level_id)

    def training_list(self, list_id: int) -> dict[str, Any] | None:
        return self.db.get_training_list(list_id)

    def classes(self, club_id: int | None) -> list[dict[str, Any]]:
        if not club_id:
            return []
        return list(self.db.list_classes(club_id=club_id, active_only=True))

    def levels(self) -> list[dict[str, Any]]:
        return list(self.db.list_learning_levels(active_only=True))

    def training_lists(self, club_id: int | None, class_id: int | None) -> list[dict[str, Any]]:
        return list(self.db.list_training_lists(club_id=club_id, class_id=class_id, include_archived=False))

    # ---- Aulas ------------------------------------------------------------ #

    def session_rows(self, query: str = "", start_date: str = "", end_date: str = "") -> list[tuple[Any, ...]]:
        sessoes = self.db.list_training_sessions(start_date=start_date.strip(), end_date=end_date.strip())
        return [session_row(sessao) for sessao in sessoes if session_matches(sessao, query)]

    def session(self, session_id: int) -> dict[str, Any] | None:
        return self.db.get_training_session(session_id)

    def save_session(self, payload: dict[str, Any], session_id: int | None) -> int:
        return int(self.training_service.save_session(payload, session_id))

    # ---- Chamada ---------------------------------------------------------- #

    def attendance(self, session_id: int | None) -> list[dict[str, Any]]:
        if not session_id:
            return []
        return list(self.db.list_session_members_for_attendance(session_id))

    def mark_attendance(self, session_id: int | None, member_id: int | None, status: str, notes: str) -> int:
        if not session_id or not member_id:
            raise AppError(t("training.error.select_session_and_member"))
        self.training_service.record_attendance(
            session_id, [{"member_id": member_id, "status": status, "notes": notes}]
        )
        return session_id

    def mark_all_present(self, session_id: int | None, member_ids: Iterable[int]) -> int:
        if not session_id:
            raise AppError(t("training.error.select_session"))
        linhas = [{"member_id": member_id, "status": "present"} for member_id in member_ids]
        if not linhas:
            raise AppError(t("training.error.no_members"))
        self.training_service.record_attendance(session_id, linhas)
        return session_id
