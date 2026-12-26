"""O que cada lista oficial diz de um jogador — puro.

A coluna ``standard_rating`` guarda o rating clássico *da própria lista*: na da
FIDE é o Elo FIDE; na CBX, na LBX e nas estrangeiras é o rating nacional. Quem a
lia sem olhar a fonte levava rating nacional para o campo do Elo FIDE do jogador
e, dali, para o TRF. O mesmo vale para rápido e blitz: as colunas do jogador
guardam os da FIDE. A regra mora aqui, na leitura, porque as listas já gravadas
no banco do usuário também precisam dela.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

FIDE = "FIDE"
CBX = "CBX"
LBX = "LBX"

_TEXT_FIELDS = (
    "name", "surname", "given_name", "title", "sex", "federation", "club", "birth_date", "fide_id", "cbx_id",
)
# Nestes a FIDE é a autoridade; nos demais (nome, clube, nacional) vence a lista mais local.
_FIDE_FIRST = ("title", "sex", "federation", "birth_date", "fide_id", "international_rating")


def source_of(record: Mapping[str, Any]) -> str:
    return str(record.get("source") or "").strip().upper()


def _number(record: Mapping[str, Any], field: str) -> int:
    return int(record.get(field) or 0)


def read_official_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """O registro com cada rating no campo que lhe cabe; só entram os campos preenchidos.

    Rating 0 é "sem rating" (o banco não guarda vazio), então não entra: na
    junção ele apagaria o rating que outra lista traz.
    """
    source = source_of(record)
    national = _number(record, "national_rating")
    international = _number(record, "international_rating")
    standard = _number(record, "standard_rating")
    if source == FIDE:
        ratings = {
            "national_rating": national,
            "international_rating": international or standard,
            "rapid_rating": _number(record, "rapid_rating"),
            "blitz_rating": _number(record, "blitz_rating"),
        }
    else:
        ratings = {
            "national_rating": national or standard,
            # A CBX publica o Elo FIDE em coluna própria; a LBX e as estrangeiras só espelham o nacional.
            "international_rating": international if source == CBX else 0,
        }
    lido: dict[str, Any] = {campo: record.get(campo) for campo in _TEXT_FIELDS}
    if source == LBX:
        # A lista LBX guarda o ID_No (registro próprio) em ``external_id``.
        lido["lbx_id"] = record.get("external_id")
    lido.update(ratings)
    return {campo: valor for campo, valor in lido.items() if valor not in (None, "", 0)}


def _first(records: Iterable[Mapping[str, Any]], source: str) -> Mapping[str, Any] | None:
    return next((record for record in records if source_of(record) == source), None)


def merge_official_records(
    by_fide: Iterable[Mapping[str, Any]] = (),
    by_cbx: Iterable[Mapping[str, Any]] = (),
    by_lbx: Iterable[Mapping[str, Any]] = (),
) -> dict[str, Any] | None:
    """Um jogador só, a partir do que as listas trazem para os IDs dele; ``None`` se nenhuma o conhece.

    Cada argumento são os registros achados por aquele ID, do mais novo para o
    mais velho. De cada lista entra um registro — o do ID dela, se houver.
    """
    fide_rows, cbx_rows, lbx_rows = list(by_fide), list(by_cbx), list(by_lbx)
    estrangeira = next(
        (record for record in [*fide_rows, *cbx_rows] if source_of(record) not in (FIDE, CBX, LBX)), None
    )
    escolhidos = [
        estrangeira,
        _first([*fide_rows, *cbx_rows], FIDE),
        _first([*cbx_rows, *fide_rows], CBX),
        _first([*lbx_rows, *fide_rows, *cbx_rows], LBX),
    ]
    lidos = [read_official_record(record) if record else {} for record in escolhidos]
    if not any(lidos):
        return None
    merged: dict[str, Any] = {}
    for lido in lidos:
        merged.update(lido)
    for lido in lidos[:2]:
        merged.update({campo: valor for campo, valor in lido.items() if campo in _FIDE_FIRST})
    return merged


def working_rating(official: Mapping[str, Any]) -> int:
    """O rating de trabalho que a tela oferece: o Elo FIDE e, sem ele, o nacional."""
    return _number(official, "international_rating") or _number(official, "national_rating")


def suspect_fide_rating(player: Mapping[str, Any], official: Mapping[str, Any]) -> bool:
    """O Elo FIDE do inscrito parece ser o nacional copiado por engano?

    Versões anteriores gravavam o rating nacional no campo do FIDE. O valor não
    se corrige sozinho (pode ter sido digitado); aqui só se reconhece o sinal:
    nenhuma lista traz Elo FIDE para ele, e o que está gravado é igual ao nacional.
    """
    gravado = _number(player, "international_rating")
    if not gravado or _number(official, "international_rating"):
        return False
    return gravado in (_number(player, "national_rating"), _number(official, "national_rating"))


def official_import_text(source: str, result: Mapping[str, Any]) -> str:
    """O que dizer depois de importar uma lista oficial: quantos entraram e que linhas não.

    Linha recusada em silêncio faz um arquivo truncado parecer importação completa.
    """
    texto = f"{result['imported']} jogadores da {source} importados."
    recusadas = result.get("errors") or []
    return texto + ("\n\nLinhas ignoradas:\n" + "\n".join(recusadas) if recusadas else "")
