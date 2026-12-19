"""Arquivos de backup: o que se faz com um ``.db`` sem saber de torneio nem de configuração."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ._database_base import BUSY_TIMEOUT_MS


def copy_database(source_path: Path | str, target_path: Path | str) -> None:
    """Copia um banco pela API de backup do SQLite.

    Em WAL (RGS-08) o estado gravado mora no `.db` MAIS o `-wal`; a API de
    backup lê os dois de forma consistente, mesmo com outra conexão aberta.
    """
    source = sqlite3.connect(source_path, timeout=BUSY_TIMEOUT_MS / 1000)
    try:
        target = sqlite3.connect(target_path, timeout=BUSY_TIMEOUT_MS / 1000)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()
