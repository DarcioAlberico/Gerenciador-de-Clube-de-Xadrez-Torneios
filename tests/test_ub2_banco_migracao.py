"""Banco antigo sai da migração com o esquema completo já na primeira abertura.

``tiebreak_engine`` foi acrescentada a uma migração que os bancos v28 a v43 já
tinham passado. O conserto de esquema só rodava quando o banco JÁ abria na
versão atual: na primeira sessão depois de atualizar, criar torneio quebrava
com "no column named tiebreak_engine"; na segunda, funcionava.
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.core.database import Database


class PrimeiraAberturaTest(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)

    def _banco_antigo(self, versao: int) -> Path:
        """Um banco dessa versão, sem a coluna que ela não tinha."""
        caminho = self.raiz / f"v{versao}" / "albericus.db"
        Database(caminho, backup_dir=self.raiz / "b").create_tournament("Antigo")
        with closing(sqlite3.connect(caminho)) as conexao:
            conexao.execute("ALTER TABLE tournament_settings DROP COLUMN tiebreak_engine")
            conexao.execute(f"PRAGMA user_version = {versao}")
            conexao.commit()
        return caminho

    def test_cria_torneio_e_salva_perfil_na_primeira_sessao(self) -> None:
        for versao in (28, 43):
            with self.subTest(versao=versao):
                db = Database(self._banco_antigo(versao), backup_dir=self.raiz / "b")

                novo = db.create_tournament("Novo")
                db.save_tournament_settings(novo, {"director": "Ana"})

                self.assertEqual({"Antigo", "Novo"}, {item["name"] for item in db.list_tournaments()})
                self.assertEqual("Ana", (db.get_tournament_settings(novo) or {})["director"])


if __name__ == "__main__":
    unittest.main()
