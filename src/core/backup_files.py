"""Arquivos de backup: o que se faz com um ``.db`` sem saber de torneio nem de configuração.

Um backup nasce com um nome provisório, é conferido e só então ganha o nome
definitivo. Um processo morto no meio deixa uma sobra que ninguém confunde com
backup, e não um ``.db`` pela metade como o mais novo da lista.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

from ._database_base import BUSY_TIMEOUT_MS

PARTIAL_SUFFIX = ".parcial"
# Sobra mais nova que isto pode ser a cópia de outra thread, ainda em curso.
ORPHAN_AGE_SECONDS = 3600

SQLITE_MAGIC = b"SQLite format 3\x00"
SQLITE_HEADER_SIZE = 100


class InvalidBackupError(ValueError):
    """A cópia não serve como backup: a recém-feita foi descartada, ou a escolhida não foi restaurada."""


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


def write_backup(source: Path, folder: Path, stem: str, *, verify: bool = True) -> Path:
    """Grava a cópia de ``source`` em ``folder``: inteira e conferida, ou nada.

    ``verify=False`` é o retrato do banco como ele está, danificado ou não: o
    de antes de uma restauração não pode impedir a troca por um bom.
    """
    folder.mkdir(parents=True, exist_ok=True)
    _remove_orphans(folder)
    target, partial = _reserve_name(folder, stem, source.suffix)
    try:
        copy_database(source, partial)
        if verify:
            _check_copy(partial)
        os.replace(partial, target)
    except BaseException:
        _discard(partial)
        raise
    return target


def copy_backup_file(backup: Path, folder: Path) -> Path:
    """Copia um backup pronto para outra pasta (a da nuvem), também inteiro ou nada."""
    target = folder / backup.name
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    try:
        shutil.copy2(backup, partial)
        os.replace(partial, target)
    except BaseException:
        _discard(partial)
        raise
    return target


def looks_complete(header: bytes, size: int) -> bool:
    """O cabeçalho é de um banco SQLite e o arquivo tem o tamanho que ele declara.

    Barato o bastante para cada item da lista; a conferência inteira
    (``quick_check``) fica para gravar e para restaurar.
    """
    if len(header) < SQLITE_HEADER_SIZE or not header.startswith(SQLITE_MAGIC):
        return False
    page_size = int.from_bytes(header[16:18], "big")
    page_size = 65536 if page_size == 1 else page_size
    page_count = int.from_bytes(header[28:32], "big")
    return page_count > 0 and size >= page_size * page_count


def is_complete_file(path: Path) -> bool:
    """``looks_complete`` sobre o arquivo; o que não se consegue ler não conta."""
    try:
        with path.open("rb") as handle:
            return looks_complete(handle.read(SQLITE_HEADER_SIZE), path.stat().st_size)
    except OSError:  # silencioso: arquivo ilegível não conta como backup (a lista simplesmente não o mostra)
        return False


def check_restorable(path: Path, newest_version: int) -> None:
    """Recusa, com ``InvalidBackupError``, o que não é um banco do Albericus íntegro.

    ``user_version`` 0 passa: é o banco de antes do controle de versão, que a
    migração sabe ler. Um arquivo vazio também tem 0, e cai por não ter a
    tabela de torneios.
    """
    try:
        with closing(_open_readonly(path)) as connection:
            _quick_check(connection)
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            ours = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'tournaments'"
            ).fetchone()
    except sqlite3.DatabaseError as exc:
        raise InvalidBackupError(
            f"O backup {path.name} está danificado ou incompleto e não foi restaurado. "
            "O banco em uso não mudou. Escolha outro backup."
        ) from exc
    if ours is None:
        raise InvalidBackupError(
            f"O arquivo {path.name} não é um backup do Albericus e não foi restaurado. O banco em uso não mudou."
        )
    if version > newest_version:
        raise InvalidBackupError(
            f"O backup {path.name} é de uma versão mais nova do Albericus e não foi restaurado. "
            "Atualize o programa antes de restaurá-lo."
        )


def _open_readonly(path: Path) -> sqlite3.Connection:
    """Abre sem escrever nada ao lado do arquivo (nem ``-wal``, nem ``-shm``).

    ``immutable`` porque o backup já está fechado; a URI leva o caminho depois
    de ``//`` vazio, para ``C:/...`` e ``//servidor/pasta`` valerem igual.
    """
    caminho = path.absolute().as_posix()
    separador = "" if caminho.startswith("/") else "/"
    return sqlite3.connect(f"file://{separador}{quote(caminho, safe='/:')}?immutable=1", uri=True)


def _check_copy(partial: Path) -> None:
    try:
        with closing(_open_readonly(partial)) as connection:
            _quick_check(connection)
    except sqlite3.DatabaseError as exc:
        raise InvalidBackupError(
            "A cópia de segurança saiu com defeito e foi descartada: o banco em uso pode estar danificado. "
            "Em Configurações, restaure o último backup bom."
        ) from exc


def _quick_check(connection: sqlite3.Connection) -> None:
    problema = str(connection.execute("PRAGMA quick_check(1)").fetchone()[0])
    if problema != "ok":
        raise sqlite3.DatabaseError(f"Cópia do banco com defeito: {problema}")


def _reserve_name(folder: Path, stem: str, suffix: str) -> tuple[Path, Path]:
    """Nome livre (RGS-11) e o provisório dele, já criado: dois backups no mesmo segundo não se cruzam."""
    counter = 1
    while True:
        target = folder / f"{stem}{'' if counter == 1 else f'_{counter}'}{suffix}"
        partial = target.with_name(target.name + PARTIAL_SUFFIX)
        counter += 1
        if target.exists():
            continue
        try:
            partial.open("xb").close()
        except FileExistsError:  # silencioso: outra cópia reservou este nome (o laço tenta o seguinte)
            continue
        if target.exists():  # outra thread terminou entre a conferência e a reserva
            _discard(partial)
            continue
        return target, partial


def _remove_orphans(folder: Path) -> None:
    limite = time.time() - ORPHAN_AGE_SECONDS
    for sobra in folder.glob(f"*{PARTIAL_SUFFIX}"):
        try:
            if sobra.stat().st_mtime < limite:
                _discard(sobra)
        except OSError:
            continue  # silencioso: sobra em uso ou já apagada (a próxima cópia tenta de novo)


def _discard(partial: Path) -> None:
    for arquivo in (partial, partial.with_name(partial.name + "-journal")):
        try:
            arquivo.unlink(missing_ok=True)
        except OSError:
            continue  # silencioso: sobra presa por outro programa não é backup (sai na próxima cópia)
