"""Clube (B-6): unidades e turmas, níveis de aprendizagem e responsáveis.

O nome não é ``club/`` porque ``club.py`` continua existindo como fachada
(``screens/__init__`` e o app importam ``ClubPagesMixin`` de lá).

- [`state.py`](state.py) — dado puro: campos, colunas, linhas, painel, filtros;
- [`controller.py`](controller.py) — banco e serviços, sem Tk;
- [`units.py`](units.py) — clubes, escolas e turmas, com o painel do clube;
- [`levels.py`](levels.py) — níveis de aprendizagem;
- [`guardians.py`](guardians.py) — responsáveis e vínculos com alunos.
"""
from __future__ import annotations

from .guardians import GuardiansMixin
from .levels import LevelsMixin
from .units import UnitsMixin

__all__ = ["GuardiansMixin", "LevelsMixin", "UnitsMixin"]
