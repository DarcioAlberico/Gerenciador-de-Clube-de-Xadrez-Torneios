"""A súmula QR vale para a mesa como foi impressa.

Trocadas as cores ou um jogador, o "1-0" enviado antes passava a dar a vitória
ao adversário quando o árbitro aprovava.
"""
from __future__ import annotations

import unittest
from unittest import mock

from src.core.services import QRResultService
from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class QrDepoisDaTrocaTest(CoreServiceTestCase):
    MOTIVO = "cores trocadas na mesa pelo árbitro"

    def setUp(self) -> None:
        super().setUp()
        self._create_players(6)
        self.qr = QRResultService(self.db, self.service)
        self.rodada = int(self.service.generate_next_round(self.tournament_id)["id"])
        self.mesas = [int(m["id"]) for m in self.db.get_pairings_for_round(self.rodada)]
        self.tokens = {m: self.qr.result_url_for_pairing(self.tournament_id, m)["token"] for m in self.mesas}

    def _status(self, envio: dict) -> str:
        return str(self.db.get_result_submission(int(envio["id"]))["status"])

    def _trocar_cores(self, mesa: int) -> None:
        self.service.swap_pairing_colors(self.tournament_id, self.rodada, mesa, reason=self.MOTIVO)

    def test_trocar_cores_rejeita_o_envio_e_cancela_o_qr(self) -> None:
        mesa, outra = self.mesas[0], self.mesas[1]
        envio = self.qr.submit_result(self.tokens[mesa], "1-0", "Pai")
        envio_da_outra = self.qr.submit_result(self.tokens[outra], "1-0", "Mãe")
        self._trocar_cores(mesa)

        self.assertEqual("rejected", self._status(envio))
        with self.assertRaises(AppError):
            self.qr.approve_submission(int(envio["id"]))
        with self.assertRaises(AppError):
            self.qr.submit_result(self.tokens[mesa], "1-0")
        self.assertEqual("", self.db.get_pairing(mesa)["result"])
        self.assertEqual("submitted", self._status(envio_da_outra))

        novo = self.qr.result_url_for_pairing(self.tournament_id, mesa)["token"]
        self.assertEqual("submitted", self.qr.submit_result(novo, "0-1")["status"])
        rejeicao = self.db.list_audit_events(self.tournament_id, action="result_submission_rejected")
        self.assertEqual([self.MOTIVO in rejeicao[0]["reason"], 1], [True, len(rejeicao)])
        revogacao = self.db.list_audit_events(self.tournament_id, action="public_result_tokens_revoked")
        self.assertEqual(1, len(revogacao))

    def test_trocar_jogador_alcanca_as_duas_mesas(self) -> None:
        origem, destino = self.mesas[0], self.mesas[1]
        envio = self.qr.submit_result(self.tokens[destino], "1-0")
        substituto = int(self.db.get_pairing(destino)["white_player_id"])
        self.service.adjust_pairing_player(
            self.tournament_id, self.rodada, origem, "white", substituto, reason="sentaram trocados"
        )
        self.assertEqual("rejected", self._status(envio))
        for mesa in (origem, destino):
            with self.assertRaises(AppError):
                self.qr.submit_result(self.tokens[mesa], "1-0")
        self.assertEqual("submitted", self.qr.submit_result(self.tokens[self.mesas[2]], "1-0")["status"])

    def test_sem_qr_a_troca_nao_gera_evento(self) -> None:
        for mesa in self.mesas:
            token = self.db.get_active_public_token_for_pairing(mesa)
            self.db.update_public_token_status(int(token["id"]), "revoked")
        self._trocar_cores(self.mesas[0])
        self.assertEqual([], self.db.list_audit_events(self.tournament_id, action="public_result_tokens_revoked"))

    def test_falha_no_meio_desfaz_a_troca(self) -> None:
        mesa = self.mesas[0]
        antes = self.db.get_pairing(mesa)["white_player_id"]
        self.qr.submit_result(self.tokens[mesa], "1-0")
        with mock.patch.object(self.db, "update_result_submission_status", side_effect=RuntimeError("falha injetada")):
            with self.assertRaises(RuntimeError):
                self._trocar_cores(mesa)
        self.assertEqual(antes, self.db.get_pairing(mesa)["white_player_id"])
        self.assertIsNotNone(self.db.get_active_public_token_for_pairing(mesa))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
