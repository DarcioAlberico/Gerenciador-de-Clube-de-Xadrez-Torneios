from __future__ import annotations
import csv
import hashlib
import hmac
import html
import json
import logging
import math
import os
import secrets
import sqlite3
import unicodedata
from datetime import date, datetime, time, timedelta
from pathlib import Path
from time import monotonic
from typing import Any, Mapping, TYPE_CHECKING

from src.domain.dates import is_iso_date
from src.core.backup_files import InvalidBackupError
from src.core.database import BASE_DIR, DEFAULT_CERTIFICATE_TEMPLATES, Database
from src.core.operator import SYSTEM_ACTOR, Operator
from src.config.permissions import ROLE_PERMISSIONS
from src.services.audit_filter import matching_actors
from src.services.permissions import has_permission, require_permission
from src.services.constants import *

if TYPE_CHECKING:
    from src.services.club_service import ClubService
    from src.services.member_service import MemberService, GuardianService
    from src.services.tournament_service import TournamentService, RefereeService, TeamService
    from src.services.pairing_service import PairingService
    from src.services.finance_service import FinanceService
    from src.services.event_service import EventService, CalendarService
    from src.services.education_service import TrainingService, ExerciseService, LibraryService, LearningLevelService
    from src.services.inventory_service import InventoryService
    from src.services.security_service import SecurityService
    from src.services.export_service import ExportService, ImportService, CertificateService
    from src.services.rating_service import OfficialRatingService, InternalRatingService
    from src.services.dashboard_service import DashboardService, CommunicationService

logger = logging.getLogger(__name__)

class SecurityService:
    _PASSWORD_ALGORITHM = "pbkdf2_sha256"
    _PASSWORD_ITERATIONS = 210_000

    def __init__(self, db: Database) -> None:
        self.db = db
        # usuário → (erros seguidos, quando foi o último). Na memória: a espera
        # é contra quem está na frente da tela agora (RG2-37).
        self._login_failures: dict[str, tuple[int, float]] = {}

    @property
    def _current_user(self) -> dict[str, str] | None:
        """O usuário logado, lido do operador do banco — a única fonte (RG2-43)."""
        operator = self.db.current_operator()
        if operator is None:
            return None
        return {"id": str(operator.user_id), "username": operator.name, "role": operator.role}

    @_current_user.setter
    def _current_user(self, user: Mapping[str, Any] | None) -> None:
        self.db.set_operator(
            None
            if not user
            else Operator(user_id=int(user.get("id") or 0), name=str(user["username"]), role=str(user["role"]))
        )

    # Erros seguidos antes da primeira espera, e o teto da espera (RG2-37).
    _LOGIN_FREE_FAILURES = 3
    _LOGIN_MAX_WAIT_SECONDS = 300

    def login(self, username: str, password_raw: str) -> bool:
        """Entra com a senha **como foi digitada** (sem ``strip``, RG2-37).

        Depois de 3 erros seguidos o mesmo usuário espera 5 s, depois 10, 20…
        até 5 min — sem travar a tela: o login só devolve ``False`` e
        ``login_wait_seconds`` diz quanto falta. Todo erro vai para a auditoria
        (sem a senha). Senha vazia no banco (primeiro acesso) nunca entra.
        """
        if self.login_wait_seconds(username):
            self.audit("login_failed", description=f"Login de {username} recusado: aguardando após erros seguidos.")
            return False
        with self.db.connect() as conn:
            cursor = conn.execute("SELECT id, username, role, password_hash FROM users WHERE username = ?", (username,))
            row = cursor.fetchone()
            stored = str(row["password_hash"] or "") if row else ""
            if not row or not stored or not self._verify_password(password_raw, stored):
                falhas = self._login_failures.get(username, (0, 0.0))[0] + 1
                self._login_failures[username] = (falhas, monotonic())
                self.audit("login_failed", description=f"Falha de login para {username} ({falhas} seguida(s)).")
                return False
            if self._needs_password_rehash(stored):
                conn.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (self._hash_password(password_raw), self.db.now(), row["id"]),
                )
            self._login_failures.pop(username, None)
            self._current_user = {
                "id": str(row["id"]),
                "username": row["username"],
                "role": row["role"]
            }
        self.audit("login", description=f"Usuário {username} fez login.")
        return True

    def login_wait_seconds(self, username: str) -> int:
        """Quantos segundos o usuário ainda espera antes de tentar de novo (0 = pode)."""
        falhas, ultima = self._login_failures.get(username, (0, 0.0))
        if falhas < self._LOGIN_FREE_FAILURES:
            return 0
        janela = min(5 * 2 ** (falhas - self._LOGIN_FREE_FAILURES), self._LOGIN_MAX_WAIT_SECONDS)
        return max(0, math.ceil(janela - (monotonic() - ultima)))

    def needs_first_password(self) -> bool:
        """Há usuário sem senha — o administrador de um banco novo (RG2-37)."""
        with self.db.connect() as conn:
            return bool(conn.execute("SELECT COUNT(*) FROM users WHERE password_hash = ''").fetchone()[0])

    def set_first_password(self, username: str, password_raw: str) -> None:
        """Define a senha do primeiro acesso. Só vale para usuário ainda sem senha.

        Sem permissão: é o fluxo que vem antes do primeiro login. O que o
        protege é só aceitar quem ainda não tem senha.
        """
        if not password_raw:
            raise AppError("Informe a senha.")
        with self.db.connect() as conn:
            row = conn.execute("SELECT id, password_hash FROM users WHERE username = ?", (username,)).fetchone()
            if not row:
                raise AppError("Usuário não encontrado.")
            if str(row["password_hash"] or ""):
                raise AppError("A senha deste usuário já foi definida. Use \"Trocar senha\".")
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (self._hash_password(password_raw), self.db.now(), row["id"]),
            )
        self.audit("first_password_set", entity_id=int(row["id"]), description=f"Senha do primeiro acesso definida para {username}.")

    def change_password(self, username: str, current_raw: str, new_raw: str) -> None:
        """Troca a própria senha na tela de login: confere a atual primeiro."""
        if not new_raw:
            raise AppError("Informe a nova senha.")
        if self.login_wait_seconds(username):
            raise AppError(f"Aguarde {self.login_wait_seconds(username)} s para tentar de novo.")
        with self.db.connect() as conn:
            row = conn.execute("SELECT id, password_hash FROM users WHERE username = ?", (username,)).fetchone()
            stored = str(row["password_hash"] or "") if row else ""
            if not row or not stored or not self._verify_password(current_raw, stored):
                falhas = self._login_failures.get(username, (0, 0.0))[0] + 1
                self._login_failures[username] = (falhas, monotonic())
                self.audit("login_failed", description=f"Troca de senha recusada para {username} (senha atual).")
                raise AppError("Usuário ou senha atual não conferem.")
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (self._hash_password(new_raw), self.db.now(), row["id"]),
            )
        self._login_failures.pop(username, None)
        self.audit("password_updated", entity_id=int(row["id"]), description=f"Senha trocada por {username}.")

    def list_users(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            cursor = conn.execute("SELECT id, username, role, created_at FROM users ORDER BY username")
            return [dict(row) for row in cursor.fetchall()]

    def create_user(self, username: str, password_raw: str, role: str) -> None:
        self.require_permission("settings_write")
        if not username.strip():
            raise AppError("Informe o nome de usuário.")
        if not password_raw:
            raise AppError("Informe a senha.")
        if role not in ROLE_PERMISSIONS:
            raise AppError(f"Papel desconhecido: {role}. Use um de: {', '.join(ROLE_PERMISSIONS)}.")
        pw_hash = self._hash_password(password_raw)
        now = self.db.now()
        try:
            with self.db.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO users (username, password_hash, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (username.strip(), pw_hash, role, now, now),
                )
            self.audit("user_created", description=f"Usuário {username} criado.")
        except sqlite3.IntegrityError:
            raise AppError("Nome de usuário já existe.")

    def update_user_password(self, user_id: int, new_password_raw: str) -> None:
        self.require_permission("settings_write")
        if not new_password_raw:
            raise AppError("Informe a nova senha.")
        pw_hash = self._hash_password(new_password_raw)
        with self.db.connect() as conn:
            conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?", (pw_hash, self.db.now(), user_id))
        self.audit("password_updated", entity_id=user_id, description="Senha do usuário atualizada.")

    def delete_user(self, user_id: int) -> None:
        self.require_permission("settings_write")
        with self.db.connect() as conn:
            cursor = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            if row and row["role"] == "admin":
                count = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
                if count <= 1:
                    raise AppError("Não é possível deletar o último administrador.")
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self.audit("user_deleted", entity_id=user_id, description="Usuário deletado.")

    def current_user_id(self) -> int:
        """Id do usuário logado, ou 0 para o operador padrão (sem login).

        Zero é um id de verdade aqui, não "ausente": é a identidade de quem usa
        o app sem sessão iniciada, e é sob ele que preferências de interface
        (largura de coluna, por exemplo) ficam guardadas.
        """
        if not self._current_user:
            return 0
        try:
            return int(self._current_user["id"])
        except (KeyError, TypeError, ValueError):  # silencioso: usuário sem id legível vale 0, o operador padrão (as preferências de interface ficam sob ele)
            return 0

    def current_operator(self) -> dict[str, str]:
        """O operador do banco (RG2-43). Sem login é o sistema, com permissão total:
        só os fluxos sem tela (migração, autoteste, testes de serviço) chegam aqui
        sem login — o app abre na tela de login."""
        operator = self.db.current_operator()
        if operator is None:
            return {"name": SYSTEM_ACTOR, "role": "admin", "role_label": "Sistema"}
        return {
            "name": operator.name,
            "role": operator.role,
            "role_label": OPERATOR_ROLES.get(operator.role, operator.role),
        }

    def has_permission(self, action: str) -> bool:
        """Se o operador do banco tem a permissão — a regra mora em ``permissions`` (RG2-04)."""
        return has_permission(self.db, action)

    def require_permission(self, action: str) -> None:
        """Recusa (e audita a recusa) — a mesma regra dos serviços (RG2-04)."""
        require_permission(self.db, action)

    @classmethod
    def _hash_password(cls, password_raw: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password_raw.encode("utf-8"),
            salt,
            cls._PASSWORD_ITERATIONS,
        )
        return (
            f"{cls._PASSWORD_ALGORITHM}${cls._PASSWORD_ITERATIONS}$"
            f"{salt.hex()}${digest.hex()}"
        )

    @classmethod
    def _verify_password(cls, password_raw: str, stored_hash: str) -> bool:
        if not stored_hash:
            return False  # primeiro acesso: senha ainda não definida (RG2-37)
        parts = stored_hash.split("$")
        if len(parts) == 4 and parts[0] == cls._PASSWORD_ALGORITHM:
            try:
                iterations = int(parts[1])
                salt = bytes.fromhex(parts[2])
                expected = bytes.fromhex(parts[3])
            except ValueError:  # silencioso: hash de senha mal formado não confere (o login recusa e audita a falha)
                return False
            digest = hashlib.pbkdf2_hmac("sha256", password_raw.encode("utf-8"), salt, iterations)
            return hmac.compare_digest(digest, expected)

        legacy_digest = hashlib.sha256(password_raw.encode()).hexdigest()
        return hmac.compare_digest(legacy_digest, stored_hash)

    @classmethod
    def _needs_password_rehash(cls, stored_hash: str) -> bool:
        parts = stored_hash.split("$")
        if len(parts) != 4 or parts[0] != cls._PASSWORD_ALGORITHM:
            return True
        try:
            return int(parts[1]) < cls._PASSWORD_ITERATIONS
        except ValueError:
            return True

    def save_security_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        self.require_permission("settings_write")
        try:
            retention_count = int(data.get("backup_retention_count") or 10)
        except ValueError as exc:
            raise AppError("Retenção de backups inválida.") from exc
        if retention_count < 1 or retention_count > 999:
            raise AppError("Retenção de backups deve ficar entre 1 e 999.")
        payload = {
            "backup_retention_count": str(retention_count),
        }
        self.db.save_app_settings(payload)
        self.audit(
            "settings_saved",
            entity_type="app_settings",
            description="Configurações de segurança operacional atualizadas.",
            metadata=payload,
        )
        return payload

    def audit(
        self,
        action: str,
        entity_type: str = "",
        entity_id: int | None = None,
        description: str = "",
        metadata: Mapping[str, Any] | None = None,
    ) -> int:
        operator = self.current_operator()
        metadata_json = json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True)
        return self.db.create_audit_log(
            action=action,
            actor=operator["name"],
            role=operator["role"],
            entity_type=entity_type,
            entity_id=entity_id,
            description=description,
            metadata_json=metadata_json,
        )

    def list_audit_logs(
        self,
        limit: int = 200,
        action: str = "",
        entity_type: str = "",
        start_date: str = "",
        end_date: str = "",
        actor: str = "",
    ) -> list[dict[str, Any]]:
        """``actor`` é parte do nome do operador; entra na consulta, antes do limite."""
        self._validate_optional_date(start_date, "Data inicial da auditoria inválida.")
        self._validate_optional_date(end_date, "Data final da auditoria inválida.")
        return self.db.list_audit_logs(
            limit=limit,
            action=action,
            entity_type=entity_type,
            start_date=start_date.strip(),
            end_date=end_date.strip(),
            actors=matching_actors(self.db.list_audit_actors(), actor) if actor.strip() else None,
        )

    def create_backup(self, reason: str = "manual") -> dict[str, Any]:
        """Backup pedido pelo usuário: exige ``settings_write``."""
        self.require_permission("settings_write")
        return self._backup_with_retention(reason)

    def shutdown_backup(self) -> Path:
        """Backup do fechamento do programa — fluxo do sistema, sem permissão (RG2-44).

        Passava por ``create_backup``, que exige ``settings_write``; o árbitro
        não tem, e quem fechava o programa como árbitro saía sem backup.
        """
        return Path(self._backup_with_retention("auto_shutdown")["path"])

    def _backup_with_retention(self, reason: str) -> dict[str, Any]:
        path = self.db.backup(reason)
        deleted = self.enforce_backup_retention()

        # db.backup() já copiou para a nuvem (caminho único, sem duplicar). Aqui
        # só lemos o resultado para auditar e reportar.
        cloud_result = self.db.last_cloud_backup or {"status": "not_configured", "path": ""}
        cloud_status = cloud_result.get("status", "not_configured")
        cloud_path = cloud_result.get("path", "")

        self.audit(
            "backup_created",
            entity_type="backup",
            description=f"Backup criado: {path.name}",
            metadata={
                "path": str(path),
                "reason": reason,
                "deleted_by_retention": [str(item) for item in deleted],
                "cloud_sync_status": cloud_status,
                "cloud_path": cloud_path,
            },
        )
        logger.info("Backup criado por SecurityService: %s (Cloud: %s)", path, cloud_status)
        return {"path": path, "deleted": deleted, "cloud_status": cloud_status}

    def restore_backup(self, backup_path: Path | str) -> Path:
        self.require_permission("settings_write")
        source = Path(backup_path)
        try:
            safety_backup = self.db.restore_backup(source)
        except InvalidBackupError as exc:
            raise AppError(str(exc)) from exc
        self.audit(
            "backup_restored",
            entity_type="backup",
            description=f"Backup restaurado: {source.name}",
            metadata={"source": str(source), "safety_backup": str(safety_backup)},
        )
        logger.info("Backup restaurado por SecurityService: %s", source)
        return safety_backup

    def enforce_backup_retention(self, keep_count: int | None = None) -> list[Path]:
        if keep_count is None:
            settings = self.db.get_app_settings()
            try:
                keep_count = int(settings.get("backup_retention_count") or 10)
            except ValueError:
                keep_count = 10
        pruned = self.db.prune_backups(keep_count)
        deleted = pruned.deleted
        if pruned.failed:
            nomes = ", ".join(item.name for item in pruned.failed)
            self.audit(
                "backup_retention_failed",
                entity_type="backup",
                description=f"Retenção não apagou {len(pruned.failed)} backup(s) antigo(s).",
                metadata={"keep_count": keep_count, "failed": [str(item) for item in pruned.failed]},
            )
            self.db.notices.add(
                f"A retenção não conseguiu apagar backup antigo: {nomes}. "
                "Feche o programa que está usando o arquivo. Os backups novos não foram afetados."
            )
        if deleted:
            self.audit(
                "backup_retention_applied",
                entity_type="backup",
                description=f"Retenção aplicada: {len(deleted)} backup(s) removido(s).",
                metadata={"keep_count": keep_count, "deleted": [str(item) for item in deleted]},
            )
        return deleted

    @staticmethod
    def _validate_optional_date(value: str, message: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            return
        # Regra única de data (RGS-07); o serviço grava o texto como veio,
        # então só a forma canônica ISO passa.
        if not is_iso_date(cleaned):
            raise AppError(message)
