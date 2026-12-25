"""O desfecho de uma mensagem agendada e o aviso que ele pede. Puro."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Num aviso de poucos segundos, uma lista longa de nomes ninguém lê.
MAX_NAMES_IN_NOTICE = 3


@dataclass(frozen=True)
class ScheduledOutcome:
    subject: str
    sent_count: int  # inclui quem recebeu antes de uma interrupção
    skipped_no_email: int = 0
    failed: list[dict[str, Any]] = field(default_factory=list)
    stopped_by: str = ""  # o que interrompeu o lote inteiro (sem conexão, conta recusada)

    @property
    def status(self) -> str:
        """Falhou a que não chegou a ninguém, ou parou no meio."""
        nobody_got_it = bool(self.failed) and not self.sent_count
        return "failed" if self.stopped_by or nobody_got_it else "sent"

    @property
    def error(self) -> str:
        if self.status != "failed":
            return ""
        return self.stopped_by or str(self.failed[0]["error"])

    @property
    def summary(self) -> str:
        return f"enviados={self.sent_count} falhas={len(self.failed)} sem_email={self.skipped_no_email}"


def outcome_notices(outcomes: list[ScheduledOutcome]) -> list[str]:
    """O que o operador precisa saber: ele não pediu o disparo agora, e não está olhando para ele."""
    notices = [_partial_notice(item) for item in outcomes if item.status == "sent" and item.failed]
    failed = [item for item in outcomes if item.status == "failed"]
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
        notices.append(
            f"{what}. {first.error.rstrip('.')}. Em Comunicação, aba Disparo em massa, dá para tentar de novo: "
            "quem já recebeu não recebe outra vez."
        )
    return notices


def _partial_notice(outcome: ScheduledOutcome) -> str:
    names = [str(item["recipient"].get("name") or item["recipient"]["email"]) for item in outcome.failed]
    shown = ", ".join(names[:MAX_NAMES_IN_NOTICE])
    if len(names) > MAX_NAMES_IN_NOTICE:
        shown += f" e mais {len(names) - MAX_NAMES_IN_NOTICE}"
    total = outcome.sent_count + len(names)
    return (
        f"A mensagem agendada “{outcome.subject}” não chegou a {len(names)} de {total} destinatários: {shown}. "
        "Confira o e-mail no cadastro."
    )
