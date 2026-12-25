from __future__ import annotations
import csv
import html
import json
import logging
import math
import secrets
import shutil
import sqlite3
import unicodedata
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Mapping, TYPE_CHECKING

from src.core.database import BASE_DIR, DEFAULT_CERTIFICATE_TEMPLATES, Database
from src.domain.dates import normalize_date
from src.services.constants import *
from src.services.permissions import requires
from src.services.scheduled_outcome import ScheduledOutcome, outcome_notices
from src.services.security_service import SecurityService

if TYPE_CHECKING:
    from src.services.club_service import ClubService
    from src.services.member_service import MemberService, GuardianService
    from src.services.tournament_service import TournamentService, RefereeService, TeamService
    from src.services.pairing_service import PairingService
    from src.services.finance_service import FinanceService
    from src.services.event_service import EventService, CalendarService
    from src.services.education_service import TrainingService, ExerciseService, LibraryService, LearningLevelService
    from src.services.inventory_service import InventoryService
    from src.services.export_service import ExportService, ImportService, CertificateService
    from src.services.rating_service import OfficialRatingService, InternalRatingService
    from src.services.dashboard_service import DashboardService, CommunicationService

logger = logging.getLogger(__name__)

class DashboardService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def overview(self) -> dict[str, Any]:
        finance_service = __import__('src.services.finance_service', fromlist=['FinanceService']).FinanceService(self.db)
        ranking = __import__('src.services.rating_service', fromlist=['InternalRatingService']).InternalRatingService(self.db).ranking(active_only=True)
        recent_tournaments = []
        for tournament in self.db.list_tournaments()[:5]:
            tournament_id = int(tournament["id"])
            recent_tournaments.append(
                {
                    **tournament,
                    "players_count": len(self.db.list_players(tournament_id, active_only=False)),
                    "rounds_count_generated": len(self.db.list_rounds(tournament_id)),
                }
            )
        
        # New additions for Phase 4
        active_announcements = CommunicationService(self.db).get_active_announcements()
        
        # Inadimplente é o membro com algo atrasado, pela regra do financeiro.
        defaulters = {
            payment["member_id"]
            for payment in finance_service.payments_report()
            if payment["effective_status"] == "late"
        }

        return {
            "summary": self.db.club_summary(),
            "upcoming_events": __import__('src.services.event_service', fromlist=['EventService']).EventService(self.db).upcoming_events(limit=5),
            "finance_summary": finance_service.finance_summary(),
            "ranking_leaders": ranking[:5],
            "recent_tournaments": recent_tournaments,
            "recent_sessions": self.db.list_training_sessions()[:5],
            "backups_count": len(self.db.list_backups()),
            "active_announcements": active_announcements,
            "defaulters_count": len(defaulters)
        }

@dataclass
class _Batch:
    """O que aconteceu com um lote de e-mails."""

    sent_count: int = 0
    failed: list[dict[str, Any]] = field(default_factory=list)
    connection_error: str = ""
    interrupted: bool = False


class CommunicationService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @requires("member_write")
    def save_announcement(self, data: dict[str, Any], announcement_id: int | None = None) -> int:
        title = str(data.get("title", "")).strip()
        content = str(data.get("content", "")).strip()
        if not title or not content:
            raise ValueError("Título e conteúdo são obrigatórios para um aviso.")
        
        payload = {
            "club_id": int(data.get("club_id", 1)),
            "title": title,
            "content": content,
            "category": str(data.get("category", "general")).strip(),
            "expiration_date": normalize_date(data.get("expiration_date"))
        }

        if announcement_id:
            self.db._update("announcements", announcement_id, {**payload, "updated_at": self.db.now()})
            return announcement_id
        return self.db._insert(
            "announcements", {**payload, "created_at": self.db.now(), "updated_at": self.db.now()}
        )

    @requires("member_write")
    def delete_announcement(self, announcement_id: int) -> None:
        self.db._delete("announcements", announcement_id)

    def get_active_announcements(self) -> list[dict[str, Any]]:
        now_date = self.db.now()[:10]
        return self.db._fetch_all(
            "SELECT * FROM announcements WHERE expiration_date = '' OR expiration_date >= ? ORDER BY created_at DESC",
            (now_date,)
        )

    @requires("member_write")
    def log_communication(self, member_id: int, subject: str, content: str = "") -> int:
        return self._log_communication(member_id, subject, content)

    def _log_communication(self, member_id: int, subject: str, content: str) -> int:
        if member_id <= 0 or not subject.strip():
            raise ValueError("Membro e Assunto são obrigatórios.")
        return self.db._insert(
            "communication_logs",
            {
                "member_id": member_id,
                "subject": subject.strip(),
                "content": content.strip(),
                "sent_at": self.db.now()
            }
        )

    def list_member_communications(self, member_id: int) -> list[dict[str, Any]]:
        return self.db._fetch_all(
            "SELECT * FROM communication_logs WHERE member_id = ? ORDER BY sent_at DESC",
            (member_id,)
        )

    @requires("member_write")
    def send_single_email(self, message_service: Any, to_email: str, subject: str, body: str) -> None:
        """E-mail avulso pela conta do clube, com o rastro que o disparo em massa deixa.

        Enviado, entra na auditoria (o destinatário pode não ser membro) e no
        histórico de cada membro que tem esse e-mail. Falha de envio sobe.
        """
        to_email, subject, body = to_email.strip(), subject.strip(), body.strip()
        if not to_email or not subject or not body:
            raise ValueError("Destinatário, assunto e mensagem são obrigatórios.")
        message_service.send_email(to_email, subject, body)
        SecurityService(self.db).audit(
            "email_sent", entity_type="communication", description=f"E-mail avulso para {to_email}: {subject}"
        )
        for member in self.db.list_members(active_only=False):
            if str(member.get("email") or "").strip().casefold() == to_email.casefold():
                self._log_communication(int(member["id"]), subject, body)

    @requires("member_write")
    def bulk_email_members(
        self,
        message_service: Any,
        subject: str,
        body: str,
        *,
        active_only: bool = True,
        club_id: int | None = None,
        class_id: int | None = None,
        member_type: str = "",
    ) -> dict[str, Any]:
        """Dispara o mesmo e-mail para um publico-alvo de membros e registra cada
        entrega em `communication_logs` assim que ela acontece.

        O público é o de `_resolve_recipients`. Membros sem e-mail são contados em
        `skipped_no_email` e nunca contam como falha de envio. Devolve um resumo
        com `sent_count`, `failed_count`, `skipped_no_email`, `recipients_total` e
        a lista `failed` (motivo por destinatário)."""
        subject = (subject or "").strip()
        body = (body or "").strip()
        if not subject or not body:
            raise ValueError("Assunto e mensagem são obrigatórios.")

        recipients, skipped_no_email = self._resolve_recipients(
            active_only=active_only, club_id=club_id, class_id=class_id, member_type=member_type
        )
        batch = self._deliver(
            message_service, recipients, subject, body,
            on_sent=lambda member_id: self._log_communication(member_id, subject, body),
        )
        return {
            "sent_count": batch.sent_count,
            "failed_count": len(batch.failed),
            "skipped_no_email": skipped_no_email,
            "recipients_total": len(recipients),
            "failed": batch.failed,
        }

    def _resolve_recipients(
        self,
        *,
        active_only: bool = True,
        club_id: int | None = None,
        class_id: int | None = None,
        member_type: str = "",
    ) -> tuple[list[dict[str, Any]], int]:
        """Os membros do público que têm e-mail, e quantos ficaram de fora por não ter.

        O público vem de `list_members` (filtros `active_only`/`club_id`/
        `class_id`) e pode ser refinado por `member_type`."""
        member_type = (member_type or "").strip()
        recipients: list[dict[str, Any]] = []
        skipped_no_email = 0
        for member in self.db.list_members(active_only=active_only, club_id=club_id, class_id=class_id):
            if member_type and str(member.get("member_type") or "") != member_type:
                continue
            email = str(member.get("email") or "").strip()
            if not email:
                skipped_no_email += 1
                continue
            recipients.append(
                {"member_id": int(member["id"]), "email": email, "name": member.get("name", "")}
            )
        return recipients, skipped_no_email

    @staticmethod
    def _deliver(
        message_service: Any,
        recipients: list[dict[str, Any]],
        subject: str,
        body: str,
        *,
        on_sent: Callable[[int], object],
        keep_going: Callable[[], bool] = lambda: True,
    ) -> _Batch:
        """Um destinatário por vez, gravando a entrega antes de sair a próxima.

        Se o programa cai no meio, o que foi entregue está gravado. Quem quer uma
        conexão só para o lote abre o carteiro com ``with``.
        """
        batch = _Batch()
        for index, recipient in enumerate(recipients):
            if not keep_going():
                batch.interrupted = True
                break
            result = message_service.send_bulk_email([recipient], subject, body)
            for sent in result["sent"]:
                on_sent(int(sent["member_id"]))
                batch.sent_count += 1
            batch.failed.extend(result["failed"])
            batch.connection_error = str(result.get("connection_error") or "")
            if batch.connection_error:
                batch.failed.extend(
                    {"recipient": waiting, "error": batch.connection_error} for waiting in recipients[index + 1 :]
                )
                break
        return batch

    # --- Mensagens agendadas ---------------------------------------------
    # Atenção: num desktop offline, mensagens agendadas só disparam enquanto o
    # app estiver aberto. A fila e persistida; o despacho roda na inicialização
    # e em um tick periódico (ver app._dispatch_scheduled_messages_once).

    _AUDIENCE_KINDS = {"all_active", "class", "member_type"}

    @staticmethod
    def _normalize_schedule_datetime(value: Any) -> str:
        text = str(value or "").strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:  # silencioso: tenta o formato seguinte (sem nenhum, o ValueError abaixo diz o formato certo)
                continue
        raise ValueError("Data/hora inválida. Use o formato AAAA-MM-DD HH:MM.")

    @requires("member_write")
    def schedule_email(
        self,
        subject: str,
        body: str,
        scheduled_at: str,
        *,
        audience_kind: str = "all_active",
        audience_value: str = "",
        club_id: int | None = None,
    ) -> int:
        """Enfileira um e-mail em massa para disparo futuro. O envio em si
        acontece quando `dispatch_due_scheduled_messages` roda (na inicialização
        e no tick periódico do app)."""
        subject = (subject or "").strip()
        body = (body or "").strip()
        if not subject or not body:
            raise ValueError("Assunto e mensagem são obrigatórios.")
        if audience_kind not in self._AUDIENCE_KINDS:
            raise ValueError("Público-alvo inválido.")
        return self.db._insert(
            "scheduled_messages",
            {
                "club_id": club_id,
                "channel": "email",
                "subject": subject,
                "body": body,
                "audience_kind": audience_kind,
                "audience_value": str(audience_value or ""),
                "scheduled_at": self._normalize_schedule_datetime(scheduled_at),
                "status": "pending",
                "created_at": self.db.now(),
            },
        )

    def list_scheduled_messages(self, status: str | None = None) -> list[dict[str, Any]]:
        if status:
            return self.db._fetch_all(
                "SELECT * FROM scheduled_messages WHERE status = ? ORDER BY scheduled_at ASC",
                (status,),
            )
        return self.db._fetch_all(
            "SELECT * FROM scheduled_messages ORDER BY scheduled_at ASC"
        )

    @requires("member_write")
    def cancel_scheduled_message(self, message_id: int) -> None:
        if not self.db.cancel_scheduled_message(int(message_id)):
            raise AppError("Esta mensagem já saiu ou já foi cancelada.")

    @requires("member_write")
    def retry_scheduled_message(self, message_id: int) -> None:
        """Devolve à fila uma mensagem que falhou; quem já recebeu não recebe de novo."""
        if not self.db.reopen_scheduled_message(int(message_id)):
            raise AppError("Esta mensagem não está mais entre as que falharam.")

    def due_scheduled_message_ids(self) -> set[int]:
        return {int(message["id"]) for message in self.db.list_due_scheduled_messages(self.db.now())}

    def dispatch_due_scheduled_messages(
        self,
        message_service: Any,
        now: str | None = None,
        *,
        keep_going: Callable[[], bool] = lambda: True,
    ) -> list[dict[str, Any]]:
        """Envia as mensagens pendentes cujo horário já chegou (`scheduled_at <=
        now`), pulando quem já recebeu cada uma. O desfecho (`sent` só quando não
        faltou ninguém) é o de `ScheduledOutcome`; a falha de uma mensagem não
        impede as demais, e o que o operador precisa saber vai para `db.notices`.

        `keep_going` é consultado antes de cada destinatário. Quando diz não (o
        programa está fechando), a mensagem segue pendente e a próxima abertura
        continua dali. O mesmo vale para a que foi cancelada no meio.

        Sem `@requires`: quem chama é o relógio do app, não o operador logado —
        a permissão foi conferida em `schedule_email`."""
        dispatched: list[dict[str, Any]] = []
        outcomes: list[ScheduledOutcome] = []
        for message in self.db.list_due_scheduled_messages(now or self.db.now()):
            message_id = int(message["id"])

            def still_wanted(message_id: int = message_id) -> bool:
                return keep_going() and self.db.is_scheduled_message_pending(message_id)

            try:
                outcome = self._dispatch_scheduled(message_service, message, still_wanted)
            except Exception as exc:
                logger.exception("Mensagem agendada %s interrompida", message_id)
                reached = len(self.db.list_scheduled_deliveries(message_id))
                outcome = ScheduledOutcome(message["subject"], reached, stopped_by=str(exc) or repr(exc))
            if outcome is None or not self.db.close_scheduled_message(
                message_id, outcome.status, outcome.error, outcome.summary
            ):
                continue
            outcomes.append(outcome)
            dispatched.append({"id": message_id, "status": outcome.status, "summary": asdict(outcome)})
        for notice in outcome_notices(outcomes):
            self.db.notices.add(notice)
        return dispatched

    def _dispatch_scheduled(
        self, message_service: Any, message: dict[str, Any], keep_going: Callable[[], bool]
    ) -> ScheduledOutcome | None:
        """O desfecho desta mensagem, ou ``None`` se o disparo parou antes do fim."""
        message_id, subject, body = int(message["id"]), str(message["subject"]), str(message["body"])
        audience: dict[str, Any] = {}
        kind, value = str(message.get("audience_kind") or "all_active"), str(message.get("audience_value") or "")
        if kind == "class" and value:
            audience["class_id"] = int(value)
        elif kind == "member_type" and value:
            audience["member_type"] = value
        recipients, skipped_no_email = self._resolve_recipients(**audience)
        already = self.db.list_scheduled_deliveries(message_id)

        def record(member_id: int) -> None:
            with self.db.transaction():
                self.db.create_scheduled_delivery(message_id, member_id)
                self._log_communication(member_id, subject, body)

        batch = self._deliver(
            message_service,
            [recipient for recipient in recipients if recipient["member_id"] not in already],
            subject,
            body,
            on_sent=record,
            keep_going=keep_going,
        )
        if batch.interrupted:
            return None
        return ScheduledOutcome(
            subject, len(already) + batch.sent_count, skipped_no_email, batch.failed, batch.connection_error
        )
