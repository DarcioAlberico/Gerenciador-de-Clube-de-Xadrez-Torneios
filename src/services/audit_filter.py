"""Quais operadores casam com o texto digitado na auditoria (puro).

Em Python, e não no ``LIKE``: o do SQLite só ignora maiúsculas em ASCII
("érica" não acha "ÉRICA") e trata "_" e "%" do nome como curinga.
"""
from __future__ import annotations

from collections.abc import Iterable


def matching_actors(actors: Iterable[str], query: str) -> list[str]:
    """Os nomes que contêm ``query``, sem diferenciar maiúsculas; vazio devolve todos."""
    procurado = query.strip().casefold()
    return [nome for nome in actors if procurado in nome.casefold()]
