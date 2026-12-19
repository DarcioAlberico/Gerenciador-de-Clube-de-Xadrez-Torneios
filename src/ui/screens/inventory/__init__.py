"""Inventário (B-6): materiais, empréstimos e manutenções do clube ou escola.

- [`state.py`](state.py) — dado puro: campos, colunas, linhas, resumo, formulários;
- [`controller.py`](controller.py) — lê o banco e fala com o ``InventoryService``, sem Tk;
- [`view.py`](view.py) — a tela;
- [`details.py`](details.py) — empréstimo e manutenção do item selecionado.
"""
from __future__ import annotations

from .view import InventoryMixin, InventoryView

__all__ = ["InventoryMixin", "InventoryView"]
