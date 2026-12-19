"""Padrões de um torneio novo: motores e cor inicial."""
from __future__ import annotations

import os
import secrets
from typing import Any


def default_pairing_system() -> str:
    """Motor de pareamento padrão para novos torneios.

    Produção usa o Gacrux (motor FIDE oficial). Lido em runtime para que os
    testes possam forçar o motor próprio via ALBERICUS_DEFAULT_PAIRING_SYSTEM
    (ver tests/conftest.py) — suite rápida e determinística, sem subprocesso.
    """
    return os.environ.get("ALBERICUS_DEFAULT_PAIRING_SYSTEM", "gacrux_swiss")


INITIAL_COLORS = ("W", "B")


def normalize_initial_color(value: Any) -> str:
    """'W', 'B' ou '' (sem cor gravada). Aceita 'w'/'b' e 'white1'/'black1'."""
    texto = str(value or "").strip().upper()
    if texto in ("WHITE1", "WHITE"):
        return "W"
    if texto in ("BLACK1", "BLACK"):
        return "B"
    return texto if texto in INITIAL_COLORS else ""


def draw_initial_color() -> str:
    """Sorteio da cor inicial (RGS-14; C.04.3: a cor inicial e sorteada).

    ALBERICUS_INITIAL_COLOR fixa o resultado — os testes usam para que o motor
    reserva continue determinístico, como `default_pairing_system`.
    """
    fixa = normalize_initial_color(os.environ.get("ALBERICUS_INITIAL_COLOR"))
    if fixa:
        return fixa
    return secrets.choice(INITIAL_COLORS)


def default_tiebreak_engine() -> str:
    """Motor de desempate/classificacao padrão para novos torneios.

    Produção usa o Gacrux (motor FIDE oficial, tiebreakchecker.py). Lido em
    runtime para que os testes possam forçar o motor próprio via
    ALBERICUS_DEFAULT_TIEBREAK_ENGINE (ver tests/conftest.py) — suite rápida e
    determinística, sem subprocesso.
    """
    return os.environ.get("ALBERICUS_DEFAULT_TIEBREAK_ENGINE", "gacrux")
