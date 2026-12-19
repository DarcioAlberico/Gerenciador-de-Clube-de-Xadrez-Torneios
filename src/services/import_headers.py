"""Cabeçalho de planilha → campo do jogador. Puro: só texto.

A regra é por palavra inteira. Casar por pedaço fazia "Cidade" virar Idade e
"Mensagem" virar Idade ("age"), e a cidade do jogador sumia.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

_MIN_SYNONYM = 3  # sinônimo mais curto que isso só vale como cabeçalho inteiro


def normalize_text(value: str) -> str:
    """Minúsculas, sem acento e sem espaço nas pontas."""
    decomposto = unicodedata.normalize("NFKD", value.strip().casefold())
    return "".join(letra for letra in decomposto if not unicodedata.combining(letra))


def normalize_key(value: str) -> str:
    """``normalize_text`` só com letras e números: "Clube / Cidade" → "clubecidade"."""
    return "".join(letra for letra in normalize_text(value) if letra.isalnum())


def _words(value: str) -> str:
    """As palavras entre espaços, com um nas pontas: procurar nele é achar palavra inteira."""
    palavras = re.findall(r"[^\W_]+", normalize_text(value))
    return f" {' '.join(palavras)} "


def suggest_mapping(headers: Sequence[str], fields: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """``{campo: cabeçalho}`` (vazio = sem palpite), cada cabeçalho num campo só.

    Primeiro a igualdade exata, em todos os campos; depois o sinônimo que aparece
    como palavra inteira, do mais longo para o mais curto — em "Rating FIDE em
    2026", "rating fide" ganha de "rating".
    """
    sinonimos = {str(campo["key"]): [str(texto) for texto in campo["synonyms"] if texto] for campo in fields}
    palpite = dict.fromkeys(sinonimos, "")
    livres = [cabecalho for cabecalho in headers if normalize_key(cabecalho)]

    for campo, textos in sinonimos.items():
        chaves = {normalize_key(texto) for texto in textos}
        exato = next((cabecalho for cabecalho in livres if normalize_key(cabecalho) in chaves), "")
        if exato:
            palpite[campo] = exato
            livres.remove(exato)

    candidatos = [
        (len(normalize_key(texto)), campo, cabecalho)
        for campo, textos in sinonimos.items()
        if not palpite[campo]
        for texto in textos
        for cabecalho in livres
        if len(normalize_key(texto)) >= _MIN_SYNONYM and _words(texto) in _words(cabecalho)
    ]
    for _tamanho, campo, cabecalho in sorted(candidatos, key=lambda item: -item[0]):
        if not palpite[campo] and cabecalho in livres:
            palpite[campo] = cabecalho
            livres.remove(cabecalho)
    return palpite
