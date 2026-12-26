"""O disparo agendado roda fora da thread da janela, um por vez, e a tela mostra o que falhou.

Ele rodava no ``after`` do Tk: com o servidor mudo, entrar no programa prendia a
janela pelo tempo de espera de cada destinatário.
"""
from __future__ import annotations

import smtplib
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import customtkinter as ctk
import pytest

from src.core.database import Database
from src.services.dashboard_service import CommunicationService
from src.services.message_service import MessageService
from src.ui.scheduled_dispatch import ScheduledEmailDispatch
from tests.support.janela import JanelaTestCase, descendentes
from tests.support.smtp_local import SmtpLocal


def _agenda(db: Database, *nomes: str) -> CommunicationService:
    for nome in nomes:
        db.create_member(nome, email=f"{nome.lower()}@x.test")
    comunicacao = CommunicationService(db)
    comunicacao.schedule_email("Aviso", "Oi", "2000-01-01 08:00")
    return comunicacao


class SegundoPlanoTest(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Database(Path(pasta.name) / "a.db", backup_dir=Path(pasta.name) / "b")
        self.comunicacao = _agenda(self.db, "Ana", "Beto", "Caio")
        self.disparo = ScheduledEmailDispatch(self.db, self.comunicacao)
        self.addCleanup(self.disparo.wait, 10)
        self.entregues: list[str] = []
        self.threads: set[str] = set()
        self.no_meio, self.pode_seguir = threading.Event(), threading.Event()
        self.addCleanup(self.pode_seguir.set)

        def envia(_carteiro: MessageService, para: str, _assunto: str, _corpo: str) -> bool:
            self.threads.add(threading.current_thread().name)
            self.no_meio.set()
            self.pode_seguir.wait(10)
            self.entregues.append(para)
            return True

        remendo = mock.patch.object(MessageService, "send_email", envia)
        remendo.start()
        self.addCleanup(remendo.stop)

    def test_o_tique_nao_comeca_um_segundo_disparo(self) -> None:
        self.assertTrue(self.disparo.start_if_due())
        self.assertTrue(self.no_meio.wait(10))
        self.assertEqual([False, False], [self.disparo.start_if_due(), self.disparo.start_if_due()])
        self.pode_seguir.set()
        self.assertTrue(self.disparo.wait(10))
        self.assertEqual(["ana@x.test", "beto@x.test", "caio@x.test"], self.entregues)
        self.assertNotIn(threading.main_thread().name, self.threads)
        self.assertFalse(self.disparo.start_if_due(), "sem nada vencido não abre thread")

    def test_fechar_termina_o_da_vez_e_deixa_o_resto_pendente(self) -> None:
        self.disparo.start_if_due()
        self.assertTrue(self.no_meio.wait(10))
        self.disparo.stop()
        self.pode_seguir.set()
        self.assertTrue(self.disparo.wait(10))
        self.assertEqual(["ana@x.test"], self.entregues)
        (mensagem,) = self.comunicacao.list_scheduled_messages(status="pending")
        self.assertEqual(1, len(self.db.list_scheduled_deliveries(mensagem["id"])))
        self.assertFalse(self.disparo.start_if_due(), "fechando, não começa outro")

    def test_a_que_entra_na_fila_durante_o_disparo_sai_em_seguida(self) -> None:
        """"Tentar de novo" em duas seguidas: a segunda encontra o disparo rodando."""
        self.disparo.start_if_due()
        self.assertTrue(self.no_meio.wait(10))
        self.comunicacao.schedule_email("Segunda", "Oi", "2000-01-02 08:00")
        self.assertFalse(self.disparo.start_if_due())
        self.pode_seguir.set()
        self.assertTrue(self.disparo.wait(10))
        self.assertEqual(["sent", "sent"], [m["status"] for m in self.comunicacao.list_scheduled_messages()])

    def test_cancelar_a_da_vez_nao_para_a_que_entrou_depois(self) -> None:
        self.disparo.start_if_due()
        self.assertTrue(self.no_meio.wait(10))
        self.comunicacao.schedule_email("Segunda", "Oi", "2000-01-02 08:00")
        (primeira, _segunda) = self.comunicacao.list_scheduled_messages()
        self.comunicacao.cancel_scheduled_message(primeira["id"])
        self.pode_seguir.set()
        self.assertTrue(self.disparo.wait(10))
        self.assertEqual(["cancelled", "sent"], [m["status"] for m in self.comunicacao.list_scheduled_messages()])

    def test_a_que_nao_sai_de_pendente_nao_prende_o_disparo_num_laco(self) -> None:
        self.pode_seguir.set()
        with mock.patch.object(self.db, "close_scheduled_message", return_value=False) as encerra:
            self.disparo.start_if_due()
            self.assertTrue(self.disparo.wait(10))
        self.assertEqual(1, encerra.call_count)
        self.assertEqual(3, len(self.entregues))
        self.assertTrue(self.disparo.start_if_due(), "o próximo tique tenta de novo")

    def test_erro_no_banco_nao_impede_o_proximo_tique(self) -> None:
        self.pode_seguir.set()
        with mock.patch.object(self.db, "get_app_settings", side_effect=sqlite3.OperationalError("locked")):
            self.disparo.start_if_due()
            self.assertTrue(self.disparo.wait(10))
        self.assertTrue(self.disparo.start_if_due())
        self.assertTrue(self.disparo.wait(10))
        self.assertEqual(3, len(self.entregues))


@pytest.mark.gui
class TelaTest(JanelaTestCase):
    def _servidor(self, **opcoes: bool) -> SmtpLocal:
        servidor = SmtpLocal(**opcoes)
        self.addCleanup(servidor.close)
        self.db.save_app_settings(
            {"smtp_server": "127.0.0.1", "smtp_port": str(servidor.port), "smtp_user": "clube@x.test"}
        )
        return servidor

    def _textos(self) -> str:
        return "\n".join(
            str(w.cget("text")) for w in descendentes(self.app.content) if isinstance(w, ctk.CTkLabel)
        )

    def _espera_tela(self, texto: str, segundos: float = 15) -> None:
        limite = time.monotonic() + segundos
        while texto not in self._textos():
            self.assertLess(time.monotonic(), limite, f"{texto!r} não apareceu; na tela:\n{self._textos()}")
            self.app.update()
            time.sleep(0.05)

    def test_servidor_mudo_nao_prende_a_janela_e_a_falha_aparece_com_nova_tentativa(self) -> None:
        servidor = self._servidor(mudo=True)
        _agenda(self.db, "Ana", "Beto")
        self.app.show_communication()
        with mock.patch.object(MessageService, "timeout_seconds", 2), mock.patch.object(
            smtplib.SMTP, "starttls", lambda _servidor: (220, b"ok")
        ):
            inicio = time.monotonic()
            self.app._start_scheduled_dispatch()
            self.app._dispatch_scheduled_messages_once()  # o tique de 5 min chega no meio
            self.assertLess(time.monotonic() - inicio, 1.0)

            self._espera_tela("Falhou: 2000-01-01 08:00:00 - Aviso")
            self.assertIn("não respondeu", self._textos())
            self.assertEqual(1, servidor.conexoes)
            (aviso,) = self.db.notices.drain()
            self.assertIn("dá para tentar de novo", aviso)

            servidor = self._servidor()
            self.clica("Tentar de novo")
            self._espera_tela("Nenhum agendamento pendente.")
        self.assertEqual((["ana@x.test", "beto@x.test"], 1), (servidor.entregues, servidor.conexoes))
        self.assertEqual([], self.erros)

    def test_descartar_a_que_falhou_tira_da_lista(self) -> None:
        comunicacao = _agenda(self.db, "Ana")
        comunicacao.dispatch_due_scheduled_messages(MessageService())
        self.app.show_communication()
        self.assertIn("SMTP não configurado", self._textos())
        self.clica("Descartar")
        self.assertIn("Nenhum agendamento pendente.", self._textos())
        self.assertEqual("cancelled", comunicacao.list_scheduled_messages()[0]["status"])
