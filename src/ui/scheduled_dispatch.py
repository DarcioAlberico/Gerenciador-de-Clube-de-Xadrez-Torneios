"""O disparo das mensagens agendadas em segundo plano, um por vez. Sem Tk.

O relógio do app chama ``start_if_due`` na thread da janela; o SMTP roda na
thread daqui, que só fala com o banco. O que o operador precisa saber sai por
``db.notices``, que a janela vem buscar.
"""
from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING

from .mail_settings import mail_service

if TYPE_CHECKING:
    from src.core.database import Database
    from src.services.dashboard_service import CommunicationService

logger = logging.getLogger(__name__)


class ScheduledEmailDispatch:
    def __init__(self, db: Database, communication: CommunicationService) -> None:
        self._db = db
        self._communication = communication
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    def start_if_due(self) -> bool:
        """Começa um disparo se há mensagem vencida e nenhum outro em andamento."""
        if not self._communication.has_due_scheduled_messages():
            return False
        with self._lock:
            if self._stopping.is_set() or (self._thread is not None and self._thread.is_alive()):
                return False
            self._thread = threading.Thread(target=self._run, name="albericus-agendadas", daemon=True)
            self._thread.start()
        return True

    def stop(self) -> None:
        """O programa vai fechar: termina o destinatário da vez e para. Não espera."""
        self._stopping.set()

    def wait(self, timeout: float) -> bool:
        """Espera o disparo em andamento parar; False se o tempo acabou antes."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        return thread is None or not thread.is_alive()

    def _run(self) -> None:
        try:
            with mail_service(self._db.get_app_settings()) as mailer:
                done = self._communication.dispatch_due_scheduled_messages(
                    mailer, keep_going=lambda: not self._stopping.is_set()
                )
            logger.info("Mensagens agendadas despachadas: %s", len(done))
        except Exception:
            logger.exception("Falha no despacho de mensagens agendadas; as pendentes ficam para a próxima vez")
