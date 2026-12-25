"""Quem aparece quando se busca no ranking interno (puro)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

SEARCH_FIELDS = (
    "name", "club_name", "class_name", "category", "age_category", "rating_category", "prize_tags",
)


def matches_ranking_search(item: Mapping[str, Any], query: str) -> bool:
    """A linha tem ``query`` em algum campo de texto, sem diferenciar maiúsculas; vazio aceita todas."""
    texto = " ".join(str(item.get(campo) or "") for campo in SEARCH_FIELDS)
    return query.strip().casefold() in texto.casefold()
