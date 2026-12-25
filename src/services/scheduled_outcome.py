"""O desfecho de uma mensagem agendada e o aviso que ele pede. Puro."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Num aviso de poucos segundos, uma lista longa de nomes ninguém lê.
MAX_NAMES_IN_NOTICE = 3
MAX_REASONS = 2

HOW_TO_RETRY = (
    "Em Comunicação, aba Disparo em massa, dá para tentar de novo: quem já recebeu não recebe outra vez."
)


@dataclass(frozen=True)
class ScheduledOutcome:
    subject: str
    sent_count: int  # inclui quem recebeu antes de uma interrupção
    skipped_no_email: int = 0
    failed: list[dict[str, Any]] = field(default_factory=list)
    stopped_by: str = ""  # o que interrompeu o lote inteiro (sem conexão, conta recusada)

    @property
    def status(self) -> str:
        """Só é enviada a que não deixou ninguém para trás; a que falhou se retoma."""
        return "failed" if self.stopped_by or self.failed else "sent"

    @property
    def partial(self) -> bool:
        """O lote foi até o fim, mas parte dos destinatários ficou sem receber."""
        return bool(self.failed and self.sent_count and not self.stopped_by)

    @property
    def error(self) -> str:
        if self.partial:
            return f"Não chegou a {self._who_missed_it()}. {self._reasons()}"
        return self.stopped_by or self._reasons()

    def _who_missed_it(self) -> str:
        names = [str(item["recipient"].get("name") or item["recipient"]["email"]) for item in self.failed]
        shown = ", ".join(names[:MAX_NAMES_IN_NOTICE])
        if len(names) > MAX_NAMES_IN_NOTICE:
            shown += f" e mais {len(names) - MAX_NAMES_IN_NOTICE}"
        return f"{len(names)} de {self.sent_count + len(names)} destinatários: {shown}"

    def _reasons(self) -> str:
        """Os motivos diferentes, sem repetir; o servidor pode variar o texto a cada recusa."""
        distinct = list(dict.fromkeys(str(item["error"]).rstrip(".") for item in self.failed))
        return ". ".join(distinct[:MAX_REASONS])

    @property
    def summary(self) -> str:
        return f"enviados={self.sent_count} falhas={len(self.failed)} sem_email={self.skipped_no_email}"


def outcome_notices(outcomes: list[ScheduledOutcome]) -> list[str]:
    """O que o operador precisa saber: ele não pediu o disparo agora, e não está olhando para ele."""
    notices = [
        f"Mensagem agendada “{item.subject}”: {item.error}. {HOW_TO_RETRY}" for item in outcomes if item.partial
    ]
    failed = [item for item in outcomes if item.status == "failed" and not item.partial]
    if failed:
        first = failed[0]
        what = (
            f"A mensagem agendada “{first.subject}” não saiu"
            if len(failed) == 1
            else f"{len(failed)} mensagens agendadas não saíram"
        )
        if len(failed) == 1 and first.sent_count:
            what = (
                f"A mensagem agendada “{first.subject}” parou no meio "
                f"(entregues: {first.sent_count}; faltam: {len(first.failed)})"
            )
        notices.append(f"{what}. {first.error.rstrip('.')}. {HOW_TO_RETRY}")
    return notices
