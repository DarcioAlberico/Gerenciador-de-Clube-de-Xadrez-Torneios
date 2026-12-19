"""Quem recebe o bye no motor próprio (Suíço, `fide_dutch`).

Caracterização antes de dividir `choose_bye_player_with_pairing_quality`
(ub-mode). NÃO é a regra FIDE escrita do zero: é o comportamento ATUAL do
motor reserva, fixado em cenários pequenos e explícitos. Cada teste chama a
função como `swiss_pairings` chama (mesmas penalidades do `PairingService`) e
confere o jogador escolhido.

O que o motor faz hoje, em ordem:
1. Sem nenhum histórico (nem confronto, nem bye, nem cor W/B): o bye padrão —
   menor pontuação, depois menor rating, depois nome.
2. Candidatos: quem ainda não teve bye (todos, se todos já tiveram), só os da
   menor pontuação. Um só: é ele.
3. Campo grande limita os empatados aos de menor rating (4 até 31 jogadores,
   3 até 64, 2 acima).
4. Quem tem menos partidas não jogadas ("bye" no histórico de flutuação) fica;
   havendo essa diferença, o rating passa à frente da penalidade fina.
5. Entre os que sobram, vence quem deixa o melhor pareamento para o resto:
   menos repetições, menos violações duras de cor, menor penalidade; empate
   vai para o menor rating e depois o nome.
"""
from __future__ import annotations

import pytest

from src.services.pairing import swiss_pairings
from src.services.pairing.constraints import rank_by_player_id
from src.services.pairing.fide_dutch import choose_bye_player_with_pairing_quality

PENALIDADES = {
    "max_exhaustive_pairing_players": 16,
    "repeat_pairing_penalty": 1_000_000,
    "score_group_float_penalty": 10_000,
    "score_diff_penalty": 1_000,
}


def _jogador(pid: int, rating: int | None, nome: str | None = None) -> dict:
    return {"id": pid, "name": nome if nome is not None else f"J{pid}", "rating": rating}


def _tabela(pontos: dict[int, float], posicoes: dict[int, int] | None = None) -> dict[int, dict]:
    posicoes = posicoes or {pid: i for i, pid in enumerate(pontos, start=1)}
    return {pid: {"player_id": pid, "points": pts, "position": posicoes[pid]} for pid, pts in pontos.items()}


def _bye(jogadores, pontos, *, posicoes=None, cores=None, flutuacoes=None, jogados=(), byes=()) -> int:
    tabela = _tabela(pontos, posicoes)
    escolhido = choose_bye_player_with_pairing_quality(
        jogadores,
        tabela,
        cores or {},
        flutuacoes or {},
        {frozenset(par) for par in jogados},
        set(byes),
        rank_by_player_id(tabela),
        **PENALIDADES,
    )
    return escolhido["id"]


TRES = [_jogador(1, 2000), _jogador(2, 1900), _jogador(3, 1800)]
EMPATADOS = {1: 1.0, 2: 1.0, 3: 1.0}


# --- 1. sem histórico: o bye padrão -------------------------------------------
def test_sem_historico_menor_rating_mesmo_que_o_pareamento_preferisse_outro():
    # Com o 3 no meio da classificação, tirar o 3 seria o pior pareamento; sem
    # histórico, a qualidade nem é olhada.
    assert _bye(TRES, {1: 0.0, 2: 0.0, 3: 0.0}, posicoes={1: 1, 3: 2, 2: 3}) == 3


def test_sem_historico_menor_pontuacao_antes_do_rating():
    assert _bye(TRES, {1: 0.0, 2: 1.0, 3: 1.0}) == 1


def test_historico_so_com_ausencias_nao_conta():
    assert _bye(TRES, {1: 0.0, 2: 0.0, 3: 0.0}, posicoes={1: 1, 3: 2, 2: 3},
                cores={1: ["-"], 2: [""], 3: []}) == 3


# --- o histórico liga a escolha pela qualidade ---------------------------------
# Posições 1, 3, 2: o 3 está no meio. Tirar o 3 deixa 1 x 2 (duas posições de
# distância); tirar o 1 ou o 2 deixa vizinhos. Empate entre 1 e 2 → menor rating: 2.
MEIO = {1: 1, 3: 2, 2: 3}


def test_confronto_anterior_liga_a_qualidade():
    jogadores = [*TRES, _jogador(4, 2100)]  # 4 x 5 jogaram; 5 saiu do torneio
    assert _bye(jogadores[:3], EMPATADOS, posicoes=MEIO, jogados=[(4, 5)]) == 2


def test_bye_anterior_liga_a_qualidade():
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, byes=[9]) == 2


def test_cor_jogada_liga_a_qualidade():
    # Todos jogaram de brancas: nenhum par satisfaz os dois, a cor não desempata.
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, cores={1: ["W"], 2: ["W"], 3: ["W"]}) == 2


def test_preferencia_de_cor_atendida_pesa_na_penalidade():
    # 1 jogou de brancas e 2 de pretas: 1 x 2 atende os dois, e isso vale mais
    # que a distância de classificação (o 3 está entre eles).
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, cores={1: ["W"], 2: ["B"], 3: ["-"]}) == 3


# --- 2. candidatos ----------------------------------------------------------
def test_unico_com_a_menor_pontuacao_recebe_mesmo_com_pareamento_pior():
    # O 3 sozinho embaixo, no meio da classificação, e todo mundo já se enfrentou.
    assert _bye(TRES, {1: 1.0, 2: 1.0, 3: 0.0}, posicoes=MEIO, jogados=[(1, 2), (1, 3), (2, 3)]) == 3


def test_quem_ja_teve_bye_sai_da_disputa():
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, byes=[2]) == 1


def test_quem_ja_teve_bye_sai_mesmo_com_pontuacao_menor():
    # O 3 tem menos pontos mas já teve bye: a menor pontuação passa a ser a dos
    # outros. O 3 desce para jogar; o vizinho dele na classificação (2) fica, e o
    # bye vai para o 1.
    assert _bye(TRES, {1: 1.0, 2: 1.0, 3: 0.0}, posicoes={1: 1, 2: 2, 3: 3}, byes=[3]) == 1


def test_todos_ja_tiveram_bye_todos_voltam_a_ser_candidatos():
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, byes=[1, 2, 3]) == 2


def test_pontos_ausentes_contam_como_zero():
    tabela = _tabela({1: 1.0, 2: 0.0, 3: 1.0})
    tabela.pop(3)
    escolhido = choose_bye_player_with_pairing_quality(
        TRES, tabela, {}, {}, {frozenset((1, 2))}, set(), rank_by_player_id(tabela), **PENALIDADES
    )
    # 3 (fora da tabela) empata com o 2 em zero; tirar o 3 deixaria 1 x 2 repetido.
    assert escolhido["id"] == 2


# --- 5. qualidade do resto ----------------------------------------------------
def test_bye_vai_para_quem_evita_repeticao_mesmo_sendo_o_de_maior_rating():
    # 1 já jogou com 2 e com 3: só tirando o 1 o resto (2 x 3) não repete.
    assert _bye(TRES, EMPATADOS, jogados=[(1, 2), (1, 3)]) == 1


def test_bye_vai_para_quem_evita_violacao_dura_de_cor():
    # 1 e 2 vêm de duas brancas (precisam de pretas); 3 de duas pretas. Tirar o 3
    # obrigaria um dos dois a três brancas seguidas.
    cores = {1: ["W", "W"], 2: ["W", "W"], 3: ["B", "B"]}
    assert _bye(TRES, EMPATADOS, cores=cores) == 1


def test_repeticao_pesa_mais_que_cor():
    # Tirar o 1 ou o 2 deixa um par sem problema de cor, mas repetido; tirar o 3
    # deixa 1 x 2 com cor dura violada, mas inédito.
    cores = {1: ["W", "W"], 2: ["W", "W"], 3: ["B", "B"]}
    assert _bye(TRES, EMPATADOS, cores=cores, jogados=[(2, 3), (1, 3)]) == 3


def test_menor_penalidade_decide_entre_pareamentos_sem_repeticao():
    # Tirar o 3 (meio) deixa 1 x 2 com duas posições de distância: pior.
    assert _bye(TRES, EMPATADOS, posicoes={1: 1, 2: 2, 3: 3}) == 3
    assert _bye(TRES, EMPATADOS, posicoes=MEIO, jogados=[(4, 5)]) == 2


def test_empate_de_qualidade_vai_para_o_menor_rating():
    # 1 x 3 já jogaram: tirar o 1 ou o 3 deixa vizinhos inéditos, mesma qualidade.
    assert _bye(TRES, EMPATADOS, jogados=[(1, 3)]) == 3


def test_empate_de_qualidade_e_de_rating_vai_pelo_nome_sem_caixa():
    jogadores = [_jogador(1, 1800, "bruno"), _jogador(2, 1900), _jogador(3, 1800, "Ana")]
    assert _bye(jogadores, EMPATADOS, jogados=[(1, 3)]) == 3
    jogadores = [_jogador(1, 1800, "Ana"), _jogador(2, 1900), _jogador(3, 1800, "bruno")]
    assert _bye(jogadores, EMPATADOS, jogados=[(1, 3)]) == 1


def test_rating_ausente_conta_como_zero():
    jogadores = [_jogador(1, None), _jogador(2, 1900), _jogador(3, 1800)]
    assert _bye(jogadores, EMPATADOS, jogados=[(1, 3)]) == 1


@pytest.mark.parametrize(("rating_da_mara", "esperado"), [(0, 3), (None, 3), (1, 1)])
def test_rating_ausente_vale_zero_abaixo_de_qualquer_rating_positivo(rating_da_mara, esperado):
    # Zeca sem rating contra Mara, mesma qualidade: com 0 (ou também sem rating)
    # empatam no rating e o nome dá o bye à Mara; com rating 1, o Zeca (zero) fica abaixo.
    jogadores = [_jogador(1, None, "Zeca"), _jogador(2, 1900), _jogador(3, rating_da_mara, "Mara")]
    assert _bye(jogadores, EMPATADOS, jogados=[(1, 3)]) == esperado


# --- 4. partidas não jogadas ----------------------------------------------------
# Ratings 2000, 1700, 1800 nas posições 1, 2, 3. Tirar o 3 deixa 1 x 2 vizinhos
# (penalidade menor); tirar o 2 deixa 1 x 3 a duas posições.
RATING_INVERTIDO = [_jogador(1, 2000), _jogador(2, 1700), _jogador(3, 1800)]


def test_sem_diferenca_de_nao_jogadas_a_penalidade_vem_antes_do_rating():
    assert _bye(RATING_INVERTIDO, EMPATADOS, byes=[9]) == 3


def test_todos_com_as_mesmas_nao_jogadas_nao_muda_nada():
    flut = {1: ["bye"], 2: ["bye"], 3: ["bye", "down"]}
    assert _bye(RATING_INVERTIDO, EMPATADOS, byes=[9], flutuacoes=flut) == 3


def test_quem_tem_mais_nao_jogadas_sai_e_o_rating_passa_a_frente_da_penalidade():
    flut = {1: ["bye"], 2: ["up"], 3: []}
    assert _bye(RATING_INVERTIDO, EMPATADOS, byes=[9], flutuacoes=flut) == 2


def test_nao_jogadas_tiram_quem_seria_o_melhor_pelo_pareamento():
    flut = {1: ["bye", "down"]}  # 2 e 3 sem histórico de flutuação: zero
    assert _bye(TRES, EMPATADOS, jogados=[(1, 2), (1, 3)]) == 1
    assert _bye(TRES, EMPATADOS, jogados=[(1, 2), (1, 3)], flutuacoes=flut) == 3


def test_repeticao_ainda_vem_antes_do_rating_quando_ha_nao_jogadas():
    flut = {1: ["bye"]}
    # Entre 2 e 3: tirar o 2 deixa 1 x 3 repetido; tirar o 3 deixa 1 x 2 inédito.
    assert _bye(RATING_INVERTIDO, EMPATADOS, flutuacoes=flut, jogados=[(1, 3)]) == 3


# --- 3. campo grande: só os empatados de menor rating ---------------------------
def _campo(total: int, empatados: int) -> tuple[list[dict], dict[int, float], list[tuple[int, int]]]:
    """`empatados` jogadores com 0 ponto, o resto com 1. O empatado de MAIOR rating
    (id = empatados) já enfrentou todo mundo: tirar ele é o único pareamento sem
    repetição — se ele estiver entre os candidatos."""
    jogadores = [_jogador(pid, 1000 + pid) for pid in range(1, total + 1)]
    pontos = {pid: (0.0 if pid <= empatados else 1.0) for pid in range(1, total + 1)}
    veterano = empatados
    jogados = [(veterano, outro) for outro in range(1, total + 1) if outro != veterano]
    return jogadores, pontos, jogados


@pytest.mark.parametrize(
    ("total", "empatados", "limite"),
    [
        (17, 5, 5),   # até 17: todos os empatados são candidatos
        (19, 5, 4),   # 18 a 31: só os 4 de menor rating
        (19, 4, 4),
        (31, 4, 4),
        (33, 4, 3),   # 32 a 64: só 3
        (33, 3, 3),
        (63, 3, 3),
        (65, 3, 2),   # acima de 64: só 2
        (65, 2, 2),
    ],
)
def test_limite_de_candidatos_pelo_tamanho_do_campo(total, empatados, limite):
    jogadores, pontos, jogados = _campo(total, empatados)
    escolhido = _bye(jogadores, pontos, jogados=jogados)
    if empatados <= limite:
        assert escolhido == empatados  # o veterano é candidato: tirar ele evita a repetição
    else:
        assert escolhido in range(1, limite + 1)  # cortado; o bye fica entre os de menor rating


@pytest.mark.parametrize(("nome_do_veterano", "candidato"), [("A", True), ("Z", False)])
def test_limite_corta_pelo_rating_e_depois_pelo_nome(nome_do_veterano, candidato):
    # Os 5 empatados têm o mesmo rating: o corte (4, com 19 jogadores) vai pelo nome.
    jogadores, pontos, jogados = _campo(19, 5)
    for jogador, nome in zip(jogadores[:5], ["e", "B", "c", "D", nome_do_veterano]):
        jogador["rating"] = 1500
        jogador["name"] = nome
    assert (_bye(jogadores, pontos, jogados=jogados) == 5) is candidato


# --- pela porta de entrada: swiss_pairings ------------------------------------
def test_swiss_pairings_da_o_bye_a_quem_evita_repeticao():
    pares = swiss_pairings(
        list(TRES), _tabela(EMPATADOS), {}, {}, {frozenset((1, 2)), frozenset((1, 3))}, set(), **PENALIDADES
    )
    byes = [p["white_player_id"] for p in pares if p["is_bye"]]
    jogos = [frozenset((p["white_player_id"], p["black_player_id"])) for p in pares if not p["is_bye"]]
    assert byes == [1]
    assert jogos == [frozenset((2, 3))]
