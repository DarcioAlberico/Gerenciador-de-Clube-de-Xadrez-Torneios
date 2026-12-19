"""Tabela de relatório que cabe na página do PDF.

As colunas saíam na largura do conteúdo: com nomes comuns, a tabela passava da
folha dos dois lados e a classificação era impressa sem a posição. Aqui a
largura é dividida (`column_widths`, pura) e só a célula que não couber vira
parágrafo com quebra de linha — texto escapado, porque nome de torneio e de
clube não é marcação. A célula que cabe segue como texto simples, que o
ReportLab desenha muito mais rápido.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from xml.sax.saxutils import escape

# Coluna que só serve na planilha: no papel o link (cento e tantos caracteres)
# não se clica, e quem imprime o QR é o cartão de mesa.
QR_LINK_HEADER = "Link resultado QR"

MARGIN = 36  # meia polegada
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_SIZES = (8.0, 7.0, 6.0)  # tenta a maior; encolhe só se uma palavra não couber
_PADDING = 4.0
_SLACK = 0.5  # folga de arredondamento, para não quebrar o que cabe justo

Section = tuple[str, list[str], list[list[Any]]]


def without_qr_links(section: Section) -> Section:
    """A seção sem a coluna do link do QR, para o papel."""
    title, headers, rows = section
    if QR_LINK_HEADER not in headers:
        return section
    fora = headers.index(QR_LINK_HEADER)
    return (
        title,
        [*headers[:fora], *headers[fora + 1:]],
        [[*row[:fora], *row[fora + 1:]] for row in rows],
    )


def column_widths(natural: Sequence[float], minimum: Sequence[float], available: float) -> list[float]:
    """Larguras que somam no máximo ``available``.

    Tudo cabe: fica a largura natural. Não cabe: cada coluna leva o seu mínimo
    (a maior palavra) e a sobra é dividida na proporção do que falta a cada uma.
    Nem os mínimos cabem: encolhem todos na mesma proporção.
    """
    if sum(natural) <= available:
        return list(natural)
    total_minimo = sum(minimum)
    if total_minimo >= available:
        return [largura * available / total_minimo for largura in minimum]
    faltas = [cheia - menor for cheia, menor in zip(natural, minimum)]
    parte = (available - total_minimo) / sum(faltas)
    return [menor + falta * parte for menor, falta in zip(minimum, faltas)]


def report_table(headers: Sequence[str], rows: Sequence[Sequence[Any]], available: float) -> Any:
    """`Table` do ReportLab com as colunas ajustadas a ``available`` pontos."""
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Table, TableStyle

    textos = [[_text(valor) for valor in linha] for linha in (headers, *rows)]
    colunas = max(len(linha) for linha in textos)
    for linha in textos:
        linha.extend([""] * (colunas - len(linha)))

    for tamanho in FONT_SIZES:
        natural, minimo, medidas = _measure(textos, tamanho)
        if sum(minimo) <= available:
            break
    larguras = column_widths(natural, minimo, available)

    estilos = [
        ParagraphStyle(nome, fontName=nome, fontSize=tamanho, leading=tamanho * 1.2, splitLongWords=1)
        for nome in (FONT_BOLD, FONT)
    ]
    dados = [
        [
            texto
            if medida + 2 * _PADDING <= largura + _SLACK
            else Paragraph(escape(texto).replace("\n", "<br/>"), estilos[min(indice, 1)])
            for texto, medida, largura in zip(linha, medidas[indice], larguras)
        ]
        for indice, linha in enumerate(textos)
    ]
    tabela = Table(dados, colWidths=larguras, repeatRows=1, splitInRow=1)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E5E7EB")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9CA3AF")),
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
                ("FONTSIZE", (0, 0), (-1, -1), tamanho),
                ("LEADING", (0, 0), (-1, -1), tamanho * 1.2),
                ("LEFTPADDING", (0, 0), (-1, -1), _PADDING),
                ("RIGHTPADDING", (0, 0), (-1, -1), _PADDING),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tabela


def _text(valor: Any) -> str:
    return "" if valor is None else str(valor)


def _measure(
    textos: Sequence[Sequence[str]], tamanho: float
) -> tuple[list[float], list[float], list[list[float]]]:
    """Por coluna, a largura do maior texto e a da maior palavra; por célula, a do texto."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    natural = [0.0] * len(textos[0])
    minimo = list(natural)
    medidas: list[list[float]] = []
    for indice, linha in enumerate(textos):
        fonte = FONT if indice else FONT_BOLD
        medidas.append([])
        for coluna, texto in enumerate(linha):
            largura = max((stringWidth(parte, fonte, tamanho) for parte in texto.split("\n")), default=0.0)
            medidas[-1].append(largura)
            natural[coluna] = max(natural[coluna], largura + 2 * _PADDING)
            if largura + 2 * _PADDING > minimo[coluna]:
                palavra = max((stringWidth(parte, fonte, tamanho) for parte in texto.split()), default=0.0)
                minimo[coluna] = max(minimo[coluna], palavra + 2 * _PADDING)
    return natural, minimo, medidas
