"""RG2-40 — dois envios simultâneos da mesma mesa pelo QR deixam um pendente só.

Antes: ``submit_result`` conferia "já existe envio pendente?" e inseria sem
transação nem ``UNIQUE``. Dois celulares lendo o mesmo QR ao mesmo tempo
passavam os dois pela conferência e gravavam dois pendentes — o árbitro via
duas versões da mesma mesa.

Agora: a conferência e a gravação estão numa transação (o ``@atomic`` veio no
RG2-25) e o banco tem um índice ``UNIQUE(pairing_id) WHERE status = 'submitted'``
(migração v63, que resolve as duplicatas antigas) — a garantia fica na
estrutura, não só na ordem das chamadas.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import closing
from pathlib import Path

from src.core.database import Database
from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class _QrBase(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(2)
        rodada = self.service.generate_next_round(self.tournament_id)
        self.mesa = self.db.get_pairings_for_round(int(rodada["id"]))[0]
        self.token = self.qr_result_service.result_url_for_pairing(self.tournament_id, int(self.mesa["id"]))["token"]

    def _pendentes(self) -> list[dict]:
        return self.qr_result_service.pending_submissions(self.tournament_id)


class EnvioSimultaneoTest(_QrBase):
    def test_dois_envios_ao_mesmo_tempo_deixam_um_pendente(self) -> None:
        # Os dois param depois de conferir "não há pendente" e antes de gravar:
        # é a janela da corrida. Com a transação, o segundo nem chega à conferência
        # até o primeiro gravar — a barreira vence o prazo e ele segue sozinho.
        barreira = threading.Barrier(2, timeout=1.0)
        conferir = self.qr_result_service._has_pending_submission

        def conferir_e_esperar(token_row):
            pendente = conferir(token_row)
            try:
                barreira.wait()
            except threading.BrokenBarrierError:  # silencioso: o outro envio já está serializado (é o esperado)
                pass
            return pendente

        self.qr_result_service._has_pending_submission = conferir_e_esperar  # type: ignore[method-assign]
        resultados: list[object] = []

        def enviar(resultado: str) -> None:
            try:
                resultados.append(self.qr_result_service.submit_result(self.token, resultado, submitter="Celular"))
            except Exception as exc:  # silencioso: devolvido ao teste (o assert lê `resultados`)
                resultados.append(exc)

        threads = [threading.Thread(target=enviar, args=(r,)) for r in ("1-0", "0-1")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(15)

        self.assertEqual(1, len(self._pendentes()))
        erros = [item for item in resultados if isinstance(item, Exception)]
        self.assertEqual(1, len(erros), resultados)
        self.assertIsInstance(erros[0], AppError, "o segundo recebe a mensagem da casa, não um IntegrityError")


class MigracaoV63Test(CoreServiceTestCase):
    def test_banco_com_dois_pendentes_da_mesma_mesa_fica_com_o_mais_antigo(self) -> None:
        self._create_players(2)
        rodada = self.service.generate_next_round(self.tournament_id)
        mesa = self.db.get_pairings_for_round(int(rodada["id"]))[0]
        caminho = Path(self.db.db_path)
        with closing(sqlite3.connect(caminho)) as conexao:
            conexao.execute("DROP INDEX IF EXISTS idx_result_submissions_one_pending")
            for resultado, quando in (("1-0", "2026-11-01 10:00:00"), ("0-1", "2026-11-01 10:00:05")):
                conexao.execute(
                    "INSERT INTO result_submissions (tournament_id, round_id, pairing_id, board_number, "
                    "submitted_result, status, submitted_at) VALUES (?, ?, ?, 1, ?, 'submitted', ?)",
                    (self.tournament_id, int(rodada["id"]), int(mesa["id"]), resultado, quando),
                )
            conexao.execute("PRAGMA user_version = 62")
            conexao.commit()

        banco = Database(caminho, backup_dir=self.backup_dir)

        pendentes = banco.list_result_submissions(tournament_id=self.tournament_id, status="submitted")
        self.assertEqual(["1-0"], [item["submitted_result"] for item in pendentes])
        (recusado,) = banco.list_result_submissions(tournament_id=self.tournament_id, status="rejected")
        self.assertIn("duplicado", recusado["reason"])
        with closing(sqlite3.connect(caminho)) as conexao:
            with self.assertRaises(sqlite3.IntegrityError):
                conexao.execute(
                    "INSERT INTO result_submissions (tournament_id, round_id, pairing_id, board_number, "
                    "submitted_result, status, submitted_at) VALUES (?, ?, ?, 1, '1-0', 'submitted', 'x')",
                    (self.tournament_id, int(rodada["id"]), int(mesa["id"])),
                )
