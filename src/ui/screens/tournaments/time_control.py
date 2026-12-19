"""Ritmo de jogo — o menu de ritmos e o construtor "Personalizado..." (B-6).

O menu é usado pelo formulário de criação de torneio e pela configuração do
torneio; o construtor monta o texto por ``compose_time_control`` (puro, em
[`time_control_state.py`](time_control_state.py)).
"""
from __future__ import annotations

import customtkinter as ctk

from src.services.constants import AppError

from ...components import Dialog, actions_bar, select_field
from ...i18n import t
from ...support import SIZE_BODY, THEME_TEXT_SUB
from .time_control_state import DEFAULT_PRESET, compose_time_control, custom_option, menu_values, with_value

__all__ = ["TimeControlMixin", "compose_time_control"]


class TimeControlMixin:
    def _make_time_control_menu(self, parent: ctk.CTkFrame, width: int = 230) -> ctk.CTkOptionMenu:
        var = ctk.StringVar(value=DEFAULT_PRESET)
        escolhido = [DEFAULT_PRESET]  # o último ritmo de verdade: é para ele que o cancelar volta
        menu = select_field(parent, values=menu_values(), variable=var)

        def mostrar(valor: str) -> None:
            menu.configure(values=with_value(list(menu.cget("values")), valor))
            var.set(valor)
            escolhido[0] = valor

        def on_change(choice: str) -> None:
            if choice == custom_option():
                choice = self._open_time_control_builder() or escolhido[0]
            mostrar(choice)

        menu.configure(command=on_change)

        # Quem preenche o formulário (configuração do torneio, duplicar) chama
        # ``insert(0, ritmo)`` como num CTkEntry: o ritmo salvo pode não estar
        # entre as opções, e precisa aparecer selecionado.
        def inserir(_index: int, texto: str) -> None:
            if texto:
                mostrar(texto)

        menu.insert = inserir  # type: ignore[attr-defined]
        return menu

    def _open_time_control_builder(self) -> str | None:
        dialog = Dialog(self, t("time_control.builder.title"), size=(470, 460))
        result: list[str | None] = [None]

        def campo(linha: int, rotulo: str, **opcoes: object) -> ctk.CTkEntry:
            pady = (16, 4) if linha == 0 else 4
            ctk.CTkLabel(dialog, text=rotulo).grid(row=linha, column=0, padx=16, pady=pady, sticky="w")
            entrada = ctk.CTkEntry(dialog, width=100, **opcoes)
            entrada.grid(row=linha, column=1, padx=16, pady=pady, sticky="w")
            return entrada

        base_time = campo(0, t("time_control.builder.base"))
        inc_time = campo(1, t("time_control.builder.increment"))

        adv_var = ctk.IntVar(value=0)

        def toggle_adv() -> None:
            state = "normal" if adv_var.get() else "disabled"
            moves_period_1.configure(state=state)
            time_period_2.configure(state=state)

        ctk.CTkCheckBox(
            dialog, text=t("time_control.builder.multiple"), variable=adv_var, command=toggle_adv
        ).grid(row=2, column=0, columnspan=2, padx=16, pady=(16, 4), sticky="w")

        moves_period_1 = campo(3, t("time_control.builder.moves_1"), state="disabled")
        time_period_2 = campo(4, t("time_control.builder.time_2"), state="disabled")

        ctk.CTkLabel(
            dialog,
            text=t("time_control.builder.examples"),
            justify="left",
            text_color=THEME_TEXT_SUB,
            font=ctk.CTkFont(size=SIZE_BODY),
        ).grid(row=5, column=0, columnspan=2, padx=16, pady=(15, 0), sticky="w")

        def save() -> None:
            try:
                result[0] = compose_time_control(
                    base_time.get(),
                    inc_time.get(),
                    multiple=bool(adv_var.get()),
                    moves_1=moves_period_1.get(),
                    time_2=time_period_2.get(),
                )
            except AppError as exc:
                # RG2-32: antes, `except Exception: logger.debug` — o Confirmar
                # não fazia nada e não dizia por quê.
                self._show_error(exc)
                return
            dialog.close()

        actions_bar(dialog, row=6, primary=(t("time_control.builder.confirm"), save), close_text=t("dialog.cancel"))

        dialog.wait_window()
        return result[0]
