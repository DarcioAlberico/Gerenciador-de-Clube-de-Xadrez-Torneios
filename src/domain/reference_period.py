"""Mês de referência da mensalidade: uma forma só, para comparar e não cobrar duas vezes."""
from __future__ import annotations

import re

_MES_E_ANO = re.compile(r"(0?[1-9]|1[0-2])[/-](\d{4})", re.ASCII)


def normalize_reference_period(text: str) -> str:
    """``M/AAAA``, ``MM/AAAA`` e ``MM-AAAA`` viram ``AAAA-MM``; outro texto fica como veio."""
    cleaned = text.strip()
    match = _MES_E_ANO.fullmatch(cleaned)
    return f"{match[2]}-{int(match[1]):02d}" if match else cleaned
