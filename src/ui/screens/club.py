"""Fachada de compatibilidade (B-6): as telas do clube saíram deste arquivo.

Moram em [`club_pages/`](club_pages/__init__.py) (unidades e turmas, níveis,
responsáveis); a de membros, em [`members/`](members/__init__.py).
``screens/__init__`` continua importando ``ClubPagesMixin`` daqui.
"""
from __future__ import annotations

from .club_members_ui import ClubMembersMixin
from .club_pages import GuardiansMixin, LevelsMixin, UnitsMixin


class ClubPagesMixin(ClubMembersMixin, UnitsMixin, LevelsMixin, GuardiansMixin):
    """Telas do clube: membros, unidades e turmas, níveis e responsáveis."""
