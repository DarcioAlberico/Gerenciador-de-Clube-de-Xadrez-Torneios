"""Como cada ajuste do torneio é gravado: uma linha por coluna, num lugar só (puro).

O salvamento tinha três listas paralelas com sessenta colunas, alinhadas à mão;
coluna nova exigia acertar a mesma posição nas três.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from src.domain.numbers import setting_number

from .tournament_defaults import default_pairing_system, default_tiebreak_engine, normalize_initial_color

Reader = Callable[[Any], Any]


def _text(default: str = "") -> Reader:
    """Texto sem espaço nas pontas; vazio ou nulo vale ``default``."""
    return lambda value: str("" if value is None else value).strip() or default


def _integer(default: int = 0) -> Reader:
    return lambda value: int(value or default)


def _number(value: Any) -> float:
    return float(value or 0.0)


def _points(default: float) -> Reader:
    """Pontos de equipe: zero escolhido pelo organizador é zero, só o vazio vale ``default``."""
    return lambda value: setting_number({"value": value}, "value", default)


_READERS: dict[str, Reader] = {
    # Identificação e federação
    "fide_event_id": _text(),
    "organizer": _text(),
    "website": _text(),
    "contact_email": _text(),
    "director": _text(),
    "chief_arbiter": _text(),
    "arbiters": _text(),
    "federation": _text(),
    "state": _text(),
    "categories": _text(),
    "cutoff_date": _text(),
    "comments": _text(),
    "prizes": _text(),
    "category_reference_date": _text(),
    "rating_speed": _text(),
    "rating_regulation": _text(),
    "rating_fee_fide": _number,
    "rating_fee_cbx": _number,
    "rating_fee_lbx": _number,
    # Tipo, permissões e publicação
    "tournament_type": _text("real"),
    "tournament_profile": _text("free"),
    "allow_public_registration": _integer(),
    "allow_player_result_edit": _integer(),
    "allow_dangerous_changes": _integer(),
    "hide_standings": _integer(),
    "hide_color_names": _integer(),
    "show_opponents_in_standings": _integer(),
    "calculate_performance": _integer(),
    "archived": _integer(),
    # Emparceiramento
    "initial_order": _text("rating"),
    "initial_color": normalize_initial_color,
    "pairing_method": _text("swiss"),
    "pairing_system": lambda value: _text(default_pairing_system())(value),
    "accelerated_system": _integer(),
    "acceleration_method": _text("none"),
    "round_robin_double": _integer(),
    "knockout_third_place": _integer(),
    "disable_bye": _integer(),
    "max_requested_byes": _integer(),
    "last_requested_bye_round": _integer(),
    "late_entry_points": _number,
    "late_tolerance_minutes": _integer(),
    # Desempate e premiação
    "tiebreak_engine": lambda value: _text(default_tiebreak_engine())(value),
    "tiebreak_strict": _integer(),
    "tiebreak_sequence": _text(),
    "team_tiebreak_sequence": _text(),
    "prize_policy": _text("best_only"),
    "prize_tax_percent": _number,
    "prize_tie_split": _text("equal"),
    "prize_exclude_withdrawn": _integer(),
    # Equipes
    "team_boards_count": _integer(4),
    "team_match_win_points": _points(2.0),
    "team_match_draw_points": _points(1.0),
    "team_match_loss_points": _points(0.0),
    "team_pairing_method": _text("swiss"),
    "team_standing_primary": _text("match_points"),
    "team_standing_secondary": _text("game_points"),
    "team_fixed_board_order": _integer(),
    "team_board_order_policy": _text("fixed"),
    "team_reserve_policy": _text("same_team"),
    "team_lineup_deadline": _text(),
    "team_rating_tolerance": _integer(),
    "team_max_substitutions": _integer(),
}


def settings_to_save(data: Mapping[str, Any]) -> dict[str, Any]:
    """Os ajustes presentes em ``data``, prontos para gravar; o que não é ajuste desta tela fica de fora."""
    return {column: read(data[column]) for column, read in _READERS.items() if column in data}
