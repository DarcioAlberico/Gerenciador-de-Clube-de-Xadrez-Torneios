"""Mixin dos backups da Database: criar, listar, aplicar a retenção e restaurar.

Extraído de ``src.core.database``. O que é só arquivo — cópia íntegra,
conferência, cabeçalho — mora em ``backup_files``; aqui ficam as regras: nome,
pasta, cotas e a ordem da restauração.
"""
from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from ._database_base import _DatabaseInfra
from .backup_files import copy_database

logger = logging.getLogger(__name__)

# Retratos de segurança (RG2-01): ficam fora da cota comum da retenção, com uma
# cota própria. São o caminho de volta de uma migração, de uma restauração e
# da normalização de datas — os únicos que ninguém recria depois.
SAFETY_BACKUP_REASONS = frozenset(
    {"before_schema_migration", "before_restore", "before_normalizar_datas"}
)
SAFETY_BACKUP_KEEP = 3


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
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = self._unique_backup_path(f"{self.db_path.stem}_{safe_reason}_{timestamp}")
        copy_database(self.db_path, backup_path)

        self.last_cloud_backup = self.copy_backup_to_cloud(backup_path)
        return backup_path

    def _unique_backup_path(self, stem: str) -> Path:
        """Nome livre na pasta de backups (RGS-11).

        O carimbo tem resolução de segundos: dois backups no mesmo segundo
        gravavam no MESMO arquivo, e o segundo apagava o primeiro.
        """
        suffix = self.db_path.suffix
        candidate = self.backup_dir / f"{stem}{suffix}"
        counter = 2
        while candidate.exists():
            candidate = self.backup_dir / f"{stem}_{counter}{suffix}"
            counter += 1
        return candidate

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
        """Os backups do Albericus nesta pasta, do mais novo ao mais antigo (RG2-01).

        Só o nome que ``backup`` escreve, e nunca o banco vivo: com a pasta de
        backups apontada para a pasta do banco, qualquer ``.db`` dali entrava
        na lista — e a retenção apagava o banco de trabalho. A ordem é por
        ``st_mtime_ns`` (a de texto tinha resolução de segundo) e, no empate,
        pelo carimbo e pelo contador do nome: o último criado vem primeiro.
        """
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        padrao = self._own_backup_name()
        vivo = self.db_path.resolve()
        backups = []
        for path in self.backup_dir.glob(f"*{self.db_path.suffix}"):
            achado = padrao.match(path.name)
            if achado is None or not path.is_file() or path.resolve() == vivo:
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

    def prune_backups(self, keep_count: int) -> list[Path]:
        """Aplica a retenção: ``keep_count`` comuns e ``SAFETY_BACKUP_KEEP`` de segurança.

        Os retratos de segurança (antes de migração, de restauração e da
        normalização de datas) têm cota própria: um torneio de 9 rodadas gera
        mais de 18 backups comuns, e o único retrato pré-migração sumia no
        primeiro dia (RG2-01).
        """
        keep = max(1, int(keep_count or 1))
        comuns: list[dict[str, Any]] = []
        seguranca: list[dict[str, Any]] = []
        for backup in self.list_backups():
            (seguranca if backup["reason"] in SAFETY_BACKUP_REASONS else comuns).append(backup)
        deleted: list[Path] = []
        for backup in comuns[keep:] + seguranca[SAFETY_BACKUP_KEEP:]:
            path = Path(str(backup["path"]))
            if path.exists() and path.is_file() and path.resolve() != self.db_path.resolve():
                path.unlink()
                deleted.append(path)
        return deleted

    def restore_backup(self, backup_path: Path | str) -> Path:
        source_path = Path(backup_path).resolve()
        backup_root = self.backup_dir.resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Backup não encontrado: {source_path}")
        if not source_path.is_file() or source_path.suffix.lower() != self.db_path.suffix.lower():
            raise ValueError("Selecione um arquivo de backup válido.")
        if source_path != backup_root and backup_root not in source_path.parents:
            raise ValueError("Por segurança, restaure apenas arquivos da pasta de backups configurada.")

        safety_backup = self.backup("before_restore")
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
