"""Árbitros do torneio — dado puro (B-6): o cadastro rápido e as opções do vínculo.

Sem Tk. Papéis e categorias **são dado**: o papel escolhido é gravado como está
(``assign_tournament_referee(..., role)``) e a categoria também, então ficam
fora do catálogo de tradução — traduzir mudaria o que vai para o banco.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from ...i18n import t

ROLES: tuple[str, ...] = ("Árbitro Principal", "Árbitro Auxiliar", "Diretor")
ROLE_FOR_EXISTING = ROLES[0]  # o vínculo de um árbitro já cadastrado começa como principal
ROLE_FOR_NEW = ROLES[1]  # o recém-cadastrado entra como auxiliar
CATEGORIES: tuple[str, ...] = ("AN", "AR", "AF", "AI", "Outro")
DEFAULT_CATEGORY = CATEGORIES[0]


def registration_fields() -> tuple[tuple[str, str], ...]:
    """Campos de texto do cadastro, na ordem da tela: chave e rótulo."""
    return (
        ("name", t("tournament_referees.field.name")),
        ("fide_id", t("tournament_referees.field.fide_id")),
        ("cbx_id", t("tournament_referees.field.cbx_id")),
        ("federation_id", t("tournament_referees.field.federation_id")),
        ("phone", t("tournament_referees.field.phone")),
        ("email", t("tournament_referees.field.email")),
        ("notes", t("tournament_referees.field.notes")),
    )


@dataclass(frozen=True)
class RefereeRegistration:
    """O cadastro de um árbitro novo, já com o papel dele no torneio."""

    name: str = ""
    fide_id: str = ""
    cbx_id: str = ""
    federation_id: str = ""
    phone: str = ""
    email: str = ""
    notes: str = ""
    category: str = DEFAULT_CATEGORY
    role: str = ROLE_FOR_NEW

    def validation_error(self) -> str | None:
        if not self.name.strip():
            return t("tournament_referees.error.name_required")
        return None

    def payload(self) -> dict[str, Any]:
        """O que vai para ``RefereeService.create_referee`` (o papel vai no vínculo)."""
        return {
            "name": self.name.strip(),
            "phone": self.phone.strip(),
            "email": self.email.strip(),
            "federation_id": self.federation_id.strip(),
            "fide_id": self.fide_id.strip(),
            "cbx_id": self.cbx_id.strip(),
            "category": self.category,
            "active": 1,
            "notes": self.notes.strip(),
        }


def referee_options(referees: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Rótulo "Nome (Categoria)" → id dos árbitros ativos."""
    return {f"{r['name']} ({r['category']})": int(r["id"]) for r in referees}


def assigned_rows(assigned: Iterable[Mapping[str, Any]]) -> list[tuple[Any, ...]]:
    """Linhas da tabela de vinculados: id do árbitro, nome, papel e categoria."""
    return [(r["referee_id"], r["name"], r["role"], r["category"]) for r in assigned]
