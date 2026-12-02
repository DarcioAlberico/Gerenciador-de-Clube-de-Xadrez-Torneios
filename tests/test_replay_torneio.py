"""Replay de torneio (RGS F0.3, spec §11): `src/services/pairing/replay.py` e `scripts/replay_torneio.py`.

As funções puras (ler as saídas dos motores, montar e comparar a linha de base)
são testadas sem motor. O replay de verdade roda o Gacrux (marcador ``gacrux``)
e, se o binário estiver na máquina, o bbpPairings.

Fixtures (``tests/fixtures/replay``): um torneio de 13 jogadores e 5 rodadas
gerado pelo ``bbpPairings -g`` (PAB, ausência de ½ ponto e W.O.), com a posição
publicada recalculada pelo Gacrux com ``PTS BH/C1 BH SB``. ``pareamento_alterado``
troca dois pares da rodada 3 (5-2 e 6-4 viram 5-4 e 6-2); ``posicao_trocada``
inverte o 1º e o 2º publicados.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import pytest

from src.services.pairing.replay import (
    Divergencia,
    Resultado,
    classificacao_gacrux,
    comparar,
    gerar_linha_de_base,
    ler_linha_de_base,
    ler_saida_bbp,
    para_o_bbp,
    pareamento_bbp,
    pareamento_gacrux,
    publicado,
    replay,
    rodadas_no_trf,
)

RAIZ = Path(__file__).resolve().parents[1]
FIXTURES = RAIZ / "tests" / "fixtures" / "replay"
DESEMPATES = ["BH/C1", "BH", "SB"]
BBP = RAIZ / "bbpPairings-6.0.0" / ".bin" / "v6.0.0" / "extract" / "bbpPairings-v6.0.0" / "bbpPairings.exe"

SAIDA_BBP = """t.trf: Round #1
t.trf: Round #2
t.trf: Round #3
  Checker pairings        Tournament pairings
      5 -   2                  5 -   4
      6 -   4                  6 -   2
      9 -   0                  9 -   0

t.trf: Round #4
"""


class FuncoesPurasTest(unittest.TestCase):
    def test_saida_do_bbp_so_lista_o_que_difere(self) -> None:
        rodadas = ler_saida_bbp(SAIDA_BBP)
        self.assertEqual([1, 2, 3, 4], sorted(rodadas))
        motor, torneio = rodadas[3]
        self.assertEqual({(5, 2), (6, 4), (9, 0)}, motor)
        self.assertEqual({(5, 4), (6, 2), (9, 0)}, torneio)
        (divergencia,) = pareamento_bbp(SAIDA_BBP, "t.trf")
        self.assertEqual((3, "bbp"), (divergencia.rodada, divergencia.motor))
        self.assertEqual("jogado 5-4, 6-2 | motor 5-2, 6-4", divergencia.detalhe)  # o PAB igual não entra

    def test_saida_do_gacrux_compara_current_com_pairs(self) -> None:
        dados = {"pairingResult": {"roundpairing": [
            {"round": 1, "pairs": [[1, 2], [3, 0]], "current": [[1, 2], [3, 0]]},
            {"round": 2, "pairs": [[2, 1], [0, 3]], "current": [[2, 3], [1, 0]]},
        ]}}  # fmt: skip
        achados = pareamento_gacrux(dados, "t.trf", rodadas=3)
        self.assertEqual(
            [
                Divergencia("t.trf", "pareamento", "gacrux", 2, "jogado 1-PAB, 2-3 | motor 2-1, 3-PAB"),
                Divergencia("t.trf", "nao_verificado", "gacrux", 3, "o verificador não devolveu a rodada"),
            ],
            achados,
        )

    def test_trf_com_cr_e_valores_publicados(self) -> None:
        texto = (FIXTURES / "ok.trf").read_text(encoding="utf-8").replace("\r\n", "\r")
        self.assertEqual(5, rodadas_no_trf(texto))
        valores = publicado(texto)
        self.assertEqual(13, len(valores))
        self.assertEqual(1, min(posicao for _, posicao in valores.values()))
        convertido = para_o_bbp(texto)
        self.assertIn("\r\nXXR 5\r\n", convertido)
        self.assertNotIn("\r\r", convertido)

    def test_classificacao_compara_pontos_e_so_com_desempates_a_posicao(self) -> None:
        dados = {"tiebreakResult": {"competitors": [
            {"cid": 1, "rank": 2, "tiebreakScore": ["3.0"]},
            {"cid": 2, "rank": 1, "tiebreakScore": ["3.5"]},
        ]}}  # fmt: skip
        publicados = {1: ("3.0", 1), 2: ("3.0", 2)}
        self.assertEqual(
            ["jogador 2: publicado 3.0, calculado 3.5"],
            [d.detalhe for d in classificacao_gacrux(dados, publicados, "t.trf", com_posicao=False)],
        )
        self.assertEqual(
            {"pontos", "posicao"}, {d.tipo for d in classificacao_gacrux(dados, publicados, "t.trf", com_posicao=True)}
        )

    def test_linha_de_base_ida_e_volta_e_so_encolhe(self) -> None:
        a = Divergencia("t.trf", "pareamento", "gacrux", 3, "jogado 5-4 | motor 5-2")
        b = Divergencia("t.trf", "posicao", "gacrux", 0, "jogador 2: publicado 2º, calculado 1º")
        outra = Divergencia("u.trf", "pontos", "gacrux", 0, "jogador 7: publicado 1.0, calculado 1.5")
        texto = gerar_linha_de_base([Resultado("t.trf", 5, [a, b])], "2026-12-02", "python x", mantidas=[outra])
        self.assertEqual({a, b, outra}, ler_linha_de_base(texto))
        self.assertIn("só pode encolher", texto)
        novas, resolvidas = comparar([b, Divergencia("t.trf", "pareamento", "bbp", 3, "x")], {a, b})
        self.assertEqual((["bbp"], [a]), ([d.motor for d in novas], resolvidas))

    def test_linha_de_base_vazia(self) -> None:
        texto = gerar_linha_de_base([], "2026-12-02", "python x")
        self.assertEqual(set(), ler_linha_de_base(texto))
        self.assertIn("Nenhum torneio no replay ainda", texto)
        self.assertEqual(set(), ler_linha_de_base("arquivo sem bloco"))


@pytest.mark.gacrux
class ReplayComMotorTest(unittest.TestCase):
    def _replay(self, nome: str) -> Resultado:
        return replay(FIXTURES / nome, bbp=BBP if BBP.exists() else None, desempates=DESEMPATES)

    def test_torneio_correto_nao_diverge(self) -> None:
        resultado = self._replay("ok.trf")
        self.assertEqual((5, []), (resultado.rodadas, resultado.divergencias))
        self.assertFalse([a for a in resultado.avisos if "Gacrux" in a], resultado.avisos)

    def test_rodada_alterada_diverge_nos_dois_motores(self) -> None:
        resultado = self._replay("pareamento_alterado.trf")
        pareamento = [d for d in resultado.divergencias if d.tipo == "pareamento"]
        esperado = "jogado 5-4, 6-2 | motor 5-2, 6-4"
        motores = ["bbp", "gacrux"] if BBP.exists() else ["gacrux"]
        self.assertEqual([(m, 3, esperado) for m in motores], [(d.motor, d.rodada, d.detalhe) for d in pareamento])

    def test_posicao_publicada_errada(self) -> None:
        resultado = self._replay("posicao_trocada.trf")
        self.assertEqual(
            ["jogador 2: publicado 2º, calculado 1º", "jogador 5: publicado 1º, calculado 2º"],
            [d.detalhe for d in resultado.divergencias],
        )

    def test_sem_desempates_so_confere_pontos(self) -> None:
        resultado = replay(FIXTURES / "posicao_trocada.trf", bbp=None, desempates=())
        self.assertEqual([], resultado.divergencias)
        self.assertIn("posição não conferida: informe a lista de desempates do torneio", resultado.avisos)
        self.assertIn("pareamento pelo bbpPairings não verificado: executável não informado", resultado.avisos)


def _script():
    especificacao = importlib.util.spec_from_file_location("replay_torneio", RAIZ / "scripts" / "replay_torneio.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


@pytest.mark.gacrux
def test_linha_de_comando_grava_compara_e_recusa_crescer(tmp_path: Path) -> None:
    script = _script()
    base = tmp_path / "REPLAY_BASELINE.md"
    comum = ["--sem-bbp", "--desempates", "BH/C1 BH SB", "--linha-de-base", str(base)]
    trocada = str(FIXTURES / "posicao_trocada.trf")

    assert script.main([trocada, *comum, "--gravar"]) == 0  # primeira gravação aceita o que houver
    assert len(ler_linha_de_base(base.read_text(encoding="utf-8"))) == 2
    assert script.main([trocada, *comum]) == 0  # nada novo
    assert script.main([str(FIXTURES / "pareamento_alterado.trf"), *comum]) == 1  # outro torneio: tudo novo
    assert script.main([str(FIXTURES / "pareamento_alterado.trf"), *comum, "--gravar"]) == 1  # não cresce
    assert script.main([str(FIXTURES / "pareamento_alterado.trf"), *comum, "--gravar", "--forcar"]) == 0
    registradas = ler_linha_de_base(base.read_text(encoding="utf-8"))
    assert {d.arquivo for d in registradas} == {"posicao_trocada.trf", "pareamento_alterado.trf"}  # a outra ficou


def test_linha_de_comando_sem_arquivo(tmp_path: Path) -> None:
    script = _script()
    assert script.main([str(tmp_path / "nao_existe.trf"), "--sem-bbp"]) == 2
