"""O servidor de e-mail que não responde não segura o programa, e o lote usa uma conexão só."""
from __future__ import annotations

import smtplib
import socket
import time
import unittest
from unittest import mock

from src.services import mail_failure
from src.services.mail_failure import MailConnectionError
from src.services.message_service import MessageService
from tests.support.smtp_local import SmtpLocal

TRES = [{"member_id": n, "email": f"m{n}@x.test"} for n in (1, 2, 3)]


class _ComServidor(unittest.TestCase):
    def setUp(self) -> None:
        remendo = mock.patch.object(smtplib.SMTP, "starttls", lambda _servidor: (220, b"ok"))
        remendo.start()
        self.addCleanup(remendo.stop)

    def _servidor(self, **opcoes) -> SmtpLocal:
        servidor = SmtpLocal(**opcoes)
        self.addCleanup(servidor.close)
        return servidor

    def _carteiro(self, servidor: SmtpLocal) -> MessageService:
        carteiro = MessageService("127.0.0.1", servidor.port, "clube@x.test")
        carteiro.timeout_seconds = 1
        return carteiro


class LoteTest(_ComServidor):
    def test_servidor_mudo_para_o_lote_na_primeira_espera(self) -> None:
        servidor = self._servidor(mudo=True)
        inicio = time.monotonic()
        resumo = self._carteiro(servidor).send_bulk_email(TRES, "Aviso", "Oi")
        self.assertLess(time.monotonic() - inicio, 2.5, "esperou de novo por destinatário")
        self.assertEqual((1, 0, 3), (servidor.conexoes, resumo["sent_count"], resumo["failed_count"]))
        self.assertIn("não respondeu", resumo["connection_error"])
        self.assertEqual([1, 2, 3], [item["recipient"]["member_id"] for item in resumo["failed"]])

    def test_o_lote_usa_uma_conexao_e_um_endereco_ruim_nao_para_os_outros(self) -> None:
        servidor = self._servidor(recusa=("m2@x.test",))
        resumo = self._carteiro(servidor).send_bulk_email(TRES, "Aviso", "Oi")
        self.assertEqual(["m1@x.test", "m3@x.test"], servidor.entregues)
        self.assertEqual((1, 2, 1), (servidor.conexoes, resumo["sent_count"], resumo["failed_count"]))
        self.assertIn("recusou este endereço", resumo["failed"][0]["error"])
        self.assertEqual("", resumo["connection_error"])

    def test_conexao_que_cai_no_meio_para_o_lote_sem_perder_quem_recebeu(self) -> None:
        servidor = self._servidor(cai_na=2)
        resumo = self._carteiro(servidor).send_bulk_email(TRES, "Aviso", "Oi")
        self.assertEqual([1], [r["member_id"] for r in resumo["sent"]])
        self.assertEqual([2, 3], [item["recipient"]["member_id"] for item in resumo["failed"]])
        self.assertTrue(resumo["connection_error"])

    def test_conexao_parada_que_o_servidor_fechou_e_reaberta(self) -> None:
        """Entre um lote e outro o servidor pode fechar por ociosidade: não é falha."""
        servidor = self._servidor()
        with self._carteiro(servidor) as carteiro:
            carteiro.send_email("a@x.test", "A", "B")
            assert carteiro._connection is not None and carteiro._connection.sock is not None
            carteiro._connection.sock.shutdown(socket.SHUT_RDWR)
            carteiro.send_email("b@x.test", "A", "B")
        self.assertEqual((2, ["a@x.test", "b@x.test"]), (servidor.conexoes, servidor.entregues))
        self.assertIsNone(carteiro._connection)

    def test_envio_avulso_fecha_a_conexao(self) -> None:
        carteiro = self._carteiro(self._servidor())
        self.assertTrue(carteiro.send_email("a@x.test", "A", "B"))
        self.assertIsNone(carteiro._connection)


class NaoConectaTest(unittest.TestCase):
    """O que falha ao abrir a conexão falha para todos: uma tentativa só, com o motivo em português."""

    def test_servidor_sem_starttls(self) -> None:
        servidor = SmtpLocal()
        self.addCleanup(servidor.close)
        resumo = MessageService("127.0.0.1", servidor.port, "clube@x.test").send_bulk_email(TRES, "Aviso", "Oi")
        self.assertEqual((1, 3), (servidor.conexoes, resumo["failed_count"]))
        self.assertIn("não oferece conexão segura", resumo["connection_error"])
        self.assertNotIn("STARTTLS extension", resumo["connection_error"])

    def test_qualquer_erro_ao_abrir_para_o_lote(self) -> None:
        erros = {
            "não oferece conexão segura com senha": smtplib.SMTPNotSupportedError("SMTP AUTH extension not supported by server."),
            "não foi possível abrir a conexão (454 TLS not available)": smtplib.SMTPResponseException(454, b"TLS not available"),
            "não foi possível abrir a conexão (No suitable": smtplib.SMTPException("No suitable authentication method found."),
            "caractere que o servidor não aceita": UnicodeEncodeError("ascii", "sã", 1, 2, "ordinal not in range(128)"),
        }
        for motivo, erro in erros.items():
            with self.subTest(motivo), mock.patch.object(smtplib, "SMTP") as conexao:
                conexao.return_value.login.side_effect = erro
                resumo = MessageService("smtp.x.test", 587, "u", "s").send_bulk_email(TRES, "Aviso", "Oi")
                self.assertEqual(1, conexao.call_count)
                self.assertIn(motivo, resumo["connection_error"])

    def test_endereco_com_acento_e_so_deste_destinatario(self) -> None:
        """O mesmo tipo de erro do STARTTLS, mas na mensagem: os outros recebem."""
        servidor = SmtpLocal()
        self.addCleanup(servidor.close)
        com_acento = [{"member_id": 9, "email": "joão@x.test"}, *TRES]
        with mock.patch.object(smtplib.SMTP, "starttls", lambda _servidor: (220, b"ok")):
            resumo = MessageService("127.0.0.1", servidor.port, "clube@x.test").send_bulk_email(com_acento, "A", "B")
        self.assertEqual((3, 1, ""), (resumo["sent_count"], servidor.conexoes, resumo["connection_error"]))
        self.assertIn("acento", resumo["failed"][0]["error"])


class PortaTest(_ComServidor):
    def test_465_abre_ja_com_tls_e_com_limite_de_espera(self) -> None:
        with mock.patch.object(smtplib, "SMTP_SSL") as ssl, mock.patch.object(smtplib, "SMTP") as comum:
            MessageService("smtp.x.test", 465, "u", "s").send_email("a@x.test", "A", "B")
        ssl.assert_called_once_with("smtp.x.test", 465, timeout=MessageService.timeout_seconds)
        ssl.return_value.starttls.assert_not_called()
        ssl.return_value.login.assert_called_once_with("u", "s")
        comum.assert_not_called()

    def test_587_sobe_para_tls_com_limite_de_espera(self) -> None:
        with mock.patch.object(smtplib, "SMTP") as comum:
            MessageService("smtp.x.test", 587, "u", "s").send_email("a@x.test", "A", "B")
        comum.assert_called_once_with("smtp.x.test", 587, timeout=MessageService.timeout_seconds)
        comum.return_value.starttls.assert_called_once_with()


class MotivoTest(unittest.TestCase):
    def test_o_que_para_o_lote_e_o_que_e_so_deste_destinatario(self) -> None:
        do_lote = (
            socket.gaierror(11001, "getaddrinfo failed"), TimeoutError("timed out"), ConnectionRefusedError(),
            smtplib.SMTPServerDisconnected("x"), smtplib.SMTPAuthenticationError(535, b"x"),
            smtplib.SMTPSenderRefused(550, b"x", "u"),
        )
        do_destinatario = (
            smtplib.SMTPRecipientsRefused({}), smtplib.SMTPDataError(552, b"grande"), UnicodeEncodeError("ascii", "ã", 0, 1, "x"),
        )
        self.assertEqual([True] * len(do_lote), [mail_failure.stops_the_batch(e) for e in do_lote])
        self.assertEqual([False] * len(do_destinatario), [mail_failure.stops_the_batch(e) for e in do_destinatario])

    def test_o_motivo_sai_em_portugues(self) -> None:
        self.assertIn("sem internet", mail_failure.failure_reason(socket.gaierror(11001, "getaddrinfo failed")))
        self.assertIn("usuário ou a senha", mail_failure.failure_reason(smtplib.SMTPAuthenticationError(535, b"x")))

    def test_sem_configuracao_para_o_lote(self) -> None:
        with self.assertRaisesRegex(MailConnectionError, "SMTP não configurado"):
            MessageService().send_email("a@x.test", "A", "B")
        self.assertEqual(3, MessageService().send_bulk_email(TRES, "A", "B")["failed_count"])
