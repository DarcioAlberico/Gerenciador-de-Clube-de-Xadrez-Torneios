"""Clube, níveis e responsáveis — dado puro (B-6): campos, colunas, linhas e filtros.

Sem Tk, sem banco. O painel do clube mostrava dinheiro como ``1500.00``
(sem "R$", ponto decimal); agora passa por ``format_brl``.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.domain.numbers import format_brl

from ...i18n import t

DEFAULT_KIND = "club"
DASHBOARD_LINES = 4
GUARDIAN_SEARCH_KEYS: tuple[str, ...] = ("name", "phone", "email", "document")


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def yes_no(valor: Any) -> str:
    return t("club.yes") if valor else t("club.no")


# ---- Unidades e turmas ----------------------------------------------------- #


def club_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("name", t("club.field.name")),
        ("city", t("club.field.city")),
        ("address", t("club.field.address")),
        ("phone", t("club.field.phone")),
        ("email", t("club.field.email")),
        ("notes", t("club.field.notes")),
    )


def class_fields() -> tuple[tuple[str, str, int, int, int], ...]:
    """Campos da turma: chave, rótulo, largura, linha e coluna (grade de três colunas)."""
    return (
        ("name", t("club.class.field.name"), 160, 0, 0),
        ("teacher", t("club.class.field.teacher"), 150, 0, 1),
        ("weekday", t("club.class.field.weekday"), 90, 0, 2),
        ("time", t("club.class.field.time"), 90, 2, 0),
        ("location", t("club.class.field.location"), 130, 2, 1),
    )


def club_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.column.id"), 55),
        ("name", t("club.column.name"), 240),
        ("kind", t("club.column.kind"), 90),
        ("active", t("club.column.active"), 70),
        ("members", t("club.column.members"), 75),
        ("classes", t("club.column.classes"), 70),
        ("city", t("club.column.city"), 130),
    )


def class_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.class.column.id"), 55),
        ("name", t("club.class.column.name"), 180),
        ("teacher", t("club.class.column.teacher"), 160),
        ("weekday", t("club.class.column.weekday"), 90),
        ("time", t("club.class.column.time"), 90),
        ("members", t("club.class.column.members"), 70),
        ("active", t("club.class.column.active"), 70),
    )


def club_row(club: Mapping[str, Any], kind_labels: Mapping[str, str]) -> tuple[Any, ...]:
    tipo = _texto(club.get("kind") or DEFAULT_KIND)
    return (
        club["id"],
        club.get("name") or "",
        kind_labels.get(tipo, tipo),
        yes_no(club.get("active")),
        club.get("members_count") or 0,
        club.get("active_classes_count") or 0,
        club.get("city") or "",
    )


def class_row(item: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        item["id"],
        item.get("name") or "",
        item.get("teacher") or "",
        item.get("weekday") or "",
        item.get("time") or "",
        item.get("active_members_count") or 0,
        yes_no(item.get("active")),
    )


# ---- Painel do clube ------------------------------------------------------- #


def summary_cards(dashboard: Mapping[str, Any]) -> tuple[tuple[str, Any], ...]:
    resumo = dashboard.get("summary") or {}
    return (
        (t("club.card.active_clubs"), resumo.get("active_clubs", 0)),
        (t("club.card.active_classes"), resumo.get("active_classes", 0)),
        (t("club.card.active_members"), resumo.get("active_members", 0)),
        (t("club.card.members"), resumo.get("total_members", 0)),
        (t("club.card.tournaments"), resumo.get("total_tournaments", 0)),
        (t("club.card.upcoming_events"), len(dashboard.get("upcoming_events") or [])),
        (t("club.card.backups"), dashboard.get("backups_count", 0)),
    )


def dashboard_columns(dashboard: Mapping[str, Any]) -> tuple[tuple[str, list[str]], ...]:
    """As quatro colunas do painel: título e até ``DASHBOARD_LINES`` linhas (vazio = "Sem registros")."""
    financeiro = dashboard.get("finance_summary") or {}
    colunas = (
        (
            t("club.dashboard.events"),
            [
                f"{evento.get('event_date') or t('club.dashboard.no_date')} - {evento.get('title', '')}"
                for evento in dashboard.get("upcoming_events") or []
            ],
        ),
        (
            t("club.dashboard.finance"),
            [
                t("club.dashboard.paid", amount=format_brl(financeiro.get("paid_amount"))),
                t("club.dashboard.pending", amount=format_brl(financeiro.get("pending_amount"))),
                t("club.dashboard.late", amount=format_brl(financeiro.get("late_amount"))),
            ],
        ),
        (
            t("club.dashboard.ranking"),
            [
                f"{item.get('position')}. {item.get('name')} ({item.get('rating')})"
                for item in dashboard.get("ranking_leaders") or []
            ],
        ),
        (
            t("club.dashboard.tournaments"),
            [f"{item.get('name')} - {item.get('status')}" for item in dashboard.get("recent_tournaments") or []],
        ),
    )
    return tuple(
        (titulo, (linhas or [t("club.dashboard.empty")])[:DASHBOARD_LINES]) for titulo, linhas in colunas
    )


# ---- Níveis ---------------------------------------------------------------- #


def level_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.level.column.id"), 55),
        ("order", t("club.level.column.order"), 70),
        ("name", t("club.level.column.name"), 180),
        ("description", t("club.level.column.description"), 420),
        ("members", t("club.level.column.members"), 75),
        ("active", t("club.level.column.active"), 70),
    )


def level_row(level: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        level["id"],
        level.get("display_order") if level.get("display_order") is not None else "",
        level.get("name") or "",
        level.get("description") or "",
        level.get("members_count") or 0,
        yes_no(level.get("active")),
    )


@dataclass(frozen=True)
class LevelForm:
    name: str = ""
    display_order: str = ""
    description: str = ""
    active: bool = True

    def payload(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "display_order": self.display_order,
            "description": self.description,
            "active": 1 if self.active else 0,
        }


# ---- Responsáveis ---------------------------------------------------------- #


ALL, ACTIVE, INACTIVE = "all", "active", "inactive"


def guardian_fields() -> tuple[tuple[str, str], ...]:
    return (
        ("name", t("club.guardian.field.name")),
        ("phone", t("club.guardian.field.phone")),
        ("email", t("club.guardian.field.email")),
        ("document", t("club.guardian.field.document")),
        ("address", t("club.guardian.field.address")),
        ("notes", t("club.guardian.field.notes")),
    )


def guardian_filter_labels() -> dict[str, str]:
    return {
        ALL: t("club.guardian.filter.all"),
        ACTIVE: t("club.guardian.filter.active"),
        INACTIVE: t("club.guardian.filter.inactive"),
    }


def guardian_filter_key(label: str) -> str:
    return next((chave for chave, rotulo in guardian_filter_labels().items() if rotulo == label), ALL)


def guardian_matches(guardian: Mapping[str, Any], query: str, scope: str) -> bool:
    if scope == ACTIVE and not guardian.get("active"):
        return False
    if scope == INACTIVE and guardian.get("active"):
        return False
    alvo = query.strip().casefold()
    if not alvo:
        return True
    return alvo in " ".join(_texto(guardian.get(chave)) for chave in GUARDIAN_SEARCH_KEYS).casefold()


def guardian_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.guardian.column.id"), 55),
        ("name", t("club.guardian.column.name"), 260),
        ("phone", t("club.guardian.column.phone"), 130),
        ("email", t("club.guardian.column.email"), 220),
        ("members", t("club.guardian.column.members"), 80),
        ("active", t("club.guardian.column.active"), 70),
    )


def linked_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.link.column.id"), 55),
        ("member", t("club.link.column.member"), 210),
        ("relationship", t("club.link.column.relationship"), 110),
        ("primary", t("club.link.column.primary"), 75),
        ("emergency", t("club.link.column.emergency"), 75),
        ("phone", t("club.link.column.phone"), 120),
        ("club", t("club.link.column.club"), 150),
        ("class", t("club.link.column.class"), 120),
        ("status", t("club.link.column.status"), 80),
    )


def minor_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("club.minor.column.id"), 55),
        ("name", t("club.minor.column.name"), 220),
        ("birth_date", t("club.minor.column.birth_date"), 105),
        ("phone", t("club.minor.column.phone"), 120),
        ("club", t("club.minor.column.club"), 170),
        ("class", t("club.minor.column.class"), 140),
    )


def guardian_row(guardian: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        guardian["id"],
        guardian.get("name") or "",
        guardian.get("phone") or "",
        guardian.get("email") or "",
        guardian.get("members_count") or 0,
        yes_no(guardian.get("active")),
    )


def linked_row(item: Mapping[str, Any], status_labels: Mapping[str, str]) -> tuple[Any, ...]:
    status = _texto(item.get("member_status"))
    return (
        item["member_id"],
        item.get("member_name") or "",
        item.get("relationship") or "",
        yes_no(item.get("primary_contact")),
        yes_no(item.get("emergency_contact")),
        item.get("member_phone") or "",
        item.get("club_name") or "",
        item.get("active_class_name") or "",
        status_labels.get(status, status),
    )


def minor_row(member: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        member["id"],
        member.get("name") or "",
        member.get("birth_date") or "",
        member.get("phone") or "",
        member.get("club_name") or "",
        member.get("active_class_name") or "",
    )


def member_option_label(member_id: Any, display_name: str, club_name: Any) -> str:
    """"12 - Ana Silva (Clube X)"; sem clube, sem o "()" vazio que aparecia antes."""
    clube = _texto(club_name).strip()
    return f"{member_id} - {display_name} ({clube})" if clube else f"{member_id} - {display_name}"


@dataclass(frozen=True)
class LinkForm:
    guardian_id: int | None = None
    member_id: int | None = None
    relationship: str = ""
    primary_contact: bool = False
    emergency_contact: bool = False
    notes: str = ""

    def payload(self) -> dict[str, Any]:
        return {
            "guardian_id": self.guardian_id,
            "member_id": self.member_id,
            "relationship": self.relationship,
            "primary_contact": 1 if self.primary_contact else 0,
            "emergency_contact": 1 if self.emergency_contact else 0,
            "notes": self.notes,
        }
