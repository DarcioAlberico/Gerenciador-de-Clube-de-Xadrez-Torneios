"""Narrativa "por que está nesta posição?" (tela de desempates).

Caracterização antes de dividir `tiebreak_narrative_from_standings` (ub-mode):
cada teste chama a função como a tela chama e confere as linhas que o árbitro lê.
"""
from __future__ import annotations

from typing import Any

from src.services.pairing.tiebreaks import tiebreak_narrative_from_standings


def _linha(pid: int, nome: str, pontos: float, posicao: int, **criterios: Any) -> dict[str, Any]:
    ordem = criterios.pop("ordem", None)
    componentes = {
        chave: {"value": valor, "label": chave.capitalize()} for chave, valor in criterios.items()
    }
    linha: dict[str, Any] = {
        "player_id": pid,
        "name": nome,
        "points": pontos,
        "position": posicao,
        "tiebreak_components": componentes,
    }
    if ordem is not None:
        linha["tiebreak_order"] = ordem
    return linha


def _cabecalho(texto: str) -> list[str]:
    return [texto, "", "Por que está nesta posição?", ""]


def test_jogador_fora_da_classificacao():
    saida = tiebreak_narrative_from_standings([_linha(1, "Ana", 3, 1)], 99)
    assert saida == {"lines": ["Jogador não encontrado na classificação."], "decisive": None}


def test_unico_com_a_pontuacao_nao_precisa_de_desempate():
    tabela = [_linha(1, "Ana", 3, 1), _linha(2, "Bia", 2, 2)]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida == {
        "lines": _cabecalho("1º — Ana — 3 pontos")
        + ["• Pontos: único com 3. Sem necessidade de desempate."],
        "tied_group_size": 1,
        "decisive": None,
    }


def test_um_ponto_no_singular():
    saida = tiebreak_narrative_from_standings([_linha(1, "Ana", 1, 1)], 1)
    assert saida["lines"][0] == "1º — Ana — 1 ponto"


def test_meio_ponto_a_mais_de_um_e_plural():
    saida = tiebreak_narrative_from_standings([_linha(1, "Ana", 1.5, 1)], 1)
    assert saida["lines"][0] == "1º — Ana — 1.5 pontos"


def test_criterio_configurado_decide_o_empate():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=10, wins=2, ordem=["wins", "buchholz"]),
        _linha(2, "Bia", 3, 2, buchholz=10, wins=1),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida == {
        "lines": _cabecalho("1º — Ana — 3 pontos")
        + [
            "• Pontos: empate com Bia.",
            "• 1º desempate (Wins): 2.",
            "     – Bia: 1",
            "",
            "Decidido por: Wins.",
        ],
        "tied_group_size": 2,
        "decisive": "wins",
    }


def test_sem_ordem_configurada_usa_a_ordem_padrao_e_pula_o_igual():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=10, sonneborn_berger=7),
        _linha(2, "Bia", 3, 2, buchholz=10, sonneborn_berger=5),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida["lines"][4:] == [
        "• Pontos: empate com Bia.",
        "• 1º desempate (Buchholz): 10.",
        "     – Bia: 10",
        "• 3º desempate (Sonneborn_berger): 7.",
        "     – Bia: 5",
        "",
        "Decidido por: Sonneborn_berger.",
    ]
    assert saida["decisive"] == "sonneborn_berger"


def test_ordem_configurada_ignora_criterio_que_o_jogador_nao_tem():
    tabela = [
        _linha(1, "Ana", 3, 1, wins=2, ordem=["koya", "wins"]),
        _linha(2, "Bia", 3, 2, wins=1),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert "• 1º desempate (Wins): 2." in saida["lines"]


def test_valor_zero_e_pulado_menos_em_vitorias():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=0, wins=0, ordem=["buchholz", "wins"]),
        _linha(2, "Bia", 3, 2, buchholz=4, wins=1),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida["lines"][4:] == [
        "• Pontos: empate com Bia.",
        "• 2º desempate (Wins): 0.",
        "     – Bia: 1",
        "",
        "Decidido por: Wins.",
    ]


def test_criterio_sem_valor_nos_outros_e_pulado():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=9, wins=2, ordem=["buchholz", "wins"]),
        _linha(2, "Bia", 3, 2, buchholz="", wins=1),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida["lines"][5] == "• 2º desempate (Wins): 2."


def test_empate_que_persiste_em_tudo():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=10, ordem=["buchholz"]),
        _linha(2, "Bia", 3, 2, buchholz=10),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida["lines"][-2:] == ["", "Empate persistente em todos os critérios disponíveis."]
    assert saida["decisive"] is None
    assert saida["tied_group_size"] == 2


def test_decide_so_quando_difere_de_todos_os_empatados():
    tabela = [
        _linha(1, "Ana", 3, 1, buchholz=10, wins=3, ordem=["buchholz", "wins"]),
        _linha(2, "Bia", 3, 2, buchholz=9, wins=1),
        _linha(3, "Caio", 3, 3, buchholz=10, wins=2),
    ]
    saida = tiebreak_narrative_from_standings(tabela, 1)
    assert saida["decisive"] == "wins"
    assert saida["tied_group_size"] == 3


def test_nomes_dos_empatados_dois_e_tres_ou_mais():
    base = [_linha(1, "Ana", 3, 1)]
    dois = base + [_linha(2, "Bia", 3, 2), _linha(3, "Caio", 3, 3)]
    tres = dois + [_linha(4, "", 3, 4)]
    assert tiebreak_narrative_from_standings(dois, 1)["lines"][4] == "• Pontos: empate com Bia e Caio."
    assert (
        tiebreak_narrative_from_standings(tres, 1)["lines"][4]
        == "• Pontos: empate com Bia, Caio e ?."
    )
