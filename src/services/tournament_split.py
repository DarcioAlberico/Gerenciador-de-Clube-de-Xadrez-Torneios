"""O que a divisão de um torneio leva das decisões do árbitro para cada filho.

Os ajustes, o edital e os prêmios valem iguais nos dois lados e são copiados
inteiros. As proibições e os byes pedidos falam de jogadores, que no filho têm
outro id: aqui eles são refeitos pelo mapa ``id no torneio de origem → id no
filho``. Proibição entre dois jogadores que caíram em grupos diferentes não tem
o que proibir e fica para trás.

Chamar na transação da divisão, depois de inscrever os jogadores do filho.
"""

from __future__ import annotations

from collections.abc import Mapping

from src.core.database import Database


def copy_player_decisions(
    db: Database, source_id: int, child_id: int, child_player_ids: Mapping[int, int]
) -> None:
    for proibicao in db.list_prohibited_pairings(source_id):
        jogador_a = child_player_ids.get(int(proibicao["player_a_id"]))
        jogador_b = child_player_ids.get(int(proibicao["player_b_id"]))
        if jogador_a and jogador_b:
            db.add_prohibited_pairing(
                child_id,
                jogador_a,
                jogador_b,
                first_round=int(proibicao["first_round"]),
                last_round=int(proibicao["last_round"]),
                reason=str(proibicao["reason"] or ""),
            )
    for pedido in db.list_requested_byes(source_id):
        jogador = child_player_ids.get(int(pedido["player_id"]))
        if jogador:
            db.add_requested_bye(
                child_id,
                jogador,
                int(pedido["round_number"]),
                str(pedido["bye_type"]),
                reason=str(pedido["reason"] or ""),
            )
