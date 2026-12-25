"""Torneios com a primeira rodada gerada e em aberto, para as telas de arbitragem."""
from __future__ import annotations

from typing import Any


def torneio(app: Any, **dados: str) -> int:
    return app.tournament_service.create_tournament(
        {"name": "Aberto", "rounds_count": "3", "bye_points": "1", **dados}
    )


def rodada_individual(app: Any) -> int:
    """Oito mesas."""
    novo = torneio(app)
    for numero in range(16):
        app.db.create_player(novo, name=f"Jogador {numero}", rating=2000 - numero)
    app.pairing_service.generate_next_round(novo)
    return novo


def rodada_por_equipes(app: Any) -> int:
    """Dois confrontos de dois tabuleiros."""
    novo = torneio(app, name="Equipes", competition_type="team")
    app.db.save_tournament_settings(novo, {"team_boards_count": "2", "team_pairing_method": "swiss"})
    for equipe in range(4):
        nome = f"Equipe {equipe + 1}"
        equipe_id = app.team_service.create_team(novo, {"name": nome})
        for ordem in (1, 2):
            jogador = app.db.create_player(novo, name=f"{nome} {ordem}", rating=2200 - equipe * 100 - ordem)
            app.team_service.add_player(equipe_id, jogador, board_number=str(ordem), role="starter")
    app.pairing_service.generate_next_round(novo)
    return novo
