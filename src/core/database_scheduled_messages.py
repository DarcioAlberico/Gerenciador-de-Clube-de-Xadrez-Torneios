"""Mixin da fila de mensagens agendadas e de quem já recebeu cada uma (v64).

A entrega é gravada assim que acontece, por agendamento e membro: se o programa
fecha no meio do disparo, a retomada sabe quem pular. Só acesso ao banco; o que
cada desfecho significa é regra de :mod:`src.services.scheduled_outcome`.
"""
from __future__ import annotations

from typing import Any

from ._database_base import _DatabaseInfra


class ScheduledMessagesMixin(_DatabaseInfra):
    def list_due_scheduled_messages(self, now: str) -> list[dict[str, Any]]:
        return self._fetch_all(
            "SELECT * FROM scheduled_messages "
            "WHERE status = 'pending' AND scheduled_at <= ? ORDER BY scheduled_at ASC",
            (now,),
        )

    def is_scheduled_message_pending(self, message_id: int) -> bool:
        row = self._get_by_id("scheduled_messages", int(message_id))
        return row is not None and row["status"] == "pending"

    def list_scheduled_deliveries(self, message_id: int) -> set[int]:
        """Os membros que já receberam esta mensagem."""
        rows = self._fetch_all(
            "SELECT member_id FROM scheduled_message_deliveries WHERE message_id = ?", (int(message_id),)
        )
        return {int(row["member_id"]) for row in rows}

    def create_scheduled_delivery(self, message_id: int, member_id: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO scheduled_message_deliveries (message_id, member_id, sent_at) VALUES (?, ?, ?)",
                (int(message_id), int(member_id), self.now()),
            )

    def close_scheduled_message(self, message_id: int, status: str, error: str, summary: str) -> bool:
        """Encerra a mensagem ainda pendente; False se ela foi cancelada nesse meio-tempo."""
        return self._change_scheduled_message(
            "UPDATE scheduled_messages SET status = ?, error = ?, result_summary = ?, sent_at = ? "
            "WHERE id = ? AND status = 'pending'",
            (status, error, summary, self.now(), int(message_id)),
        )

    def reopen_scheduled_message(self, message_id: int) -> bool:
        """A que falhou volta para a fila; False se ela não está mais entre as que falharam."""
        return self._change_scheduled_message(
            "UPDATE scheduled_messages SET status = 'pending', error = '', result_summary = '', sent_at = '' "
            "WHERE id = ? AND status = 'failed'",
            (int(message_id),),
        )

    def cancel_scheduled_message(self, message_id: int) -> bool:
        """False se ela já tinha saído."""
        return self._change_scheduled_message(
            "UPDATE scheduled_messages SET status = 'cancelled' WHERE id = ? AND status IN ('pending', 'failed')",
            (int(message_id),),
        )

    def _change_scheduled_message(self, sql: str, params: tuple[Any, ...]) -> bool:
        with self.connect() as connection:
            return int(connection.execute(sql, params).rowcount) > 0
