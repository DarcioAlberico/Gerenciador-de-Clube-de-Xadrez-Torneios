"""O que de fato aparece de um widget na janela, e se a rolagem o alcança.

``winfo_ismapped`` diz que o widget está no leiaute, não que se veja: a coluna
que passa da janela tem os botões de baixo mapeados e cortados.
"""
from __future__ import annotations

import tkinter as tk
from typing import Any

import customtkinter as ctk


def redimensiona(app: Any, tamanho: str, escala: int) -> None:
    """A janela com ``tamanho`` pixels de verdade ("1366x768") e a escala da interface."""
    app.db.save_app_settings({**app.db.get_app_settings(), "ui_scale_percent": str(escala)})
    app._apply_app_settings()
    app.resizable(True, True)
    app.minsize(1, 1)
    tk.Tk.geometry(app, f"{tamanho}+0+0")
    app.update()


def area_visivel(widget: Any, app: Any) -> tuple[int, int]:
    """Largura e altura que sobram do widget depois do recorte de cada ancestral."""
    if not widget.winfo_ismapped():
        return 0, 0
    x0, y0 = widget.winfo_rootx(), widget.winfo_rooty()
    x1, y1 = x0 + widget.winfo_width(), y0 + widget.winfo_height()
    atual = widget
    while atual is not app:
        atual = atual.master
        px, py = atual.winfo_rootx(), atual.winfo_rooty()
        x0, y0 = max(x0, px), max(y0, py)
        x1, y1 = min(x1, px + atual.winfo_width()), min(y1, py + atual.winfo_height())
    return max(0, x1 - x0), max(0, y1 - y0)


def cabe_ou_rola(widget: Any, app: Any) -> bool:
    """O widget aparece inteiro, como está ou depois de rolar a área que o contém."""
    pedido = (min(widget.winfo_width(), widget.winfo_reqwidth()), widget.winfo_height())
    if min(widget.winfo_width(), widget.winfo_height()) <= 2:
        return False
    rolavel = widget.master
    while rolavel is not app and not isinstance(rolavel, ctk.CTkScrollableFrame):
        rolavel = rolavel.master
    if rolavel is not app:
        canvas = rolavel._parent_canvas
        topo = widget.winfo_rooty() - rolavel.winfo_rooty()
        canvas.yview_moveto(max(0, topo) / max(1, rolavel.winfo_height()))
        app.update()
    visivel = area_visivel(widget, app)
    return visivel[0] >= pedido[0] - 1 and visivel[1] >= pedido[1] - 1
