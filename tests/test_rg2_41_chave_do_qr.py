"""RG2-41 — a chave que assina o QR é aleatória, por instalação, e guardada pela DPAPI.

Antes: a chave HMAC era ``sha256(operator_name + caminho do banco)`` — dois
valores que qualquer um adivinha ("Administrador", ``%LOCALAPPDATA%``...).

Agora: 32 bytes de ``secrets`` criados uma vez, gravados protegidos.

Súmula já impressa: o QR assinado com a chave antiga continua valendo **até
expirar** (8 h por padrão), desde que o token tenha sido registrado antes de a
chave nova existir — o árbitro não precisa reimprimir a rodada em andamento.
Token novo assinado com a chave antiga é recusado.
"""
from __future__ import annotations

import hmac
import sqlite3
import sys
import unittest
from contextlib import closing
from hashlib import sha256
from unittest import mock

from src.services.constants import AppError
from src.services.qr_result_service import QR_KEY_SETTING
from tests.support.core_service_base import CoreServiceTestCase


class _QrBase(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(2)
        rodada = self.service.generate_next_round(self.tournament_id)
        self.mesa = self.db.get_pairings_for_round(int(rodada["id"]))[0]

    def _chave_antiga(self) -> bytes:
        semente = str(self.db.get_app_settings().get("operator_name") or "albericus") + str(self.db.db_path)
        return sha256(semente.encode("utf-8")).digest()

    def _token_com_a_chave_antiga(self, criado_em: str) -> str:
        """Token como a versão anterior assinava, registrado no banco em ``criado_em``."""
        servico = self.qr_result_service
        token = servico._new_signed_token(self.tournament_id, self.mesa, secret=self._chave_antiga())
        self.db.create_public_token(
            token_hash=servico._token_hash(token),
            tournament_id=self.tournament_id,
            round_id=int(self.mesa["round_id"]),
            pairing_id=int(self.mesa["id"]),
            board_number=int(self.mesa.get("board_number") or 0),
            expires_at="2999-01-01 00:00:00",
            purpose=servico.PURPOSE,
        )
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            conexao.execute(
                "UPDATE public_tokens SET created_at = ? WHERE token_hash = ?", (criado_em, servico._token_hash(token))
            )
            conexao.commit()
        return token


class ChaveAleatoriaTest(_QrBase):
    def test_a_chave_nao_e_derivada_de_nome_e_caminho(self) -> None:
        token = self.qr_result_service.result_url_for_pairing(self.tournament_id, int(self.mesa["id"]))["token"]
        payload, assinatura = token.rsplit(":", 1)
        com_a_antiga = hmac.new(self._chave_antiga(), payload.encode("utf-8"), sha256).hexdigest()[:32]
        self.assertNotEqual(com_a_antiga, assinatura)
        self.assertEqual("submitted", self.qr_result_service.submit_result(token, "1-0")["status"])

    def _gravado(self) -> str:
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            (gravado,) = conexao.execute(
                "SELECT value FROM app_settings WHERE key = ?", (QR_KEY_SETTING,)
            ).fetchone()
        return str(gravado)

    @unittest.skipUnless(sys.platform.startswith("win"), "DPAPI só existe no Windows, onde o app é entregue")
    def test_a_chave_e_a_mesma_entre_aberturas_e_fica_protegida(self) -> None:
        primeira = self.qr_result_service._secret()
        self.assertEqual(32, len(primeira))
        self.assertEqual(primeira, self.qr_result_service._secret())
        gravado = self._gravado()
        self.assertTrue(gravado.startswith("dpapi$"))
        self.assertNotIn(primeira.hex(), gravado)

    def test_sem_dpapi_a_chave_e_gravada_com_aviso(self) -> None:
        with mock.patch.object(sys, "platform", "linux"), self.assertLogs("src.core.database", "WARNING") as aviso:
            primeira = self.qr_result_service._secret()
        self.assertEqual(primeira, self.qr_result_service._secret())
        self.assertTrue(any("Sem DPAPI" in linha for linha in aviso.output))


class SumulaJaImpressaTest(_QrBase):
    def test_qr_antigo_registrado_antes_da_chave_nova_continua_valendo(self) -> None:
        token = self._token_com_a_chave_antiga("2000-01-01 00:00:00")
        self.qr_result_service._secret()  # a chave nova passa a existir
        self.assertEqual("submitted", self.qr_result_service.submit_result(token, "1-0")["status"])

    def test_token_novo_assinado_com_a_chave_antiga_e_recusado(self) -> None:
        self.qr_result_service._secret()
        token = self._token_com_a_chave_antiga("2999-01-01 00:00:00")
        with self.assertRaisesRegex(AppError, "Assinatura"):
            self.qr_result_service.submit_result(token, "1-0")
