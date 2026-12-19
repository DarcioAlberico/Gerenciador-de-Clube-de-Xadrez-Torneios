"""Fachada de compatibilidade (B-6): a configuração do torneio saiu deste arquivo.

Ela agora mora em [`tournament_settings/`](tournament_settings/__init__.py).
``tournaments/__init__.py`` continua compondo ``TournamentSettingsMixin``.
"""
from __future__ import annotations

from .tournament_settings import TournamentSettingsMixin

__all__ = ["TournamentSettingsMixin"]
