"""Configuração do torneio — aba "Regras e desempates" (B-6).

Correção que veio com a migração: o cabeçalho "Por equipes" saía **vazio**,
logo antes de "Byes solicitados", e os campos de equipe apareciam embaixo da
seção de byes. Agora cada seção tem os seus campos.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import PAIRING_SYSTEMS, TIEBREAK_ENGINES
from src.services.pairing import (
    DEFAULT_PLAYER_TIEBREAKS,
    DEFAULT_TEAM_TIEBREAKS,
    PLAYER_TIEBREAKS,
    TEAM_TIEBREAKS,
    parse_player_tiebreak_sequence,
    parse_team_tiebreak_sequence,
    serialize_tiebreak_sequence,
)
from src.services.pairing.acceleration import acceleration_spec
from src.services.pairing.tiebreak_engine import LEGACY_ENGINE_CHOICE_HINT
from src.services.pairing.tiebreak_engine_limits import informative_notes

from ...components import form_of
from ...i18n import t
from ...support import (
    ACCELERATION_METHODS,
    INITIAL_ORDER_OPTIONS,
    PAIRING_METHODS,
    TEAM_PAIRING_METHODS,
    TEAM_STANDING_CRITERIA,
    TOURNAMENT_FLAG_FIELDS,
    TOURNAMENT_PROFILES,
    TOURNAMENT_TYPES,
)
from ..tournament_widgets import TiebreakSequenceEditor
from .state import (
    SCHEME_TO_KEY,
    acceleration_custom_labels,
    acceleration_defaults,
    custom_acceleration,
    flag_keys,
    flag_labels,
    initial_color_labels,
    requested_bye_fields,
    team_fields,
    text_value,
)


def _inverse(mapa: dict[str, str]) -> dict[str, str]:
    """Rótulo de tela → chave gravada."""
    return {rotulo: chave for chave, rotulo in mapa.items()}


class RulesTab:
    def __init__(self, view: Any) -> None:
        self.view = view
        self.host = view.host
        self.entries: dict[str, Any] = {}
        self.flags: dict[str, ctk.CTkCheckBox] = {}
        self.custom_entries: dict[str, ctk.CTkEntry] = {}
        self.options: dict[str, tuple[Any, dict[str, str]]] = {}  # chave gravada → (menu, rótulo→valor)

    # ---- Montagem --------------------------------------------------------- #

    def _menu(
        self, pilha: Any, key: str, label: str, mapa: dict[str, str], current: Any, default: str, **kwargs: Any
    ) -> Any:
        menu = pilha.select(label, list(mapa.values()), **kwargs)
        menu.set(mapa.get(current, mapa[default]))
        self.options[key] = (menu, _inverse(mapa))
        return menu

    def build(self, tab: Any, settings: dict[str, Any]) -> None:
        pilha = form_of(tab)
        s = settings.get

        pilha.section(t("tournament_settings.section.pairing"))
        self._menu(pilha, "initial_order", t("tournament_settings.field.initial_order"),
                   INITIAL_ORDER_OPTIONS, s("initial_order", "rating"), "rating",
                   help_text=t("tournament_settings.help.initial_order"))
        self._menu(pilha, "tournament_profile", t("tournament_settings.field.tournament_profile"),
                   TOURNAMENT_PROFILES, s("tournament_profile", "free"), "free")
        self._menu(pilha, "tournament_type", t("tournament_settings.field.tournament_type"),
                   TOURNAMENT_TYPES, s("tournament_type", "real"), "real")
        self._menu(pilha, "pairing_method", t("tournament_settings.field.pairing_method"),
                   PAIRING_METHODS, s("pairing_method", "swiss"), "swiss")
        self._menu(pilha, "pairing_system", t("tournament_settings.field.pairing_system"),
                   PAIRING_SYSTEMS, s("pairing_system", "gacrux_swiss"), "gacrux_swiss")
        # Cor inicial (RGS-14): sorteada quando o torneio nasce; a mesma na prévia,
        # na geração e no Gacrux. Torneio antigo com R1 mostra a da R1.
        self._menu(pilha, "initial_color", t("tournament_settings.field.initial_color"),
                   initial_color_labels(), self.view.controller.initial_color(settings), "W",
                   help_text=t("tournament_settings.help.initial_color"))
        self._menu(pilha, "tiebreak_engine", t("tournament_settings.field.tiebreak_engine"),
                   TIEBREAK_ENGINES, s("tiebreak_engine", "gacrux"), "gacrux",
                   help_text=LEGACY_ENGINE_CHOICE_HINT)

        # Bye SOLICITADO (ARB-04): vale para o individual. A ajuda quebra à mão —
        # `note()` não tem `wraplength` e texto longo alarga o painel (B-8).
        pilha.section(t("tournament_settings.section.requested_byes"), help_text=t("tournament_settings.help.requested_byes"))
        for chave, rotulo, dica in requested_bye_fields():
            entrada = pilha.text(rotulo, placeholder=dica)
            entrada.insert(0, str(s(chave, 0) or 0))
            self.entries[chave] = entrada

        pilha.section(t("tournament_settings.section.teams"), help_text=t("tournament_settings.help.teams"))
        for chave, rotulo, dica in team_fields():
            entrada = pilha.text(rotulo, placeholder=dica)
            entrada.insert(0, text_value(s(chave)))
            self.entries[chave] = entrada
        self._menu(pilha, "team_pairing_method", t("tournament_settings.field.team_pairing_method"),
                   TEAM_PAIRING_METHODS, s("team_pairing_method", "swiss"), "swiss")
        self._menu(pilha, "team_standing_primary", t("tournament_settings.field.team_standing_primary"),
                   TEAM_STANDING_CRITERIA, s("team_standing_primary", "match_points"), "match_points")
        self._menu(pilha, "team_standing_secondary", t("tournament_settings.field.team_standing_secondary"),
                   TEAM_STANDING_CRITERIA, s("team_standing_secondary", "game_points"), "game_points")
        self.fixed_order_check = pilha.widget(ctk.CTkCheckBox(tab, text=t("tournament_settings.field.team_fixed_board_order")))
        if s("team_fixed_board_order", 1):
            self.fixed_order_check.select()

        pilha.section(t("tournament_settings.section.flags"))
        rotulos = flag_labels()
        for chave in flag_keys(TOURNAMENT_FLAG_FIELDS):
            caixa = pilha.widget(ctk.CTkCheckBox(tab, text=rotulos.get(chave, chave)))
            if s(chave):
                caixa.select()
            self.flags[chave] = caixa

        self._build_acceleration(tab, pilha, settings)
        self._build_tiebreaks(tab, settings)

    def _build_acceleration(self, tab: Any, pilha: Any, settings: dict[str, Any]) -> None:
        espec = acceleration_spec(settings.get("acceleration_method", "none"))
        atual = SCHEME_TO_KEY.get(espec.get("scheme", "none"), "none")
        pilha.section(t("tournament_settings.section.acceleration"))
        self.acceleration_map = _inverse(ACCELERATION_METHODS)
        self.acceleration_option = pilha.select(
            t("tournament_settings.field.acceleration"), list(self.acceleration_map),
            command=lambda _v: self.refresh_acceleration_state(),
        )
        self.acceleration_option.set(ACCELERATION_METHODS.get(atual, ACCELERATION_METHODS["none"]))
        quadro = pilha.widget(ctk.CTkFrame(tab, fg_color="transparent"))
        padroes = acceleration_defaults(espec)
        for coluna, (chave, rotulo) in enumerate(acceleration_custom_labels()):
            quadro.grid_columnconfigure(coluna, weight=1)
            margem = (0 if coluna == 0 else 8, 0)
            ctk.CTkLabel(quadro, text=rotulo).grid(row=0, column=coluna, padx=margem, pady=(0, 2), sticky="w")
            entrada = ctk.CTkEntry(quadro, width=110)
            entrada.grid(row=1, column=coluna, padx=margem, pady=(0, 4), sticky="ew")
            entrada.insert(0, padroes[chave])
            self.custom_entries[chave] = entrada
        self.refresh_acceleration_state()

    def _build_tiebreaks(self, tab: Any, settings: dict[str, Any]) -> None:
        # Sequência salva → códigos + parâmetros por critério (TBK-04): sem os
        # parâmetros, o corte configurado sumia ao reabrir a tela.
        individual = parse_player_tiebreak_sequence(settings.get("tiebreak_sequence"))
        self.tiebreak_editor = TiebreakSequenceEditor(
            tab, PLAYER_TIEBREAKS, DEFAULT_PLAYER_TIEBREAKS,
            [item["code"] for item in individual], {item["code"]: item.get("params", {}) for item in individual},
            informative_notes(),
        )
        self.host._settings_stack(
            tab, self.tiebreak_editor, label=t("tournament_settings.section.tiebreaks"), section=True,
            help_text=t("tournament_settings.help.tiebreaks"),
        )
        equipes = parse_team_tiebreak_sequence(settings.get("team_tiebreak_sequence"))
        self.team_tiebreak_editor = TiebreakSequenceEditor(
            tab, TEAM_TIEBREAKS, DEFAULT_TEAM_TIEBREAKS,
            [item["code"] for item in equipes], {item["code"]: item.get("params", {}) for item in equipes},
            informative_notes(team=True),
        )
        self.host._settings_stack(
            tab, self.team_tiebreak_editor, label=t("tournament_settings.section.team_tiebreaks"), section=True,
            help_text=t("tournament_settings.help.team_tiebreaks"),
        )

    # ---- Estado ----------------------------------------------------------- #

    def refresh_acceleration_state(self) -> None:
        personalizada = self.acceleration_map.get(self.acceleration_option.get()) == "custom"
        for entrada in self.custom_entries.values():
            entrada.configure(state="normal" if personalizada else "disabled")

    def team_widgets(self) -> list[Any]:
        """O que só vale no formato "Equipes" (a aba Dados gerais decide)."""
        menus = [self.options[chave][0] for chave in ("team_pairing_method", "team_standing_primary", "team_standing_secondary")]
        return [self.entries[chave] for chave, _, _ in team_fields()] + menus + [self.fixed_order_check]

    def pairing_method(self) -> str:
        menu, mapa = self.options["pairing_method"]
        return mapa.get(menu.get(), "swiss")

    # ---- Coleta ----------------------------------------------------------- #

    def collect(self) -> dict[str, Any]:
        dados: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.entries.items()}
        for chave, (menu, mapa) in self.options.items():
            dados[chave] = mapa[menu.get()]
        dados["tiebreak_sequence"] = serialize_tiebreak_sequence(self.tiebreak_editor.get_sequence())
        dados["team_tiebreak_sequence"] = serialize_tiebreak_sequence(self.team_tiebreak_editor.get_sequence())
        dados["team_fixed_board_order"] = self.fixed_order_check.get()
        metodo = self.acceleration_map[self.acceleration_option.get()]
        if metodo == "custom":
            metodo = custom_acceleration(
                self.custom_entries["rounds"].get(),
                self.custom_entries["bonus"].get(),
                self.custom_entries["upper"].get(),
            )
        dados["acceleration_method"] = metodo
        for chave, caixa in self.flags.items():
            dados[chave] = caixa.get()
        return dados
