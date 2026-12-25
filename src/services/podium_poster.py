"""Pôster do pódio em PDF (A4): os três primeiros e o campeão de cada categoria.

Recebe os dados prontos (``ExportSectionsMixin._podium_data``) e só desenha.
Nome longo encolhe até caber na moldura; categorias que não cabem na folha
continuam na seguinte.
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from src.services.constants import AppError
from src.services.pdf_fonts import fit_line, install_pdf_fonts

_FRAME = 30  # da borda da folha à moldura
_PADDING = 12  # da moldura ao texto
_BOTTOM = 80  # abaixo daqui fica só o rodapé
_MEDALS = {1: "1o lugar", 2: "2o lugar", 3: "3o lugar"}


class _Poster:
    """A folha corrente: moldura, rodapé e linhas centralizadas que sempre cabem."""

    def __init__(self, path: Path) -> None:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas
        except ImportError as exc:
            raise AppError("Instale reportlab para gerar o pôster do pódio (pip install reportlab).") from exc

        install_pdf_fonts()
        self.width, self.height = A4
        self.document = canvas.Canvas(str(path), pagesize=A4)
        self._frame()

    def _frame(self) -> None:
        self.document.setLineWidth(2)
        self.document.rect(_FRAME, _FRAME, self.width - 2 * _FRAME, self.height - 2 * _FRAME)

    def _footer(self) -> None:
        self.line(50, "Gerado pelo Albericus", "Helvetica-Oblique", 9)

    def line(self, y: float, text: str, font: str, size: float) -> None:
        texto, corpo = fit_line(text, self.width - 2 * (_FRAME + _PADDING), font, size, min_size=8)
        self.document.setFont(font, corpo)
        self.document.drawCentredString(self.width / 2, y, texto)

    def next_page(self) -> None:
        self._footer()
        self.document.showPage()
        self._frame()

    def save(self) -> None:
        self._footer()
        self.document.save()


def _header(poster: _Poster, tournament: Mapping[str, Any]) -> None:
    top = poster.height
    poster.line(top - 90, str(tournament.get("name") or "Torneio"), "Helvetica-Bold", 24)
    poster.line(top - 116, "Premiação - Pódio", "Helvetica", 14)
    subtitle = " - ".join(
        part for part in (str(tournament.get("location") or ""), str(tournament.get("start_date") or "")) if part
    )
    if subtitle:
        poster.line(top - 136, subtitle, "Helvetica", 11)


def _winners(poster: _Poster, top: list[dict[str, Any]], y: float) -> float:
    """Desenha o pódio a partir de ``y`` e devolve onde a próxima parte começa."""
    for entry in top:
        rank = int(entry["rank"])
        name = f"{_MEDALS.get(rank, f'{rank}o')}: {entry['name']}"
        poster.line(y, name, "Helvetica-Bold", 22 if rank == 1 else 16)
        poster.line(y - 20, f"{entry['points']} pts  ({entry['detail']})", "Helvetica", 12)
        y -= 70 if rank == 1 else 60
    if not top:
        poster.line(y, "Sem classificação disponível.", "Helvetica", 12)
    return y


def _champions(poster: _Poster, categories: list[dict[str, Any]], y: float) -> None:
    title = "Campeões por categoria"
    poster.line(y, title, "Helvetica-Bold", 14)
    y -= 24
    for champion in categories:
        if y < _BOTTOM:
            poster.next_page()
            y = poster.height - 90
            poster.line(y, f"{title} (continuação)", "Helvetica-Bold", 14)
            y -= 24
        poster.line(y, f"{champion['category']}: {champion['name']}", "Helvetica", 12)
        y -= 20


def write_podium_poster(path: Path, data: Mapping[str, Any]) -> None:
    poster = _Poster(path)
    _header(poster, data["tournament"])
    y = _winners(poster, data["top"], poster.height - 230)
    if data["categories"]:
        _champions(poster, data["categories"], y - 20)
    poster.save()
