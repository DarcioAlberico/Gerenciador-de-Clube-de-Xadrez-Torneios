"""Aulas e presenças (B-6): cadastro de aula/treino e chamada por turma ou clube.

- [`state.py`](state.py) — dado puro: campos, colunas, linhas, busca e menus;
- [`controller.py`](controller.py) — lê o banco e fala com o ``TrainingService``, sem Tk;
- [`view.py`](view.py) — a tela.
"""
from __future__ import annotations

from .view import TrainingMixin, TrainingView

__all__ = ["TrainingMixin", "TrainingView"]
