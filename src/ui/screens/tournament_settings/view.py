"""Configuração do torneio — a tela (B-6): seis abas e o rodapé de ações.

Antes: um método de 950 linhas em ``tournament_settings_ui.py``. Agora cada
aba é uma classe com ``build`` e ``collect`` (``general``, ``rules``,
``prizes_schedule``), a validação é ``state`` e a gravação passa pelo
``TournamentSettingsController``. O que continua no mixin é o que outras telas
e os testes alcançam pelo app: ``_settings_tab``/``_settings_stack`` (a tela
de Configurações gerais usa), ``_confirm_configuration`` (os testes trocam) e
a seção de "mudanças perigosas" (RGS-20), que grava sozinha.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import AppError
from src.services.tournament_configuration import Confirmacao, PerfilTorneio

from ...components import FormStack, form_of, primary_button, secondary_button
from ...i18n import t
from .controller import TournamentSettingsController
from .general import GeneralTab, OfficialTab
from .prizes_schedule import PrizesTab, ScheduleTab
from .rules import RulesTab


class TournamentSettingsMixin:
    @staticmethod
    def _settings_tab(tabview: ctk.CTkTabview, name: str) -> ctk.CTkScrollableFrame:
        """Aba rolável no tabview, já com a pilha de formulário (``FormStack``).

        Quem tem o painel na mão alcança a mesma pilha por ``form_of``: dois
        contadores de linha sobre o mesmo grid é como o formulário se desalinha.
        """
        tab = tabview.add(name)
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(0, weight=1)
        panel = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        panel.grid(row=0, column=0, sticky="nsew")
        FormStack(panel)
        return panel

    @staticmethod
    def _settings_stack(
        panel: ctk.CTkScrollableFrame,
        widget: Any,
        *,
        label: str = "",
        section: bool = False,
        help_text: str = "",
    ) -> Any:
        """Empilha (rótulo + ajuda + widget) na pilha do painel — para editores que não são campos."""
        pilha = form_of(panel)
        if section:
            pilha.section(label, help_text=help_text)
            return pilha.place(widget, "widget")
        return pilha.widget(widget, label=label, help_text=help_text)

    def _build_dangerous_changes_section(self: Any, tab: Any, settings: dict[str, Any]) -> None:
        """Aba Avançado: "Permitir mudanças perigosas", gravando sozinha (RGS-20).

        Saiu da aba Regras porque era a rota do incidente: ligada junto com o
        formulário, ficava gravada pela metade quando outro campo era recusado.
        """
        pilha = form_of(tab)
        pilha.section(t("tournament_settings.dangerous.section"), help_text=t("tournament_settings.dangerous.section_help"))
        caixa = ctk.CTkCheckBox(tab, text=t("tournament_settings.dangerous.check"))
        pilha.widget(caixa, help_text=t("tournament_settings.dangerous.check_help"))
        if settings.get("allow_dangerous_changes"):
            caixa.select()
        self._dangerous_changes_check = caixa
        controlador = TournamentSettingsController(self, int(self.current_tournament_id))

        def voltar(ligar: bool) -> None:
            if ligar:
                caixa.deselect()
            else:
                caixa.select()

        def alternar() -> None:
            ligar = bool(caixa.get())
            try:
                confirmacoes = controlador.plan_dangerous(ligar)
                motivo = ""
                if confirmacoes:
                    resposta = self._confirm_configuration(confirmacoes)
                    if resposta is None:
                        voltar(ligar)
                        return
                    motivo = resposta
                controlador.save_dangerous(ligar, confirmacoes, motivo)
                self._show_toast(
                    t("tournament_settings.dangerous.on") if ligar else t("tournament_settings.dangerous.off"),
                    kind="success",
                )
            except Exception as exc:
                voltar(ligar)
                self._show_error(exc)

        caixa.configure(command=alternar)
        self._disable_if_unauthorized(caixa, "tournament_write")

    def _confirm_configuration(self, confirmacoes: list[Confirmacao]) -> str | None:
        """UM diálogo com todas as confirmações do plano (RGS-09).

        ``None`` se o árbitro cancelou; senão, o motivo digitado (vazio quando
        nenhuma confirmação pede motivo).
        """
        from ...components.dialogs import confirm_dialog, reason_dialog

        itens = "\n\n".join(f"• {item.mensagem}" for item in confirmacoes)
        titulo = t("tournament_settings.confirm.title")
        if any(item.exige_motivo for item in confirmacoes):
            return reason_dialog(
                self,
                titulo,
                t("tournament_settings.confirm.reason", items=itens),
                confirm_text=t("tournament_settings.action.save"),
                danger=True,
                size=(620, 300 + 60 * len(confirmacoes)),
            )
        confirmado = confirm_dialog(self, titulo, itens, danger=True, confirm_text=t("tournament_settings.action.save"))
        return "" if confirmado else None

    def show_tournament_settings(self: Any) -> None:
        if not self._require_tournament():
            return
        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            self._show_error(AppError(t("tournament.error.select_valid")))
            return
        self._tournament_settings_view = TournamentSettingsView(self, tournament)
        self._tournament_settings_view.build()


class TournamentSettingsView:
    def __init__(self, host: Any, tournament: dict[str, Any]) -> None:
        self.host = host
        self.tournament = tournament
        self.controller = TournamentSettingsController(host, int(tournament["id"]))
        self.general = GeneralTab(self)
        self.official = OfficialTab(self)
        self.rules = RulesTab(self)
        self.prizes = PrizesTab(self)
        self.schedule = ScheduleTab(self)

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        settings = self.controller.settings()
        host._clear_content()
        host._page_title(
            t("tournament_settings.title"),
            t("tournament_settings.subtitle", name=self.tournament["name"], scope=host._tournament_scope_text(self.tournament)),
        )
        host._build_tournament_nav("settings")
        container = ctk.CTkFrame(host.content, fg_color="transparent")
        container.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(0, weight=1)
        abas = ctk.CTkTabview(container)
        abas.grid(row=0, column=0, sticky="nsew")
        tab_general = host._settings_tab(abas, t("tournament_settings.tab.general"))
        tab_official = host._settings_tab(abas, t("tournament_settings.tab.official"))
        tab_rules = host._settings_tab(abas, t("tournament_settings.tab.rules"))
        tab_prizes = host._settings_tab(abas, t("tournament_settings.tab.prizes"))
        tab_reports = host._settings_tab(abas, t("tournament_settings.tab.reports"))
        # RGS-20: "mudanças perigosas" mora longe das regras do dia a dia e grava
        # sozinha — não vai junto com o "Salvar" do formulário.
        tab_advanced = host._settings_tab(abas, t("tournament_settings.tab.advanced"))

        self.general.build(tab_general, self.tournament)
        self.official.build(tab_official, settings)
        self.rules.build(tab_rules, settings)
        host._build_friendly_mode_section(tab_advanced, settings)  # MA-07
        host._build_dangerous_changes_section(tab_advanced, settings)
        self.refresh_team_state()
        self.prizes.build(tab_prizes, settings)
        self.schedule.build(tab_reports, self.tournament)
        self._build_actions(container, (tab_general, tab_official, tab_rules, tab_prizes, tab_reports))

    def _build_actions(self, container: Any, abas: tuple[Any, ...]) -> None:
        host = self.host
        acoes = ctk.CTkFrame(container, fg_color="transparent")
        acoes.grid(row=1, column=0, pady=(10, 0), sticky="e")
        for rotulo, comando, fabrica in (
            (t("tournament_settings.action.save"), self.save, primary_button),
            (t("tournament_settings.action.save_as_new"), self.save_as_new, secondary_button),
            (t("tournament_settings.action.referees"), host.show_tournament_referees_dialog, secondary_button),
        ):
            botao = fabrica(acoes, rotulo, comando)
            botao.pack(side="right", padx=(8, 0))
            host._disable_if_unauthorized(botao, "tournament_write")
        # Enter em qualquer campo de qualquer aba salva (F5.10): as abas dividem
        # um rodapé só, então a ação primária é a mesma para todas.
        for aba in abas:
            form_of(aba).submit(self.save)

    def refresh_team_state(self) -> None:
        estado = "normal" if self.general.is_team() else "disabled"
        for widget in self.rules.team_widgets():
            try:
                widget.configure(state=estado)
            except Exception:
                pass  # silencioso: widget sem a opção state, rótulo ou moldura: não há o que travar (nada a tratar)

    # ---- Coleta e gravação ------------------------------------------------ #

    def payloads(self) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        """(torneio, configurações, agenda) já validados; recusa antes de ler (RGS-06)."""
        # Campo de data inválido devolve "" no get(): salvar assim apagaria a
        # data gravada. Recusa antes de ler o formulário.
        self.host._refuse_invalid_dates(
            self.general.entries,
            {**self.official.entries, **self.rules.entries, **self.prizes.entries},
            self.schedule.date_entries(),
        )
        torneio = self.general.collect(self.rules.pairing_method())
        configuracoes: dict[str, Any] = {}
        for aba in (self.official, self.rules, self.prizes):
            configuracoes.update(aba.collect())
        return torneio, configuracoes, self.schedule.collect()

    def save(self) -> None:
        host = self.host
        try:
            torneio, configuracoes, agenda = self.payloads()
            perfil = PerfilTorneio(torneio, configuracoes, agenda)
            premios = self.prizes.prize_editor.get_rows()
            categorias = self.prizes.category_editor.get_rows()
            colunas = self.schedule.columns_editor.get_columns()
            # RGS-09: o serviço valida TUDO e devolve de uma vez o que confirmar.
            confirmacoes = self.controller.plan(perfil, premios, categorias, colunas)
            motivo = ""
            if confirmacoes:
                resposta = host._confirm_configuration(confirmacoes)
                if resposta is None:
                    return
                motivo = resposta
            # RGS-08: uma gravação só, depois de um backup.
            self.controller.save(perfil, premios, categorias, colunas, confirmacoes, motivo)
        except Exception as exc:
            host._show_error(exc)
            return
        host._set_current_tournament(self.controller.tournament_id)
        host._show_toast(t("tournament_settings.toast.saved"), kind="success")
        host.show_tournament_settings()

    def save_as_new(self) -> None:
        host = self.host
        try:
            torneio, configuracoes, agenda = self.payloads()
            nome = host._ask_string(t("tournament_settings.new.title"), t("tournament_settings.new.prompt"))
            if nome is None:
                return
            if nome.strip():
                torneio["name"] = nome.strip()
            novo = self.controller.create_from_profile(torneio, configuracoes, agenda)
        except Exception as exc:
            host._show_error(exc)
            return
        host._set_current_tournament(novo)
        host._show_info(t("tournament_settings.new.done"))
        host.show_tournament_settings()
