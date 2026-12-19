"""A apostila em PDF (ReportLab).

O ``Paragraph`` lê marcação: o texto do professor entra escapado (RG2-41), e só
a marcação do programa (o negrito do número, o itálico da fase) vale.
"""
from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer
from svglib.svglib import svg2rlg

from src.services.library.diagram import board_svg
from src.services.library.html import NO_SOLUTION
from src.services.pdf_fonts import install_pdf_fonts

_BOARD_SIZE = 250


def write_collection_pdf(
    file_path: Path, collection: Mapping[str, Any], items: Sequence[Mapping[str, Any]], *, for_student: bool
) -> None:
    install_pdf_fonts()
    styles = getSampleStyleSheet()
    story: list[Flowable] = [Paragraph(_text(collection["name"]), styles["Title"])]
    if collection["description"]:
        story.append(Paragraph(_text(collection["description"]), styles["Normal"]))
    story.append(Spacer(1, 20))
    for number, item in enumerate(items, 1):
        story.extend(_exercise(number, item, styles))
    if not for_student:
        story.extend(_answers(items, styles))
    SimpleDocTemplate(
        str(file_path), pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    ).build(story)


def _exercise(number: int, item: Mapping[str, Any], styles: Any) -> list[Flowable]:
    story: list[Flowable] = [
        Paragraph(f"<b>{number}. {_text(item['title'])}</b>", styles["Heading3"]),
        Paragraph(f"<i>Fase: {_text(item['phase'])} | Nível: {_text(item['level'])}</i>", styles["Normal"]),
    ]
    if item["content"]:
        story += [Spacer(1, 5), Paragraph(_text(item["content"]), styles["Normal"])]
    position = str(item["fen_pgn"] or "").strip()
    if position:
        story += _board(position, styles)
    story.append(Spacer(1, 20))
    return story


def _board(position: str, styles: Any) -> list[Flowable]:
    try:
        svg = board_svg(position, _BOARD_SIZE)
    except ValueError as exc:  # texto que não é FEN nem PGN: a apostila sai e diz por quê
        return [Paragraph(f"<i>Erro ao renderizar: {_text(exc)}</i>", styles["Normal"])]
    drawing = svg2rlg(io.BytesIO(svg.encode("utf-8")))
    drawing.hAlign = "CENTER"
    return [Spacer(1, 10), drawing]


def _answers(items: Sequence[Mapping[str, Any]], styles: Any) -> list[Flowable]:
    story: list[Flowable] = [PageBreak(), Paragraph("Gabarito do Professor", styles["Title"]), Spacer(1, 20)]
    for number, item in enumerate(items, 1):
        story += [
            Paragraph(f"<b>{number}. {_text(item['title'])}</b>", styles["Heading4"]),
            Paragraph(_text(item["solution"] or NO_SOLUTION), styles["Normal"]),
            Spacer(1, 10),
        ]
    return story


def _text(value: Any) -> str:
    return escape(str(value or ""))
