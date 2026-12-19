"""O diagrama de um item do acervo. O campo aceita FEN ou PGN."""
from __future__ import annotations

import io

import chess
import chess.pgn
import chess.svg


def is_pgn(fen_pgn: str) -> bool:
    return "[" in fen_pgn or "1." in fen_pgn


def board_of(fen_pgn: str) -> chess.Board:
    """A posição a desenhar; ``ValueError`` quando o texto não é FEN nem PGN.

    PGN com posição inicial própria (problema) mostra essa posição; partida
    desde o começo mostra onde ela chegou.
    """
    if not is_pgn(fen_pgn):
        return chess.Board(fen_pgn)
    game = chess.pgn.read_game(io.StringIO(fen_pgn))
    if game is None:
        raise ValueError("PGN sem partida")
    return game.board() if "FEN" in game.headers else game.end().board()


def board_svg(fen_pgn: str, size: int) -> str:
    return str(chess.svg.board(board_of(fen_pgn), size=size))
