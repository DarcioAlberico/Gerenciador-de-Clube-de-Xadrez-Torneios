"""Filtros de período das telas do clube."""
from __future__ import annotations

from typing import Any


def add_date_filter(host: Any, row: Any, label: str) -> Any:
    """Data do período na faixa de filtros, com ``label`` no campo vazio.

    É o mesmo campo dos formulários: aceita dd/mm/aaaa, entrega ISO, e a data
    ainda incompleta vale como sem filtro. Num campo de texto livre a tela de
    aulas comparava "01/12/2026" com ISO e a financeira abria um erro a cada
    pausa na digitação.
    """
    entry = host._make_date_entry(row.frame, width=17)
    entry.configure(placeholder_text=label)
    return row.add(entry, width=120)
