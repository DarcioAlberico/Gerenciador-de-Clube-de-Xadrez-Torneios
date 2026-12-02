"""Exercícios e listas de treino (B-6): banco de posições e listas por turma.

- [`state.py`](state.py) — dado puro: campos, colunas, linhas, filtros, formulários;
- [`controller.py`](controller.py) — lê o banco e fala com o serviço de exercícios, sem Tk;
- [`view.py`](view.py) — a tela.
"""
from __future__ import annotations

from .view import ExercisesMixin, ExercisesView

__all__ = ["ExercisesMixin", "ExercisesView"]
