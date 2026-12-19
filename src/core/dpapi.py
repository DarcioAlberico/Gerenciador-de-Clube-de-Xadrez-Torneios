"""Segredos guardados pela criptografia do Windows (DPAPI), no formato ``dpapi$<base64>``.

A DPAPI prende o segredo a este usuário neste computador. Por isso a leitura
tem dois fracassos diferentes: o blob que o Windows **recusa** (veio de outro
computador, o perfil foi refeito) nunca mais vai abrir; o resto é passageiro.
"""
from __future__ import annotations

import base64
import ctypes
import sys
from typing import Any

PREFIX = "dpapi$"

# Respostas que condenam o blob: dados inválidos, parâmetro inválido (nem blob
# é), dados ruins e chave-mestra que este usuário não tem. As duas primeiras e
# a última foram vistas com blobs adulterados (fim, lixo e GUID da chave).
_REFUSED_CODES = frozenset({13, 87, 0x80090005, 0x8009000B})


class SecretUnavailableError(ValueError):
    """O segredo não pôde ser lido agora; tentar de novo pode dar certo."""


class SecretRefusedError(SecretUnavailableError):
    """O segredo não é deste usuário neste computador: não vai abrir nunca mais."""


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint), ("pbData", ctypes.POINTER(ctypes.c_char))]


def protect(value: str) -> str:
    """``value`` protegido. Falha com ``ValueError``: devolver o texto o gravaria em claro (RG2-41)."""
    ok, encrypted, _code = _call("CryptProtectData", value.encode("utf-8"))
    if not ok:
        raise ValueError(
            "Não foi possível proteger a senha com a criptografia do Windows (DPAPI). "
            "A senha não foi gravada."
        )
    return PREFIX + base64.b64encode(encrypted).decode("ascii")


def unprotect(value: str) -> str:
    """O texto de ``value``; sem o prefixo, ele já está em claro."""
    if not value.startswith(PREFIX):
        return value
    if not sys.platform.startswith("win"):
        raise SecretRefusedError("O segredo foi protegido num Windows e não abre neste sistema.")
    try:
        encrypted = base64.b64decode(value.removeprefix(PREFIX), validate=True)
    except ValueError as exc:
        raise SecretRefusedError("O segredo gravado está corrompido.") from exc
    ok, decrypted, code = _call("CryptUnprotectData", encrypted)
    if not ok:
        erro = SecretRefusedError if code in _REFUSED_CODES else SecretUnavailableError
        raise erro(f"O Windows não abriu o segredo gravado (código 0x{code:08X}).")
    return decrypted.decode("utf-8")


def _call(function: str, data: bytes) -> tuple[bool, bytes, int]:
    """Chama a DPAPI; devolve (deu certo, dados, código do erro)."""
    if sys.platform != "win32":  # sem DPAPI; o mypy do CI (Linux) também lê esta linha
        return False, b"", 0
    windll: Any = ctypes.windll
    buffer = ctypes.create_string_buffer(data)
    in_blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DataBlob()
    ok = getattr(windll.crypt32, function)(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    )
    code = ctypes.GetLastError() & 0xFFFFFFFF
    if not ok:
        return False, b"", code
    try:
        return True, ctypes.string_at(out_blob.pbData, out_blob.cbData), 0
    finally:
        windll.kernel32.LocalFree(out_blob.pbData)
