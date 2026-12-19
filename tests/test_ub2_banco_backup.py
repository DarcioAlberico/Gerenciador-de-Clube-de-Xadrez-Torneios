"""Backup pela metade não passa por backup bom, e restaurar confere antes de tocar no banco.

Antes: a cópia era gravada direto no nome final. Um processo morto no meio
deixava um ``.db`` parcial que virava o "mais novo" da lista, expulsava um bom
da retenção e, ao restaurar, devolvia "sucesso" com o banco vazio.
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from src.core import backup_files
from src.core.database import Database
from src.services.constants import AppError
from src.services.security_service import SecurityService


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.backups = self.raiz / "backups"
        self.db = Database(self.raiz / "albericus.db", backup_dir=self.backups)
        self.db.create_tournament("Aberto")

    def _nomes(self) -> list[str]:
        return [item["name"] for item in self.db.list_backups()]

    def _torneios(self) -> list[str]:
        return [item["name"] for item in self.db.list_tournaments()]

    def _parcial_no_nome_final(self) -> Path:
        """O que a versão anterior deixava quando o processo morria no meio da cópia."""
        bom = self.db.backup("manual")
        parcial = bom.with_name("albericus_manual_29990101_000000.db")
        conteudo = bom.read_bytes()
        parcial.write_bytes(conteudo[: len(conteudo) // 2])
        return parcial


class GravacaoInteiraOuNadaTest(_Base):
    def test_copia_interrompida_nao_deixa_backup_com_nome_valido(self) -> None:
        def morre_no_meio(_origem: Path, destino: Path) -> None:
            destino.write_bytes(b"SQLite format 3\x00 pela metade")
            raise sqlite3.OperationalError("disk I/O error")

        with mock.patch.object(backup_files, "copy_database", morre_no_meio):
            with self.assertRaises(sqlite3.OperationalError):
                self.db.backup("manual")

        self.assertEqual([], self._nomes())
        self.assertEqual([], list(self.backups.iterdir()), "a sobra da cópia não foi apagada")

    def test_durante_a_copia_o_arquivo_ainda_nao_tem_o_nome_final(self) -> None:
        vistos: list[list[str]] = []
        copia = backup_files.copy_database

        def espia(origem: Path, destino: Path) -> None:
            copia(origem, destino)
            vistos.append(self._nomes())

        with mock.patch.object(backup_files, "copy_database", espia):
            criado = self.db.backup("manual")

        self.assertEqual([[]], vistos)
        self.assertEqual([criado.name], self._nomes())

    def test_copia_da_nuvem_interrompida_nao_fica_com_nome_de_backup(self) -> None:
        nuvem = self.raiz / "nuvem"
        nuvem.mkdir()
        self.db.save_app_settings({"cloud_sync_dir": str(nuvem)})

        def morre_no_meio(_origem: Path, destino: Path) -> None:
            Path(destino).write_bytes(b"pela metade")
            raise OSError("rede caiu")

        with mock.patch("shutil.copy2", morre_no_meio):
            criado = self.db.backup("manual")

        self.assertTrue(criado.exists())
        self.assertEqual([], list(nuvem.iterdir()))
        self.assertIn("rede caiu", (self.db.last_cloud_backup or {})["status"])

    def test_copia_corrompida_e_recusada(self) -> None:
        copia = backup_files.copy_database

        def estraga(origem: Path, destino: Path) -> None:
            copia(origem, destino)
            with destino.open("r+b") as arquivo:
                arquivo.seek(4096)
                arquivo.write(b"\xff" * 4096)

        with mock.patch.object(backup_files, "copy_database", estraga):
            with self.assertRaisesRegex(ValueError, "saiu com defeito"):
                self.db.backup("manual")
        self.assertEqual([], self._nomes())

    def test_sobra_de_processo_morto_sai_no_proximo_backup(self) -> None:
        self.backups.mkdir()
        sobra = self.backups / f"albericus_manual_20260101_000000.db{backup_files.PARTIAL_SUFFIX}"
        recente = self.backups / f"albericus_manual_20260101_000001.db{backup_files.PARTIAL_SUFFIX}"
        for arquivo in (sobra, recente):
            arquivo.write_bytes(b"x")
        os.utime(sobra, (0, 0))

        self.db.backup("manual")

        self.assertFalse(sobra.exists())
        self.assertTrue(recente.exists(), "pode ser a cópia de outra thread, ainda em curso")


class ListaERetencaoTest(_Base):
    def test_backup_parcial_antigo_nao_e_listado_nem_expulsa_um_bom(self) -> None:
        parcial = self._parcial_no_nome_final()
        bom = self._nomes()
        self.assertEqual(1, len(bom))

        self.db.prune_backups(1)

        self.assertEqual(bom, self._nomes())
        self.assertTrue(parcial.exists(), "a retenção não apaga o que não reconhece")


class RestauracaoTest(_Base):
    def _recusa(self, arquivo: Path, motivo: str) -> None:
        seguranca = SecurityService(self.db)
        antes = self._nomes()
        with self.assertRaisesRegex(AppError, motivo):
            seguranca.restore_backup(arquivo)
        self.assertEqual(["Aberto"], self._torneios())
        self.assertEqual(antes, self._nomes(), "recusou depois de já ter começado")

    def test_arquivo_parcial_e_recusado_e_o_banco_fica(self) -> None:
        self._recusa(self._parcial_no_nome_final(), "danificado|incompleto")

    def test_arquivo_vazio_e_recusado(self) -> None:
        self.backups.mkdir()
        vazio = self.backups / "albericus_manual_20260101_000000.db"
        vazio.touch()
        self._recusa(vazio, "não é um backup do Albericus")

    def test_banco_de_outro_programa_e_recusado(self) -> None:
        self.backups.mkdir()
        alheio = self.backups / "outro.db"
        with closing(sqlite3.connect(alheio)) as conexao:
            conexao.execute("CREATE TABLE receitas (id INTEGER)")
            conexao.commit()
        self._recusa(alheio, "não é um backup do Albericus")

    def test_backup_de_versao_mais_nova_e_recusado(self) -> None:
        novo = self.db.backup("manual")
        with closing(sqlite3.connect(novo)) as conexao:
            conexao.execute(f"PRAGMA user_version = {Database.SCHEMA_VERSION + 1}")
        self._recusa(novo, "versão mais nova")

    def test_banco_vivo_danificado_ainda_pode_ser_restaurado(self) -> None:
        """A conferência não pode barrar o uso principal: trocar um banco ruim por um bom."""
        bom = self.db.backup("manual")
        self.db.create_tournament("Depois do backup")
        copia = backup_files.copy_database

        def vivo_ruim(origem: Path, destino: Path) -> None:
            copia(origem, destino)
            if "before_restore" in Path(destino).name:
                with Path(destino).open("r+b") as arquivo:
                    arquivo.seek(4096)
                    arquivo.write(b"\xff" * 4096)

        with mock.patch.object(backup_files, "copy_database", vivo_ruim):
            self.db.restore_backup(bom)
        self.assertEqual(["Aberto"], self._torneios())


if __name__ == "__main__":
    unittest.main()
