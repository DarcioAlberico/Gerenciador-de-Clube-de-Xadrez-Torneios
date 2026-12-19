"""De um PGN aos itens do acervo (puro).

Cada lance marcado com ``!`` ou ``!!`` vira um exercício com a posição de antes
do lance. Partida sem marca, mas com posição inicial própria, é um problema: a
posição vira o exercício e os lances, a solução.
"""
from __future__ import annotations

import io
from collections.abc import Iterator
from typing import Any

import chess.pgn

_TACTIC_NAGS = frozenset({chess.pgn.NAG_GOOD_MOVE, chess.pgn.NAG_BRILLIANT_MOVE})


def items_from_pgn(pgn: str) -> Iterator[dict[str, Any]]:
    handle = io.StringIO(pgn)
    while (game := chess.pgn.read_game(handle)) is not None:
        tactics = list(_tactics(game))
        if tactics:
            yield from tactics
        elif game.headers.get("FEN"):
            yield _puzzle(game)


def _title(game: chess.pgn.Game) -> str:
    event = game.headers.get("Event", "Estudo PGN")
    return "Exercício Importado" if event == "?" else event


def _tactics(game: chess.pgn.Game) -> Iterator[dict[str, Any]]:
    for node in game.mainline():
        if _TACTIC_NAGS.isdisjoint(node.nags):
            continue
        before = node.parent.board()
        yield {
            "title": f"{_title(game)} - Lance Tático",
            "item_type": "exercise",
            "phase": "middlegame",
            "level": "intermediate",
            "fen_pgn": before.fen(),
            "solution": f"Lance correto: {before.san(node.move)}",
            "tags": "importado, tática",
            "author": f"{game.headers.get('White', '')} vs {game.headers.get('Black', '')}",
        }


def _puzzle(game: chess.pgn.Game) -> dict[str, Any]:
    return {
        "title": f"{_title(game)} - Puzzle",
        "item_type": "exercise",
        "phase": "general",
        "level": "intermediate",
        "fen_pgn": game.headers["FEN"],
        "solution": " ".join(node.san() for node in game.mainline()),
        "tags": "importado, puzzle",
        "author": game.headers.get("Site", ""),
    }
