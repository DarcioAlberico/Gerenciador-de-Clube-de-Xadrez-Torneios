"""Montagem de uma página de diploma, despachando por preset.

Recebe uma ``DrawingSurface`` já dimensionada e desenha o diploma inteiro:
fundo, marca d'água, moldura, banner, nome-herói, corpo, selo/medalha,
assinaturas e código. O *arranjo* mora aqui; o *traçado* das peças mora em
``shapes``; os *dados* de estilo em ``styles``/``palettes``. Sem I/O.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.services.pdf_fonts import fit_line

from . import shapes
from .layout import CM, compute_zones, fit_font_size
from .palettes import Palette
from .styles import StylePreset
from .surface import DrawingSurface


@dataclass(frozen=True)
class CertificateContent:
    title: str = ""
    intro: str = ""
    name: str = ""
    body: str = ""
    footer: str = ""
    signature_left: str = ""
    signature_right: str = ""
    source_title: str = ""
    verification_code: str = ""
    position: int = 0          # 1..3 habilita medalha; 0 = sem colocação
    seal_label: str = ""       # rótulo do selo (ex.: "1º"); vazio usa padrão


@dataclass(frozen=True)
class RenderOptions:
    seal_enabled: bool = True
    watermark_enabled: bool = True
    medal_by_placement: bool = True
    watermark_kind: str = ""        # "" = padrão do preset; senão piece/board/numeral/image/none
    watermark_piece: str = ""       # rook|king|knight|pawn (quando kind=piece)
    watermark_image: object | None = None  # ImageReader/caminho (quando kind=image)
    watermark_opacity: float = 0.0  # 0 = padrão por tipo


def render_certificate(surface: DrawingSurface, preset: StylePreset, palette: Palette,
                       content: CertificateContent, options: RenderOptions | None = None) -> None:
    opts = options or RenderOptions()
    zones = compute_zones(surface.width, surface.height, preset.key)

    surface.rect(0, 0, surface.width, surface.height, fill=palette.paper)
    if opts.watermark_enabled:
        _draw_watermark(surface, preset, palette, zones, content, opts)
    _draw_border(surface, preset, palette, zones)
    _draw_header(surface, preset, palette, zones, content)
    _draw_hero(surface, preset, palette, zones, content)
    _draw_body(surface, preset, palette, zones, content)
    if opts.seal_enabled and preset.seal_shape != "none":
        _draw_seal(surface, preset, palette, zones, content, opts)
    _draw_signatures(surface, preset, palette, zones, content)
    _draw_footer(surface, preset, palette, zones, content)
    _draw_code(surface, preset, palette, zones, content)


# --- blocos ----------------------------------------------------------------
_PIECE_NAMES = ("rook", "king", "queen", "pawn", "knight")


def _draw_watermark(surface, preset, palette, zones, content, options):
    """Desenha a marca d'água escolhida (ou a padrão do preset); tipo desconhecido não desenha nada."""
    kind = (options.watermark_kind or preset.default_watermark or "").strip()
    if kind == "piece":
        _watermark_piece(surface, options.watermark_piece or "rook", palette, zones, options)
    elif kind in _PIECE_NAMES:
        _watermark_piece(surface, kind, palette, zones, options)
    elif kind in _WATERMARK_DRAWERS:
        _WATERMARK_DRAWERS[kind](surface, palette, zones, content, options)


def _watermark_alpha(options, default: float) -> float:
    """Opacidade escolhida no modelo; zero (ou menos) quer dizer "a padrão do tipo"."""
    return options.watermark_opacity if options.watermark_opacity > 0 else default


def _short_side(zones) -> float:
    return min(zones.width, zones.height)


def _watermark_piece(surface, name, palette, zones, options):
    shapes.piece(surface, name, zones.center_x, zones.height * 0.46, _short_side(zones) * 0.42,
                 palette.ink, alpha=_watermark_alpha(options, 0.06))


def _watermark_board(surface, palette, zones, content, options):
    shapes.board_watermark(surface, zones.center_x, zones.height * 0.5, _short_side(zones) * 0.5,
                           palette.ink, alpha=_watermark_alpha(options, 0.05))


def _numeral_label(content) -> str:
    """Rótulo do selo, senão a colocação; sem nenhum dos dois, vazio."""
    return content.seal_label or (str(content.position) if content.position else "")


def _watermark_numeral(surface, palette, zones, content, options):
    label = _numeral_label(content)
    if not label:
        return
    with surface.alpha(_watermark_alpha(options, 0.10)):
        shapes.numeral_watermark(surface, zones.content_right - 1.2 * CM,
                                 zones.footer_y, label, 4.6 * CM, palette.ink, anchor="end")


def _watermark_image(surface, palette, zones, content, options):
    if options.watermark_image is None:
        return
    size = _short_side(zones) * 0.5
    surface.image(options.watermark_image, zones.center_x - size / 2.0, zones.height * 0.5 - size / 2.0,
                  size, size, opacity=_watermark_alpha(options, 0.10))


_WATERMARK_DRAWERS = {
    "board": _watermark_board,
    "numeral": _watermark_numeral,
    "image": _watermark_image,
}


def _draw_border(surface, preset, palette, zones):
    x, y = zones.margin, zones.margin
    w, h = zones.width - 2 * zones.margin, zones.height - 2 * zones.margin
    if preset.border_kind == "double_rule":
        shapes.double_rule_border(surface, x, y, w, h, palette.accent, palette.ink, gap=8.0)
        if preset.corner_motif == "chess":
            shapes.chess_corners(surface, x, y, w, h, 7.0, palette.accent, palette.ink)
    elif preset.border_kind == "rounded":
        shapes.rounded_border(surface, x, y, w, h, palette.ink, dash_color=palette.accent)
        if preset.corner_motif == "dots":
            extras = palette.extras or (palette.accent, palette.ink, palette.accent_dark)
            for i, (cxr, cyr) in enumerate(((x + 18, y + h - 18), (x + w - 18, y + h - 18),
                                            (x + 18, y + 18), (x + w - 18, y + 18))):
                surface.circle(cxr, cyr, 5.0, fill=extras[i % len(extras)])
    elif preset.border_kind == "side_band":
        side_band_x = zones.margin * 0.4
        shapes.side_band(surface, side_band_x, zones.margin, zones.height - 2 * zones.margin, palette.accent, width=7.0)
    elif preset.border_kind == "chess_strip":
        shapes.chess_strip_border(surface, x, y, w, h, 0.5 * CM, palette.ink, palette.accent)
        inset = 0.64 * CM
        surface.rect(x + inset, y + inset, w - 2 * inset, h - 2 * inset, stroke=palette.ink, line_width=1.0)


def _est_text_width(text: str, size: float, char_space: float = 0.0) -> float:
    """Largura aproximada de um texto (para dimensionar banners)."""
    return len(text) * size * 0.62 + char_space * max(0, len(text) - 1)


# Corpo mínimo do nome e do título: abaixo disto, o fim vira reticências.
MIN_NAME_SIZE = 10.0
_MIN_TITLE_SIZE = 6.0


def _fit_title(preset, content, max_width: float, char_space: float = 0.0) -> tuple[str, float, float]:
    """``(título, corpo, espaço entre letras)`` que cabem em ``max_width``."""
    title, size = fit_line(content.title.upper(), max_width, preset.title_font, preset.title_size,
                           min_size=_MIN_TITLE_SIZE, char_space=char_space)
    return title, size, char_space * size / preset.title_size


def _draw_header(surface, preset, palette, zones, content):
    cx = zones.center_x
    top = zones.height - zones.margin
    if preset.banner == "bar":
        bh = 0.95 * CM
        padding = 1.8 * CM
        title, size, char_space = _fit_title(preset, content, zones.safe_width - padding, 1.5)
        bw = min(zones.safe_width, max(10.0 * CM, _est_text_width(title, size, char_space) + padding))
        shapes.banner_bar(surface, cx, top - bh + 0.3 * CM, bw, bh, palette.ink,
                          title, palette.accent, preset.title_font, size, char_space)
    elif preset.banner == "pill":
        bh = 0.9 * CM
        padding = 1.6 * CM
        max_bw = zones.safe_width - 2 * CM  # sobra lugar para os brilhos dos lados
        title, size, _ = _fit_title(preset, content, max_bw - padding)
        bw = min(max_bw, max(7.0 * CM, _est_text_width(title, size) + padding))
        ty = top - bh + 0.2 * CM
        shapes.banner_pill(surface, cx, ty, bw, bh, palette.accent,
                           title, palette.accent_dark, preset.title_font, size)
        sx = bw / 2.0 + 0.7 * CM
        shapes.sparkle(surface, cx - sx, ty + bh * 0.5, 5.0, palette.accent)
        shapes.sparkle(surface, cx + sx, ty + bh * 0.5, 5.0, palette.accent)
    else:  # label_caps — alinhado à esquerda
        lx = zones.content_left
        ty = zones.banner_y + 0.2 * CM
        title, size, char_space = _fit_title(preset, content, zones.safe_right - lx - 0.7 * CM, 4.0)
        if preset.border_kind == "chess_strip":  # limpa a faixa de casas atrás do rótulo
            tw = min(zones.safe_right - lx + 0.2 * CM, _est_text_width(title, size, char_space) + 1.1 * CM)
            surface.rect(lx - 0.2 * CM, ty - 0.22 * CM, tw, preset.title_size + 10, fill=palette.paper)
        surface.rect(lx, ty, 10.0, 10.0, fill=palette.accent)
        surface.text(lx + 0.7 * CM, ty, title,
                     font=preset.title_font, size=size, fill=palette.muted,
                     anchor="start", char_space=char_space)

    if content.intro:
        if preset.name_align == "left":
            surface.text(zones.content_left, zones.hero_y + 1.1 * CM, content.intro,
                         font=preset.meta_font, size=11, fill=palette.muted, anchor="start")
        else:
            surface.text(cx, zones.hero_y + 1.1 * CM, content.intro,
                         font=preset.meta_font, size=12, fill=palette.muted, anchor="middle")


def _draw_hero(surface, preset, palette, zones, content):
    left = preset.name_align == "left"
    x = zones.content_left if left else zones.center_x
    anchor = "start" if left else "middle"
    max_width = zones.safe_right - x if left else zones.safe_width
    name, size = fit_line(content.name, max_width, preset.name_font, preset.name_size, min_size=MIN_NAME_SIZE)
    surface.text(x, zones.hero_y, name, font=preset.name_font, size=size, fill=palette.ink, anchor=anchor)
    rule_y = zones.hero_y - 0.55 * CM
    if left:
        surface.line(x, rule_y, x + 9.0 * CM, rule_y, stroke=palette.accent, line_width=1.0)
    else:
        half = 4.6 * CM
        surface.line(x - half, rule_y, x + half, rule_y, stroke=palette.accent, line_width=1.5)
        d = 5.0
        surface.polygon([(x, rule_y + d), (x + d, rule_y), (x, rule_y - d), (x - d, rule_y)], fill=palette.accent)


def _draw_body(surface, preset, palette, zones, content):
    left = preset.name_align == "left"
    x = zones.content_left if left else zones.center_x
    anchor = "start" if left else "middle"
    max_chars = max(20, int(zones.content_width / (preset.body_size * 0.52)))
    line_y = zones.hero_y - 1.35 * CM
    for line in _wrap(content.body, max_chars):
        surface.text(x, line_y, line, font=preset.body_font, size=preset.body_size, fill=palette.body, anchor=anchor)
        line_y -= preset.body_size + 6


def _draw_seal(surface, preset, palette, zones, content, opts):
    position = content.position if opts.medal_by_placement else 0
    is_award = position in (1, 2, 3)
    cx = zones.content_left + 1.5 * CM
    cy = zones.footer_y + 0.4 * CM
    label = content.seal_label or (f"{position}º" if is_award else "★")
    if preset.seal_shape == "rosette":
        shapes.rosette_seal(surface, cx, cy, 0.95 * CM, palette.accent, palette.accent_dark,
                            palette.ink, palette.paper, label, preset.name_font)
        if position == 1:
            shapes.crown(surface, cx, cy + 1.35 * CM, 0.8 * CM, palette.accent)
    elif preset.seal_shape == "medal":
        shapes.medal(surface, cx, cy, 0.9 * CM, position, label, palette.accent_dark, preset.name_font)
        if position == 1:
            shapes.crown(surface, cx, cy + 1.3 * CM, 0.8 * CM, palette.accent)
    elif preset.seal_shape == "ring":
        shapes.ring_seal(surface, cx, cy, 0.9 * CM, palette.accent, palette.ink, palette.paper, label, preset.name_font)
        if position == 1:
            shapes.crown(surface, cx, cy + 1.32 * CM, 0.78 * CM, palette.accent)


def _draw_signatures(surface, preset, palette, zones, content):
    # Com a faixa de xadrez a última linha sobe; a assinatura sobe junto.
    y = _bottom_line(preset, zones) + 1.1 * CM
    if preset.name_align == "left":
        x = zones.content_left
        surface.line(x, y, x + 4.0 * CM, y, stroke=palette.ink, line_width=1.0)
        surface.text(x, y - 0.5 * CM, content.signature_left or "Direção",
                     font=preset.meta_font, size=11, fill=palette.ink, anchor="start")
        return
    for cx_frac, sig in ((0.50, content.signature_left), (0.74, content.signature_right)):
        if not sig:
            continue
        cx = zones.width * cx_frac
        half = 1.9 * CM
        surface.line(cx - half, y, cx + half, y, stroke=palette.ink, line_width=1.0)
        surface.text(cx, y - 0.5 * CM, sig, font=preset.meta_font, size=11, fill=palette.ink, anchor="middle")


# Largura reservada, à direita, para "Código XXXX · verificável" em corpo 8.
_CODE_WIDTH = 4.2 * CM


def _draw_footer(surface, preset, palette, zones, content):
    """Rodapé do modelo (``footer_template``): local e período do evento.

    Na mesma linha do código de verificação, que fica à direita.
    """
    if not content.footer:
        return
    surface.text(zones.center_x, _bottom_line(preset, zones), content.footer,
                 font=preset.meta_font, size=footer_font_size(zones, content.footer),
                 fill=palette.muted, anchor="middle")


def footer_font_size(zones, footer: str) -> float:
    """Encolhe o rodapé longo para não encostar no código de verificação."""
    livre = zones.content_right - _CODE_WIDTH - zones.center_x
    return fit_font_size(footer, 2 * livre, 9, min_size=5)


def _bottom_line(preset, zones) -> float:
    """Altura da última linha de texto, acima da faixa de xadrez quando há uma."""
    return zones.margin + (0.9 * CM if preset.border_kind == "chess_strip" else 0.4 * CM)


def _draw_code(surface, preset, palette, zones, content):
    if not content.verification_code:
        return
    surface.text(zones.content_right, _bottom_line(preset, zones),
                 f"Código {content.verification_code} · verificável",
                 font="Helvetica", size=8, fill=palette.muted, anchor="end")


def _wrap(text: str, max_chars: int) -> list[str]:
    words = (text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]
