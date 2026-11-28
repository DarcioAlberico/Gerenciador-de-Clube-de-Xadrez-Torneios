"""Uma instância do Albericus por banco (RG2-40).

A trava é do sistema operacional, sobre o arquivo ``<banco>.lock``: some
sozinha quando o processo termina, inclusive quando ele morre sem fechar. Por
isso não há "trava velha" a conferir por PID — a próxima abertura retoma o
arquivo. O PID gravado dentro serve só para a mensagem.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import IO

if sys.platform == "win32":
    import msvcrt
else:  # pragma: no cover - o app é entregue no Windows
    import fcntl


# Byte travado, longe do PID: no Windows a trava de região é obrigatória, e o
# segundo processo não conseguiria ler o PID se ele estivesse na região travada.
_BYTE_TRAVADO = 4096


class InstanceLockedError(RuntimeError):
    """Outro processo já está com o banco aberto."""


class InstanceLock:
    def __init__(self, db_path: Path | str) -> None:
        self.path = Path(f"{db_path}.lock")
        self._file: IO[str] | None = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        arquivo = open(self.path, "a+", encoding="ascii")  # noqa: SIM115 - fica aberto enquanto a trava vale
        try:
            self._lock(arquivo)
        except OSError as exc:
            arquivo.seek(0)
            dono = arquivo.read().strip() or "?"
            arquivo.close()
            raise InstanceLockedError(
                "O Albericus já está aberto com este banco de dados "
                f"(processo {dono}). Feche a outra janela antes de abrir de novo."
            ) from exc
        arquivo.seek(0)
        arquivo.truncate()
        arquivo.write(str(os.getpid()))
        arquivo.flush()
        self._file = arquivo

    def release(self) -> None:
        if self._file is None:
            return
        arquivo, self._file = self._file, None
        try:
            self._unlock(arquivo)
        finally:
            arquivo.close()

    @staticmethod
    def _lock(arquivo: IO[str]) -> None:
        if sys.platform == "win32":
            # Travar além do fim do arquivo é permitido no Windows.
            arquivo.seek(_BYTE_TRAVADO)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:  # pragma: no cover
            fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    @staticmethod
    def _unlock(arquivo: IO[str]) -> None:
        if sys.platform == "win32":
            arquivo.seek(_BYTE_TRAVADO)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
        else:  # pragma: no cover
            fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)
