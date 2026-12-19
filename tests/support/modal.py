"""Agir dentro de um diálogo bloqueante (``wait_window``) como o usuário agiria.

Quem abre o diálogo fica preso até ele fechar; a ação do teste precisa ser
agendada antes. Com espera fixa ("300 ms e clica"), a máquina ocupada ainda não
tinha aberto o diálogo, ou ainda o montava, a ação se perdia e o teste esperava
para sempre. O diálogo está pronto quando prende o foco (``grab``) e continua
visível por três conferências: logo depois de abrir, o CustomTkinter esconde a
janela para pintar a barra de título, e uma tecla enviada nesse instante some.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

WAIT_LIMIT_SECONDS = 60.0
_RETRY_MS = 50
_STEADY_CHECKS = 3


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

    Se a ação levantar, ou não fechar o diálogo, o erro vai para ``on_error`` e
    o diálogo é fechado à força — senão o teste ficaria preso nele. ``jobs`` recebe cada agendamento,
    para o ``tearDown`` cancelar.
    """
    already_open = set(map(str, open_dialogs(window)))
    deadline = time.monotonic() + WAIT_LIMIT_SECONDS
    steady = 0

    def schedule(ms: int, step: Callable[[], None]) -> None:
        jobs.append(window.after(ms, step))

    def run() -> None:
        nonlocal steady
        new = [dialog for dialog in open_dialogs(window) if str(dialog) not in already_open]
        steady = steady + 1 if new and _is_usable(new[-1]) else 0
        if steady >= _STEADY_CHECKS:
            schedule(int(WAIT_LIMIT_SECONDS * 1000), lambda: _give_up(new[-1:], "a ação não fechou o diálogo", on_error))
            _act(new[-1], action, on_error)
        elif time.monotonic() < deadline:
            schedule(_RETRY_MS, run)
        else:
            _give_up(new, "nenhum diálogo ficou pronto", on_error)

    schedule(delay, run)


def _is_usable(dialog: ctk.CTkToplevel) -> bool:
    return bool(dialog.winfo_viewable()) and str(dialog.grab_current()) == str(dialog)


def _give_up(dialogs: list[ctk.CTkToplevel], reason: str, on_error: Callable[[BaseException], None]) -> None:
    still_open = [dialog for dialog in dialogs if dialog.winfo_exists()]
    if still_open or not dialogs:
        on_error(AssertionError(reason))
    for dialog in still_open:
        dialog.destroy()


def _act(
    dialog: ctk.CTkToplevel, action: Callable[[ctk.CTkToplevel], None], on_error: Callable[[BaseException], None]
) -> None:
    try:
        action(dialog)
    except BaseException as exc:  # noqa: BLE001 - relançado no tearDown de quem agendou
        on_error(exc)
        if dialog.winfo_exists():
            dialog.destroy()
