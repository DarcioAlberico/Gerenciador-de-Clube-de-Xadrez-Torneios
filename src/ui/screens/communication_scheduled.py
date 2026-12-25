"""A lista de mensagens agendadas da tela Comunicação: as que esperam e as que falharam.

O disparo roda em segundo plano, então a lista muda sozinha: enquanto a tela
está aberta, ela confere o banco de tempos em tempos e se redesenha se mudou.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..support import THEME_DANGER, THEME_TEXT_MAIN, THEME_TEXT_SUB, ctk, font_section

REFRESH_MS = 3000
WRAP = 520


class ScheduledMessagesList:
    def __init__(self, host: Any, parent: Any) -> None:
        self._host = host
        self._service = host.communication_service
        self._shown: list[tuple[Any, ...]] | None = None
        self._job: str | None = None
        # Quem rola é a aba: uma lista rolável dentro dela moveria as duas juntas.
        self.frame = ctk.CTkFrame(parent, fg_color="transparent")
        self.frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.frame, text="Agendados pendentes e com falha", font=font_section()).grid(
            row=0, column=0, sticky="w", padx=4, pady=(4, 4)
        )
        self._rows = ctk.CTkFrame(self.frame, fg_color="transparent")
        self._rows.grid(row=1, column=0, sticky="ew")
        self._rows.grid_columnconfigure(0, weight=1)
        self.frame.bind("<Destroy>", self._stop, add="+")
        self._tick()

    def refresh(self) -> None:
        messages = [
            *self._service.list_scheduled_messages(status="failed"),
            *self._service.list_scheduled_messages(status="pending"),
        ]
        current = [(item["id"], item["status"], item["error"]) for item in messages]
        if current == self._shown:
            return
        self._shown = current
        for child in self._rows.winfo_children():
            child.destroy()
        if not messages:
            ctk.CTkLabel(self._rows, text="Nenhum agendamento pendente.", text_color=THEME_TEXT_SUB).grid(
                row=0, column=0, sticky="w", padx=4, pady=4
            )
        for index, item in enumerate(messages):
            self._row(index, item)

    def _row(self, index: int, item: dict[str, Any]) -> None:
        failed = item["status"] == "failed"
        text = f"{item['scheduled_at']} - {item['subject']}"
        if failed:
            text = f"Falhou: {text}\n{item['error']}"
        row = ctk.CTkFrame(self._rows, fg_color="transparent")
        row.grid(row=index, column=0, sticky="ew", pady=2)
        row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            row, anchor="w", justify="left", wraplength=WRAP, text=text,
            text_color=THEME_DANGER if failed else THEME_TEXT_MAIN,
        ).grid(row=0, column=0, sticky="ew", padx=(4, 8))
        message_id = int(item["id"])
        if failed:
            self._button(row, 1, "Tentar de novo", lambda: self._retry(message_id))
        self._button(
            row, 2, "Descartar" if failed else "Cancelar",
            lambda: self._service.cancel_scheduled_message(message_id),
        )

    def _button(self, row: Any, column: int, text: str, action: Callable[[], None]) -> None:
        def run() -> None:
            try:
                action()
            except Exception as exc:
                self._host._show_error(exc)
            self.refresh()

        ctk.CTkButton(row, text=text, width=80, command=run).grid(row=0, column=column, padx=(0, 4))

    def _retry(self, message_id: int) -> None:
        self._service.retry_scheduled_message(message_id)
        self._host._dispatch_scheduled_messages_once()
        self._host._show_toast("A mensagem voltou para a fila; o envio segue em segundo plano.", kind="info")

    def _tick(self) -> None:
        self.refresh()
        self._job = self.frame.after(REFRESH_MS, self._tick)

    def _stop(self, _event: Any = None) -> None:
        if self._job is not None:
            self.frame.after_cancel(self._job)
            self._job = None
