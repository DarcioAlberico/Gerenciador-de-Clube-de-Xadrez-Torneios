"""Ritmo de jogo — dado puro (B-6): as opções do menu e a montagem do texto.

Sem Tk. O construtor de ritmo (`time_control.py`) lê os campos e chama
``compose_time_control``; a regra de "o campo é um inteiro de minutos ou
segundos" mora aqui, onde dá para testar sem abrir o diálogo.
"""
from __future__ import annotations

from src.services.constants import AppError

from ...i18n import t

# Ritmos oferecidos no menu antes do "Personalizado...". O primeiro é o padrão.
PRESETS: tuple[str, ...] = ("10 min", "15 min + 10 s", "3 min + 2 s", "90 min + 30 s")
DEFAULT_PRESET = PRESETS[0]


def custom_option() -> str:
    """O item do menu que abre o construtor (traduzido a cada montagem)."""
    return t("time_control.custom")


def menu_values() -> list[str]:
    return [*PRESETS, custom_option()]


def with_value(values: list[str], value: str) -> list[str]:
    """Lista do menu com ``value`` no topo — sem repetir e sem pôr o "Personalizado..."."""
    if not value or value in values or value == custom_option():
        return list(values)
    return [value, *values]


def _number(text: str, field: str, *, required: bool = False) -> str:
    valor = str(text or "").strip()
    if not valor:
        if required:
            raise AppError(t("time_control.error.required", field=field))
        return "0"
    if not valor.isdigit():
        raise AppError(t("time_control.error.not_integer", field=field[0].upper() + field[1:], value=valor))
    return str(int(valor))


def compose_time_control(
    base: str,
    increment: str,
    *,
    multiple: bool = False,
    moves_1: str = "",
    time_2: str = "",
) -> str:
    """O texto do ritmo montado pelo construtor ("90 min / 40 lances + 30 min + 30 s").

    Recusa com ``AppError`` o campo que não é inteiro não negativo — antes,
    "abc" virava "abc min" no ritmo do torneio (RG2-32).
    """
    minutos = _number(base, t("time_control.field.base"), required=True)
    incremento = _number(increment, t("time_control.field.increment"))
    if multiple:
        lances = _number(moves_1, t("time_control.field.moves_1"), required=True)
        segundo = _number(time_2, t("time_control.field.time_2"), required=True)
        texto = f"{minutos} min / {lances} lances + {segundo} min"
    else:
        texto = f"{minutos} min"
    if incremento != "0":
        texto += f" + {incremento} s"
    return texto
