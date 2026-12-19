"""Central do torneio — a tela (B-6). O resumo vem pronto de [`central_state.py`](central_state.py)."""
from __future__ import annotations

import customtkinter as ctk

from src.services.constants import AppError

from ...components import secondary_button
from ...i18n import t
from ...support import THEME_TEXT_MAIN, THEME_TEXT_SUB, font_section
from .central_state import summary_rows


class TournamentCentralMixin:
    def show_tournament_dashboard(self) -> None:
        if not self._require_tournament():
            return
        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            self._show_error(AppError(t("tournament.error.select_valid")))
            return

        settings = self.db.get_tournament_settings(self.current_tournament_id) or {}
        por_equipes = str(tournament.get("competition_type") or "individual") == "team"
        rows = summary_rows(
            tournament,
            rounds_generated=len(self.db.list_rounds(self.current_tournament_id)),
            players=len(self.db.list_players(self.current_tournament_id, active_only=False)),
            settings=settings,
            teams=len(self.db.list_teams(self.current_tournament_id)) if por_equipes else None,
        )

        self._clear_content()
        self._page_title(
            t("central.title"),
            t("central.subtitle", name=tournament["name"], scope=self._tournament_scope_text(tournament)),
        )
        self._build_tournament_nav("central")

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        panel = self._make_panel(body)
        panel.grid(row=0, column=0, sticky="new")
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(panel, text=t("central.summary"), font=font_section()).grid(
            row=0, column=0, padx=16, pady=(16, 8), sticky="w"
        )
        for index, (label, value) in enumerate(rows, start=1):
            linha = ctk.CTkFrame(panel, fg_color="transparent")
            linha.grid(row=index, column=0, padx=16, pady=(2, 8), sticky="ew")
            linha.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(linha, text=label, text_color=THEME_TEXT_SUB, width=84, anchor="w").grid(
                row=0, column=0, sticky="w"
            )
            ctk.CTkLabel(linha, text=value, text_color=THEME_TEXT_MAIN, anchor="w", wraplength=260).grid(
                row=0, column=1, sticky="ew"
            )

        secondary_button(panel, t("central.back_to_list"), self.show_tournaments).grid(
            row=len(rows) + 1, column=0, padx=16, pady=(10, 16), sticky="ew"
        )
