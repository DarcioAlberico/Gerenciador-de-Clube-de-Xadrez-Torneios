"""Banco levado para outro computador: o QR se refaz sozinho e o documento sempre sai.

Antes: a chave que assina o QR não se decifrava no outro Windows, e isso
derrubava o mural, o site e o relatório completo de toda rodada aberta, sem
saída — justo no segundo computador que o manual manda ter pronto.
"""
from __future__ import annotations

import base64
import sqlite3
import sys
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from src.core import dpapi
from src.services.constants import AppError
from src.services.qr_result_service import QR_KEY_SETTING, QRResultService
from tests.support.core_service_base import CoreServiceTestCase


class _Base(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(4)
        self.rodada = int(self.service.generate_next_round(self.tournament_id)["id"])
        self.mesa = int(self.db.get_pairings_for_round(self.rodada)[0]["id"])
        self.db.notices.drain()

    def _gravado(self) -> str:
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            return str(conexao.execute("SELECT value FROM app_settings WHERE key = ?", (QR_KEY_SETTING,)).fetchone()[0])

    def _token(self) -> str:
        return str(self.qr_result_service.result_url_for_pairing(self.tournament_id, self.mesa)["token"])

    def _exporta_tudo(self) -> None:
        saida = Path(self.temp_dir.name) / "saida"
        saida.mkdir(exist_ok=True)
        self.export_service.export_pairings(self.rodada, saida / "mural.pdf")
        self.export_service.export_pairings(self.rodada, saida / "mural.csv")
        self.export_service.export_table_cards(saida / "cartoes.pdf", 1, 2, self.rodada, True)
        self.export_service.export_site(self.tournament_id, saida / "site")
        for nome in ("mural.pdf", "mural.csv", "cartoes.pdf", "site/index.html"):
            self.assertGreater((saida / nome).stat().st_size, 0, nome)


@unittest.skipUnless(sys.platform.startswith("win"), "DPAPI só existe no Windows")
class OutroComputadorTest(_Base):
    def _chave_de_outro_windows(self) -> str:
        """O GUID da chave-mestra do blob passa a ser um que este usuário não tem."""
        blob = bytearray(base64.b64decode(self._gravado().removeprefix("dpapi$")))
        blob[30] ^= 0xFF
        ilegivel = "dpapi$" + base64.b64encode(bytes(blob)).decode("ascii")
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            conexao.execute("UPDATE app_settings SET value = ? WHERE key = ?", (ilegivel, QR_KEY_SETTING))
            conexao.commit()
        return ilegivel

    def test_exporta_com_chave_nova_avisa_e_audita(self) -> None:
        antigo = self._token()
        ilegivel = self._chave_de_outro_windows()

        self._exporta_tudo()

        self.assertNotEqual(ilegivel, self._gravado())
        (aviso,) = self.db.notices.drain()
        self.assertIn("imprima de novo", aviso)
        self.assertEqual(1, len(self.db.list_audit_events(action="qr_key_renewed")))
        with self.assertRaises(AppError):
            self.qr_result_service.submit_result(antigo, "1-0")
        self.assertEqual("submitted", self.qr_result_service.submit_result(self._token(), "1-0")["status"])

    def test_os_qr_ativos_de_todas_as_mesas_sao_cancelados(self) -> None:
        mesas = [int(item["id"]) for item in self.db.get_pairings_for_round(self.rodada)]
        for mesa in mesas:
            self.qr_result_service.result_url_for_pairing(self.tournament_id, mesa)
        self._chave_de_outro_windows()

        self._token()  # só a primeira mesa ganha QR novo

        self.assertIsNotNone(self.db.get_active_public_token_for_pairing(mesas[0]))
        self.assertIsNone(self.db.get_active_public_token_for_pairing(mesas[1]))

    def test_receber_um_envio_nao_troca_a_chave(self) -> None:
        """Quem manda o formulário é a rede: só o operador, ao gerar QR, renova a chave."""
        antigo = self._token()
        ilegivel = self._chave_de_outro_windows()
        with self.assertRaisesRegex(AppError, "QR novo"):
            self.qr_result_service.submit_result(antigo, "1-0")
        self.assertEqual(ilegivel, self._gravado())


class FalhaPassageiraTest(_Base):
    def test_erro_passageiro_nao_troca_a_chave_e_o_documento_sai(self) -> None:
        self._token()
        antes = self._gravado()
        with mock.patch.object(dpapi, "unprotect", side_effect=dpapi.SecretUnavailableError("RPC indisponível")):
            self._exporta_tudo()
        self.assertEqual(antes, self._gravado())
        (aviso,) = self.db.notices.drain()
        self.assertIn("sem QR", aviso)

    def test_qualquer_falha_do_qr_deixa_o_documento_sair(self) -> None:
        with mock.patch.object(QRResultService, "_signing_secret", side_effect=sqlite3.OperationalError("locked")):
            self._exporta_tudo()


if __name__ == "__main__":
    unittest.main()
