"""Financeiro (B-6): mensalidades e planos, fluxo de caixa e patrocínios.

- [`state.py`](state.py) — dado puro: campos, colunas, linhas, filtros, formulários;
- [`controller.py`](controller.py) — lê o banco e fala com os serviços, sem Tk;
- [`view.py`](view.py) — a tela e as abas;
- [`memberships.py`](memberships.py), [`cashflow.py`](cashflow.py),
  [`sponsors.py`](sponsors.py) — uma aba cada; as duas últimas sobre o molde
  [`records.py`](records.py).
"""
from __future__ import annotations

from .view import FinanceMixin, FinanceView

__all__ = ["FinanceMixin", "FinanceView"]
