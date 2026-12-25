"""O TPN que vale agora (EQ-01), para quem o mostra, exporta ou corrige.

O número é gravado pela geração da R1. Excluída a R1, o gravado é resto dela:
quem se inscreveu, desistiu ou teve o rating corrigido depois ainda não conta. A
geração refaz a numeração; até lá, a tela, o arquivo TRF e a troca de TPN têm de
ver a mesma ordem que ela vai usar, e não a velha.
"""

from __future__ import annotations

from typing import Any

from src.core.database import Database
from src.services.pairing.team_swiss import first_round_pairing_numbers, team_seed


def order_corrected_by_arbiter(db: Database, tournament_id: int) -> bool:
    """O árbitro já trocou TPN à mão (EQ-01.5)? Então a ordem gravada fica."""
    return bool(db.list_audit_events(tournament_id, action="team_pairing_number_corrected", limit=1))


def teams_with_current_numbers(db: Database, tournament_id: int) -> list[dict[str, Any]]:
    """Todas as equipes, com o TPN e a semente que valem agora.

    Com rodada, ou sem R1 nenhuma até hoje, é o que está gravado. Com a R1
    excluída, as ativas recebem o número que a próxima geração vai gravar, e a
    inativa fica sem.
    """
    teams = db.list_teams(tournament_id, active_only=False)
    if db.get_latest_round(tournament_id) or not any(team.get("pairing_number") for team in teams):
        return teams
    boards = int((db.get_tournament_settings(tournament_id) or {}).get("team_boards_count") or 4)
    active = [team for team in teams if team.get("active")]
    seeds = {
        int(team["id"]): team_seed(db.list_team_players(int(team["id"]), active_only=True), boards)
        for team in active
    }
    numbers = first_round_pairing_numbers(
        active, seeds, keep_order=order_corrected_by_arbiter(db, tournament_id)
    )
    return [
        {**team, "pairing_number": numbers.get(int(team["id"])), "seed_rating": seeds.get(int(team["id"]))}
        for team in teams
    ]
