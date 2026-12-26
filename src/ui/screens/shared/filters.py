"""Filtros de período das telas do clube."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from ...support import DATE_CHANGED

WIDTH = 120


def add_date_filter(host: Any, row: Any, label: str) -> Any:
    """Data do período na faixa de filtros, com ``label`` no campo vazio.

    É o mesmo campo dos formulários: aceita dd/mm/aaaa, entrega ISO, e a data
    ainda incompleta vale como sem filtro. Num campo de texto livre a tela de
    aulas comparava "01/12/2026" com ISO e a financeira abria um erro a cada
    pausa na digitação.
    """
    entry = _date_entry(host, row.frame)
    entry.configure(placeholder_text=label)
    return row.add(entry, width=WIDTH)


def add_labeled_date_filter(host: Any, row: Any, label: str) -> Any:
    """O mesmo campo, com ``label`` por cima, para a faixa de campos rotulados."""
    return row.add_field(label, lambda parent: _date_entry(host, parent), width=WIDTH)


def on_period_change(entries: Iterable[Any], reload: Callable[[], None]) -> None:
    """Refiltra quando uma das datas muda, digitada ou escolhida no calendário.

    Sem espera: o aviso só sai com a data completa ou apagada, não a cada tecla.
    """
    for entry in entries:
        entry.bind(DATE_CHANGED, lambda _event: reload(), add="+")


def _date_entry(host: Any, parent: Any) -> Any:
    return host._make_date_entry(parent, width=17)
