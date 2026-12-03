"""Marca d'água do diploma (renderer de certificados).

Caracterização antes de dividir `_draw_watermark` (ub-mode). Os testes chamam
`render_certificate` como o serviço de emissão chama, numa superfície que só
anota as primitivas pedidas (é o contrato que o PDF e o preview obedecem). A
marca d'água é o que aparece a mais quando ela está ligada: o mesmo diploma é
desenhado com e sem marca, e a diferença é conferida — o que se desenha, onde,
de que cor e com que transparência; e que nada aparece quando não deve.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace

import pytest

from src.services.certificates.layout import CM, compute_zones
from src.services.certificates.palettes import resolve_palette
from src.services.certificates.renderer import CertificateContent, RenderOptions, render_certificate
from src.services.certificates.styles import resolve_preset
from src.services.certificates.surface import DrawingSurface

LARGURA, ALTURA = 842.0, 595.0  # A4 deitado, como o PDF


class SuperficieAnotada(DrawingSurface):
    """Anota cada primitiva com a transparência em vigor quando foi pedida."""

    def __init__(self) -> None:
        self.width, self.height = LARGURA, ALTURA
        self.chamadas: list[tuple] = []
        self._alfas: list[float] = [1.0]

    def _anota(self, nome: str, *args, **kwargs) -> None:
        self.chamadas.append((nome, self._alfas[-1], args, tuple(sorted(kwargs.items()))))

    def rect(self, *a, **k): self._anota("rect", *a, **k)
    def line(self, *a, **k): self._anota("line", *a, **k)
    def circle(self, *a, **k): self._anota("circle", *a, **k)
    def polygon(self, *a, **k): self._anota("polygon", *a, **k)
    def path(self, *a, **k): self._anota("path", *a, **k)
    def text(self, *a, **k): self._anota("text", *a, **k)
    def image(self, *a, **k): self._anota("image", *a, **k)

    @contextmanager
    def alpha(self, value):
        self._alfas.append(value)
        try:
            yield
        finally:
            self._alfas.pop()


def _desenha(preset_key: str, conteudo: CertificateContent, opcoes: RenderOptions) -> list[tuple]:
    sup = SuperficieAnotada()
    preset = resolve_preset(preset_key)
    render_certificate(sup, preset, resolve_palette("", preset.key), conteudo, opcoes)
    return sup.chamadas


def _marca(preset_key: str = "classic", conteudo: CertificateContent | None = None, **opcoes) -> list[tuple]:
    """As primitivas que a marca d'água acrescenta ao diploma."""
    conteudo = conteudo or CertificateContent(title="Campeonato", name="Ana", body="Pelo 1º lugar")
    com = _desenha(preset_key, conteudo, RenderOptions(**opcoes))
    sem = _desenha(preset_key, conteudo, RenderOptions(**{**opcoes, "watermark_enabled": False}))
    extra = len(com) - len(sem)
    # Fundo primeiro, marca logo depois, o resto do diploma idêntico.
    assert com[:1] == sem[:1]
    assert com[1 + extra:] == sem[1:]
    return com[1:1 + extra]


def _tinta(preset_key: str = "classic") -> str:
    return resolve_palette("", preset_key).ink


ZONAS = compute_zones(LARGURA, ALTURA)
LADO = min(LARGURA, ALTURA)


def _caixa(segmentos) -> tuple[float, float, float, float]:
    xs = [v for seg in segmentos for v in seg[1::2]]
    ys = [v for seg in segmentos for v in seg[2::2]]
    return min(xs), min(ys), max(xs), max(ys)


# --- quando nada aparece ---------------------------------------------------
@pytest.mark.parametrize("tipo", ["none", " none ", "xadrez", "image"])
def test_sem_marca_quando_tipo_none_desconhecido_ou_imagem_ausente(tipo):
    assert _marca(watermark_kind=tipo) == []


def test_desligada_nao_desenha_nada_mesmo_com_tipo():
    conteudo = CertificateContent(name="Ana")
    com = _desenha("classic", conteudo, RenderOptions(watermark_enabled=False, watermark_kind="board"))
    sem = _desenha("classic", conteudo, RenderOptions(watermark_enabled=False))
    assert com == sem


def test_numeral_sem_colocacao_nem_rotulo_nao_aparece():
    assert _marca(watermark_kind="numeral", conteudo=CertificateContent(name="Ana")) == []


# --- peças ------------------------------------------------------------------
def test_padrao_do_preset_classico_e_o_cavalo_em_tinta_quase_transparente():
    marca = _marca("classic")  # sem tipo: vale o padrão do preset (knight)
    assert [(c[0], c[1]) for c in marca] == [("path", 0.06)]
    assert marca == _marca("classic", watermark_kind="knight")
    assert dict(marca[0][3])["fill"] == _tinta()
    x0, y0, x1, y1 = _caixa(marca[0][2][0])
    tamanho = LADO * 0.42
    # A peça ocupa o quadrado de lado 0,42·menor lado, centrado em (meio, 46% da altura).
    assert ZONAS.center_x - tamanho / 2 <= x0 < x1 <= ZONAS.center_x + tamanho / 2
    assert ALTURA * 0.46 - tamanho / 2 <= y0 < y1 <= ALTURA * 0.46 + tamanho / 2
    assert x1 - x0 > tamanho * 0.6 and y1 - y0 > tamanho * 0.8


def test_tipo_peca_sem_nome_desenha_a_torre():
    torre = _marca(watermark_kind="rook")
    assert _marca(watermark_kind="piece") == torre
    assert _marca(watermark_kind="piece", watermark_piece="rook") == torre
    assert torre != _marca(watermark_kind="knight")


def test_tipo_peca_usa_a_peca_escolhida():
    assert _marca(watermark_kind="piece", watermark_piece="king") == _marca(watermark_kind="king")
    assert _marca(watermark_kind="piece", watermark_piece="king") != _marca(watermark_kind="rook")


def test_peca_escolhida_so_vale_no_tipo_peca():
    assert _marca(watermark_kind="pawn", watermark_piece="king") == _marca(watermark_kind="pawn")


def test_dama_ganha_as_tres_bolinhas_da_coroa():
    marca = _marca(watermark_kind="queen")
    assert [(c[0], c[1]) for c in marca] == [("path", 0.06)] + [("circle", 0.06)] * 3


def test_tipo_com_espacos_e_aparado():
    assert _marca(watermark_kind="  king ") == _marca(watermark_kind="king")


def test_opacidade_escolhida_substitui_a_padrao():
    marca = _marca(watermark_kind="rook", watermark_opacity=0.3)
    assert [(c[0], c[1]) for c in marca] == [("path", 0.3)]
    assert marca[0][2] == _marca(watermark_kind="rook")[0][2]


@pytest.mark.parametrize("opacidade", [0.0, -0.5])
def test_opacidade_zero_ou_negativa_usa_a_padrao(opacidade):
    marca = _marca(watermark_kind="rook", watermark_opacity=opacidade)
    assert [(c[0], c[1]) for c in marca] == [("path", 0.06)]


# --- tabuleiro --------------------------------------------------------------
def test_tabuleiro_metade_das_casas_de_8x8_centrado():
    marca = _marca(watermark_kind="board")
    assert len(marca) == 32
    assert {(c[0], c[1], dict(c[3])["fill"]) for c in marca} == {("rect", 0.05, _tinta())}
    xs = [c[2][0] for c in marca]
    ys = [c[2][1] for c in marca]
    casa = LADO * 0.5 / 8
    assert [c[2][2] for c in marca] == [pytest.approx(casa)] * 32
    assert min(xs) == pytest.approx(ZONAS.center_x - 4 * casa)
    assert max(xs) + casa == pytest.approx(ZONAS.center_x + 4 * casa)
    assert min(ys) == pytest.approx(ALTURA * 0.5 - 4 * casa)
    assert max(ys) + casa == pytest.approx(ALTURA * 0.5 + 4 * casa)


def test_tabuleiro_com_opacidade_escolhida():
    marca = _marca(watermark_kind="board", watermark_opacity=0.2)
    assert {c[1] for c in marca} == {0.2}


def test_tabuleiro_e_o_padrao_do_preset_ludico():
    assert len(_marca("playful")) == 32


# --- numeral ----------------------------------------------------------------
def _numeral(conteudo: CertificateContent, **opcoes) -> tuple:
    marca = _marca("classic", conteudo=conteudo, watermark_kind="numeral", **opcoes)
    assert len(marca) == 1
    return marca[0]


def test_numeral_mostra_a_colocacao_no_canto_do_rodape():
    nome, alfa, args, kwargs = _numeral(CertificateContent(name="Ana", position=2))
    kwargs = dict(kwargs)
    assert (nome, alfa) == ("text", 0.10)
    assert args == (pytest.approx(ZONAS.content_right - 1.2 * CM), pytest.approx(ZONAS.footer_y), "2")
    assert kwargs["anchor"] == "end"
    assert kwargs["size"] == pytest.approx(4.6 * CM)
    assert kwargs["fill"] == _tinta()


def test_numeral_prefere_o_rotulo_do_selo():
    _, _, args, _ = _numeral(CertificateContent(name="Ana", position=2, seal_label="Vice"))
    assert args[2] == "Vice"


def test_numeral_so_com_rotulo_sem_colocacao():
    _, _, args, _ = _numeral(CertificateContent(name="Ana", seal_label="Destaque"))
    assert args[2] == "Destaque"


def test_numeral_com_opacidade_escolhida():
    _, alfa, _, _ = _numeral(CertificateContent(name="Ana", position=1), watermark_opacity=0.25)
    assert alfa == 0.25


def test_numeral_e_o_padrao_do_preset_moderno():
    marca = _marca("modern", conteudo=CertificateContent(name="Ana", position=3))
    assert [(c[0], c[2][2]) for c in marca] == [("text", "3")]


# --- imagem -----------------------------------------------------------------
def test_imagem_centrada_com_metade_do_menor_lado():
    figura = object()
    marca = _marca(watermark_kind="image", watermark_image=figura)
    assert len(marca) == 1
    nome, alfa, args, kwargs = marca[0]
    lado = LADO * 0.5
    assert (nome, alfa) == ("image", 1.0)
    assert args[0] is figura
    assert args[1:] == (pytest.approx(ZONAS.center_x - lado / 2), pytest.approx(ALTURA * 0.5 - lado / 2),
                        pytest.approx(lado), pytest.approx(lado))
    assert dict(kwargs) == {"opacity": 0.10}


def test_imagem_com_opacidade_escolhida():
    marca = _marca(watermark_kind="image", watermark_image="logo.png", watermark_opacity=0.4)
    assert dict(marca[0][3]) == {"opacity": 0.4}


def test_imagem_so_aparece_no_tipo_imagem():
    assert _marca(watermark_kind="board", watermark_image="logo.png") == _marca(watermark_kind="board")


def test_retrato_usa_a_largura_como_menor_lado():
    sup_com, sup_sem = SuperficieAnotada(), SuperficieAnotada()
    for sup in (sup_com, sup_sem):
        sup.width, sup.height = ALTURA, LARGURA
    preset, paleta = resolve_preset("classic"), resolve_palette("", "classic")
    conteudo = CertificateContent(name="Ana")
    render_certificate(sup_com, preset, paleta, conteudo, RenderOptions(watermark_kind="image", watermark_image="x"))
    render_certificate(sup_sem, preset, paleta, conteudo, replace(RenderOptions(), watermark_enabled=False))
    imagem = [c for c in sup_com.chamadas if c[0] == "image"]
    assert len(imagem) == 1
    lado = ALTURA * 0.5  # a largura do retrato (595) é o menor lado
    assert imagem[0][2][1:] == (pytest.approx(ALTURA / 2 - lado / 2), pytest.approx(LARGURA * 0.5 - lado / 2),
                                pytest.approx(lado), pytest.approx(lado))
