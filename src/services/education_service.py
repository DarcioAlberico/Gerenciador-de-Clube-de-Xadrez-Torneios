from __future__ import annotations
import csv
import json
import logging
import math
import secrets
import shutil
import sqlite3
import unicodedata
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping, TYPE_CHECKING

from src.domain.dates import is_iso_date
from src.core.database import BASE_DIR, DEFAULT_CERTIFICATE_TEMPLATES, Database
from src.services.constants import *
from src.services.library import LibraryService  # mora em library/; este nome continua valendo aqui
from src.services.numeric_fields import decimal_field
from src.services.transactions import atomic
from src.services.permissions import requires
from src.services.records import save_record, toggle_active

if TYPE_CHECKING:
    from src.services.club_service import ClubService
    from src.services.member_service import MemberService, GuardianService
    from src.services.tournament_service import TournamentService, RefereeService, TeamService
    from src.services.pairing_service import PairingService
    from src.services.finance_service import FinanceService
    from src.services.event_service import EventService, CalendarService
    from src.services.education_service import TrainingService, ExerciseService, LearningLevelService
    from src.services.inventory_service import InventoryService
    from src.services.security_service import SecurityService
    from src.services.export_service import ExportService, ImportService, CertificateService
    from src.services.rating_service import OfficialRatingService, InternalRatingService
    from src.services.dashboard_service import DashboardService, CommunicationService

logger = logging.getLogger(__name__)


# --- Leitura dos campos de formulário da educação -------------------------
# Aula, lista e tentativa leem os mesmos tipos de campo; a regra de cada tipo
# fica aqui, uma vez só, e cada validador diz só o campo e a frase da recusa.

_SESSION_TEXT_FIELDS = (
    "start_time", "end_time", "instructor", "location",
    "objective", "content", "homework", "notes",
)


def _required_text(data: Mapping[str, Any], key: str, missing: str) -> str:
    """Texto obrigatório, sem espaços nas pontas."""
    value = str(data.get(key, "")).strip()
    if not value:
        raise AppError(missing)
    return value


def _form_int(data: Mapping[str, Any], key: str, invalid: str, *, default: int = 0) -> int:
    """Inteiro do formulário: vazio vale ``default``; texto que não é número é recusado."""
    try:
        return int(data.get(key) or default)
    except ValueError as exc:
        raise AppError(invalid) from exc


def _reference_id(
    data: Mapping[str, Any],
    key: str,
    exists: Callable[[int], object],
    invalid: str,
    missing: str,
    *,
    default: int = 0,
    required: bool = False,
) -> int:
    """Id que aponta para outro cadastro: precisa existir quando informado (sempre, se ``required``)."""
    value = _form_int(data, key, invalid, default=default)
    if (required or value) and not exists(value):
        raise AppError(missing)
    return value


def _choice(data: Mapping[str, Any], key: str, default: str, allowed: Mapping[str, str], invalid: str) -> str:
    """Opção de lista fechada: vazio vale ``default``; fora da lista é recusado."""
    value = str(data.get(key, default)).strip() or default
    if value not in allowed:
        raise AppError(invalid)
    return value


def _class_in_club(db: Database, class_id: int, club_id: int) -> bool:
    found = db.get_class(class_id)
    return bool(found) and int(found["club_id"]) == club_id


# Pontuação que a tentativa ganha quando o instrutor não digita nenhuma.
_RESULT_SCORES = {"correct": 1.0, "partial": 0.5}


def _attempt_score(value: object, result: str) -> float:
    """Pontuação da tentativa: a digitada vale (de 0 a 1); em branco, sai do resultado."""
    if value in (None, ""):
        return _RESULT_SCORES.get(result, 0.0)
    score = decimal_field(value, "Pontuação da tentativa inválida.", vazio=0.0)
    if not 0 <= score <= 1:
        raise AppError("Pontuação da tentativa deve ficar entre 0 e 1.")
    return score


class TrainingService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @requires("education_write")
    def save_session(self, data: dict[str, Any], session_id: int | None = None) -> int:
        payload = self._validated_session_payload(data)
        return save_record(
            payload, session_id,
            get=self.db.get_training_session, create=self.db.create_training_session, update=self.db.update_training_session,
            not_found="Aula/treino não encontrado.", label="session",
        )

    @requires("education_write")
    @atomic
    def record_attendance(self, session_id: int, rows: list[dict[str, Any]]) -> dict[str, int]:
        session = self.db.get_training_session(session_id)
        if not session:
            raise AppError("Aula/treino não encontrado.")
        saved = 0
        skipped = 0
        for item in rows:
            try:
                member_id = int(item.get("member_id") or 0)
            except ValueError as exc:
                raise AppError("Membro inválido na chamada.") from exc
            member = self.db.get_member(member_id)
            if not member:
                skipped += 1
                continue
            status = str(item.get("status", "")).strip()
            if not status:
                skipped += 1
                continue
            if status not in ATTENDANCE_STATUSES:
                raise AppError("Status de presença inválido.")
            self.db.save_attendance(
                session_id=session_id,
                member_id=member_id,
                status=status,
                notes=str(item.get("notes", "")),
            )
            saved += 1
        logger.info("Chamada da sessao %s atualizada: %s registros", session_id, saved)
        return {"saved": saved, "skipped": skipped}

    def member_attendance_summary(
        self,
        member_id: int,
        start_date: str = "",
        end_date: str = "",
    ) -> dict[str, Any]:
        if not self.db.get_member(member_id):
            raise AppError("Membro não encontrado.")
        self._validate_optional_date(start_date, "Data inicial inválida.")
        self._validate_optional_date(end_date, "Data final inválida.")
        return self.db.member_attendance_summary(member_id, start_date.strip(), end_date.strip())

    def attendance_report(
        self,
        start_date: str = "",
        end_date: str = "",
        club_id: int | None = None,
        member_id: int | None = None,
    ) -> list[dict[str, Any]]:
        self._validate_optional_date(start_date, "Data inicial inválida.")
        self._validate_optional_date(end_date, "Data final inválida.")
        return self.db.list_attendance_report(
            start_date=start_date.strip(),
            end_date=end_date.strip(),
            club_id=club_id,
            member_id=member_id,
        )

    def _validated_session_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        # A ordem das checagens é a ordem da recusa: o instrutor vê o primeiro erro.
        title = _required_text(data, "title", "Informe o título da aula/treino.")
        club_id = _reference_id(
            data, "club_id", self.db.get_club,
            "Clube/escola da aula inválido.", "Clube/escola da aula não encontrado.",
            default=1, required=True,
        )
        class_id = _reference_id(
            data, "class_id", lambda value: _class_in_club(self.db, value, club_id),
            "Turma da aula inválida.", "Turma não pertence ao clube/escola selecionado.",
        )
        learning_level_id = _reference_id(
            data, "learning_level_id", self.db.get_learning_level,
            "Nível pedagógico da aula inválido.", "Nível pedagógico da aula não encontrado.",
        )
        training_list_id = _form_int(data, "training_list_id", "Lista de treino da aula inválida.")
        if training_list_id:
            self._check_list_fits_session(training_list_id, club_id, class_id)
        session_type = _choice(data, "session_type", "aula", TRAINING_SESSION_TYPES, "Tipo de aula/treino inválido.")
        status = _choice(data, "status", "planned", TRAINING_SESSION_STATUSES, "Status de aula/treino inválido.")
        session_date = str(data.get("session_date", "")).strip()
        self._validate_optional_date(session_date, "Data da aula inválida.")

        return {
            "club_id": club_id,
            "class_id": class_id or None,
            "training_list_id": training_list_id or None,
            "learning_level_id": learning_level_id or None,
            "title": title,
            "session_type": session_type,
            "status": status,
            "session_date": session_date,
            **{key: str(data.get(key, "")) for key in _SESSION_TEXT_FIELDS},
        }

    def _check_list_fits_session(self, training_list_id: int, club_id: int, class_id: int) -> None:
        """A lista da aula é da mesma escola e, se tem turma, da mesma turma da aula."""
        training_list = self.db.get_training_list(training_list_id)
        if not training_list:
            raise AppError("Lista de treino da aula não encontrada.")
        # club_id da lista vira NULL quando a escola é apagada (ON DELETE SET NULL).
        if int(training_list.get("club_id") or 1) != club_id:
            raise AppError("Lista de treino não pertence ao clube/escola selecionado.")
        list_class_id = int(training_list.get("class_id") or 0)
        if list_class_id and list_class_id != class_id:
            raise AppError("Lista de treino não pertence a turma selecionada.")

    @staticmethod
    def _validate_optional_date(value: str, message: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            return
        # Regra única de data (RGS-07); o serviço grava o texto como veio,
        # então só a forma canônica ISO passa.
        if not is_iso_date(cleaned):
            raise AppError(message)

class ExerciseService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @requires("education_write")
    def save_exercise(self, data: dict[str, Any], exercise_id: int | None = None) -> int:
        payload = self._validated_exercise_payload(data)
        return save_record(
            payload, exercise_id,
            get=self.db.get_exercise, create=self.db.create_exercise, update=self.db.update_exercise,
            not_found="Exercício não encontrado.", label="exercise",
        )

    @requires("education_write")
    def toggle_exercise_active(self, exercise_id: int) -> int:
        return toggle_active(
            exercise_id, get=self.db.get_exercise, set_active=self.db.set_exercise_active,
            not_found="Exercício não encontrado.", label="exercise",
        )

    @requires("education_write")
    def save_training_list(self, data: dict[str, Any], list_id: int | None = None) -> int:
        payload = self._validated_training_list_payload(data)
        return save_record(
            payload, list_id,
            get=self.db.get_training_list, create=self.db.create_training_list, update=self.db.update_training_list,
            not_found="Lista de treino não encontrada.", label="training_list",
        )

    @requires("education_write")
    def set_training_list_exercises(self, list_id: int, exercise_ids: list[int]) -> None:
        training_list = self.db.get_training_list(list_id)
        if not training_list:
            raise AppError("Lista de treino não encontrada.")
        unique_ids: list[int] = []
        for exercise_id in exercise_ids:
            value = int(exercise_id or 0)
            if not value or value in unique_ids:
                continue
            exercise = self.db.get_exercise(value)
            if not exercise:
                raise AppError("Exercício da lista não encontrado.")
            if int(exercise.get("club_id") or 1) != int(training_list.get("club_id") or 1):
                raise AppError("Exercício não pertence ao clube/escola da lista.")
            unique_ids.append(value)
        rows = [
            {"exercise_id": exercise_id, "position_order": index}
            for index, exercise_id in enumerate(unique_ids, start=1)
        ]
        self.db.replace_training_list_exercises(list_id, rows)
        logger.info("Lista de treino %s atualizada com %s exercicios", list_id, len(rows))

    def add_exercise_to_training_list(self, list_id: int, exercise_id: int) -> None:
        current = [int(item["exercise_id"]) for item in self.db.list_training_list_exercises(list_id)]
        if exercise_id not in current:
            current.append(exercise_id)
        self.set_training_list_exercises(list_id, current)

    def remove_exercise_from_training_list(self, list_id: int, exercise_id: int) -> None:
        current = [
            int(item["exercise_id"])
            for item in self.db.list_training_list_exercises(list_id)
            if int(item["exercise_id"]) != int(exercise_id)
        ]
        self.set_training_list_exercises(list_id, current)

    @requires("education_write")
    def record_attempt(self, data: dict[str, Any]) -> int:
        payload = self._validated_attempt_payload(data)
        attempt_id = self.db.create_exercise_attempt(**payload)
        logger.info("Tentativa de exercicio registrada: %s", attempt_id)
        return attempt_id

    def _validated_exercise_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        title = str(data.get("title", "")).strip()
        if not title:
            raise AppError("Informe o título do exercício.")

        try:
            club_id = int(data.get("club_id") or 1)
        except ValueError as exc:
            raise AppError("Clube/escola do exercício inválido.") from exc
        if not self.db.get_club(club_id):
            raise AppError("Clube/escola do exercício não encontrado.")

        try:
            learning_level_id = int(data.get("learning_level_id") or 0)
        except ValueError as exc:
            raise AppError("Nível pedagógico do exercício inválido.") from exc
        if learning_level_id and not self.db.get_learning_level(learning_level_id):
            raise AppError("Nível pedagógico do exercício não encontrado.")

        difficulty = str(data.get("difficulty", "basic")).strip() or "basic"
        if difficulty not in EXERCISE_DIFFICULTIES:
            raise AppError("Dificuldade do exercício inválida.")

        return {
            "club_id": club_id,
            "learning_level_id": learning_level_id or None,
            "title": title,
            "theme": str(data.get("theme", "")),
            "difficulty": difficulty,
            "source": str(data.get("source", "")),
            "fen": str(data.get("fen", "")),
            "pgn": str(data.get("pgn", "")),
            "solution": str(data.get("solution", "")),
            "objective": str(data.get("objective", "")),
            "tags": str(data.get("tags", "")),
            "active": 1 if data.get("active", 1) else 0,
            "notes": str(data.get("notes", "")),
        }

    def _validated_training_list_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        name = str(data.get("name", "")).strip()
        if not name:
            raise AppError("Informe o nome da lista de treino.")

        try:
            club_id = int(data.get("club_id") or 1)
        except ValueError as exc:
            raise AppError("Clube/escola da lista inválido.") from exc
        if not self.db.get_club(club_id):
            raise AppError("Clube/escola da lista não encontrado.")

        try:
            class_id = int(data.get("class_id") or 0)
        except ValueError as exc:
            raise AppError("Turma da lista inválida.") from exc
        if class_id:
            class_data = self.db.get_class(class_id)
            if not class_data or int(class_data["club_id"]) != club_id:
                raise AppError("Turma não pertence ao clube/escola selecionado.")

        try:
            learning_level_id = int(data.get("learning_level_id") or 0)
        except ValueError as exc:
            raise AppError("Nível pedagógico da lista inválido.") from exc
        if learning_level_id and not self.db.get_learning_level(learning_level_id):
            raise AppError("Nível pedagógico da lista não encontrado.")

        target_date = str(data.get("target_date", "")).strip()
        TrainingService._validate_optional_date(target_date, "Data alvo da lista inválida.")

        status = str(data.get("status", "draft")).strip() or "draft"
        if status not in TRAINING_LIST_STATUSES:
            raise AppError("Status da lista de treino inválido.")

        return {
            "club_id": club_id,
            "class_id": class_id or None,
            "learning_level_id": learning_level_id or None,
            "name": name,
            "description": str(data.get("description", "")),
            "target_date": target_date,
            "status": status,
            "notes": str(data.get("notes", "")),
        }

    def _validated_attempt_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        # A ordem das checagens é a ordem da recusa.
        exercise_id = _reference_id(
            data, "exercise_id", self.db.get_exercise,
            "Exercício da tentativa inválido.", "Exercício da tentativa não encontrado.", required=True,
        )
        member_id = _reference_id(
            data, "member_id", self.db.get_member,
            "Aluno da tentativa inválido.", "Aluno da tentativa não encontrado.", required=True,
        )
        list_id = _reference_id(
            data, "list_id", self.db.get_training_list,
            "Lista da tentativa inválida.", "Lista da tentativa não encontrada.",
        )
        session_id = _reference_id(
            data, "session_id", self.db.get_training_session,
            "Aula da tentativa inválida.", "Aula da tentativa não encontrada.",
        )
        attempt_date = str(data.get("attempt_date", "")).strip() or date.today().isoformat()
        TrainingService._validate_optional_date(attempt_date, "Data da tentativa inválida.")
        result = _choice(data, "result", "incorrect", EXERCISE_ATTEMPT_RESULTS, "Resultado da tentativa inválido.")
        score = _attempt_score(data.get("score"), result)
        time_seconds = _form_int(data, "time_seconds", "Tempo da tentativa inválido.")
        if time_seconds < 0:
            raise AppError("Tempo da tentativa não pode ser negativo.")

        return {
            "exercise_id": exercise_id,
            "member_id": member_id,
            "list_id": list_id or None,
            "session_id": session_id or None,
            "attempt_date": attempt_date,
            "result": result,
            "score": score,
            "time_seconds": time_seconds,
            "notes": str(data.get("notes", "")),
        }

class LearningLevelService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @requires("education_write")
    def create_level(self, data: dict[str, Any]) -> int:
        payload = self._validated_payload(data)
        try:
            level_id = self.db.create_learning_level(**payload)
        except sqlite3.IntegrityError as exc:
            raise AppError("Já existe um nível com este nome.") from exc
        logger.info("Nivel de aprendizagem criado: %s", level_id)
        return level_id

    @requires("education_write")
    def update_level(self, learning_level_id: int, data: dict[str, Any]) -> None:
        if not self.db.get_learning_level(learning_level_id):
            raise AppError("Nível de aprendizagem não encontrado.")
        payload = self._validated_payload(data)
        try:
            self.db.update_learning_level(learning_level_id, **payload)
        except sqlite3.IntegrityError as exc:
            raise AppError("Já existe um nível com este nome.") from exc
        logger.info("Nivel de aprendizagem atualizado: %s", learning_level_id)

    @requires("education_write")
    def toggle_level_active(self, learning_level_id: int) -> int:
        return toggle_active(
            learning_level_id, get=self.db.get_learning_level, set_active=self.db.set_learning_level_active,
            not_found="Nível de aprendizagem não encontrado.", label="level",
        )

    @staticmethod
    def _validated_payload(data: dict[str, Any]) -> dict[str, Any]:
        name = str(data.get("name", "")).strip()
        if not name:
            raise AppError("Informe o nome do nível.")
        try:
            display_order = int(data.get("display_order") or 0)
        except ValueError as exc:
            raise AppError("Ordem do nível inválida.") from exc
        if display_order < 0:
            raise AppError("A ordem do nível não pode ser negativa.")
        return {
            "name": name,
            "description": str(data.get("description", "")),
            "display_order": display_order,
            "active": 1 if data.get("active", 1) else 0,
        }
