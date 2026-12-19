"""Avisos que o banco e os serviços deixam para o operador ver na tela.

Quem avisa pode estar em outra thread (backup em segundo plano, servidor do QR)
ou rodar antes de haver janela (retrato de antes da migração). Por isso o
aviso espera numa fila, e a tela a esvazia quando pode mostrar.
"""
from __future__ import annotations

import logging
import threading

__all__ = ["OperatorNotices"]

logger = logging.getLogger(__name__)


class OperatorNotices:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: list[str] = []

    def add(self, text: str) -> None:
        """Guarda o aviso (e o registra no log). O mesmo texto ainda não visto não entra duas vezes."""
        logger.warning("Aviso ao operador: %s", text)
        with self._lock:
            if text not in self._pending:
                self._pending.append(text)

    def drain(self) -> list[str]:
        """Os avisos ainda não mostrados, na ordem em que chegaram; a fila fica vazia."""
        with self._lock:
            pending, self._pending = self._pending, []
        return pending
