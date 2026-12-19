"""O que excluir uma rodada gerada desfaz além das mesas.

Gerar a rodada N decidiu duas coisas que moram fora dela: o sorteio do
calendário fixo (na R1) e quantas rodadas o entrante tardio perdeu. Excluí-la
sem desfazer as duas deixava o sorteio valendo para quem já não era o campo, e
o ponto de uma rodada perdida com quem ia jogá-la.

Chamar na transação da exclusão, depois de apagar a rodada.
"""

from __future__ import annotations

import json
from typing import Any

from src.core.database import Database
from src.services import friendly_mode
from src.services.pairing.player_round import late_entry_without_round
from src.services.pairing.scheveningen import groups_before_draw


def undo_round_effects(db: Database, tournament_id: int, round_number: int) -> None:
    restantes = db.list_rounds(tournament_id)
    if not restantes:
        _undo_calendar_draw(db, tournament_id)
    if all(int(item["number"]) < round_number for item in restantes):
        _return_round_to_late_entries(db, tournament_id, round_number)


def _payload(evento: dict[str, Any], campo: str) -> dict[str, Any]:
    valor = json.loads(evento.get(campo) or "{}")
    return valor if isinstance(valor, dict) else {}


def _undo_calendar_draw(db: Database, tournament_id: int) -> None:
    """Sem rodada nenhuma não há sorteio: a próxima R1 sorteia com quem estiver inscrito."""
    if db.list_round_robin_numbers(tournament_id):
        db.save_round_robin_numbers(tournament_id, {})

    escalados = {
        int(player["id"]): str(player["scheveningen_group"] or "")
        for player in db.list_players(tournament_id, active_only=False)
        if int(player["scheveningen_number"] or 0)
    }
    if not escalados:
        return
    sorteio = next(iter(db.list_audit_events(tournament_id, action="scheveningen_scale_assigned", limit=1)), {})
    grupos = groups_before_draw(
        escalados,
        drawn=_payload(sorteio, "after_json").get("scale") or {},
        before=_payload(sorteio, "before_json").get("groups"),
    )
    db.save_scheveningen_scale(tournament_id, {player_id: (grupo, 0) for player_id, grupo in grupos.items()})


def _return_round_to_late_entries(db: Database, tournament_id: int, round_number: int) -> None:
    """Quem entraria na N+1 passa a entrar na N, sem o ponto por perdê-la.

    Só no torneio oficial: o amistoso escolhe a rodada de entrada na inscrição
    ("jogar já nesta rodada", MA-04).
    """
    settings = db.get_tournament_settings(tournament_id) or {}
    if friendly_mode.is_friendly(settings):
        return
    inscritos = [
        player
        for player in db.list_players(tournament_id, active_only=False)
        if int(player["entry_round"] or 0) == round_number + 1
    ]
    if not inscritos:
        return
    por_rodada: dict[int, float] = {}
    for evento in db.list_audit_events(tournament_id, action="late_entry_registered", limit=5000):
        por_rodada.setdefault(int(evento["entity_id"]), float(_payload(evento, "after_json")["per_round_points"]))
    padrao = float(settings.get("late_entry_points") or 0.0)
    for player in inscritos:
        player_id, pontos = int(player["id"]), float(player["starting_points"] or 0.0)
        novos = late_entry_without_round(pontos, por_rodada.get(player_id, padrao), round_number)
        db.update_player_entry(player_id, round_number, novos)
        db.create_audit_event(
            action="late_entry_replanned",
            tournament_id=tournament_id,
            entity_type="player",
            entity_id=player_id,
            reason=f"A rodada {round_number}, contada como perdida, foi excluída: o jogador passa a entrar nela.",
            before={"entry_round": round_number + 1, "starting_points": pontos},
            after={"entry_round": round_number, "starting_points": novos},
        )
