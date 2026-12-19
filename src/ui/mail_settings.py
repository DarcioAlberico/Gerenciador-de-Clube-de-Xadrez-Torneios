"""A conta de e-mail do clube, lida das configurações do app. Sem Tk.

Quem envia monta o serviço aqui, NA HORA do envio: guardado na abertura da
tela, ele seguia usando a conta antiga depois de "Salvar Configurações".
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.services.message_service import MessageService

DEFAULT_SMTP_PORT = 587
MAX_PORT = 65535


def parse_port(text: Any) -> int | None:
    """A porta digitada, ou ``None`` se não é uma porta de verdade."""
    digitos = str(text or "").strip()
    if not digitos.isdecimal() or not 1 <= int(digitos) <= MAX_PORT:
        return None
    return int(digitos)


def saved_port(settings: Mapping[str, Any]) -> int:
    """A porta gravada; em branco ou ilegível (banco antigo) vale a padrão."""
    return parse_port(settings.get("smtp_port")) or DEFAULT_SMTP_PORT


def mail_service(settings: Mapping[str, Any]) -> MessageService:
    return MessageService(
        smtp_server=settings.get("smtp_server", ""),
        smtp_port=saved_port(settings),
        smtp_user=settings.get("smtp_user", ""),
        smtp_password=settings.get("smtp_password", ""),
    )
