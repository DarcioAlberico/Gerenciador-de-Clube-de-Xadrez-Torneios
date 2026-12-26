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
        self._running = False
        self._stopping = threading.Event()

    def start_if_due(self) -> bool:
        """Começa um disparo se há mensagem vencida e nenhum outro em andamento."""
        if not self._communication.due_scheduled_message_ids():
            return False
        with self._lock:
            if self._stopping.is_set() or self._running:
                return False
            self._thread = threading.Thread(target=self._run, name="albericus-agendadas", daemon=True)
            self._thread.start()
            self._running = True  # a thread nova só o consulta depois desta trava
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
        stuck: set[int] = set()
        try:
            while due := self._next_pass(stuck):
                stuck = due - self._dispatch_due()
        except Exception:
            logger.exception("Falha no despacho de mensagens agendadas; as pendentes ficam para a próxima vez")
            with self._lock:
                self._running = False

    def _next_pass(self, stuck: set[int]) -> set[int]:
        """As vencidas, se há alguma além das que a passada anterior não encerrou; senão, vazio e fim.

        A decisão de parar é tomada com a trava: a mensagem que volta para a fila
        nesse instante é vista aqui, ou o ``start_if_due`` dela já pode começar outro.
        """
        with self._lock:
            due = set() if self._stopping.is_set() else self._communication.due_scheduled_message_ids()
            self._running = not due <= stuck
            return due if self._running else set()

    def _dispatch_due(self) -> set[int]:
        """Uma passada, com a conta de e-mail lida agora; devolve as que foram encerradas."""
        with mail_service(self._db.get_app_settings()) as mailer:
            done = self._communication.dispatch_due_scheduled_messages(
                mailer, keep_going=lambda: not self._stopping.is_set()
            )
        logger.info("Mensagens agendadas despachadas: %s", len(done))
        return {int(item["id"]) for item in done}
