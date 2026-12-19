"""Agir dentro de um diálogo bloqueante (``wait_window``) como o usuário agiria.

Quem abre o diálogo fica preso até ele fechar; a ação do teste precisa ser
agendada antes. Com espera fixa ("300 ms e clica"), a máquina ocupada ainda não
tinha aberto o diálogo, ou ainda o montava, a ação se perdia e o teste esperava
para sempre. O diálogo está pronto quando prende o foco (``grab``), o último
passo da abertura.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

WAIT_LIMIT_SECONDS = 60.0
_RETRY_MS = 50


def open_dialogs(window: Any) -> list[ctk.CTkToplevel]:
    """Diálogos abertos na janela ou sobre outro diálogo, do mais antigo ao mais novo."""
    dialogs = []
    for child in window.winfo_children():
        if isinstance(child, ctk.CTkToplevel) and child.winfo_exists():
            dialogs += [child, *open_dialogs(child)]
    return dialogs


def when_modal_opens(
    window: Any,
    action: Callable[[ctk.CTkToplevel], None],
    *,
    jobs: list[str],
    on_error: Callable[[BaseException], None],
    delay: int = 300,
) -> None:
    """Roda ``action(diálogo)`` assim que um diálogo NOVO estiver pronto.

    Se a ação levantar, o erro vai para ``on_error`` e o diálogo é fechado à
    força — senão o teste ficaria preso nele. ``jobs`` recebe cada agendamento,
    para o ``tearDown`` cancelar.
    """
    already_open = set(map(str, open_dialogs(window)))
    deadline = time.monotonic() + WAIT_LIMIT_SECONDS

    def run() -> None:
        new = [dialog for dialog in open_dialogs(window) if str(dialog) not in already_open]
        if new and str(new[-1].grab_current()) == str(new[-1]):
            _act(new[-1], action, on_error)
        elif time.monotonic() < deadline:
            jobs.append(window.after(_RETRY_MS, run))
        else:
            on_error(AssertionError("nenhum diálogo ficou pronto"))
            for dialog in new:
                dialog.destroy()

    jobs.append(window.after(delay, run))


def _act(
    dialog: ctk.CTkToplevel, action: Callable[[ctk.CTkToplevel], None], on_error: Callable[[BaseException], None]
) -> None:
    try:
        action(dialog)
    except BaseException as exc:  # noqa: BLE001 - relançado no tearDown de quem agendou
        on_error(exc)
        if dialog.winfo_exists():
            dialog.destroy()
