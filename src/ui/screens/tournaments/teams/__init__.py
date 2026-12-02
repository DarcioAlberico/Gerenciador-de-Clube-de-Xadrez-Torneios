"""Equipes do torneio por equipes (B-6): cadastro, escalação e troca de TPN.

- [`state.py`](state.py) — dado puro: formulários, linhas, jogadores disponíveis;
- [`controller.py`](controller.py) — lê o banco e fala com o ``TeamService``, sem Tk;
- [`view.py`](view.py) — a tela;
- [`tpn.py`](tpn.py) — o diálogo de troca de TPN (EQ-01.5).
"""
from __future__ import annotations

from .view import TeamsMixin, TeamsView

__all__ = ["TeamsMixin", "TeamsView"]
