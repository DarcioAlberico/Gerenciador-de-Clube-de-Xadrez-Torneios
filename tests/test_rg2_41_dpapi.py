"""RG2-41 — senha que a DPAPI não conseguiu proteger não é gravada em claro, calada.

Antes: ``_protect_secret`` devolvia o próprio valor quando ``CryptProtectData``
falhava — a senha do SMTP ou do FTP ia para o banco em texto puro, e ninguém
sabia. Na leitura, um valor que não se decifrava virava ``""`` sem aviso.

Agora: a falha na gravação recusa com mensagem (o mesmo ``ValueError`` das
outras recusas de ``save_app_settings``, RG2-01/26) e nada é gravado; a falha
na leitura fica no log.
"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from src.core.database import Database


@unittest.skipUnless(sys.platform.startswith("win"), "DPAPI só existe no Windows")
class DpapiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.pasta.name) / "albericus.db", backup_dir=Path(self.pasta.name) / "b")

    def tearDown(self) -> None:
        self.pasta.cleanup()

    def _valor_gravado(self, chave: str) -> str | None:
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            linha = conexao.execute("SELECT value FROM app_settings WHERE key = ?", (chave,)).fetchone()
        return None if linha is None else str(linha[0])

    def test_senha_protegida_nao_fica_em_claro(self) -> None:
        self.db.save_app_settings({"smtp_password": "Torre#2026"})
        self.assertTrue(str(self._valor_gravado("smtp_password")).startswith("dpapi$"))
        self.assertEqual("Torre#2026", self.db.get_app_settings()["smtp_password"])

    def test_falha_da_dpapi_recusa_e_nao_grava_em_claro(self) -> None:
        crypt32 = mock.Mock()
        crypt32.CryptProtectData.return_value = 0
        with mock.patch("ctypes.windll.crypt32", crypt32):
            with self.assertRaisesRegex(ValueError, "proteger a senha"):
                self.db.save_app_settings({"smtp_password": "Torre#2026"})
        self.assertNotEqual("Torre#2026", self._valor_gravado("smtp_password"))

    def test_senha_que_nao_se_decifra_fica_no_log(self) -> None:
        self.db.save_app_settings({"ftp_password": "Torre#2026"})
        crypt32 = mock.Mock()
        crypt32.CryptUnprotectData.return_value = 0
        with mock.patch("ctypes.windll.crypt32", crypt32), self.assertLogs("src.core.database", "WARNING") as log:
            self.assertEqual("", self.db.get_app_settings()["ftp_password"])
        self.assertIn("ftp_password", "\n".join(log.output))


if __name__ == "__main__":
    unittest.main()
