"""A suíte não escreve na pasta de dados de quem a roda."""

from __future__ import annotations

import tempfile
from pathlib import Path

from src.core import database


def test_pastas_padrao_ficam_no_temporario(tmp_path: Path) -> None:
    temporario = Path(tempfile.gettempdir()).resolve()
    banco = database.Database(tmp_path / "albericus.db")
    for pasta in (banco.backup_dir, database.BACKUP_DIR, database.DATA_DIR, database.LOGS_DIR):
        assert Path(pasta).resolve().is_relative_to(temporario)


def test_backup_sem_pasta_informada_nao_sai_do_temporario(tmp_path: Path) -> None:
    copia = Path(database.Database(tmp_path / "albericus.db").backup("manual"))
    assert copia.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
