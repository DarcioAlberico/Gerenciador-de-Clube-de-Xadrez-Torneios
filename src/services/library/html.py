"""As páginas HTML da biblioteca: o item avulso e a apostila (puro).

Todo texto do professor passa por ``_h``: um ``<script>`` digitado no enunciado
vira texto, e um apóstrofo no caminho da imagem não sai do ``src``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from html import escape
from typing import Any

from src.services.library.diagram import board_svg

NO_SOLUTION = "Sem solução cadastrada."

_ITEM_STYLE = """
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; color: #333; }
        .header { text-align: center; margin-bottom: 30px; border-bottom: 2px solid #ccc; padding-bottom: 10px; }
        .board { text-align: center; margin: 30px 0; }
        .solution { margin-top: 50px; padding: 20px; background-color: #f9f9f9; border-left: 4px solid #3B82F6; page-break-inside: avoid; }
        @media print {
            .solution { page-break-before: always; }
            button { display: none; }
        }"""

_COLLECTION_STYLE = """
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; color: #333; }
        .header { text-align: center; margin-bottom: 30px; border-bottom: 2px solid #ccc; padding-bottom: 10px; }
        .item-box { margin-bottom: 50px; page-break-inside: avoid; }
        .board { text-align: center; margin: 15px 0; }
        .solution-section { page-break-before: always; margin-top: 50px; padding-top: 20px; border-top: 2px solid #3B82F6; }
        .sol-item { margin-bottom: 20px; background-color: #f9f9f9; padding: 15px; border-left: 4px solid #3B82F6; }
        @media print {
            button { display: none; }
        }"""


def item_page(item: Mapping[str, Any]) -> str:
    body = f"""
    <div class="header">
        <h1>{_h(item['title'])}</h1>
        <p><strong>Fase:</strong> {_h(item['phase'])} | <strong>Nível:</strong> {_h(item['level'])} | <strong>Autor:</strong> {_h(item['author'])}</p>
    </div>
    <div class="content">
        <p>{_h(item['content'])}</p>
    </div>
    <div class="board">
        {_picture(item, 400, "Erro ao renderizar tabuleiro")}
    </div>
    <div class="solution">
        <h3>Solução / Gabarito</h3>
        <p>{_h(item['solution'])}</p>
    </div>"""
    return _page(item["title"], _ITEM_STYLE, body)


def collection_page(
    collection: Mapping[str, Any], items: Sequence[Mapping[str, Any]], *, for_student: bool
) -> str:
    """A apostila; a do professor leva o gabarito numa página à parte."""
    header = f"""
    <div class="header">
        <h1>{_h(collection['name'])}</h1>
        <p>{_h(collection['description'])}</p>
        <p><strong>Total de itens:</strong> {len(items)}</p>
    </div>
"""
    exercises = "".join(_exercise(number, item) for number, item in enumerate(items, 1))
    answers = "" if for_student else _answers(items)
    return _page(collection["name"], _COLLECTION_STYLE, header + exercises + answers)


def _exercise(number: int, item: Mapping[str, Any]) -> str:
    return f"""
    <div class="item-box">
        <h3>{number}. {_h(item['title'])}</h3>
        <p><em>Fase: {_h(item['phase'])} | Nível: {_h(item['level'])}</em></p>
        <p>{_h(item['content'])}</p>
        {_picture(item, 350, "Erro ao renderizar")}
    </div>
"""


def _answers(items: Sequence[Mapping[str, Any]]) -> str:
    answers = "".join(
        f"""
        <div class="sol-item">
            <h4>{number}. {_h(item['title'])}</h4>
            <p>{_h(item['solution'] or NO_SOLUTION)}</p>
        </div>
"""
        for number, item in enumerate(items, 1)
    )
    return f"""
    <div class="solution-section">
        <h2>Gabarito do Professor</h2>
{answers}    </div>"""


def _picture(item: Mapping[str, Any], size: int, failure: str) -> str:
    """A capa, quando há uma; senão, o diagrama da posição."""
    if item["cover_image"]:
        return f"<img src='{_h(item['cover_image'])}' style='max-width: 100%; max-height: 400px;' />"
    position = str(item["fen_pgn"] or "").strip()
    if not position:
        return ""
    try:
        return board_svg(position, size)
    except ValueError as exc:  # texto que não é FEN nem PGN: a página sai e diz por quê
        return f"<p><em>{failure}: {_h(exc)}</em></p>"


def _page(title: Any, style: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{_h(title)}</title>
    <style>{style}
    </style>
</head>
<body>
    <button onclick="window.print()" style="float: right; padding: 8px 16px; cursor: pointer;">Imprimir PDF</button>{body}
</body>
</html>"""


def _h(value: Any) -> str:
    """Texto do professor dentro do HTML, corpo ou atributo; campo nulo é vazio."""
    return escape(str(value or ""))
