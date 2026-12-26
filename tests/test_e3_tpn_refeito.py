"""Gerar de novo a R1 de equipes depois de excluí-la.

O TPN gravado pela R1 excluída continuava valendo: a equipe inscrita depois ia
para o fim mesmo sendo a mais forte, o rating corrigido não contava, e a equipe
que desistiu ficava no calendário do todos-contra-todos perdendo por W.O. Sem
rodada nenhuma, só a correção do árbitro (EQ-01.5) sobrevive.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from src.services.pairing import team_swiss
from src.ui.screens.tournaments.teams.controller import TeamsController
from tests.support.core_service_base import CoreServiceTestCase


class NumeracaoDaR1Test(unittest.TestCase):
    EQUIPES = [
        {"id": 1, "name": "A", "pairing_number": 2},
        {"id": 2, "name": "B", "pairing_number": 5},
        {"id": 3, "name": "C", "pairing_number": None},
    ]
    SEMENTES = {1: 1500, 2: 1800, 3: 2400}

    def test_a_ordem_volta_a_sair_da_semente(self) -> None:
        self.assertEqual(
            {3: 1, 2: 2, 1: 3},
            team_swiss.first_round_pairing_numbers(self.EQUIPES, self.SEMENTES, keep_order=False),
        )

    def test_com_a_correcao_do_arbitro_a_ordem_gravada_fica_sem_buraco(self) -> None:
        self.assertEqual(
            {1: 1, 2: 2, 3: 3},
            team_swiss.first_round_pairing_numbers(self.EQUIPES, self.SEMENTES, keep_order=True),
        )


class R1RefeitaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tid = self.db.create_tournament("Equipes", rounds_count=3, competition_type="team")
        self.equipes = {nome: self._equipe(nome, rating) for nome, rating in (("A", 1900), ("B", 1800), ("C", 1700))}

    def _metodo(self, metodo: str) -> None:
        self.db.save_tournament_settings(self.tid, {"team_pairing_method": metodo, "team_boards_count": 2})

    def _equipe(self, nome: str, rating: int) -> int:
        equipe = self.team_service.create_team(self.tid, {"name": nome})
        for tabuleiro in (1, 2):
            jogador = self.db.create_player(self.tid, name=f"{nome}{tabuleiro}", rating=rating)
            self.team_service.add_player(equipe, jogador, tabuleiro)
        return equipe

    def _gerar_e_excluir(self) -> None:
        rodada = self.service.generate_next_round(self.tid)
        self.service.delete_generated_round(int(rodada["id"]), "refazer a primeira rodada")

    def _numeros(self) -> dict[str, int | None]:
        return {t["name"]: t["pairing_number"] for t in self.db.list_teams(self.tid, active_only=False)}

    def test_conta_quem_se_inscreveu_e_o_rating_corrigido(self) -> None:
        for metodo in ("swiss", "round_robin"):
            with self.subTest(metodo=metodo):
                self.setUp()
                self._metodo(metodo)
                self._gerar_e_excluir()
                self._equipe("D", 2400)
                with self.db.connect() as conexao:
                    conexao.execute("UPDATE players SET rating = 2300 WHERE name IN ('C1', 'C2')")
                self.service.generate_next_round(self.tid)
                self.assertEqual({"D": 1, "C": 2, "A": 3, "B": 4}, self._numeros())
                self.assertEqual(
                    {"D": 2400, "C": 2300, "A": 1900, "B": 1800},
                    {t["name"]: t["seed_rating"] for t in self.db.list_teams(self.tid)},
                )

    def test_equipe_que_desistiu_sai_do_calendario(self) -> None:
        self._metodo("round_robin")
        self._equipe("D", 1600)
        quinta = self._equipe("E", 1500)
        self._gerar_e_excluir()
        self.team_service.update_team(quinta, {"name": "E", "active": 0})
        rodada = self.service.generate_next_round(self.tid)
        confrontos = self.db.list_team_matches_for_round(int(rodada["id"]))
        self.assertEqual(2, len(confrontos), "quatro equipes jogam todas; sem folga nem W.O.")
        self.assertNotIn(quinta, {m[lado] for m in confrontos for lado in ("white_team_id", "black_team_id")})
        self.assertIsNone(self._numeros()["E"])

    def test_tpn_corrigido_pelo_arbitro_continua_valendo(self) -> None:
        self._metodo("swiss")
        self._gerar_e_excluir()
        self.team_service.swap_pairing_numbers(
            self.equipes["A"], self.equipes["C"], reason="sorteio do árbitro-chefe"
        )
        self._equipe("D", 2400)
        self.service.generate_next_round(self.tid)
        self.assertEqual({"C": 1, "B": 2, "A": 3, "D": 4}, self._numeros())
        self.service.delete_generated_round(int(self.db.get_latest_round(self.tid)["id"]), "refazer de novo")
        self.service.generate_next_round(self.tid)
        self.assertEqual({"C": 1, "B": 2, "A": 3, "D": 4}, self._numeros())

    def _numeros_na_tela_e_no_arquivo(self) -> dict[str, int]:
        """A coluna TPN da tela de Equipes e o registro 310 do TRF25: têm de dizer o mesmo."""
        tela = {
            linha[2]: linha[1]
            for linha in TeamsController(self.db, self.team_service, self.tid).team_rows()
            if linha[1]
        }
        arquivo = Path(self.temp_dir.name) / "equipes.trf"
        self.export_service.export_chess_results_trf25(self.tid, arquivo)
        registros = [r for r in arquivo.read_text(encoding="utf-8").splitlines() if r.startswith("310")]
        exportado = {r[8:40].strip(): int(r[4:7]) for r in registros}
        self.assertEqual(tela, {nome: tpn for nome, tpn in exportado.items() if nome in tela})
        return exportado

    def test_com_a_r1_excluida_tela_e_arquivo_dizem_os_numeros_que_ela_vai_usar(self) -> None:
        self._metodo("swiss")
        self._gerar_e_excluir()
        self._equipe("D", 2400)
        self.team_service.update_team(self.equipes["B"], {"name": "B", "active": 0})
        previstos = self._numeros_na_tela_e_no_arquivo()
        self.assertEqual({"D": 1, "A": 2, "C": 3, "B": 4}, previstos)
        self.service.generate_next_round(self.tid)
        self.assertEqual({"D": 1, "A": 2, "C": 3, "B": None}, self._numeros())

    def test_troca_com_a_r1_excluida_parte_dos_numeros_mostrados(self) -> None:
        self._metodo("swiss")
        self._gerar_e_excluir()
        self._equipe("D", 2400)
        self.team_service.swap_pairing_numbers(
            self.equipes["A"], self.equipes["C"], reason="sorteio do árbitro-chefe"
        )
        esperado = {"D": 1, "C": 2, "B": 3, "A": 4}
        self.assertEqual(esperado, self._numeros_na_tela_e_no_arquivo())
        self.service.generate_next_round(self.tid)
        self.assertEqual(esperado, self._numeros())
