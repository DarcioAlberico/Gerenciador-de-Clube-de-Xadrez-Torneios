"""O que conta como arquivo de backup inteiro, e o nome livre para o próximo."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.core.backup_files import is_complete_file, looks_complete, write_backup

MAGIC = b"SQLite format 3\x00"


def _cabecalho(pagina: int, paginas: int) -> bytes:
    return (MAGIC + pagina.to_bytes(2, "big")).ljust(28, b"\x00") + paginas.to_bytes(4, "big") + bytes(68)


@pytest.mark.parametrize(
    ("cabecalho", "tamanho", "inteiro"),
    [
        (_cabecalho(4096, 3), 4096 * 3, True),
        (_cabecalho(4096, 3), 4096 * 3 - 1, False),
        (_cabecalho(1, 2), 65536 * 2, True),  # 1 no cabeçalho quer dizer página de 64 KiB
        (_cabecalho(1, 2), 65536 * 2 - 1, False),
        (_cabecalho(4096, 0), 4096, False),
        (_cabecalho(4096, 1)[:50], 4096, False),
        (b"PK\x03\x04".ljust(100, b"\x00"), 4096, False),
        (b"\x00" * 100, 0, False),
    ],
)
def test_tamanho_declarado_no_cabecalho(cabecalho: bytes, tamanho: int, inteiro: bool) -> None:
    assert looks_complete(cabecalho, tamanho) is inteiro


def test_arquivo_que_nao_se_le_nao_conta(tmp_path: Path) -> None:
    assert is_complete_file(tmp_path / "sumiu.db") is False


def test_backups_no_mesmo_segundo_ganham_nomes_em_sequencia(tmp_path: Path) -> None:
    banco = tmp_path / "albericus.db"
    with sqlite3.connect(banco) as conexao:
        conexao.execute("CREATE TABLE t (x)")
    conexao.close()
    nomes = [write_backup(banco, tmp_path / "novos" / "backups", "copia").name for _ in range(3)]
    assert nomes == ["copia.db", "copia_2.db", "copia_3.db"]
    assert all(is_complete_file(tmp_path / "novos" / "backups" / nome) for nome in nomes)
