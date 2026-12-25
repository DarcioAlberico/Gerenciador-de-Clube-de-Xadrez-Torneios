"""Torneio de equipes sorteado e o desempate dele calculado à parte (C.07 da FIDE).

O cálculo daqui não usa nada do programa: lê as mesas do banco e refaz a conta do
regulamento. Serve para conferir o que o motor FIDE devolve — inclusive com
elenco incompleto, W.O. de confronto inteiro e reserva em jogo.
"""

from __future__ import annotations

import random
from fractions import Fraction
from typing import Any

from src.core.database import Database
from src.services.constants import AppError
from src.services.pairing_service import PairingService
from src.services.tournament_service import TeamService

CRITERIOS = (
    "match_points", "game_points", "buchholz", "wins",
    "sonneborn_berger", "buchholz_game_points", "board_count",
)
_JOGADOS = ("1-0", "0-1", "1/2-1/2")
_POR_WO = ("1F-0F", "0F-1F", "0F-0F")
_MEIO = Fraction(1, 2)
_PONTOS = {
    "1-0": (1, 0), "0-1": (0, 1), "1/2-1/2": (_MEIO, _MEIO),
    "1F-0F": (1, 0), "0F-1F": (0, 1), "0F-0F": (0, 0),
}


def jogar_torneio(
    db: Database, service: PairingService, semente: int, *, rodadas: int = 3, elencos_curtos: bool = True
) -> tuple[int, int]:
    """Torneio jogado por inteiro; devolve ``(tournament_id, tabuleiros)``."""
    sorte = random.Random(semente)
    equipes = TeamService(db)
    tabuleiros = sorte.randint(2, 4)
    tid = db.create_tournament(f"Sorteio {semente}", rounds_count=rodadas, competition_type="team")
    db.save_tournament_settings(tid, {"team_pairing_method": "swiss", "team_boards_count": tabuleiros})
    for indice in range(sorte.randint(4, 7)):
        letra = "ABCDEFG"[indice]
        equipe = equipes.create_team(tid, {"name": letra})
        curto = elencos_curtos and (indice == 0 or sorte.random() < 0.3)
        for tabuleiro in range(1, tabuleiros + (0 if curto else 1)):
            jogador = db.create_player(
                tid, name=f"{letra}{tabuleiro}", rating=2000 - 100 * indice - 10 * tabuleiro
            )
            equipes.add_player(equipe, jogador, tabuleiro)
        if not curto and sorte.random() < 0.6:
            equipes.add_player(equipe, db.create_player(tid, name=f"{letra}r", rating=1000), None, "reserve")
    for _numero in range(rodadas):
        rodada = int(service.generate_next_round(tid)["id"])
        for confronto in db.list_team_matches_for_round(rodada):
            _jogar_confronto(db, service, tid, rodada, confronto, sorte)
        service.close_round(tid, rodada)
    return tid, tabuleiros


def _jogar_confronto(
    db: Database, service: PairingService, tid: int, rodada: int, confronto: dict[str, Any], sorte: random.Random
) -> None:
    tudo_por_wo = sorte.random() < 0.2
    vence_a_primeira = sorte.random() < 0.5
    for mesa in db.list_team_boards(int(confronto["id"])):
        if mesa["result"]:
            continue
        if sorte.random() < 0.3:
            _por_reserva(db, service, tid, rodada, mesa)
        impar = int(mesa["board_number"]) % 2 == 1
        if tudo_por_wo:
            resultado = "1F-0F" if vence_a_primeira == impar else "0F-1F"
        else:
            resultado = sorte.choice([*_JOGADOS, *_JOGADOS, *_POR_WO])
        service.update_result(tid, int(mesa["id"]), resultado)


def _por_reserva(db: Database, service: PairingService, tid: int, rodada: int, mesa: dict[str, Any]) -> None:
    vinculo = db.get_team_player_by_player(int(mesa["white_player_id"]))
    reservas = [item for item in db.list_team_players(int(vinculo["team_id"])) if item["role"] == "reserve"]
    if not reservas:
        return
    try:
        service.adjust_team_board_player(
            tid, rodada, int(mesa["id"]), "white", int(reservas[0]["player_id"]), "titular passou mal"
        )
    except AppError:  # a reserva já está em outro tabuleiro da rodada
        return


def desempates(db: Database, tid: int, rodadas: int, tabuleiros: int) -> dict[int, dict[str, float]]:
    """``{team_id: {critério: valor}}`` depois de ``rodadas``, pela regra da FIDE.

    Confronto não jogado (bye ou W.O. inteiro): a força do adversário é a menor
    entre os pontos da própria equipe e os do adversário — ou, no bye, os de quem
    empatasse todas as rodadas (C.07, 16.4). No board count, o motor credita a
    pontuação do confronto não jogado a todos os tabuleiros.
    """
    celulas = _celulas(db, tid, rodadas)
    empate = {"mp": Fraction(1), "gp": Fraction(tabuleiros, 2)}
    total = {
        chave: {equipe: sum(c[chave] for c in linha) for equipe, linha in celulas.items()} for chave in empate
    }

    def forca(equipe: int, celula: dict[str, Any], chave: str) -> Fraction:
        adversario = total[chave].get(celula["adversario"], rodadas * empate[chave])
        return adversario if celula["jogado"] else min(total[chave][equipe], adversario)

    return {
        equipe: {
            "match_points": float(total["mp"][equipe]),
            "game_points": float(total["gp"][equipe]),
            "wins": float(sum(1 for c in linha if c["jogado"] and c["mp"] == 2)),
            "buchholz": float(sum(forca(equipe, c, "mp") for c in linha)),
            "buchholz_game_points": float(sum(forca(equipe, c, "gp") for c in linha)),
            "sonneborn_berger": float(sum(forca(equipe, c, "mp") * c["gp"] for c in linha)),
            "board_count": float(
                sum(
                    c["por_tabuleiro"] if c["jogado"] else c["mp"] / 2 * Fraction(tabuleiros * (tabuleiros + 1), 2)
                    for c in linha
                )
            ),
        }
        for equipe, linha in celulas.items()
    }


def _celulas(db: Database, tid: int, rodadas: int) -> dict[int, list[dict[str, Any]]]:
    celulas: dict[int, list[dict[str, Any]]] = {int(t["id"]): [] for t in db.list_teams(tid)}
    for confronto in db.list_team_matches_for_tournament(tid, closed_only=True):
        if int(confronto["round_number"]) > rodadas:
            continue
        brancas = int(confronto["white_team_id"])
        if confronto["is_bye"]:
            celulas[brancas].append({
                "jogado": False, "adversario": None, "por_tabuleiro": 0,
                "mp": Fraction(confronto["white_match_points"]), "gp": Fraction(confronto["white_game_points"]),
            })
            continue
        pretas = int(confronto["black_team_id"])
        pontos = {brancas: Fraction(0), pretas: Fraction(0)}
        por_tabuleiro = {brancas: Fraction(0), pretas: Fraction(0)}
        mesas = db.list_team_boards(int(confronto["id"]))
        for mesa in mesas:
            numero = int(mesa["board_number"])
            lados = (brancas, pretas) if numero % 2 == 1 else (pretas, brancas)
            for equipe, valor in zip(lados, _PONTOS[mesa["result"]]):
                pontos[equipe] += valor
                por_tabuleiro[equipe] += numero * valor
        jogado = any(mesa["result"] in _JOGADOS for mesa in mesas)
        for equipe, outra in ((brancas, pretas), (pretas, brancas)):
            if pontos[equipe] == pontos[outra]:
                match_points = 1 if jogado or pontos[equipe] else 0
            else:
                match_points = 2 if pontos[equipe] > pontos[outra] else 0
            celulas[equipe].append({
                "jogado": jogado, "adversario": outra, "mp": Fraction(match_points),
                "gp": pontos[equipe], "por_tabuleiro": por_tabuleiro[equipe],
            })
    return celulas
