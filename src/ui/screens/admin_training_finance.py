"""Fachada de compatibilidade (B-6): treinos e financeiro saíram deste arquivo.

As telas agora moram em [`training/`](training/__init__.py) e
[`finance/`](finance/__init__.py), cada uma com estado, controlador e view.
``admin.py`` continua compondo ``TrainingFinanceMixin``.
"""
from __future__ import annotations

from .finance import FinanceMixin
from .training import TrainingMixin


class TrainingFinanceMixin(TrainingMixin, FinanceMixin):
    """Sub-mixin de Admin: aulas e presenças + financeiro."""
