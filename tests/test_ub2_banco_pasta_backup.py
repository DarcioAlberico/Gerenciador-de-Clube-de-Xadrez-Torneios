"""A pasta de backups: some sem derrubar nada, vale desde a migração, e a retenção avisa.

Antes: com o pendrive fora, ler a lista já dava WinError (painel, tela inicial)
e gerar rodada parava. O retrato de antes da migração ia para a pasta padrão,
não para a configurada, e a restauração dele era recusada. Um backup antigo
aberto em outro programa fazia o backup novo, já gravado, acusar erro.
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from src.core.database import Database
from src.services.dashboard_service import DashboardService
from src.services.pairing_service import PairingService
from src.services.security_service import SecurityService


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.padrao = self.raiz / "padrao"
        self.escolhida = self.raiz / "escolhida"
        self.db = self._abrir()

    def _abrir(self) -> Database:
        return Database(self.raiz / "albericus.db", backup_dir=self.padrao)

    def _pasta_fora(self) -> Path:
        """Pasta configurada que não se cria: um arquivo ocupa o lugar da unidade."""
        unidade = self.raiz / "pendrive"
        unidade.write_text("não é pasta", encoding="utf-8")
        fora = unidade / "backups"
        self.db.save_app_settings({"backup_dir": str(fora)})
        return fora


class PastaIndisponivelTest(_Base):
    def test_ler_nao_falha_nem_cria_pasta(self) -> None:
        self._pasta_fora()
        self.assertEqual([], self.db.list_backups())
        self.assertEqual(0, DashboardService(self.db).overview()["backups_count"])
        self.assertFalse(self.padrao.exists())

    def test_gerar_rodada_grava_o_backup_na_pasta_padrao_e_avisa(self) -> None:
        fora = self._pasta_fora()
        torneio = self.db.create_tournament("Aberto", rounds_count=3)
        for indice in range(4):
            self.db.create_player(torneio, name=f"J{indice}", rating=1500 + indice)

        PairingService(self.db).generate_next_round(torneio)

        (backup,) = self.db.list_backups()
        self.assertEqual(self.padrao, Path(backup["path"]).parent)
        (aviso,) = self.db.notices.drain()
        self.assertIn(str(fora), aviso)
        self.assertIn(str(self.padrao), aviso)

    def test_o_aviso_da_pasta_nao_se_repete_a_cada_backup(self) -> None:
        self._pasta_fora()
        self.db.backup("manual")
        self.assertEqual(1, len(self.db.notices.drain()))
        self.db.backup("manual")
        self.assertEqual([], self.db.notices.drain())

    def test_backup_da_pasta_padrao_se_restaura(self) -> None:
        self._pasta_fora()
        self.db.create_tournament("Antes")
        copia = self.db.backup("manual")
        self.db.create_tournament("Depois")
        self.db.restore_backup(copia)
        self.assertEqual(["Antes"], [item["name"] for item in self.db.list_tournaments()])

    def test_retencao_vale_na_pasta_em_que_se_gravou(self) -> None:
        """Voltar a usar a pasta padrão não a deixa crescer sem fim; a outra não é mexida."""
        self.db.save_app_settings({"backup_dir": str(self.escolhida), "backup_retention_count": "2"})
        seguranca = SecurityService(self.db)
        for _ in range(2):
            seguranca.create_backup("manual")
        self._pasta_fora()
        for _ in range(4):
            seguranca.create_backup("manual")
        self.assertEqual(2, len(list(self.padrao.glob("*.db"))))
        self.assertEqual(2, len(list(self.escolhida.glob("*.db"))))

    def test_sem_nenhuma_pasta_o_erro_aparece(self) -> None:
        self._pasta_fora()
        self.padrao.write_text("ocupada", encoding="utf-8")
        with self.assertRaises(OSError):
            self.db.backup("manual")

    def test_conferir_na_entrada_avisa_que_a_pasta_sumiu(self) -> None:
        self.db.warn_if_backup_dir_unavailable()
        self.assertEqual([], self.db.notices.drain())
        fora = self._pasta_fora()
        self.db.warn_if_backup_dir_unavailable()
        (aviso,) = self.db.notices.drain()
        self.assertIn(str(fora), aviso)


class RetratoPreMigracaoTest(_Base):
    def test_vai_para_a_pasta_configurada_aparece_na_lista_e_se_restaura(self) -> None:
        self.db.create_tournament("Aberto")
        self.db.save_app_settings({"backup_dir": str(self.escolhida)})
        with closing(sqlite3.connect(self.db.db_path)) as conexao:
            conexao.execute("PRAGMA user_version = 55")

        db = self._abrir()

        (retrato,) = db.list_backups()
        self.assertEqual("before_schema_migration", retrato["reason"])
        self.assertEqual(self.escolhida, Path(retrato["path"]).parent)
        db.restore_backup(retrato["path"])
        self.assertEqual(["Aberto"], [item["name"] for item in db.list_tournaments()])

    def test_retrato_que_versao_anterior_deixou_na_pasta_padrao_se_restaura(self) -> None:
        retrato = self.db.backup("before_schema_migration")
        self.db.save_app_settings({"backup_dir": str(self.escolhida)})
        self.assertEqual([retrato.name], [item["name"] for item in self.db.list_backups()])
        self.db.restore_backup(retrato)


class RetencaoComArquivoEmUsoTest(_Base):
    def test_backup_novo_vale_e_o_antigo_preso_vira_aviso_e_auditoria(self) -> None:
        self.db.save_app_settings({"backup_retention_count": "1"})
        seguranca = SecurityService(self.db)
        antigo = Path(seguranca.create_backup("manual")["path"])
        apagar = Path.unlink

        def preso(caminho: Path, missing_ok: bool = False) -> None:
            if caminho == antigo:
                raise PermissionError(13, "em uso por outro programa", str(caminho))
            apagar(caminho, missing_ok=missing_ok)

        with mock.patch.object(Path, "unlink", preso):
            novo = seguranca.create_backup("manual")

        self.assertTrue(Path(novo["path"]).exists())
        self.assertEqual([], novo["deleted"])
        (aviso,) = self.db.notices.drain()
        self.assertIn(antigo.name, aviso)
        acoes = {linha["action"]: linha for linha in seguranca.list_audit_logs(limit=20)}
        self.assertIn("backup_created", acoes)
        self.assertIn(antigo.name, acoes["backup_retention_failed"]["metadata_json"])


if __name__ == "__main__":
    unittest.main()
