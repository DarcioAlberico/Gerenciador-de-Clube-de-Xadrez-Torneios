"""Membros — exportar evolução, modelo de importação e importar planilha (B-6).

Os três rodam fora da thread da UI e desabilitam o próprio botão enquanto
rodam (``busy_widget``, F5.9): antes dava para disparar a mesma importação
duas vezes clicando de novo enquanto a primeira ainda lia o arquivo.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog
from typing import Any

from ...i18n import t
from .controller import MembersController

EVOLUTION_SUFFIXES = frozenset({".csv", ".xlsx", ".pdf"})
TEMPLATE_SUFFIXES = frozenset({".csv", ".xlsx"})


def with_known_suffix(path: Path, allowed: frozenset[str]) -> Path:
    """Extensão desconhecida (ou nenhuma) vira ``.xlsx``."""
    return path if path.suffix.lower() in allowed else path.with_suffix(".xlsx")


def import_summary(result: dict[str, Any], limit: int = 12) -> str:
    mensagem = t("members.import.done", imported=result.get("imported", 0), skipped=result.get("skipped", 0))
    erros = list(result.get("errors") or [])
    if erros:
        mensagem += "\n\n" + t("members.import.errors") + "\n" + "\n".join(erros[:limit])
    return mensagem


class MemberFiles:
    def __init__(self, host: Any, controller: MembersController, on_imported: Callable[[], None]) -> None:
        self.host = host
        self.controller = controller
        self.on_imported = on_imported
        self.buttons: dict[str, Any] = {}

    def export_evolution(self, member: dict[str, Any] | None) -> None:
        try:
            member_id = self.controller.require_member(member["id"] if member else None)
        except Exception as exc:
            self.host._show_error(exc)
            return
        nome = self.host._safe_filename(str(member["name"] if member else ""), "membro")
        escolhido = filedialog.asksaveasfilename(
            title=t("members.files.evolution_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile=f"{nome}_evolucao.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv"), ("PDF", "*.pdf"), (t("members.files.all"), "*.*")],
        )
        if not escolhido:
            return
        caminho = with_known_suffix(Path(escolhido), EVOLUTION_SUFFIXES)
        self.host._run_background(
            lambda: self.controller.export_evolution(member_id, caminho),
            lambda _r: self.host._show_info(t("members.files.evolution_done", path=caminho)),
            t("members.files.evolution_busy"),
            busy_widget=self.buttons.get("evolution"),
        )

    def export_template(self) -> None:
        escolhido = filedialog.asksaveasfilename(
            title=t("members.files.template_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile="modelo_membros_alunos.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv"), (t("members.files.all"), "*.*")],
        )
        if not escolhido:
            return
        caminho = with_known_suffix(Path(escolhido), TEMPLATE_SUFFIXES)
        self.host._run_background(
            lambda: self.controller.export_template(caminho),
            lambda _r: self.host._show_info(t("members.files.template_done", path=caminho)),
            t("members.files.template_busy"),
            busy_widget=self.buttons.get("template"),
        )

    def import_members(self) -> None:
        escolhido = filedialog.askopenfilename(
            title=t("members.files.import_title"),
            initialdir=str(self.host._default_export_dir()),
            filetypes=[
                (t("members.files.spreadsheets"), "*.csv;*.xls;*.xlsx"),
                ("CSV", "*.csv"),
                ("Excel", "*.xls;*.xlsx"),
                (t("members.files.all"), "*.*"),
            ],
        )
        if not escolhido:
            return

        def mostrar(resultado: dict[str, Any]) -> None:
            self.on_imported()
            self.host._show_info(import_summary(resultado))

        self.host._run_background(
            lambda: self.controller.import_members(escolhido),
            mostrar,
            t("members.files.import_busy"),
            busy_widget=self.buttons.get("import"),
        )
