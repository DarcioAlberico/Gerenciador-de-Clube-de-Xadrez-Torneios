"""Elencos no TRF de EQUIPES que alimenta o desempate — funções puras.

O Gacrux remonta cada confronto juntando os jogadores do registro 310 e conta com
um jogador por tabuleiro (registro 352) e uma equipe por jogador. Dois elencos
legítimos fogem disso, e com qualquer um ele parava e a classificação inteira
caía no motor próprio:

- a **equipe com menos jogadores do que tabuleiros**, em que o tabuleiro que
  sobra é W.O. a favor do adversário. A vaga vira um jogador fictício, com
  `0000 - Z` (ausente, zero ponto) em todas as rodadas. Vai no fim do 310 porque
  o pareamento senta o elenco curto do primeiro tabuleiro em diante: o tabuleiro
  vazio é sempre o último;
- o **jogador inscrito e ainda sem equipe**. Ele não jogou (quem jogou não sai do
  elenco), então a linha 001 dele fica fora.

Isto só vale no arquivo do desempate: o exportador da federação não passa por
aqui, e o motor devolve uma linha por EQUIPE, então o fictício não volta em
classificação nenhuma.
"""

from __future__ import annotations

from collections.abc import Sequence

from src.services.trf_layout import (
    CELL_RESULT,
    NAME,
    POINTS,
    RANK,
    START_RANK,
    TEAM_310_RANKS_START,
    TEAM_RANK_STEP,
    TEAM_RANK_WIDTH,
    cell_blocks,
    cell_start,
    field,
)

VACANCY_NAME = "VAGA NO ELENCO"
_ABSENT_CELL = "0000 - Z"


def vacancy_line(start_rank: int, rounds: int) -> str:
    """Linha 001 de um jogador fictício ausente em todas as rodadas."""
    line = list(" " * cell_start(rounds + 1))
    line[0:3] = "001"
    for (start, end), text in (
        (START_RANK, f"{start_rank:4d}"),
        (NAME, VACANCY_NAME),
        (POINTS, f"{0.0:4.1f}"),
        (RANK, f"{start_rank:4d}"),
    ):
        line[start:end] = text.ljust(end - start)
    for number in range(1, rounds + 1):
        start = cell_start(number)
        line[start:start + CELL_RESULT + 1] = _ABSENT_CELL
    return "".join(line).rstrip()


def _roster(team_line: str) -> list[str]:
    return team_line[TEAM_310_RANKS_START:].split()


def without_teamless_players(lines: Sequence[str]) -> list[str]:
    """Linhas do TRF sem a linha 001 de quem não está em nenhum registro 310."""
    enrolled = {rank for line in lines if line.startswith("310") for rank in _roster(line)}
    return [
        line for line in lines if not line.startswith("001") or field(line, START_RANK) in enrolled
    ]


def with_complete_rosters(lines: Sequence[str], boards_count: int) -> list[str]:
    """Linhas do TRF com cada 310 de elenco curto completado até `boards_count`.

    O fictício entra no fim do 310 e a linha 001 dele depois da última linha de
    jogador, com número acima de todos: o número dos jogadores de verdade não
    muda. Sem elenco curto (ou sem jogador nenhum) as linhas voltam iguais.
    """
    player_indexes = [index for index, line in enumerate(lines) if line.startswith("001")]
    if not player_indexes:
        return list(lines)
    next_rank = max(int(field(lines[index], START_RANK)) for index in player_indexes) + 1
    rounds = max(len(cell_blocks(lines[index])) for index in player_indexes)
    completed: list[str] = []
    vacancies: list[str] = []
    for line in lines:
        if line.startswith("310"):
            for position in range(len(_roster(line)), boards_count):
                column = TEAM_310_RANKS_START + position * TEAM_RANK_STEP
                line = f"{line.rstrip().ljust(column)}{next_rank:{TEAM_RANK_WIDTH}d}"
                vacancies.append(vacancy_line(next_rank, rounds))
                next_rank += 1
        completed.append(line)
    last_player = player_indexes[-1] + 1
    return [*completed[:last_player], *vacancies, *completed[last_player:]]
