"""Lê e grava o placar dos confrontos de equipes (a conta é de ``team_match_closing``)."""

from __future__ import annotations

import logging
from typing import Any, Mapping

from src.core.database import Database
from src.services.constants import AppError
from src.services.pairing.team_match_closing import (
    boards_without_result,
    match_summary,
    score_changed,
    sides_are_known,
)

logger = logging.getLogger(__name__)


class UnknownSideError(AppError):
    """O elenco mudou depois da rodada: não dá para dizer de que equipe é o ponto."""


def _roster_ids(db: Database, team_id: Any) -> set[int]:
    if not team_id:
        return set()
    return {int(item["player_id"]) for item in db.list_team_players(int(team_id), active_only=False)}


def _summary(
    db: Database, match: dict[str, Any], boards: list[dict[str, Any]], settings: Mapping[str, Any]
) -> dict[str, Any]:
    white_ids, black_ids = _roster_ids(db, match["white_team_id"]), _roster_ids(db, match["black_team_id"])
    if not sides_are_known(boards, white_ids, black_ids):
        raise UnknownSideError(
            f"Confronto {match['match_number']}: um jogador de tabuleiro não está mais no elenco da "
            "equipe, e o ponto dele ficaria sem dono.",
            suggestion="Em Equipes, devolva o jogador ao elenco (pode ser como reserva) e tente de novo.",
        )
    return match_summary(match, boards, white_ids, black_ids, settings)


def round_summaries(db: Database, tournament_id: int, round_id: int) -> list[dict[str, Any]]:
    """O passo de equipes do fechamento: confere os tabuleiros e calcula o resumo
    de cada confronto. Só lê; quem grava é ``close_round``, na transação."""
    matches = db.list_team_matches_for_round(round_id)
    if not matches:
        raise AppError("A rodada não possui confrontos por equipes.")
    settings = db.get_tournament_settings(tournament_id) or {}
    boards_by_match = {
        int(match["id"]): [] if match["is_bye"] else db.list_team_boards(int(match["id"]))
        for match in matches
    }
    if any(boards_without_result(boards) for boards in boards_by_match.values()):
        raise AppError("Preencha todos os resultados dos tabuleiros antes de fechar a rodada.")
    return [_summary(db, match, boards_by_match[int(match["id"])], settings) for match in matches]


def save_summary(db: Database, summary: Mapping[str, Any]) -> None:
    db.update_team_match_summary(
        int(summary["team_match_id"]),
        str(summary["result"]),
        float(summary["white_match_points"]),
        float(summary["black_match_points"]),
        float(summary["white_game_points"]),
        float(summary["black_game_points"]),
    )


def _match_of_board(db: Database, board: Mapping[str, Any]) -> dict[str, Any]:
    return next(
        match
        for match in db.list_team_matches_for_round(int(board["round_id"]))
        if int(match["id"]) == int(board["team_match_id"])
    )


def resave_match_of_board(db: Database, tournament_id: int, board: Mapping[str, Any]) -> None:
    """Corrigido um tabuleiro de rodada fechada, refaz o placar do confronto dele.

    Chamar na transação da correção, depois de gravar o tabuleiro.
    """
    match = _match_of_board(db, board)
    boards = db.list_team_boards(int(match["id"]))
    save_summary(db, _summary(db, match, boards, db.get_tournament_settings(tournament_id) or {}))


def repair_corrected_matches(db: Database, tournament_id: int | None = None) -> int:
    """Acerta o placar dos confrontos corrigidos antes de a correção refazê-lo.

    Parte dos eventos de correção de tabuleiro; só toca o que difere, então roda
    em toda abertura sem efeito depois da primeira. Devolve quantos acertou.
    """
    corrigidos: dict[int, dict[str, Any]] = {}
    for evento in db.list_audit_events(tournament_id, action="team_result_corrected", limit=5000):
        board = db.get_team_board(int(evento["entity_id"] or 0))
        if board and str(board["round_status"]) == "closed":
            corrigidos[int(board["team_match_id"])] = board
    return sum(_repair_match(db, board) for board in corrigidos.values())


def _repair_match(db: Database, board: Mapping[str, Any]) -> int:
    tournament_id = int(board["tournament_id"])
    with db.transaction():
        match = _match_of_board(db, board)
        boards = db.list_team_boards(int(match["id"]))
        if boards_without_result(boards):
            return 0
        try:
            summary = _summary(db, match, boards, db.get_tournament_settings(tournament_id) or {})
        except UnknownSideError as exc:
            logger.warning("Placar do confronto %s nao conferido: %s", match["id"], exc)
            return 0
        if not score_changed(match, summary):
            return 0
        save_summary(db, summary)
        rodada = int((db.get_round(int(board["round_id"])) or {}).get("number") or 0)
        motivo = f"Placar do confronto refeito pelos tabuleiros corrigidos (rodada {rodada})."
        db.create_audit_event(
            action="team_match_summary_repaired",
            tournament_id=tournament_id,
            round_id=int(board["round_id"]),
            entity_type="team_match",
            entity_id=int(match["id"]),
            reason=motivo,
            before={campo: match.get(campo) for campo in summary if campo != "team_match_id"},
            after=summary,
        )
        db.mark_standings_snapshots_pending(tournament_id, rodada, motivo)
    return 1
