"""Domínio Torneio na camada de UI.

Pacote criado pela B-6 seguindo o molde do piloto de Árbitros (F1.5). A lista de
torneios veio primeiro:

- [`state.py`](state.py) — dado puro: regras do formulário e forma da linha;
- [`controller.py`](controller.py) — decide e fala com os serviços, sem Tk;
- [`view.py`](view.py) — monta widgets e faz a ponte.

As outras telas do domínio, que esperavam em ``pages.py``, vieram depois, uma
por módulo, cada uma com a parte pura separada (``*_state.py``, sem Tk):

- [`central.py`](central.py) — Central do torneio;
- [`teams/`](teams/) — Equipes: cadastro, escalação e troca de TPN;
- [`referees.py`](referees.py) — Equipe de Arbitragem do torneio;
- [`time_control.py`](time_control.py) — menu de ritmo e construtor "Personalizado...".

O import externo continua o mesmo (`from .screens.tournaments import
TournamentPagesMixin`): quem consome não precisou saber da mudança.
"""
from __future__ import annotations

from ..tournament_players import TournamentPlayersMixin
from ..tournament_settings_ui import TournamentSettingsMixin
from .central import TournamentCentralMixin
from .referees import TournamentRefereesMixin
from .teams import TeamsMixin
from .time_control import TimeControlMixin
from .view import TournamentListMixin, TournamentListView

__all__ = ["TournamentOtherPagesMixin", "TournamentPagesMixin", "TournamentListView"]


class TournamentOtherPagesMixin(
    TournamentCentralMixin,
    TeamsMixin,
    TournamentRefereesMixin,
    TimeControlMixin,
):
    """As telas que viviam em ``pages.py``, agora compostas."""


class TournamentPagesMixin(
    TournamentListMixin,
    TournamentOtherPagesMixin,
    TournamentPlayersMixin,
    TournamentSettingsMixin,
):
    """Mesma fachada de antes — agora composta em vez de escrita num arquivo só."""
