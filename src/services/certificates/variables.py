"""As variáveis do modelo de diploma (``{nome}``, ``{torneio}``...) e a troca delas no texto (puro)."""
from __future__ import annotations

import html
import re
from collections.abc import Mapping
from typing import Any

# variável -> campos do destinatário, na ordem de preferência
_FIELDS: dict[str, tuple[str, ...]] = {
    "nome": ("name",),
    "torneio": ("tournament",),
    "local": ("location",),
    "periodo": ("date_range",),
    "data": ("date_range",),
    "posicao": ("position_label",),
    "posicao_numero": ("position",),
    "categoria": ("category",),
    "posicao_categoria": ("category_position_label",),
    "posicao_categoria_numero": ("category_position",),
    "pontos": ("points",),
    "rating": ("rating",),
    "clube": ("club",),
    "turma": ("class_name",),
    "aula": ("session",),
    "evento": ("event",),
    "instrutor": ("instructor",),
    "professor": ("instructor",),
    "tipo": ("type_label", "member_type"),
    "status": ("status",),
    "nivel": ("learning_level",),
    "delta": ("last_delta",),
    "jogos": ("games",),
    "desempenho": ("last_performance",),
    "aproveitamento": ("score_rate",),
    "vitorias": ("wins",),
    "empates": ("draws",),
    "derrotas": ("losses",),
    "ultimo_torneio": ("last_tournament",),
    "codigo": ("verification_code",),
    "codigo_verificacao": ("verification_code",),
    "emissao": ("issued_at_label",),
    "emitido_em": ("issued_at_label",),
}
_EMPTY = {"pontos": "0"}


def template_variables(recipient: Mapping[str, Any]) -> dict[str, str]:
    return {
        variable: str(next((recipient[field] for field in fields if recipient.get(field)), _EMPTY.get(variable, "")))
        for variable, fields in _FIELDS.items()
    }


def fill_template(template: str, recipient: Mapping[str, Any]) -> str:
    """O texto em marcação do ReportLab, com as variáveis trocadas; a desconhecida fica como está.

    Numa passada só: um nome que contenha ``{torneio}`` sai como foi cadastrado.
    """
    values = template_variables(recipient)
    return re.sub(
        r"\{(\w+)\}",
        lambda match: html.escape(values[match[1]], quote=False) if match[1] in values else match[0],
        html.escape(template, quote=False).replace("\n", "<br/>"),
    )


def fill_plain(template: str, recipient: Mapping[str, Any]) -> str:
    """O mesmo texto sem marcação, numa linha."""
    return html.unescape(fill_template(template, recipient).replace("<br/>", " "))
