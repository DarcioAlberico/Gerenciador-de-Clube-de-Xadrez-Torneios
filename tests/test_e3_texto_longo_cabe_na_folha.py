"""Nome e título longos cabem no diploma e no pôster do pódio; o que já cabia não muda (A7)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz
import pytest
from reportlab.pdfbase.pdfmetrics import stringWidth

from src.services.certificates.layout import compute_zones
from src.services.certificates.overlay import render_overlay
from src.services.certificates.palettes import resolve_palette
from src.services.certificates.renderer import CertificateContent, render_certificate
from src.services.certificates.styles import STYLE_PRESETS
from src.services.certificates.surface import DrawingSurface
from src.services.pdf_fonts import fit_line, install_pdf_fonts
from src.services.podium_poster import write_podium_poster

NOME = "Maria Eduarda Albuquerque de Vasconcelos Cavalcanti Neta"
TITULO = "Diploma do XXV Campeonato Brasileiro Escolar de Xadrez - Etapa Teresina"
A4_RETRATO = (595.28, 841.89)
A4_PAISAGEM = (841.89, 595.28)


class Folha(DrawingSurface):
    """Anota cada texto com as pontas medidas na fonte, e os retângulos."""

    def __init__(self, tamanho: tuple[float, float]) -> None:
        self.width, self.height = tamanho
        self.textos: list[dict[str, Any]] = []
        self.retangulos: list[tuple[float, float]] = []
        install_pdf_fonts()

    def text(self, x, y, s, *, font, size, fill, anchor="start", char_space=0.0) -> None:
        largura = stringWidth(s, font, size) + char_space * max(0, len(s) - 1)
        esquerda = {"start": x, "middle": x - largura / 2, "end": x - largura}[anchor]
        self.textos.append(
            {"texto": s, "corpo": size, "x0": esquerda, "x1": esquerda + largura, "espaco": char_space}
        )

    def rect(self, x, y, w, h, **_estilo) -> None:
        self.retangulos.append((x, x + w))

    def line(self, *_a, **_k) -> None: ...
    def circle(self, *_a, **_k) -> None: ...
    def polygon(self, *_a, **_k) -> None: ...
    def path(self, *_a, **_k) -> None: ...
    def image(self, *_a, **_k) -> None: ...


def _desenha(modelo: str, folha: Folha, **conteudo: str) -> None:
    if modelo == "imagem":
        render_overlay(folha, resolve_palette("classic"), CertificateContent(**conteudo))
    else:
        render_certificate(folha, STYLE_PRESETS[modelo], resolve_palette("", modelo), CertificateContent(**conteudo))


@pytest.mark.parametrize("tamanho", [A4_RETRATO, A4_PAISAGEM], ids=["retrato", "paisagem"])
@pytest.mark.parametrize("modelo", [*STYLE_PRESETS, "imagem"])
def test_nome_e_titulo_longos_ficam_dentro_da_moldura(modelo: str, tamanho: tuple[float, float]) -> None:
    folha = Folha(tamanho)
    _desenha(modelo, folha, title=TITULO, name=NOME)
    margem = compute_zones(*tamanho).margin
    esperados = {NOME} if modelo == "imagem" else {NOME, TITULO.upper()}
    assert esperados <= {item["texto"] for item in folha.textos}, "o texto sai inteiro, só menor"
    for item in folha.textos:
        assert margem <= item["x0"] and item["x1"] <= tamanho[0] - margem, item
    assert all(-0.01 <= x0 and x1 <= tamanho[0] + 0.01 for x0, x1 in folha.retangulos)


@pytest.mark.parametrize("modelo", [*STYLE_PRESETS, "imagem"])
def test_nome_e_titulo_curtos_saem_no_corpo_do_estilo(modelo: str) -> None:
    folha = Folha(A4_RETRATO)
    _desenha(modelo, folha, title="Certificado", name="Ana Lima")
    por_texto = {item["texto"]: item for item in folha.textos}
    assert por_texto["Ana Lima"]["corpo"] == (30 if modelo == "imagem" else STYLE_PRESETS[modelo].name_size)
    if modelo != "imagem":
        estilo = STYLE_PRESETS[modelo]
        titulo = por_texto["CERTIFICADO"]
        assert titulo["corpo"] == estilo.title_size
        assert titulo["espaco"] == {"bar": 1.5, "pill": 0.0, "label_caps": 4.0}[estilo.banner]


def test_linha_so_perde_o_fim_depois_do_corpo_minimo() -> None:
    assert fit_line("Ana", 400, "Helvetica", 30, min_size=10) == ("Ana", 30)
    texto, corpo = fit_line(NOME, 300, "Helvetica", 30, min_size=8, char_space=2.0)
    assert texto == NOME and corpo < 30
    assert stringWidth(texto, "Helvetica", corpo) + 2.0 * corpo / 30 * (len(texto) - 1) <= 300
    texto, corpo = fit_line(NOME * 5, 300, "Helvetica", 30, min_size=10)
    assert corpo == 10 and texto.endswith("...") and stringWidth(texto, "Helvetica", corpo) <= 300


def _poster(caminho: Path, categorias: int, nome: str = "Ana") -> Any:
    write_podium_poster(caminho, {
        "tournament": {"name": TITULO, "location": "Teresina", "start_date": "2026-12-01"},
        "top": [{"rank": 1, "name": nome, "points": 3.0, "detail": "perf 1900"}],
        "categories": [{"category": f"Categoria {i:02d}", "name": nome} for i in range(categorias)],
    })
    return fitz.open(caminho)


def test_poster_traz_todas_as_categorias_em_quantas_folhas_precisar(tmp_path: Path) -> None:
    with _poster(tmp_path / "p.pdf", 60, NOME) as pdf:
        assert len(pdf) == 3
        texto = "".join(folha.get_text() for folha in pdf)
        assert [i for i in range(60) if f"Categoria {i:02d}:" not in texto] == []
        for folha in pdf:
            assert "Gerado pelo Albericus" in folha.get_text()
            for x0, _y0, x1, y1, *_resto in folha.get_text("words", clip=(-2000, -2000, 4000, 4000)):
                assert 30 <= x0 and x1 <= folha.rect.width - 30 and y1 <= folha.rect.height - 30


def test_poster_curto_continua_numa_folha_so(tmp_path: Path) -> None:
    with _poster(tmp_path / "p.pdf", 5) as pdf:
        assert len(pdf) == 1
        assert "continuação" not in pdf[0].get_text()
