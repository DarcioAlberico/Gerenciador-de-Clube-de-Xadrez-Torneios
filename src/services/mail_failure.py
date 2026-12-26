"""O que uma falha de e-mail quer dizer: puro, sem rede.

Duas perguntas: o problema é da conexão (então vale para todos, e tentar o
próximo destinatário só repete a espera) ou é deste destinatário? E como dizer o
motivo a quem está na tela, em português?
"""
from __future__ import annotations

import smtplib
import socket
import ssl

from src.services.constants import AppError


class MailConnectionError(AppError):
    """Não há como falar com o servidor (ou ele não aceita a conta): vale para o lote inteiro."""


def stops_the_batch(error: Exception) -> bool:
    """Para a falha ao mandar a mensagem; a de abrir a conexão para o lote sempre."""
    if isinstance(
        error,
        (
            smtplib.SMTPServerDisconnected,
            smtplib.SMTPConnectError,
            smtplib.SMTPHeloError,
            smtplib.SMTPAuthenticationError,
            smtplib.SMTPSenderRefused,
        ),
    ):
        return True
    # Toda exceção do smtplib é um OSError; as que sobram são deste destinatário.
    return isinstance(error, OSError) and not isinstance(error, smtplib.SMTPException)


# Na ordem: a mais específica antes (gaierror e timeout também são OSError).
_REASONS: tuple[tuple[type[Exception], str], ...] = (
    (smtplib.SMTPAuthenticationError, "o servidor recusou o usuário ou a senha"),
    (smtplib.SMTPSenderRefused, "o servidor recusou o remetente configurado"),
    (smtplib.SMTPServerDisconnected, "o servidor não respondeu ou encerrou a conexão"),
    (socket.gaierror, "servidor não encontrado (sem internet ou endereço errado)"),
    (TimeoutError, "o servidor não respondeu (sem internet ou porta errada)"),
    (ConnectionRefusedError, "o servidor recusou a conexão nesta porta"),
    (ssl.SSLError, "a conexão segura falhou (confira a porta: 465 ou 587)"),
)


def failure_reason(error: Exception) -> str:
    # A resposta do servidor vai junto: o mesmo 550 é caixa inexistente, cota ou bloqueio.
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        answer = next(iter(error.recipients.values()), (0, b""))
        return f"o servidor recusou este endereço{_quoted(*answer)}; confira o e-mail no cadastro"
    if isinstance(error, smtplib.SMTPDataError):
        return f"o servidor recusou a mensagem{_quoted(error.smtp_code, error.smtp_error)}"
    if isinstance(error, smtplib.SMTPNotSupportedError):
        return "o servidor não aceita acento no endereço"
    return _known_reason(error) or str(error)


def connection_failure_reason(error: Exception) -> str:
    """O motivo de não abrir a conexão; o mesmo tipo de erro, na mensagem, é outra coisa."""
    if isinstance(error, smtplib.SMTPNotSupportedError):
        return "o servidor não oferece conexão segura com senha nesta porta (confira a porta: 465 ou 587)"
    if isinstance(error, UnicodeError):
        return "o servidor, o usuário ou a senha tem um caractere que o servidor não aceita"
    if known := _known_reason(error):
        return known
    if isinstance(error, smtplib.SMTPResponseException):
        return f"não foi possível abrir a conexão{_quoted(error.smtp_code, error.smtp_error)}"
    return f"não foi possível abrir a conexão ({error})"


def _known_reason(error: Exception) -> str:
    return next((text for kind, text in _REASONS if isinstance(error, kind)), "")


def _quoted(code: int, answer: bytes | str) -> str:
    text = answer.decode("utf-8", "replace") if isinstance(answer, bytes) else answer
    return f" ({' '.join(f'{code} {text}'.split())})" if code else ""
