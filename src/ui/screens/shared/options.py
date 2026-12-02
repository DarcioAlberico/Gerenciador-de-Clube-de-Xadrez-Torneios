"""Menus de escolha com id por trás do rótulo (B-6). Sem Tk.

Cada tela repetia o mesmo laço "monta rótulo → guarda id → escolhe o
selecionado" para clube, turma, nível e lista; o laço é ``OptionMenuState``.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass
class OptionMenuState:
    """Um menu de escolha que guarda o id por trás de cada rótulo.

    ``none_label`` é a opção "sem X" (vale ``None``); sem ela o menu precisa de
    ao menos um item — e, se a lista vier vazia, mostra ``fallback``.
    """

    none_label: str | None = None
    fallback: tuple[str, int] | None = None
    ids: dict[str, int | None] = field(default_factory=dict)

    def load(self, items: Iterable[Mapping[str, Any]], label: Callable[[Mapping[str, Any]], str]) -> list[str]:
        self.ids = {}
        if self.none_label is not None:
            self.ids[self.none_label] = None
        for item in items:
            self.ids[label(item)] = int(item["id"])
        if not self.ids and self.fallback is not None:
            self.ids[self.fallback[0]] = self.fallback[1]
        return list(self.ids)

    def label_for(self, selected_id: Any) -> str:
        """O rótulo do id escolhido; se ele não está no menu, o primeiro item."""
        alvo = None if selected_id in (None, "") else int(selected_id)
        for rotulo, item_id in self.ids.items():
            if item_id == alvo:
                return rotulo
        return next(iter(self.ids), "")

    def id_for(self, label: str) -> int | None:
        return self.ids.get(label)


def id_name_label(item: Mapping[str, Any]) -> str:
    return f"{item['id']} - {item['name']}"


def club_label(club: Mapping[str, Any], kind_labels: Mapping[str, str]) -> str:
    kind = str(club.get("kind") or "club")
    return f"{club['id']} - {club['name']} ({kind_labels.get(kind, kind)})"
