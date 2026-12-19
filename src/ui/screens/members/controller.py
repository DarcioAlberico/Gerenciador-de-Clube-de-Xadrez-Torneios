"""Membros — controlador (B-6): lê o banco e fala com os serviços. Sem Tk.

Quem pergunta "tem certeza?", escolhe arquivo e mostra mensagem é a view.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.services.constants import AppError, INVENTORY_LOAN_STATUSES

from ...i18n import t
from .state import MemberFilters, MemberForm, categories, history_row, member_matches


class MembersController:
    def __init__(self, host: Any) -> None:
        self.db = host.db
        self.member_service = host.member_service
        self.finance_service = host.finance_service
        self.internal_rating_service = host.internal_rating_service
        self.export_service = host.export_service
        self.import_service = host.import_service

    # ---- Exigência -------------------------------------------------------- #

    @staticmethod
    def require_member(member_id: int | None) -> int:
        if not member_id:
            raise AppError(t("members.error.select_member"))
        return int(member_id)

    # ---- Menus e lista ---------------------------------------------------- #

    def clubs(self) -> list[dict[str, Any]]:
        return list(self.db.list_clubs(active_only=True))

    def club(self, club_id: int) -> dict[str, Any] | None:
        return self.db.get_club(club_id)

    def classes(self, club_id: int | None) -> list[dict[str, Any]]:
        """Turmas do clube; ``None`` traz as de todos os clubes (o filtro "Todos clubes")."""
        return list(self.db.list_classes(club_id=club_id, active_only=True))

    def levels(self) -> list[dict[str, Any]]:
        return list(self.db.list_learning_levels(active_only=True))

    def level(self, level_id: int) -> dict[str, Any] | None:
        return self.db.get_learning_level(level_id)

    def members(self, filtros: MemberFilters) -> list[dict[str, Any]]:
        return [m for m in self.db.list_members(active_only=False) if member_matches(m, filtros)]

    def categories(self) -> list[str]:
        return categories(self.db.list_members(active_only=False))

    def member(self, member_id: int) -> dict[str, Any] | None:
        return self.db.get_member(member_id)

    def class_info(self, class_id: int) -> dict[str, Any] | None:
        return self.db.get_class(class_id)

    def financial_status(self, member_id: int) -> dict[str, Any]:
        return dict(self.finance_service.member_financial_status(member_id))

    # ---- Cadastro --------------------------------------------------------- #

    def create(self, form: MemberForm) -> int:
        return int(self.member_service.create_member(form.payload()))

    def update(self, member_id: int | None, form: MemberForm) -> int:
        alvo = self.require_member(member_id)
        self.member_service.update_member(alvo, form.payload())
        return alvo

    def toggle(self, member_id: int | None) -> None:
        self.member_service.toggle_member_status(self.require_member(member_id))

    def deactivate(self, member_id: int | None, reason: str, date: str, notes: str) -> None:
        self.member_service.deactivate_member(
            self.require_member(member_id), reason=reason.strip(), date=date.strip(), notes=notes.strip()
        )

    # ---- Histórico -------------------------------------------------------- #

    def history(self, member_id: int | None) -> list[tuple[int, tuple[Any, ...]]]:
        """(torneio, linha) de cada torneio do membro."""
        if not member_id:
            return []
        return [
            (int(item["tournament_id"]), history_row(item))
            for item in self.member_service.tournament_history(member_id)
        ]

    def tournament_results(self, member_id: int, tournament_id: int) -> list[dict[str, Any]]:
        return list(self.member_service.tournament_results(member_id, tournament_id))

    def rating_history(self, member_id: int | None) -> list[dict[str, Any]]:
        return list(self.internal_rating_service.member_rating_history(self.require_member(member_id)))

    # ---- Frequência, títulos, patrimônio ---------------------------------- #

    def presences(self, member_id: int | None) -> list[tuple[Any, ...]]:
        if not member_id:
            return []
        return [(p["id"], p.get("presence_date") or "", p.get("event_type") or "")
                for p in self.member_service.list_presences(member_id)]

    def add_presence(self, member_id: int | None, date: str, event: str) -> None:
        alvo = self.require_member(member_id)
        if not date.strip() or not event.strip():
            raise AppError(t("members.presence.error.required"))
        self.member_service.register_presence(alvo, date.strip(), event.strip())

    def remove_presence(self, presence_id: int) -> None:
        self.member_service.remove_presence(presence_id)

    def titles(self, member_id: int | None) -> list[tuple[Any, ...]]:
        if not member_id:
            return []
        return [(item["id"], item.get("title_name") or "", item.get("date_earned") or "")
                for item in self.member_service.list_titles(member_id)]

    def add_title(self, member_id: int | None, name: str, date: str, issuer: str) -> None:
        alvo = self.require_member(member_id)
        if not name.strip():
            raise AppError(t("members.title.error.required"))
        self.member_service.add_title(alvo, name.strip(), date.strip(), issuer.strip())

    def remove_title(self, title_id: int) -> None:
        self.member_service.remove_title(title_id)

    def loans(self, member_id: int | None) -> list[tuple[Any, ...]]:
        if not member_id:
            return []
        return [
            (
                loan["id"],
                loan.get("item_name") or "",
                loan.get("quantity") or 0,
                loan.get("loan_date") or "",
                loan.get("due_date") or "",
                INVENTORY_LOAN_STATUSES.get(str(loan.get("status")), str(loan.get("status") or "")),
            )
            for loan in self.db.list_inventory_loans(member_id=member_id)
        ]

    # ---- Arquivos (rodam fora da thread da UI) ---------------------------- #

    def export_evolution(self, member_id: int, path: Path) -> Any:
        return self.export_service.export_member_evolution(member_id, path)

    def export_template(self, path: Path) -> Any:
        return self.export_service.export_member_import_template(path)

    def import_members(self, file_path: str) -> dict[str, Any]:
        return dict(self.import_service.import_members(file_path))
