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
    (smtplib.SMTPRecipientsRefused, "o servidor recusou este endereço"),
    (smtplib.SMTPServerDisconnected, "o servidor não respondeu ou encerrou a conexão"),
    (socket.gaierror, "servidor não encontrado (sem internet ou endereço errado)"),
    (TimeoutError, "o servidor não respondeu (sem internet ou porta errada)"),
    (ConnectionRefusedError, "o servidor recusou a conexão nesta porta"),
    (ssl.SSLError, "a conexão segura falhou (confira a porta: 465 ou 587)"),
)


def failure_reason(error: Exception) -> str:
    return next((text for kind, text in _REASONS if isinstance(error, kind)), str(error))
