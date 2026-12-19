"""TRF de ida e volta: dupla ausência e elenco das equipes.

- A dupla ausência (``0F-0F``) sai certa no TRF (``-`` dos dois lados), mas a
  importação lia só uma das células e dava o ponto a um dos ausentes.
- O registro 310 do TRF25 era lido com as colunas do 013: a força e os pontos
  da equipe viravam números de jogador e a importação caía no banco.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from src.services.constants import player_full_name
from src.services.results_registry import RESULT_CODES, code_from_trf_letters
from src.services.trf_import import build_trf_rounds, parse_trf
from tests.support.core_service_base import CoreServiceTestCase


class ResultadoPelasDuasCelulasTest(unittest.TestCase):
    """O resultado da mesa é do PAR de letras, não de uma delas."""

    def test_todo_codigo_do_registro_volta_igual(self) -> None:
        for codigo, item in RESULT_CODES.items():
            with self.subTest(codigo=codigo):
                self.assertEqual(code_from_trf_letters(item.trf_white, item.trf_black), codigo)

    def test_celula_que_falta_usa_a_do_outro_lado(self) -> None:
        self.assertEqual(code_from_trf_letters("1", ""), "1-0")
        self.assertEqual(code_from_trf_letters("", "1"), "0-1")
        self.assertEqual(code_from_trf_letters("", "+"), "0F-1F")
        self.assertEqual(code_from_trf_letters("", ""), "")

    def test_letras_que_nao_formam_par_valem_pelos_pontos(self) -> None:
        # "Venceu" de um lado e "ausente" do outro: 1 a 0, sem partida jogada.
        self.assertEqual(code_from_trf_letters("1", "-"), "1F-0F")
        self.assertEqual(code_from_trf_letters("-", "1"), "0F-1F")
        self.assertEqual(code_from_trf_letters("+", "0"), "1F-0F")
        self.assertEqual(code_from_trf_letters("1", "L"), "1U-0U")
        # Derrota dupla: o ponto não pode ir para ninguém.
        self.assertEqual(code_from_trf_letters("0", "0"), "0F-0F")

    def test_letras_impossiveis_nao_viram_resultado(self) -> None:
        for brancas, pretas in (("1", "1"), ("+", "+"), ("=", "0"), ("1", "="), ("1", "?")):
            with self.subTest(brancas=brancas, pretas=pretas):
                self.assertEqual(code_from_trf_letters(brancas, pretas), "")


class CelulasDaMesaTest(unittest.TestCase):
    def _ler(self, brancas: str, pretas: str):
        conteudo = "\n".join(
            [
                "012 Teste",
                f"001    1      {'A':<33} {1500:>4}{'':<27} {0.0:>4}    1     2 w {brancas}",
                f"001    2      {'B':<33} {1500:>4}{'':<27} {0.0:>4}    2     1 b {pretas}",
            ]
        )
        lido = parse_trf(conteudo)
        ((_rodada, (mesa,)),) = build_trf_rounds(lido["players"], {1: 10, 2: 20})
        return mesa, lido["warnings"]

    def test_par_coerente_nao_avisa(self) -> None:
        for brancas, pretas, codigo in (("-", "-", "0F-0F"), ("+", "-", "1F-0F"), ("1", "0", "1-0"), ("½", "=", "1/2-1/2")):
            with self.subTest(codigo=codigo):
                mesa, avisos = self._ler(brancas, pretas)
                self.assertEqual(mesa["result"], codigo)
                self.assertEqual(avisos, [])

    def test_par_impossivel_avisa_uma_vez_e_deixa_a_mesa_aberta(self) -> None:
        mesa, avisos = self._ler("1", "1")
        self.assertEqual(mesa["result"], "")
        self.assertEqual(len(avisos), 1)
        self.assertIn("sem resultado", avisos[0])

    def test_par_aproximado_entra_pelos_pontos_e_avisa(self) -> None:
        mesa, avisos = self._ler("0", "0")
        self.assertEqual(mesa["result"], "0F-0F")
        self.assertEqual(len(avisos), 1)
        self.assertIn("0F-0F", avisos[0])


class IdaEVoltaTest(CoreServiceTestCase):
    def _importar(self, exportar, tournament_id: int) -> int:
        arquivo = Path(self.temp_dir.name) / "torneio.trf"
        exportar(tournament_id, arquivo)
        resultado = self.import_service.import_trf(arquivo)
        self.assertEqual(resultado["warnings"], [])
        return int(resultado["tournament_id"])

    def test_dupla_ausencia_nao_da_ponto_a_ninguem(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        rodada = self.db.list_rounds(self.tournament_id)[0]["id"]
        mesas = self.db.get_pairings_for_round(rodada)
        for mesa, codigo in zip(mesas, ("0F-0F", "0F-1F")):
            self.service.update_result(self.tournament_id, mesa["id"], codigo)
        self.service.close_round(self.tournament_id, rodada)
        original = {s["name"]: s["points"] for s in self.service.standings(self.tournament_id)}

        for exportar in (self.export_service.export_trf, self.export_service.export_chess_results_trf25):
            with self.subTest(formato=exportar.__name__):
                novo = self._importar(exportar, self.tournament_id)
                self.assertEqual({s["name"]: s["points"] for s in self.service.standings(novo)}, original)
                rodada_nova = self.db.list_rounds(novo)[0]["id"]
                self.assertEqual(
                    sorted(m["result"] for m in self.db.get_pairings_for_round(rodada_nova)),
                    ["0F-0F", "0F-1F"],
                )

    def _elencos(self, tournament_id: int) -> dict[str, list[str]]:
        return {
            equipe["name"]: [
                player_full_name({"name": j["player_name"], "surname": j["player_surname"]})
                for j in sorted(self.db.list_team_players(equipe["id"]), key=lambda j: j["board_number"])
            ]
            for equipe in self.db.list_teams(tournament_id)
        }

    def test_equipes_voltam_com_o_mesmo_elenco(self) -> None:
        tournament_id, _equipes = self._create_team_tournament(4, 2)
        self.service.generate_next_round(tournament_id)
        rodada = self.db.list_rounds(tournament_id)[0]["id"]
        for confronto in self.db.list_team_matches_for_round(rodada):
            for mesa in self.db.list_team_boards(confronto["id"]):
                self.service.update_result(tournament_id, mesa["id"], "1-0")
        self.service.close_round(tournament_id, rodada)
        original = self._elencos(tournament_id)
        self.assertEqual(len(original), 4)

        for exportar in (self.export_service.export_trf, self.export_service.export_chess_results_trf25):
            with self.subTest(formato=exportar.__name__):
                self.assertEqual(self._elencos(self._importar(exportar, tournament_id)), original)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
