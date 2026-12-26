"""Motor de desempate próprio: rodada sem linha e folga de equipe.

O progressivo soma o acumulado depois de CADA rodada do torneio. Quem saiu não
tem linha nas rodadas seguintes, e elas eram puladas: o jogador perdia pontos no
critério só por ter saído, e quem o enfrentou perdia no progressivo dos
adversários. E a folga de meio ponto ou de zero contava como vitória da equipe.
"""

from __future__ import annotations

import unittest

from src.services.pairing import calculate_player_standings, calculate_team_standings

_TORNEIO = {"bye_points": 1.0}
_SEQUENCIA = [{"code": "cumulative", "params": {}}, {"code": "cumulative_opp", "params": {}}]


def _jogador(numero: int, **extra: object) -> dict:
    return {"id": numero, "name": f"J{numero}", "club": "", "category": "", "active": 1,
            "rating": 2000 - numero * 10, **extra}


def _jogo(rodada: int, brancas: int, pretas: int | None, resultado: str) -> dict:
    return {"id": rodada * 100 + brancas, "round_number": rodada, "white_player_id": brancas,
            "black_player_id": pretas, "result": resultado, "is_bye": int(pretas is None)}


def _criterios(jogadores: list[dict], jogos: list[dict]) -> dict[int, dict]:
    tabela = calculate_player_standings(_TORNEIO, jogadores, jogos, sequence=_SEQUENCIA)
    return {int(linha["player_id"]): linha["tiebreak_values"] for linha in tabela}


class ProgressivoTest(unittest.TestCase):
    def test_rodadas_depois_da_saida_repetem_o_acumulado(self) -> None:
        # J1 empata com J2 na R1 e sai; J2 e J3 jogam mais quatro rodadas.
        jogos = [_jogo(1, 1, 2, "1/2-1/2"), _jogo(1, 3, None, "BYE")]
        jogos += [_jogo(rodada, 2, 3, "0-1") for rodada in range(2, 6)]
        valores = _criterios([_jogador(1), _jogador(2), _jogador(3)], jogos)

        self.assertEqual(2.5, valores[1]["cumulative"])
        # J2 enfrentou J1 (2,5) uma vez e J3 (1+2+3+4+5) quatro vezes.
        self.assertEqual(2.5 + 4 * 15.0, valores[2]["cumulative_opp"])

    def test_pontos_do_entrante_tardio_sao_das_rodadas_que_ele_perdeu(self) -> None:
        # J3 entra na R3 com 1 ponto (½ por rodada perdida) e ganha a única que joga.
        jogos = [_jogo(1, 1, 2, "1-0"), _jogo(2, 1, 2, "1-0"), _jogo(3, 3, 1, "1-0")]
        valores = _criterios([_jogador(1), _jogador(2), _jogador(3, starting_points=1.0)], jogos)

        self.assertEqual(0.5 + 1.0 + 2.0, valores[3]["cumulative"])

    def test_falta_depois_de_entrar_nao_e_rodada_perdida(self) -> None:
        """Perdidas são as anteriores à rodada de ENTRADA, não à primeira mesa."""
        base = [_jogo(rodada, 1, 2, "1-0") for rodada in range(1, 6)]
        for entrada, pontos, jogos, esperado in (
            (3, 1.0, [_jogo(4, 3, 1, "1-0"), _jogo(5, 3, 1, "1-0")], 0.5 + 1 + 1 + 2 + 3),
            (3, 1.0, [], 0.5 + 1 + 1 + 1 + 1),
            (4, 3.0, [_jogo(5, 3, 1, "1-0")], 1 + 2 + 3 + 3 + 4),
            # Inscrito depois da última rodada fechada: os pontos cabem nas que houve.
            (7, 2.5, [], 0.5 + 1 + 1.5 + 2 + 2.5),
        ):
            with self.subTest(entrada=entrada, jogos=len(jogos)):
                tardio = _jogador(3, starting_points=pontos, entry_round=entrada)
                valores = _criterios([_jogador(1), _jogador(2), tardio], base + jogos)
                self.assertAlmostEqual(esperado, valores[3]["cumulative"], places=2)


class FolgaDeEquipeTest(unittest.TestCase):
    def test_so_a_folga_de_ponto_inteiro_conta_como_vitoria(self) -> None:
        for resultado, vitorias in (("BYE", 1), ("F", 1), ("H", 0), ("Z", 0)):
            with self.subTest(resultado=resultado):
                confronto = {
                    "id": 1, "round_number": 1, "white_team_id": 1, "black_team_id": None,
                    "is_bye": 1, "result": resultado,
                    "white_match_points": 2.0, "black_match_points": 0.0,
                    "white_game_points": 4.0, "black_game_points": 0.0,
                }
                equipe = {"id": 1, "name": "A", "club": "", "captain": "", "active": 1}
                self.assertEqual(vitorias, calculate_team_standings({}, [equipe], [confronto])[0]["wins"])


if __name__ == "__main__":
    unittest.main()
