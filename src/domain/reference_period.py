"""Mês de referência da mensalidade: uma forma só, para comparar e não cobrar duas vezes."""
from __future__ import annotations

import re

_MES = r"(?P<mes>0?[1-9]|1[0-2])"
_ANO = r"(?P<ano>\d{4})"
_FORMAS = (re.compile(rf"{_MES}[/-]{_ANO}", re.ASCII), re.compile(rf"{_ANO}[/-]{_MES}", re.ASCII))


def normalize_reference_period(text: str) -> str:
    """Mês e ano, em qualquer ordem e com ``/`` ou ``-``, viram ``AAAA-MM``; outro texto fica como veio."""
    cleaned = text.strip()
    match = next((achado for forma in _FORMAS if (achado := forma.fullmatch(cleaned))), None)
    return f"{match['ano']}-{int(match['mes']):02d}" if match else cleaned
