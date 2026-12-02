"""Clube, níveis e responsáveis — controlador (B-6): banco e serviços, sem Tk."""
from __future__ import annotations

from typing import Any

from src.services.constants import AppError

from ...i18n import t
from .state import LevelForm, LinkForm, guardian_matches


class ClubPagesController:
    def __init__(self, host: Any) -> None:
        self.db = host.db
        self.club_service = host.club_service
        self.dashboard_service = host.dashboard_service
        self.learning_level_service = host.learning_level_service
        self.guardian_service = host.guardian_service

    # ---- Unidades e turmas ------------------------------------------------ #

    def dashboard(self) -> dict[str, Any]:
        return dict(self.dashboard_service.overview())

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=False))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def classes(self, club_id: int | None) -> list[dict[str, Any]]:
        if not club_id:
            return []
        return list(self.db.list_classes(club_id=club_id, active_only=False))

    def class_info(self, class_id: int) -> dict[str, Any] | None:
        return self.db.get_class(class_id)

    def save_club(self, payload: dict[str, Any], club_id: int | None) -> int:
        return int(self.club_service.save_profile(payload, club_id))

    def save_class(self, club_id: int | None, payload: dict[str, Any], class_id: int | None) -> None:
        if not club_id:
            raise AppError(t("club.error.select_club_for_class"))
        self.club_service.save_class({**payload, "club_id": club_id}, class_id)

    # ---- Níveis ----------------------------------------------------------- #

    def levels(self) -> list[dict[str, Any]]:
        return list(self.db.list_learning_levels(active_only=False))

    def level(self, level_id: int) -> dict[str, Any] | None:
        return self.db.get_learning_level(level_id)

    def save_level(self, form: LevelForm, level_id: int | None) -> None:
        if level_id:
            self.learning_level_service.update_level(level_id, form.payload())
        else:
            self.learning_level_service.create_level(form.payload())

    def toggle_level(self, level_id: int | None) -> None:
        if not level_id:
            raise AppError(t("club.error.select_level"))
        self.learning_level_service.toggle_level_active(level_id)

    # ---- Responsáveis ----------------------------------------------------- #

    @staticmethod
    def require_guardian(guardian_id: int | None) -> int:
        if not guardian_id:
            raise AppError(t("club.error.select_guardian"))
        return int(guardian_id)

    def members(self) -> list[dict[str, Any]]:
        return list(self.db.list_members(active_only=False))

    def guardians(self, query: str, scope: str) -> list[dict[str, Any]]:
        return [g for g in self.db.list_guardians(active_only=False) if guardian_matches(g, query, scope)]

    def guardian(self, guardian_id: int) -> dict[str, Any] | None:
        return self.db.get_guardian(guardian_id)

    def linked_members(self, guardian_id: int | None) -> list[dict[str, Any]]:
        if not guardian_id:
            return []
        return list(self.db.list_guardian_members(guardian_id))

    def minors_without_guardian(self) -> list[dict[str, Any]]:
        return list(self.guardian_service.minor_members_without_guardians())

    def create_guardian(self, payload: dict[str, Any]) -> int:
        return int(self.guardian_service.create_guardian(payload))

    def update_guardian(self, guardian_id: int | None, payload: dict[str, Any]) -> int:
        alvo = self.require_guardian(guardian_id)
        self.guardian_service.update_guardian(alvo, payload)
        return alvo

    def toggle_guardian(self, guardian_id: int | None) -> None:
        alvo = self.require_guardian(guardian_id)
        self.guardian_service.toggle_guardian_active(alvo)

    def link(self, form: LinkForm) -> None:
        self.require_guardian(form.guardian_id)
        if not form.member_id:
            raise AppError(t("club.error.select_member"))
        self.guardian_service.link_guardian_to_member(form.payload())

    def unlink(self, guardian_id: int | None, member_id: int | None) -> None:
        if not guardian_id or not member_id:
            raise AppError(t("club.error.select_link"))
        self.guardian_service.unlink_guardian_from_member(member_id, guardian_id)
