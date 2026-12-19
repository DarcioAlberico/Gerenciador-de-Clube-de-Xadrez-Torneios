"""Mixin dos backups da Database: criar, listar, aplicar a retenção e restaurar.

Extraído de ``src.core.database``. O que é só arquivo — cópia íntegra,
conferência, cabeçalho — mora em ``backup_files``; aqui ficam as regras: nome,
pasta, cotas e a ordem da restauração.
"""
from __future__ import annotations

import logging
import re
import shutil
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ._database_base import _DatabaseInfra
from .backup_files import (
    InvalidBackupError,
    check_restorable,
    copy_database,
    is_complete_file,
    write_backup,
)

logger = logging.getLogger(__name__)

BEFORE_RESTORE = "before_restore"
BEFORE_SCHEMA_MIGRATION = "before_schema_migration"
# Retratos de segurança (RG2-01): ficam fora da cota comum da retenção, com uma
# cota própria. São o caminho de volta de uma migração, de uma restauração e
# da normalização de datas — os únicos que ninguém recria depois.
SAFETY_BACKUP_REASONS = frozenset(
    {BEFORE_SCHEMA_MIGRATION, BEFORE_RESTORE, "before_normalizar_datas"}
)
SAFETY_BACKUP_KEEP = 3
# Retratos do banco como ele está, sem conferir: um defeito nele não pode
# impedir a restauração de um backup bom, nem o programa de abrir.
AS_IS_BACKUP_REASONS = frozenset({BEFORE_SCHEMA_MIGRATION, BEFORE_RESTORE})


@dataclass(frozen=True)
class PruneResult:
    """O que a retenção apagou e o que não conseguiu apagar."""

    deleted: list[Path] = field(default_factory=list)
    failed: list[Path] = field(default_factory=list)


class BackupMixin(_DatabaseInfra):
    def backup(self, reason: str = "manual") -> Path:
        if not self.db_path.exists():
            raise FileNotFoundError(f"Banco não encontrado: {self.db_path}")

        safe_reason = "".join(
            character.lower() if character.isalnum() else "_"
            for character in reason.strip()
        ).strip("_")
        safe_reason = safe_reason or "manual"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self._write_backup_where_possible(
            f"{self.db_path.stem}_{safe_reason}_{timestamp}",
            verify=safe_reason not in AS_IS_BACKUP_REASONS,
        )

        self.last_cloud_backup = self.copy_backup_to_cloud(backup_path)
        return backup_path

    def _write_backup_where_possible(self, stem: str, *, verify: bool) -> Path:
        """Grava na pasta configurada; se ela falhar, na padrão, com aviso.

        O pendrive fora do lugar não pode parar o torneio, nem deixar o banco
        sem cópia calado. Se a padrão também falhar, sobe o primeiro erro, que
        é o da pasta que o operador escolheu.
        """
        try:
            backup_path = write_backup(self.db_path, self.backup_dir, stem, verify=verify)
        except (OSError, sqlite3.Error, InvalidBackupError) as exc:
            if self.backup_dir == self._default_backup_dir:
                raise
            try:
                backup_path = write_backup(self.db_path, self._default_backup_dir, stem, verify=verify)
            except (OSError, sqlite3.Error, InvalidBackupError):
                logger.exception("Backup também falhou na pasta padrão %s", self._default_backup_dir)
                raise exc from None
            logger.warning("Backup em %s falhou (%s); gravado em %s", self.backup_dir, exc, backup_path)
            if self._backup_dir_in_fallback != self.backup_dir:
                self.notices.add(
                    f"Não foi possível gravar o backup em {self.backup_dir} ({exc}). "
                    f"Os backups estão indo para {self._default_backup_dir}."
                )
            self._backup_dir_in_fallback = self.backup_dir
            return backup_path
        self._backup_dir_in_fallback = None
        return backup_path

    def warn_if_backup_dir_unavailable(self) -> None:
        """Avisa, na entrada, que a pasta configurada sumiu.

        Cobre o backup do fechamento, que ninguém vê falhar: o aviso dele
        aparece na próxima vez que o programa abre.
        """
        if self.backup_dir == self._default_backup_dir:
            return
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.notices.add(
                f"A pasta de backups {self.backup_dir} não está disponível. "
                f"Enquanto isso, os backups vão para {self._default_backup_dir}."
            )

    def _backup_folders(self) -> list[Path]:
        """Onde pode haver backup nosso: a pasta configurada e a padrão."""
        return list(dict.fromkeys((self.backup_dir, self._default_backup_dir)))

    def copy_backup_to_cloud(self, backup_path: Path | str) -> dict[str, str]:
        """Copia um backup para a pasta de nuvem configurada (`cloud_sync_dir`),
        no estilo Dropbox/OneDrive/Drive desktop. Nunca levanta exceção — o
        backup local já foi gravado, então uma falha de nuvem e registrada e
        reportada, mas não interrompe o fluxo. Devolve `{status, path}` com
        status em {`success`, `not_configured`, `invalid_directory`,
        `error: <msg>`}."""
        try:
            cloud_dir_str = (self.get_app_settings().get("cloud_sync_dir") or "").strip()
        except Exception:
            # Cedo no __init__ (backup de migração) as settings podem não existir.
            return {"status": "not_configured", "path": ""}
        if not cloud_dir_str:
            return {"status": "not_configured", "path": ""}
        cloud_dir = Path(cloud_dir_str)
        if not (cloud_dir.exists() and cloud_dir.is_dir()):
            logger.warning("Pasta de nuvem invalida para backup: %s", cloud_dir_str)
            return {"status": "invalid_directory", "path": ""}
        try:
            target = cloud_dir / Path(backup_path).name
            shutil.copy2(backup_path, target)
            return {"status": "success", "path": str(target)}
        except Exception as exc:
            logger.error("Falha ao copiar backup para nuvem %s: %s", cloud_dir_str, exc)
            return {"status": f"error: {exc}", "path": ""}

    def backup_before(
        self,
        action: str,
        tournament_id: int | None = None,
        round_id: int | None = None,
    ) -> Path:
        parts = ["before", action.strip() or "action"]
        if tournament_id is not None:
            parts.append(f"t{int(tournament_id)}")
        if round_id is not None:
            parts.append(f"r{int(round_id)}")
        backup_path = self.backup("_".join(parts))
        self.create_audit_event(
            action="backup_created",
            tournament_id=tournament_id,
            round_id=round_id,
            entity_type="backup",
            reason=f"Backup automático antes de {action}.",
            after={"path": str(backup_path), "reason": "_".join(parts)},
        )
        return backup_path

    def _own_backup_name(self) -> re.Pattern[str]:
        """O nome que ``backup`` escreve: ``{stem}_{motivo}_{AAAAMMDD_HHMMSS}[_n]{sufixo}``."""
        return re.compile(
            rf"^{re.escape(self.db_path.stem)}_(?P<reason>[a-z0-9_]+?)_(?P<stamp>\d{{8}}_\d{{6}})"
            rf"(?:_(?P<counter>\d+))?{re.escape(self.db_path.suffix)}$",
            re.IGNORECASE,
        )

    def list_backups(self) -> list[dict[str, Any]]:
        """Os backups do Albericus, do mais novo ao mais antigo (RG2-01).

        Olha a pasta configurada e a padrão, para onde vai o backup quando a
        configurada está fora. Só lê: pasta que não existe não é criada nem
        derruba quem perguntou.

        Só o nome que ``backup`` escreve, com o arquivo inteiro, e nunca o banco vivo: com a pasta de
        backups apontada para a pasta do banco, qualquer ``.db`` dali entrava
        na lista — e a retenção apagava o banco de trabalho. A ordem é por
        ``st_mtime_ns`` (a de texto tinha resolução de segundo) e, no empate,
        pelo carimbo e pelo contador do nome: o último criado vem primeiro.
        """
        padrao = self._own_backup_name()
        vivo = self.db_path.resolve()
        backups = []
        for path in self._database_files(self._backup_folders()):
            achado = padrao.match(path.name)
            if achado is None or not path.is_file() or path.resolve() == vivo or not is_complete_file(path):
                continue
            stat = path.stat()
            backups.append(
                {
                    "name": path.name,
                    "path": str(path),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "reason": achado.group("reason").lower(),
                    "_order": (
                        stat.st_mtime_ns,
                        achado.group("stamp"),
                        int(achado.group("counter") or 1),
                    ),
                }
            )
        backups.sort(key=lambda item: item["_order"], reverse=True)
        for item in backups:
            del item["_order"]
        return backups

    def _database_files(self, folders: list[Path]) -> list[Path]:
        achados: list[Path] = []
        for folder in folders:
            try:
                achados.extend(folder.glob(f"*{self.db_path.suffix}"))
            except OSError:
                logger.warning("Pasta de backups ilegível: %s", folder, exc_info=True)
        return achados

    def prune_backups(self, keep_count: int) -> PruneResult:
        """Aplica a retenção: ``keep_count`` comuns e ``SAFETY_BACKUP_KEEP`` de segurança.

        Os retratos de segurança (antes de migração, de restauração e da
        normalização de datas) têm cota própria: um torneio de 9 rodadas gera
        mais de 18 backups comuns, e o único retrato pré-migração sumia no
        primeiro dia (RG2-01). Só poda a pasta em que se está gravando. O que
        não se deixa apagar (aberto em outro programa) volta em ``failed``.
        """
        keep = max(1, int(keep_count or 1))
        comuns: list[dict[str, Any]] = []
        seguranca: list[dict[str, Any]] = []
        em_fallback = self._backup_dir_in_fallback == self.backup_dir
        pasta = self._default_backup_dir if em_fallback else self.backup_dir
        for backup in self.list_backups():
            if Path(str(backup["path"])).parent != pasta:
                continue
            (seguranca if backup["reason"] in SAFETY_BACKUP_REASONS else comuns).append(backup)
        result = PruneResult()
        for backup in comuns[keep:] + seguranca[SAFETY_BACKUP_KEEP:]:
            path = Path(str(backup["path"]))
            if path.exists() and path.is_file() and path.resolve() != self.db_path.resolve():
                try:
                    path.unlink()
                except OSError as exc:
                    logger.warning("Retenção não apagou %s: %s", path, exc)
                    result.failed.append(path)
                else:
                    result.deleted.append(path)
        return result

    def restore_backup(self, backup_path: Path | str) -> Path:
        source_path = Path(backup_path).resolve()
        roots = [folder.resolve() for folder in self._backup_folders()]
        if not source_path.exists():
            raise FileNotFoundError(f"Backup não encontrado: {source_path}")
        if not source_path.is_file() or source_path.suffix.lower() != self.db_path.suffix.lower():
            raise ValueError("Selecione um arquivo de backup válido.")
        if not any(root in source_path.parents for root in roots):
            raise ValueError("Por segurança, restaure apenas arquivos da pasta de backups configurada ou da padrão.")

        check_restorable(source_path, self.SCHEMA_VERSION)
        safety_backup = self.backup(BEFORE_RESTORE)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            copy_database(source_path, self.db_path)
            self.initialize()
        except Exception:
            # Pela API de backup, não por copia de arquivo: em WAL, copiar só o
            # `.db` por cima deixaria o `-wal` antigo ser aplicado ao arquivo novo.
            copy_database(safety_backup, self.db_path)
            self.initialize()
            raise
        return safety_backup
