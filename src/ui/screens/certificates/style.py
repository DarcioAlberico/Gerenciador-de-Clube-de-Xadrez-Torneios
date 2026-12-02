"""Diplomas — controles de estilo, paleta e marca d'água (B-6).

Era ``_build_certificate_style_controls``, que devolvia uma tupla
(frame, ler, carregar) de closures. Agora é ``StyleControls``, com os mapas
rótulo ↔ chave em funções testáveis (``style_maps``). Os rótulos "Peca de
xadrez" e "Peao" ganharam o acento que faltava.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from tkinter import filedialog
from typing import Any

import customtkinter as ctk

from ...components import secondary_button
from ...i18n import t
from ...support import BASE_DIR

DEFAULT_STYLE = "classic"
DEFAULT_PIECE = "knight"
DEFAULT_KIND = "generated"
SWITCH_KEYS: tuple[str, ...] = ("seal_enabled", "watermark_enabled", "medal_by_placement")


@dataclass(frozen=True)
class StyleMaps:
    """Rótulo de tela → chave gravada, para cada menu do estilo."""

    style: dict[str, str]
    palette: dict[str, str]
    watermark: dict[str, str]
    piece: dict[str, str]
    kind: dict[str, str]

    @staticmethod
    def label_for(mapa: Mapping[str, str], key: str, default_key: str) -> str:
        invertido = {chave: rotulo for rotulo, chave in mapa.items()}
        return invertido.get(key) or invertido.get(default_key) or next(iter(mapa), "")


def style_maps() -> StyleMaps:
    from src.services.certificates.palettes import PALETTES
    from src.services.certificates.styles import STYLE_PRESETS

    paletas = {t("certificates.style.palette.auto"): ""}
    paletas.update({paleta.name: paleta.key for paleta in PALETTES.values()})
    return StyleMaps(
        style={preset.name: preset.key for preset in STYLE_PRESETS.values()},
        palette=paletas,
        watermark={
            t("certificates.style.watermark.default"): "",
            t("certificates.style.watermark.piece"): "piece",
            t("certificates.style.watermark.board"): "board",
            t("certificates.style.watermark.numeral"): "numeral",
            t("certificates.style.watermark.image"): "image",
            t("certificates.style.watermark.none"): "none",
        },
        piece={
            t("certificates.style.piece.knight"): "knight",
            t("certificates.style.piece.rook"): "rook",
            t("certificates.style.piece.queen"): "queen",
            t("certificates.style.piece.king"): "king",
            t("certificates.style.piece.pawn"): "pawn",
        },
        kind={
            t("certificates.style.kind.generated"): "generated",
            t("certificates.style.kind.image_overlay"): "image_overlay",
        },
    )


def style_payload(maps: StyleMaps, labels: Mapping[str, str], switches: Mapping[str, bool], image: str) -> dict[str, Any]:
    """Os controles lidos (rótulos e chaves) como payload do modelo."""
    return {
        "style_preset": maps.style.get(labels.get("style", ""), DEFAULT_STYLE),
        "palette_key": maps.palette.get(labels.get("palette", ""), ""),
        "watermark_kind": maps.watermark.get(labels.get("watermark", ""), ""),
        "watermark_piece": maps.piece.get(labels.get("piece", ""), ""),
        "watermark_image_path": image.strip(),
        **{chave: 1 if switches.get(chave) else 0 for chave in SWITCH_KEYS},
        "template_kind": maps.kind.get(labels.get("kind", ""), DEFAULT_KIND),
    }


class StyleControls:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.maps = style_maps()
        self.switches: dict[str, Any] = {}

    def build(self, parent: Any) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent)
        frame.grid_columnconfigure(0, weight=1)
        linha = 0

        def rotulo(texto: str) -> None:
            nonlocal linha
            ctk.CTkLabel(frame, text=texto).grid(row=linha, column=0, padx=10, pady=(8, 4), sticky="w")
            linha += 1

        def colocar(widget: Any, sticky: str = "ew") -> Any:
            nonlocal linha
            widget.grid(row=linha, column=0, padx=10, pady=(0, 6), sticky=sticky)
            linha += 1
            return widget

        rotulo(t("certificates.style.field.style"))
        self.style_option = colocar(ctk.CTkOptionMenu(frame, values=list(self.maps.style), width=250))
        rotulo(t("certificates.style.field.palette"))
        self.palette_option = colocar(ctk.CTkOptionMenu(frame, values=list(self.maps.palette), width=250))
        rotulo(t("certificates.style.field.watermark"))
        self.watermark_option = colocar(ctk.CTkOptionMenu(frame, values=list(self.maps.watermark), width=250))
        self.piece_option = colocar(ctk.CTkOptionMenu(frame, values=list(self.maps.piece), width=250))
        self.image_entry = colocar(
            ctk.CTkEntry(frame, width=250, placeholder_text=t("certificates.style.field.watermark_image"))
        )
        colocar(secondary_button(frame, t("certificates.style.action.choose_watermark"), self._choose_watermark))
        for chave, texto in (
            ("seal_enabled", t("certificates.style.switch.seal")),
            ("watermark_enabled", t("certificates.style.switch.watermark")),
            ("medal_by_placement", t("certificates.style.switch.medal")),
        ):
            chave_switch = colocar(ctk.CTkSwitch(frame, text=texto), sticky="w")
            chave_switch.select()
            self.switches[chave] = chave_switch
        rotulo(t("certificates.style.field.kind"))
        self.kind_option = colocar(ctk.CTkOptionMenu(frame, values=list(self.maps.kind), width=250))
        return frame

    def _choose_watermark(self) -> None:
        escolhido = filedialog.askopenfilename(
            title=t("certificates.style.action.choose_watermark"),
            initialdir=str(BASE_DIR),
            filetypes=[(t("certificates.files.images"), "*.png *.jpg *.jpeg"), (t("certificates.files.all"), "*.*")],
        )
        if escolhido:
            self.image_entry.delete(0, "end")
            self.image_entry.insert(0, escolhido)

    def payload(self) -> dict[str, Any]:
        return style_payload(
            self.maps,
            {
                "style": self.style_option.get(),
                "palette": self.palette_option.get(),
                "watermark": self.watermark_option.get(),
                "piece": self.piece_option.get(),
                "kind": self.kind_option.get(),
            },
            {chave: bool(switch.get()) for chave, switch in self.switches.items()},
            self.image_entry.get(),
        )

    def load(self, template: Mapping[str, Any]) -> None:
        m = self.maps
        self.style_option.set(m.label_for(m.style, str(template.get("style_preset") or ""), DEFAULT_STYLE))
        self.palette_option.set(m.label_for(m.palette, str(template.get("palette_key") or ""), ""))
        self.watermark_option.set(m.label_for(m.watermark, str(template.get("watermark_kind") or ""), ""))
        self.piece_option.set(m.label_for(m.piece, str(template.get("watermark_piece") or ""), DEFAULT_PIECE))
        self.image_entry.delete(0, "end")
        if template.get("watermark_image_path"):
            self.image_entry.insert(0, str(template["watermark_image_path"]))
        for chave, switch in self.switches.items():
            if int(template.get(chave, 1) or 0):
                switch.select()
            else:
                switch.deselect()
        self.kind_option.set(m.label_for(m.kind, str(template.get("template_kind") or ""), DEFAULT_KIND))
