"""Mensagem agendada: quem já recebeu não recebe de novo, e a que falhou não some.

O desfecho só era gravado no fim do lote: fechado o programa no meio, a próxima
abertura mandava tudo de novo. E a que falhava por falta de internet virava
"failed" num lugar que a tela não mostrava.
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.core.database import Database
from src.core.operator import Operator
from src.services.constants import AppError
from src.services.dashboard_service import CommunicationService
from src.services.mail_failure import MailConnectionError
from src.services.message_service import MessageService
from src.services.scheduled_outcome import ScheduledOutcome, outcome_notices
from tests.support.core_service_base import CoreServiceTestCase


class _Desligou(BaseException):
    """O processo acabou no meio do envio: nada depois disto roda."""


class _Carteiro(MessageService):
    """Entrega e anota; ``falhas`` diz o que acontece com o endereço em vez disso."""

    def __init__(self, falhas: dict[str, BaseException] | None = None, ao_entregar=None) -> None:
        super().__init__()
        self.falhas = falhas or {}
        self.ao_entregar = ao_entregar
        self.entregues: list[str] = []

    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        if to_email in self.falhas:
            raise self.falhas[to_email]
        self.entregues.append(to_email)
        if self.ao_entregar:
            self.ao_entregar(to_email)
        return True


class AgendadasTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.comunicacao = CommunicationService(self.db)
        self.membros = [
            self.member_service.create_member({"name": nome, "email": f"{nome.lower()}@x.test"})
            for nome in ("Ana", "Beto", "Caio")
        ]
        self.agendada = self.comunicacao.schedule_email("Mensalidade", "Vence dia 10", "2000-01-01 08:00")

    def _status(self) -> str:
        return next(m["status"] for m in self.comunicacao.list_scheduled_messages() if m["id"] == self.agendada)

    def _registros(self) -> int:
        return sum(len(self.comunicacao.list_member_communications(m)) for m in self.membros)

    def test_programa_que_cai_no_meio_retoma_sem_repetir(self) -> None:
        with self.assertRaises(_Desligou):
            self.comunicacao.dispatch_due_scheduled_messages(_Carteiro({"caio@x.test": _Desligou()}))
        self.assertEqual(("pending", 2), (self._status(), self._registros()))

        retomada = _Carteiro()
        (feito,) = CommunicationService(self.db).dispatch_due_scheduled_messages(retomada)

        self.assertEqual(["caio@x.test"], retomada.entregues)
        self.assertEqual(("sent", 3), (feito["status"], feito["summary"]["sent_count"]))
        self.assertEqual(3, self._registros())

    def test_sem_internet_falha_aparece_e_tentar_de_novo_so_manda_a_quem_falta(self) -> None:
        cai = _Carteiro({"beto@x.test": MailConnectionError("sem internet")})
        self.comunicacao.dispatch_due_scheduled_messages(cai)
        self.assertEqual(["ana@x.test"], cai.entregues, "a conexão caiu: não há por que tentar o Caio")
        (falhou,) = self.comunicacao.list_scheduled_messages(status="failed")
        self.assertEqual(("sem internet", "enviados=1 falhas=2 sem_email=0"), (falhou["error"], falhou["result_summary"]))
        (aviso,) = self.db.notices.drain()
        self.assertIn("“Mensalidade” parou no meio (entregues: 1; faltam: 2). sem internet.", aviso)

        self.comunicacao.retry_scheduled_message(self.agendada)
        self.assertEqual("pending", self._status())
        volta = _Carteiro()
        self.comunicacao.dispatch_due_scheduled_messages(volta)
        self.assertEqual((["beto@x.test", "caio@x.test"], "sent"), (volta.entregues, self._status()))
        self.assertEqual([], self.db.notices.drain())

    def test_so_a_que_falhou_pode_ser_tentada_de_novo(self) -> None:
        with self.assertRaisesRegex(AppError, "não está mais entre as que falharam"):
            self.comunicacao.retry_scheduled_message(self.agendada)
        self.db.set_operator(Operator(9, "consulta", "viewer"))
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self.comunicacao.retry_scheduled_message(self.agendada)

    def test_cancelar_no_meio_do_disparo_para_e_continua_cancelada(self) -> None:
        """O disparo roda em segundo plano: a tela pode cancelar enquanto ele anda."""
        carteiro = _Carteiro(ao_entregar=lambda _para: self.comunicacao.cancel_scheduled_message(self.agendada))
        self.comunicacao.dispatch_due_scheduled_messages(carteiro)
        self.assertEqual((["ana@x.test"], "cancelled"), (carteiro.entregues, self._status()))

    def test_cancelar_a_que_ja_saiu_e_recusado(self) -> None:
        self.comunicacao.dispatch_due_scheduled_messages(_Carteiro())
        with self.assertRaisesRegex(AppError, "já saiu"):
            self.comunicacao.cancel_scheduled_message(self.agendada)
        self.assertEqual("sent", self._status())

    def test_programa_fechando_deixa_o_resto_para_a_proxima_abertura(self) -> None:
        carteiro = _Carteiro()
        feitos = self.comunicacao.dispatch_due_scheduled_messages(
            carteiro, keep_going=lambda: len(carteiro.entregues) < 2
        )
        self.assertEqual(([], 2, "pending"), (feitos, len(carteiro.entregues), self._status()))
        self.assertTrue(self.comunicacao.has_due_scheduled_messages())
        self.comunicacao.dispatch_due_scheduled_messages(carteiro)
        self.assertEqual(["ana@x.test", "beto@x.test", "caio@x.test"], carteiro.entregues)
        self.assertFalse(self.comunicacao.has_due_scheduled_messages())

    def test_disparo_imediato_registra_quem_recebeu_antes_de_cair(self) -> None:
        with self.assertRaises(_Desligou):
            self.comunicacao.bulk_email_members(_Carteiro({"caio@x.test": _Desligou()}), "Aviso", "Oi")
        self.assertEqual(2, self._registros())


class AvisoTest(unittest.TestCase):
    @staticmethod
    def _falhou(assunto: str) -> ScheduledOutcome:
        return ScheduledOutcome(assunto, 0, stopped_by="Servidor SMTP não configurado.")

    def test_varias_que_falham_viram_um_aviso_so(self) -> None:
        (aviso,) = outcome_notices([self._falhou("A"), self._falhou("B"), ScheduledOutcome("C", 4)])
        self.assertTrue(aviso.startswith("2 mensagens agendadas não saíram. Servidor SMTP não configurado. Em"), aviso)

    def test_falha_parcial_diz_a_quem_nao_chegou(self) -> None:
        falhas = [{"recipient": {"name": n, "email": "x"}, "error": "recusado"} for n in ("Ana", "Bia", "Caio", "Davi")]
        (aviso,) = outcome_notices([ScheduledOutcome("Aula", 6, failed=falhas)])
        self.assertIn("não chegou a 4 de 10 destinatários: Ana, Bia, Caio e mais 1.", aviso)

    def test_tudo_certo_nao_avisa(self) -> None:
        self.assertEqual([], outcome_notices([ScheduledOutcome("A", 3), ScheduledOutcome("B", 0)]))


class MigracaoTest(unittest.TestCase):
    def test_banco_v63_ganha_o_registro_e_mantem_a_fila(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "albericus.db"
            db = Database(caminho, backup_dir=Path(pasta) / "b")
            agendada = CommunicationService(db).schedule_email("Aula", "Sábado", "2999-01-01 08:00")
            membro = db.create_member("Ana", email="ana@x.test")
            with closing(sqlite3.connect(caminho)) as conexao:
                conexao.execute("DROP TABLE scheduled_message_deliveries")
                conexao.execute("PRAGMA user_version = 63")
                conexao.commit()

            for abertura in ("migra", "abre de novo"):
                with self.subTest(abertura):
                    db = Database(caminho, backup_dir=Path(pasta) / "b")
                    with db.connect() as conexao:
                        self.assertEqual(Database.SCHEMA_VERSION, conexao.execute("PRAGMA user_version").fetchone()[0])
                    self.assertTrue(db.is_scheduled_message_pending(agendada))
                    db.create_scheduled_delivery(agendada, membro)
                    db.create_scheduled_delivery(agendada, membro)
                    self.assertEqual({membro}, db.list_scheduled_deliveries(agendada))


if __name__ == "__main__":
    unittest.main()
