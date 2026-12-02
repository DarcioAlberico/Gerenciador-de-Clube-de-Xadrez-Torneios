"""Configuração do torneio (B-6): dados, regras, premiação, agenda e permissões.

- [`state.py`](state.py) — dado puro: campos por aba, rótulos e validação, sem Tk;
- [`controller.py`](controller.py) — lê o banco e fala com o ``TournamentService``, sem Tk;
- [`view.py`](view.py) — a tela, o rodapé e o que o app expõe (``_settings_tab``...);
- [`general.py`](general.py) — "Dados gerais" e "Dados oficiais";
- [`rules.py`](rules.py) — "Regras e desempates";
- [`prizes_schedule.py`](prizes_schedule.py) — "Premiação" e "Classificação e agenda".
"""
from __future__ import annotations

from .view import TournamentSettingsMixin, TournamentSettingsView

__all__ = ["TournamentSettingsMixin", "TournamentSettingsView"]
