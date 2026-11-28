"""RG2-40 — fechar a rodada não segura a escrita do banco enquanto o Gacrux calcula.

Antes: ``close_round`` calculava a classificação (o Gacrux, em subprocesso)
DENTRO do ``BEGIN IMMEDIATE``. Com o cálculo lento, a thread da reconciliação
ou o servidor de resultados esperavam o ``busy_timeout`` e falhavam com
"database is locked" — contra o docstring do próprio reconciliador, que já
calcula fora e grava dentro.

Agora: a classificação é calculada antes, "como se a rodada estivesse
fechada"; a transação só grava e confere que a rodada não mudou no meio.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from unittest import mock

from src.core import database as database_module
from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase

ESPERA_DO_BANCO_MS = 500
CALCULO_LENTO_S = 1.5


class _CalculoLento:
    """Faz cada cálculo da classificação demorar mais que o ``busy_timeout`` do banco."""

    def __init__(self, servico, nome: str) -> None:
        self.original = getattr(servico, nome)

    def __call__(self, *args, **kwargs):
        time.sleep(CALCULO_LENTO_S)
        return self.original(*args, **kwargs)


class _Base(CoreServiceTestCase):
    def _gravar_de_outra_thread_durante(self, fechar) -> list[str]:
        """Grava sem parar numa outra thread enquanto ``fechar`` roda; devolve as recusas."""
        recusas: list[str] = []
        terminou = threading.Event()

        def gravador() -> None:
            while not terminou.is_set():
                try:
                    self.db.save_app_settings({"operator_name": "Outra Thread"})
                except sqlite3.OperationalError as exc:  # silencioso: devolvido ao teste (o assert lê `recusas`)
                    recusas.append(str(exc))
                time.sleep(0.05)

        with mock.patch.object(database_module, "BUSY_TIMEOUT_MS", ESPERA_DO_BANCO_MS):
            thread = threading.Thread(target=gravador)
            thread.start()
            try:
                fechar()
            finally:
                terminou.set()
                thread.join(10)
        return recusas


class FechamentoIndividualTest(_Base):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(4)
        self.rodada = self.service.generate_next_round(self.tournament_id)
        for mesa in self.db.get_pairings_for_round(int(self.rodada["id"])):
            self.service.update_result(self.tournament_id, int(mesa["id"]), "1-0")

    def test_gravacao_de_outra_thread_conclui_durante_o_calculo(self) -> None:
        calculo = _CalculoLento(self.service, "_standings")
        with mock.patch.object(self.service, "_standings", side_effect=calculo):
            recusas = self._gravar_de_outra_thread_durante(
                lambda: self.service.close_round(self.tournament_id, int(self.rodada["id"]))
            )
        self.assertEqual([], recusas)
        self.assertEqual("Outra Thread", self.db.get_app_settings()["operator_name"])
        self.assertEqual("closed", self.db.get_round(int(self.rodada["id"]))["status"])

    def test_o_retrato_conta_a_rodada_que_esta_sendo_fechada(self) -> None:
        self.service.close_round(self.tournament_id, int(self.rodada["id"]))
        (retrato,) = self.db.list_standings_snapshots(self.tournament_id)
        depois = self.service._standings(self.tournament_id, up_to_round=1)
        self.assertEqual(json.loads(self.db._canonical_json(depois)), json.loads(retrato["standings_json"]))
        self.assertEqual([0.0, 0.0, 1.0, 1.0], sorted(float(item["points"]) for item in depois))

    def test_resultado_mudado_durante_o_calculo_nao_fecha_com_retrato_velho(self) -> None:
        mesa = self.db.get_pairings_for_round(int(self.rodada["id"]))[0]
        original = self.service._standings

        def calculo_e_correcao(*args, **kwargs):
            resultado = original(*args, **kwargs)
            if kwargs.get("closing_round_id"):
                # o árbitro corrige a mesa enquanto o fechamento calcula
                self.db.update_pairing_result(int(mesa["id"]), "0-1")
            return resultado

        with mock.patch.object(self.service, "_standings", side_effect=calculo_e_correcao):
            with self.assertRaisesRegex(AppError, "mudou"):
                self.service.close_round(self.tournament_id, int(self.rodada["id"]))
        self.assertEqual("generated", self.db.get_round(int(self.rodada["id"]))["status"])
        self.assertEqual([], self.db.list_standings_snapshots(self.tournament_id))


class FechamentoPorEquipesTest(_Base):
    def setUp(self) -> None:
        super().setUp()
        self.tid, _equipes = self._create_team_tournament(teams_count=4, boards_count=2)
        self.rodada = self.service.generate_next_round(self.tid)
        for confronto in self.db.list_team_matches_for_round(self.rodada["id"]):
            for tabuleiro in self.db.list_team_boards(int(confronto["id"])):
                self.service.update_result(self.tid, int(tabuleiro["id"]), "1-0")

    def test_gravacao_de_outra_thread_conclui_durante_o_calculo(self) -> None:
        calculo = _CalculoLento(self.service, "_team_standings")
        with mock.patch.object(self.service, "_team_standings", side_effect=calculo):
            recusas = self._gravar_de_outra_thread_durante(
                lambda: self.service.close_round(self.tid, int(self.rodada["id"]))
            )
        self.assertEqual([], recusas)
        self.assertEqual("closed", self.db.get_round(int(self.rodada["id"]))["status"])

    def test_o_retrato_conta_os_confrontos_da_rodada_que_esta_sendo_fechada(self) -> None:
        self.service.close_round(self.tid, int(self.rodada["id"]))
        (retrato,) = self.db.list_standings_snapshots(self.tid)
        depois = self.service._team_standings(self.tid)
        self.assertEqual(json.loads(self.db._canonical_json(depois)), json.loads(retrato["standings_json"]))
        self.assertTrue(all(float(item["match_points"]) > 0 for item in depois), "a rodada fechada conta")
