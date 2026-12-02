"""Configuração do torneio — abas "Premiação" e "Classificação e agenda" (B-6).

Correção que veio com a migração: "Preencher agenda" com o número de rodadas
inválido mostrava a mensagem crua do Python ("invalid literal for int()");
agora diz o que corrigir.
"""
from __future__ import annotations

import textwrap
from typing import Any

import customtkinter as ctk

from src.core.database import Database
from src.services.list_layouts import DEFAULT_STANDINGS_COLUMNS, STANDINGS_COLUMNS
from src.services.prizes import PRIZE_POLICIES, PRIZE_TIE_SPLITS

from ...components import form_of, secondary_button
from ...i18n import t
from ..tournament_widgets import CategoryEditor, ColumnLayoutEditor, PrizeEditor
from .state import schedule_rounds, text_value

DEFAULT_FIRST_TIME = "08:00"
DEFAULT_DURATION = "45"
DEFAULT_BREAK = "15"


class PrizesTab:
    def __init__(self, view: Any) -> None:
        self.view = view
        self.host = view.host
        self.entries: dict[str, Any] = {}

    def build(self, tab: Any, settings: dict[str, Any]) -> None:
        host, controlador = self.host, self.view.controller
        pilha = form_of(tab)
        pilha.section(t("tournament_settings.section.prize_summary"))
        texto = pilha.text(t("tournament_settings.field.prizes"), placeholder=t("tournament_settings.hint.prizes"))
        texto.insert(0, text_value(settings.get("prizes")))
        self.entries["prizes"] = texto

        controles = ctk.CTkFrame(tab, fg_color="transparent")
        self.policy_map = {rotulo: chave for chave, rotulo in PRIZE_POLICIES.items()}
        ctk.CTkLabel(controles, text=t("tournament_settings.field.prize_policy")).grid(row=0, column=0, padx=(0, 4), sticky="w")
        self.policy_option = ctk.CTkOptionMenu(controles, values=list(self.policy_map), width=240)
        self.policy_option.grid(row=0, column=1, padx=(0, 16))
        self.policy_option.set(PRIZE_POLICIES.get(settings.get("prize_policy", "best_only"), PRIZE_POLICIES["best_only"]))
        ctk.CTkLabel(controles, text=t("tournament_settings.field.prize_tie_split")).grid(
            row=1, column=0, padx=(0, 4), pady=(6, 0), sticky="w"
        )
        self.tie_map = {rotulo: chave for chave, rotulo in PRIZE_TIE_SPLITS.items()}
        self.tie_option = ctk.CTkOptionMenu(controles, values=list(self.tie_map), width=260)
        self.tie_option.grid(row=1, column=1, padx=(0, 16), pady=(6, 0), sticky="w")
        self.tie_option.set(PRIZE_TIE_SPLITS.get(settings.get("prize_tie_split", "equal"), PRIZE_TIE_SPLITS["equal"]))
        self.exclude_withdrawn = ctk.CTkCheckBox(controles, text=t("tournament_settings.field.prize_exclude_withdrawn"))
        self.exclude_withdrawn.grid(row=1, column=2, columnspan=2, padx=(0, 4), pady=(6, 0), sticky="w")
        if settings.get("prize_exclude_withdrawn"):
            self.exclude_withdrawn.select()
        ctk.CTkLabel(controles, text=t("tournament_settings.field.prize_tax")).grid(row=0, column=2, padx=(0, 4), sticky="w")
        self.tax_entry = ctk.CTkEntry(controles, width=80)
        self.tax_entry.grid(row=0, column=3)
        self.tax_entry.insert(0, str(settings.get("prize_tax_percent", 0.0) or 0.0))
        host._settings_stack(tab, controles, label=t("tournament_settings.section.prize_distribution"), section=True)

        self.category_editor = CategoryEditor(tab, controlador.categories())
        # Linhas curtas de propósito: rótulo longo puxa a largura mínima da tela (B-8).
        host._settings_stack(
            tab, self.category_editor, label=t("tournament_settings.section.categories"), section=True,
            help_text=t("tournament_settings.help.categories"),
        )
        # Data ou só o ano (RGS-07): a idade é a que o jogador COMPLETA no ano.
        referencia = host._make_date_entry(tab, width=20, permite_ano=True)
        referencia.insert(0, str(settings.get("category_reference_date") or ""))
        aviso = textwrap.fill(controlador.category_reference_warning(), width=46)
        host._settings_stack(
            tab, referencia, label=t("tournament_settings.field.category_reference_date"),
            help_text=t("tournament_settings.help.category_reference") + (f"\n{aviso}" if aviso else ""),
        )
        self.entries["category_reference_date"] = referencia
        self.prize_editor = PrizeEditor(tab, controlador.prizes())
        host._settings_stack(tab, self.prize_editor, help_text=t("tournament_settings.help.prizes"))

    def collect(self) -> dict[str, Any]:
        dados: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.entries.items()}
        dados.update(
            prize_policy=self.policy_map[self.policy_option.get()],
            prize_tie_split=self.tie_map[self.tie_option.get()],
            prize_exclude_withdrawn=self.exclude_withdrawn.get(),
            prize_tax_percent=self.tax_entry.get(),
        )
        return dados


class ScheduleTab:
    """Colunas da classificação e datas/horários das rodadas (ORG-03)."""

    def __init__(self, view: Any) -> None:
        self.view = view
        self.host = view.host
        self.auto_entries: dict[str, Any] = {}
        self.rounds: dict[int, dict[str, Any]] = {}

    def build(self, tab: Any, tournament: dict[str, Any]) -> None:
        host, controlador = self.host, self.view.controller
        self.columns_editor = ColumnLayoutEditor(
            tab, STANDINGS_COLUMNS, DEFAULT_STANDINGS_COLUMNS, controlador.standings_columns()
        )
        host._settings_stack(
            tab, self.columns_editor, label=t("tournament_settings.section.columns"), section=True,
            help_text=t("tournament_settings.help.columns"),
        )
        painel = ctk.CTkFrame(tab, fg_color="transparent")
        painel.grid_columnconfigure(1, weight=1)
        painel.grid_columnconfigure(2, weight=1)
        host._settings_stack(tab, painel, label=t("tournament_settings.section.schedule"), section=True)

        agenda = controlador.schedule()
        primeira_data = next((str(item.get("date") or "") for item in agenda if item.get("date")), "")
        primeira_hora = next((str(item.get("time") or "") for item in agenda if item.get("time")), "")
        self._build_generator(painel, tournament, agenda, primeira_data, primeira_hora)
        for coluna, chave in enumerate(("round", "date", "time", "rest")):
            ctk.CTkLabel(painel, text=self._heading(chave)).grid(
                row=1, column=coluna, padx=0 if coluna == 0 else 6, sticky="w"
            )
        # Local e ritmo por rodada vão numa SEGUNDA linha: seis colunas não cabem
        # na janela de 800px que o `test_ui_layout` cobre (B-8).
        for indice, item in enumerate(agenda):
            self._build_round_row(painel, 2 + indice * 2, item)

    @staticmethod
    def _heading(chave: str) -> str:
        return {
            "round": t("tournament_settings.schedule.round"),
            "date": t("tournament_settings.schedule.date"),
            "time": t("tournament_settings.schedule.time"),
            "rest": t("tournament_settings.schedule.rest"),
        }[chave]

    def _build_generator(
        self, painel: Any, tournament: dict[str, Any], agenda: list[dict[str, Any]], data: str, hora: str
    ) -> None:
        host = self.host
        quadro = ctk.CTkFrame(painel, fg_color="transparent")
        quadro.grid(row=0, column=0, columnspan=3, padx=0, pady=(0, 8), sticky="ew")
        campos = (
            ("start_date", t("tournament_settings.auto.start_date"),
             str(tournament.get("start_date") or data or Database.now()[:10]), 130),
            ("first_time", t("tournament_settings.auto.first_time"), hora or DEFAULT_FIRST_TIME, 95),
            ("rounds_per_day", t("tournament_settings.auto.rounds_per_day"),
             str(tournament.get("rounds_count") or len(agenda) or 1), 100),
            ("duration", t("tournament_settings.auto.duration"), DEFAULT_DURATION, 95),
            ("break", t("tournament_settings.auto.break"), DEFAULT_BREAK, 95),
        )
        for coluna, (chave, rotulo, valor, largura) in enumerate(campos):
            quadro.grid_columnconfigure(coluna, weight=1)
            margem = (0 if coluna == 0 else 8, 0)
            ctk.CTkLabel(quadro, text=rotulo).grid(row=0, column=coluna, padx=margem, pady=(0, 2), sticky="w")
            entrada = host._make_date_entry(quadro, width=15) if chave == "start_date" else ctk.CTkEntry(quadro, width=largura)
            entrada.grid(row=1, column=coluna, padx=margem, pady=(0, 6), sticky="ew")
            entrada.insert(0, valor)
            self.auto_entries[chave] = entrada
        self.same_day_check = ctk.CTkCheckBox(
            quadro, text=t("tournament_settings.auto.same_day"), command=self.refresh_rounds_per_day
        )
        self.same_day_check.grid(row=2, column=0, columnspan=2, pady=(2, 0), sticky="w")
        self.same_day_check.select()
        self.refresh_rounds_per_day()
        botao = secondary_button(quadro, t("tournament_settings.action.fill_schedule"), self.apply_auto_schedule)
        botao.grid(row=2, column=4, padx=(8, 0), pady=(2, 0), sticky="e")
        host._disable_if_unauthorized(botao, "tournament_write")

    def _build_round_row(self, painel: Any, linha: int, item: dict[str, Any]) -> None:
        host = self.host
        rodada = int(item["round_number"])
        ctk.CTkLabel(painel, text=str(rodada)).grid(row=linha, column=0, padx=0, pady=(6, 0), sticky="w")
        data = host._make_date_entry(painel, width=12)
        data.grid(row=linha, column=1, padx=6, pady=(6, 0), sticky="w")
        data.insert(0, str(item.get("date") or ""))
        hora = ctk.CTkEntry(painel, width=80)
        hora.grid(row=linha, column=2, padx=6, pady=(6, 0), sticky="w")
        hora.insert(0, str(item.get("time") or ""))
        folga = ctk.CTkCheckBox(painel, text="", width=40)
        folga.grid(row=linha, column=3, padx=6, pady=(6, 0), sticky="w")
        if item.get("rest_day"):
            folga.select()
        detalhe = ctk.CTkFrame(painel, fg_color="transparent")
        detalhe.grid(row=linha + 1, column=1, columnspan=3, padx=6, pady=(2, 0), sticky="w")
        ctk.CTkLabel(detalhe, text=t("tournament_settings.schedule.venue")).grid(row=0, column=0, padx=(0, 4), sticky="w")
        local = ctk.CTkEntry(detalhe, width=150)
        local.grid(row=0, column=1, padx=(0, 10), sticky="w")
        local.insert(0, str(item.get("venue") or ""))
        ctk.CTkLabel(detalhe, text=t("tournament_settings.schedule.time_control")).grid(row=0, column=2, padx=(0, 4), sticky="w")
        ritmo = ctk.CTkEntry(detalhe, width=110)
        ritmo.grid(row=0, column=3, sticky="w")
        ritmo.insert(0, str(item.get("time_control") or ""))
        self.rounds[rodada] = {"date": data, "time": hora, "venue": local, "time_control": ritmo, "rest_day": folga}

    def refresh_rounds_per_day(self) -> None:
        self.auto_entries["rounds_per_day"].configure(state="disabled" if self.same_day_check.get() else "normal")

    def date_entries(self) -> list[Any]:
        return [campos["date"] for campos in self.rounds.values()]

    def apply_auto_schedule(self) -> None:
        try:
            self.host._refuse_invalid_dates(self.auto_entries["start_date"])
            rodadas = schedule_rounds(self.view.general.entries["rounds_count"].get(), self.view.tournament.get("rounds_count"))
            gerada = self.view.controller.generate_schedule(
                rounds_count=rodadas,
                start_date=self.auto_entries["start_date"].get(),
                first_time=self.auto_entries["first_time"].get(),
                round_duration_minutes=self.auto_entries["duration"].get(),
                break_minutes=self.auto_entries["break"].get(),
                rounds_per_day=rodadas if self.same_day_check.get() else self.auto_entries["rounds_per_day"].get(),
                # RG2-39: a "Folga" marcada abre um dia livre depois da rodada.
                rest_after_rounds={numero for numero, campos in self.rounds.items() if campos["rest_day"].get()},
            )
        except Exception as exc:
            self.host._show_error(exc)
            return
        for item in gerada:
            campos = self.rounds.get(int(item["round_number"]))
            if not campos:
                continue
            for chave in ("date", "time"):
                campos[chave].delete(0, "end")
                campos[chave].insert(0, str(item[chave]))

    def collect(self) -> list[dict[str, Any]]:
        return [
            {
                "round_number": rodada,
                "date": campos["date"].get(),
                "time": campos["time"].get(),
                "venue": campos["venue"].get(),
                "time_control": campos["time_control"].get(),
                "rest_day": campos["rest_day"].get(),
            }
            for rodada, campos in self.rounds.items()
        ]
