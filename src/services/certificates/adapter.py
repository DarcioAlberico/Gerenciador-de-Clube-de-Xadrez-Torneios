"""Ponte entre o modelo persistido (certificate_templates) + destinatário e o
que o ``renderer`` consome (preset, paleta, conteúdo, opções).

Sem I/O nem ReportLab: só monta objetos. O ``CertificateService`` (fachada)
usa isto para delegar o desenho ao pacote. A marca d'água por imagem é deixada
para a fachada carregar (precisa de ImageReader); aqui tudo é puro.
"""
from __future__ import annotations

from typing import Any, Mapping

from .palettes import Palette, palette_from_colors, resolve_palette
from .renderer import CertificateContent, RenderOptions
from .styles import StylePreset, resolve_preset
from .variables import fill_plain


def resolve_palette_for(template: Mapping[str, Any], preset: StylePreset) -> Palette:
    """Paleta nomeada do modelo; se vazia, deriva das cores escolhidas pelo usuário."""
    key = str(template.get("palette_key") or "").strip()
    if key:
        return resolve_palette(key, preset.key)
    return palette_from_colors(
        str(template.get("primary_color") or ""),
        str(template.get("accent_color") or ""),
    )


def _position(recipient: Mapping[str, Any], certificate_type: str) -> int:
    raw = recipient.get("category_position") if certificate_type == "category_award" else recipient.get("position")
    try:
        return int(raw or 0)
    except (TypeError, ValueError):  # silencioso: posição ilegível vale 0, sem posição (o modelo do diploma omite a posição)
        return 0


def _flag(template: Mapping[str, Any], key: str, default: int = 1) -> bool:
    try:
        return bool(int(template.get(key, default) or 0))
    except (TypeError, ValueError):
        return bool(default)


def build_inputs(
    template: Mapping[str, Any], recipient: Mapping[str, Any]
) -> tuple[StylePreset, Palette, CertificateContent, RenderOptions]:
    preset = resolve_preset(str(template.get("style_preset") or ""))
    palette = resolve_palette_for(template, preset)
    cert_type = str(template.get("certificate_type") or "participation")
    position = _position(recipient, cert_type)
    seal_label = (
        recipient.get("category_position_label")
        if cert_type == "category_award"
        else recipient.get("position_label")
    )

    content = CertificateContent(
        title=fill_plain(str(template.get("title_template") or ""), recipient),
        intro="Certificamos que",
        name=str(recipient.get("name") or ""),
        body=fill_plain(str(template.get("body_template") or ""), recipient),
        footer=fill_plain(str(template.get("footer_template") or ""), recipient),
        signature_left=fill_plain(str(template.get("signature_left") or ""), recipient),
        signature_right=fill_plain(str(template.get("signature_right") or ""), recipient),
        source_title=str(recipient.get("tournament") or ""),
        verification_code=str(recipient.get("verification_code") or ""),
        position=position if position in (1, 2, 3) else 0,
        seal_label=str(seal_label or ""),
    )

    try:
        opacity = float(template.get("watermark_opacity") or 0.0)
    except (TypeError, ValueError):
        opacity = 0.0
    options = RenderOptions(
        seal_enabled=_flag(template, "seal_enabled"),
        watermark_enabled=_flag(template, "watermark_enabled"),
        medal_by_placement=_flag(template, "medal_by_placement"),
        watermark_kind=str(template.get("watermark_kind") or ""),
        watermark_piece=str(template.get("watermark_piece") or ""),
        watermark_opacity=opacity,
    )
    return preset, palette, content, options
