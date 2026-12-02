"""Trocar o TPN de uma equipe (EQ-01.5) — o diálogo.

A regra mora no serviço (`TeamService.swap_pairing_numbers`): motivo
obrigatório, só entre rodadas, nunca no todos-contra-todos. O diálogo usa a
mesma checagem de motivo antes do clique e mostra o recado nele mesmo, sem
fechá-lo — fechar apagaria o que já foi digitado.
"""
from __future__ import annotations

from typing import Any

from src.services.constants import AppError

from ....components import Dialog, FormStack, actions_bar, text_area
from ....i18n import t
from ....support import THEME_DANGER
from .controller import TeamsController


def open_tpn_swap(host: Any, controller: TeamsController, team_id: int, *, on_done: Any = None) -> None:
    """Abre o diálogo. Levanta ``AppError`` (antes de abrir) quando não há o que trocar."""
    equipe, outras = controller.tpn_swap_options(team_id)

    dialog = Dialog(host, t("teams.tpn.title"), size=(520, 420), resizable=False)
    pilha = FormStack(dialog)
    pilha.section(
        t("teams.tpn.heading", name=equipe["name"], tpn=int(equipe["pairing_number"])),
        help_text=t("teams.tpn.help"),
    )
    outra = pilha.select(t("teams.tpn.field.other"), list(outras))
    motivo = pilha.field(t("teams.tpn.field.reason"), lambda box: text_area(box, height=80))
    aviso = pilha.note("")
    aviso.configure(text_color=THEME_DANGER)

    def confirmar() -> None:
        texto = " ".join(motivo.get("1.0", "end").split())
        erro = controller.tpn_reason_error(texto)
        if erro:
            aviso.configure(text=erro)
            return
        try:
            controller.swap_tpn(team_id, outras[outra.get()], texto)
        except AppError as exc:
            aviso.configure(text=str(exc))
            return
        dialog.close()
        if on_done is not None:
            on_done()
        host._show_toast(t("teams.tpn.toast.done"), kind="success")

    actions_bar(dialog, primary=(t("teams.tpn.action"), confirmar), close_text=t("dialog.cancel"))
