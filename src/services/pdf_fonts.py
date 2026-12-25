"""As fontes dos PDFs — uma decisão num lugar só (RG2-29).

Os PDFs usavam só as fontes embutidas do ReportLab (Helvetica, Times), que não
têm ``Ł``, ``Ć``, ``Ş`` nem ``ễ``: "Łukasz Ćwik Şahin Nguyễn" saía
"■ukasz ■wik ■ahin Nguy■n" — no IT3, que a FIDE exige com os adversários
estrangeiros, inclusive.

``install_pdf_fonts`` registra a DejaVu (empacotada em ``assets/fonts``, com a
licença ao lado) **nos nomes que o código já usa**. Assim nenhum dos ~100
``setFont("Helvetica…")`` muda, e os modelos de diploma gravados no banco com
"Times-Roman" continuam valendo. A variante **Condensed** foi escolhida por ter
a largura da Helvetica (a DejaVu Sans normal é ~10 % mais larga e estouraria as
súmulas e os cartões de mesa, desenhados na medida).

Quem cria um documento PDF chama ``install_pdf_fonts()`` antes; a varredura em
``tests/test_rg2_29_fonte_pdf.py`` reprova o módulo que cria ``Canvas`` ou
``DocTemplate`` sem chamar.
"""
from __future__ import annotations

import math

from src.core.resources import bundled_resource

FONT_FILES: dict[str, str] = {
    "Helvetica": "DejaVuSansCondensed.ttf",
    "Helvetica-Bold": "DejaVuSansCondensed-Bold.ttf",
    "Helvetica-Oblique": "DejaVuSansCondensed-Oblique.ttf",
    "Helvetica-BoldOblique": "DejaVuSansCondensed-BoldOblique.ttf",
    "Times-Roman": "DejaVuSerifCondensed.ttf",
    "Times-Bold": "DejaVuSerifCondensed-Bold.ttf",
    "Times-Italic": "DejaVuSerifCondensed-Italic.ttf",
    "Times-BoldItalic": "DejaVuSerifCondensed-BoldItalic.ttf",
}

_FAMILIES = {
    "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"),
    "Times-Roman": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
}

_installed = False


def install_pdf_fonts() -> None:
    """Registra a DejaVu nos nomes Helvetica e Times. Chamar de novo não faz nada."""
    global _installed
    if _installed:
        return
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for name, filename in FONT_FILES.items():
        pdfmetrics.registerFont(TTFont(name, str(bundled_resource(f"assets/fonts/{filename}"))))
    for family, (normal, bold, italic, bold_italic) in _FAMILIES.items():
        pdfmetrics.registerFontFamily(family, normal=normal, bold=bold, italic=italic, boldItalic=bold_italic)
    _installed = True


def fit_text(
    text: object,
    max_width: float,
    font_name: str = "Helvetica",
    font_size: float = 9,
) -> str:
    """Encurta com reticências o que não couber em ``max_width`` (pontos).

    Mede com a fonte registrada — por isso mora aqui, junto da instalação.
    Devolve o maior começo do texto que cabe com "..." no fim."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    value = str(text or "")
    if stringWidth(value, font_name, font_size) <= max_width:
        return value
    while value and stringWidth(f"{value}...", font_name, font_size) > max_width:
        value = value[:-1]
    return f"{value}..."


def fit_line(
    text: object,
    max_width: float,
    font_name: str,
    font_size: float,
    *,
    min_size: float,
    char_space: float = 0.0,
) -> tuple[str, float]:
    """``(texto, corpo)`` de uma linha que cabe em ``max_width``, medida na fonte de verdade.

    O que já cabe volta como veio. O que não cabe encolhe até ``min_size`` e só
    então perde o fim, com reticências. ``char_space`` é o espaço entre letras
    no corpo pedido; ele encolhe na mesma proporção (``char_space * corpo / font_size``).
    """
    from reportlab.pdfbase.pdfmetrics import stringWidth

    install_pdf_fonts()

    def width(line: str, size: float) -> float:
        espacos = char_space * size / font_size * max(0, len(line) - 1)
        return stringWidth(line, font_name, size) + espacos

    value = str(text or "")
    natural = width(value, font_size)
    if natural <= max_width:
        return value, font_size
    # Para baixo no centésimo: arredondar para cima passaria da largura.
    size = max(min_size, math.floor(font_size * max_width / natural * 100) / 100)
    if width(value, size) <= max_width:
        return value, size
    while value and width(f"{value}...", size) > max_width:
        value = value[:-1]
    return f"{value.rstrip()}...", size
