"""Mostra na tela os avisos que o banco deixou na fila (``Database.notices``).

Os avisos nascem em qualquer thread e até antes de haver janela; o Tk só pode
ser tocado pela thread dele. Então a janela é que vem buscar, de tempos em
tempos. Com um diálogo aberto o aviso espera: atrás dele ninguém o veria.
"""
from __future__ import annotations

import threading
from typing import Any

from .i18n import t

POLL_MS = 1500
# Um recado que muda o que o operador deve fazer, e que ele não pediu para ver.
DURATION_MS = 15000


class OperatorNoticePump:
    def __init__(self, host: Any) -> None:
        self._host = host
        self._job: str | None = None

    def start(self) -> None:
        """Chamado depois do login. A pasta é conferida à parte: rede fora do ar demora a responder."""
        threading.Thread(target=self._host.db.warn_if_backup_dir_unavailable, daemon=True).start()
        self._tick()

    def stop(self) -> None:
        if self._job is not None:
            self._host.after_cancel(self._job)
            self._job = None

    def _tick(self) -> None:
        if not self._host._modal_is_open():
            for text in self._host.db.notices.drain():
                self._host._show_toast(
                    text,
                    kind="warning",
                    duration_ms=DURATION_MS,
                    action=(t("dialog.copy"), lambda aviso=text: self._host._copy_to_clipboard(aviso)),
                )
        self._job = self._host.after(POLL_MS, self._tick)
