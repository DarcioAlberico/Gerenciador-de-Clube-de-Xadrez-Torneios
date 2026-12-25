"""O carteiro do clube: envia e-mail pela conta SMTP e abre conversas no WhatsApp."""
from __future__ import annotations

import logging
import smtplib
from contextlib import suppress
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import urllib.parse
import webbrowser

from src.domain.phone import whatsapp_number
from src.services.constants import AppError
from src.services.mail_failure import MailConnectionError, connection_failure_reason, failure_reason, stops_the_batch

logger = logging.getLogger(__name__)

# Nesta porta o servidor espera TLS desde o primeiro byte e fica mudo sem ele.
IMPLICIT_TLS_PORT = 465


class MessageService:
    """Dentro de ``with carteiro:`` os envios usam uma conexão só; fora, cada um abre a sua."""

    timeout_seconds = 30.0
    _connection: smtplib.SMTP | None = None
    _open_blocks = 0

    def __init__(self, smtp_server: str = "", smtp_port: int = 587, smtp_user: str = "", smtp_password: str = ""):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password

    def configure(self, smtp_server: str, smtp_port: int, smtp_user: str, smtp_password: str) -> None:
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password

    def __enter__(self) -> MessageService:
        self._open_blocks += 1
        return self

    def __exit__(self, *_exc: object) -> None:
        self._open_blocks -= 1
        if not self._open_blocks and self._connection is not None:
            with suppress(OSError):  # a mensagem já foi; a despedida é só cortesia
                self._connection.quit()
            self._drop_connection()

    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        if not self.smtp_server or not self.smtp_user:
            raise MailConnectionError("Servidor SMTP não configurado.")

        msg = MIMEMultipart()
        msg['From'] = self.smtp_user
        msg['To'] = to_email
        msg['Subject'] = subject

        msg.attach(MIMEText(body, 'plain'))

        with self:
            connection = self._live_connection()
            try:
                connection.send_message(msg)
            except Exception as exc:
                logger.warning("E-mail não enviado: %r", exc)
                texto = f"Erro ao enviar e-mail: {failure_reason(exc)}"
                if stops_the_batch(exc):
                    self._drop_connection()
                    raise MailConnectionError(texto) from exc
                raise AppError(texto) from exc
        return True

    def _live_connection(self) -> smtplib.SMTP:
        """A conexão aberta, se ainda responde; senão, uma nova."""
        if self._connection is not None:
            # O servidor fecha a conexão ociosa. Perguntar antes evita dar como
            # falha uma mensagem que nem chegou a sair.
            with suppress(OSError):
                if self._connection.rset()[0] == 250:
                    return self._connection
            self._drop_connection()
        try:
            self._connection = self._connect()
        except Exception as exc:
            logger.warning("Conexão de e-mail não aberta: %r", exc)
            raise MailConnectionError(f"Erro ao enviar e-mail: {connection_failure_reason(exc)}") from exc
        return self._connection

    def _connect(self) -> smtplib.SMTP:
        implicit_tls = self.smtp_port == IMPLICIT_TLS_PORT
        kind = smtplib.SMTP_SSL if implicit_tls else smtplib.SMTP
        server = kind(self.smtp_server, self.smtp_port, timeout=self.timeout_seconds)
        try:
            if not implicit_tls:
                server.starttls()
            if self.smtp_password:
                server.login(self.smtp_user, self.smtp_password)
        except BaseException:
            server.close()
            raise
        return server

    def _drop_connection(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def send_bulk_email(self, recipients: list[dict], subject: str, body: str) -> dict:
        """Envia o mesmo e-mail para vários destinatários, por uma conexão só.

        `recipients` é uma lista de dicts; cada um precisa da chave 'email' (os
        demais campos voltam intactos no resumo, ex.: 'member_id'/'name').
        Endereço que falha entra em 'failed' com o motivo, e o envio continua.
        Falha da CONEXÃO para o lote: quem faltava entra em 'failed' com o mesmo
        motivo, que também sai em 'connection_error' (vazio quando não houve)."""
        sent: list[dict] = []
        failed: list[dict] = []
        connection_error = ""
        with self:
            for recipient in recipients:
                if connection_error:
                    failed.append({"recipient": recipient, "error": connection_error})
                    continue
                email = str(recipient.get("email") or "").strip()
                if not email:
                    failed.append({"recipient": recipient, "error": "sem e-mail"})
                    continue
                try:
                    self.send_email(email, subject, body)
                    sent.append(recipient)
                except Exception as exc:
                    failed.append({"recipient": recipient, "error": str(exc)})
                    if isinstance(exc, MailConnectionError):
                        connection_error = str(exc)
        return {
            "total": len(recipients),
            "sent": sent,
            "failed": failed,
            "sent_count": len(sent),
            "failed_count": len(failed),
            "connection_error": connection_error,
        }

    def generate_whatsapp_link(self, phone_number: str, message: str) -> str:
        """
        Gera um link do WhatsApp (wa.me) para o número e mensagem fornecidos.
        """
        encoded_message = urllib.parse.quote(message)
        return f"https://wa.me/{whatsapp_number(phone_number)}?text={encoded_message}"

    def open_whatsapp(self, phone_number: str, message: str) -> None:
        """
        Abre o WhatsApp no navegador padrão.
        """
        link = self.generate_whatsapp_link(phone_number, message)
        webbrowser.open(link)
