"""Fachada de compatibilidade (B-6): exercícios e inventário saíram deste arquivo.

As telas agora moram em [`exercises/`](exercises/__init__.py) e
[`inventory/`](inventory/__init__.py), cada uma com estado, controlador e view.
``admin.py`` continua compondo ``ExercisesInventoryMixin``.
"""
from __future__ import annotations

from .exercises import ExercisesMixin
from .inventory import InventoryMixin


class ExercisesInventoryMixin(ExercisesMixin, InventoryMixin):
    """Sub-mixin de Admin: exercícios e listas + inventário."""
