"""Configuração do torneio — abas "Dados gerais" e "Dados oficiais" (B-6)."""
from __future__ import annotations

from typing import Any

from src.services.constants import COMPETITION_TYPES, TOURNAMENT_SCOPES
from src.services.rating import parse_regulation_overrides

from ...components import clear_field_error, form_of, set_field_error, set_field_warning
from ...i18n import t
from ...support import CLUB_KIND_LABELS, TOURNAMENT_SCOPE_VALUES
from ..shared.options import OptionMenuState, id_name_label
from .state import (
    GENERAL_DATE_KEYS,
    OFFICIAL_DATE_KEYS,
    TIME_CONTROL_KEY,
    FieldError,
    general_sections,
    official_sections,
    rating_regulation_fields,
    rating_speed_labels,
    regulation_overrides,
    repetition_warning,
    scope_ids,
    text_value,
    validate_bye_points,
    validate_dates,
    validate_rounds,
)

VALIDATED_FIELDS: tuple[str, ...] = ("rounds_count", "start_date", "end_date", "bye_points")


class GeneralTab:
    """Identificação, calendário e abrangência (escopo, formato, clube, turma)."""

    def __init__(self, view: Any) -> None:
        self.view = view
        self.host = view.host
        self.entries: dict[str, Any] = {}
        self.clubs = OptionMenuState(fallback=(t("tournament_settings.club.default"), 1))
        self.classes = OptionMenuState(none_label=t("tournament_settings.option.no_class"))
        self.competition_by_label = {rotulo: chave for chave, rotulo in COMPETITION_TYPES.items()}

    def build(self, tab: Any, tournament: dict[str, Any]) -> None:
        pilha = form_of(tab)
        for titulo, campos in general_sections():
            pilha.section(titulo)
            for chave, rotulo, dica in campos:
                if chave in GENERAL_DATE_KEYS:
                    entrada = pilha.date(rotulo)
                elif chave == TIME_CONTROL_KEY:
                    entrada = pilha.field(rotulo, self.host._make_time_control_menu)
                else:
                    entrada = pilha.text(rotulo, placeholder=dica)
                entrada.insert(0, str(tournament.get(chave) or ""))
                self.entries[chave] = entrada

        pilha.section(t("tournament_settings.section.scope"))
        self.scope_option = pilha.select(
            t("tournament_settings.field.scope"), list(TOURNAMENT_SCOPE_VALUES),
            command=lambda _v: self.refresh_scope_state(),
        )
        self.scope_option.set(TOURNAMENT_SCOPES[self.host._tournament_scope_key(tournament)])
        self.competition_option = pilha.select(
            t("tournament_settings.field.competition"), list(self.competition_by_label),
            command=lambda _v: self.view.refresh_team_state(),
        )
        self.competition_option.set(
            COMPETITION_TYPES.get(tournament.get("competition_type", "individual"), COMPETITION_TYPES["individual"])
        )
        rotulo_clube = lambda c: (  # noqa: E731
            f"{c['id']} - {c['name'] or t('tournament_settings.club.unnamed')} "
            f"({CLUB_KIND_LABELS.get(c.get('kind', 'club'), c.get('kind', ''))})"
        )
        valores = self.clubs.load(self.view.controller.clubs(), rotulo_clube)
        self.club_option = pilha.select(
            t("tournament_settings.field.club"), valores, command=lambda _v: self.reload_classes()
        )
        self.club_option.set(self.clubs.label_for(int(tournament.get("club_id") or 1)))
        self.class_option = pilha.select(t("tournament_settings.field.class"), [t("tournament_settings.option.no_class")])
        self.reload_classes(tournament.get("class_id"))
        self.refresh_scope_state()

    def reload_classes(self, selected: Any = None) -> None:
        turmas = self.view.controller.classes(self.clubs.id_for(self.club_option.get()))
        self.class_option.configure(values=self.classes.load(turmas, id_name_label))
        self.class_option.set(self.classes.label_for(selected))

    def scope(self) -> str:
        return TOURNAMENT_SCOPE_VALUES[self.scope_option.get()]

    def is_team(self) -> bool:
        return self.competition_by_label.get(self.competition_option.get()) == "team"

    def refresh_scope_state(self) -> None:
        escopo = self.scope()
        self.club_option.configure(state="normal" if escopo in {"club", "class"} else "disabled")
        self.class_option.configure(state="normal" if escopo == "class" else "disabled")

    def collect(self, pairing_method: str) -> dict[str, Any]:
        """O payload do torneio, já validado. ``FieldError`` marca o campo recusado."""
        dados = {chave: entrada.get() for chave, entrada in self.entries.items()}
        for chave in VALIDATED_FIELDS:
            clear_field_error(self.entries[chave])
        try:
            rodadas = validate_rounds(str(dados.get("rounds_count", "")))
            aviso = repetition_warning(pairing_method, self.view.controller.active_players(), rodadas)
            if aviso:
                no_campo, no_toast = aviso
                set_field_warning(self.entries["rounds_count"], no_campo)
                self.host._show_toast(no_toast, kind="warning", duration_ms=6000)
            validate_bye_points(str(dados.get("bye_points", "")))
            validate_dates(self.entries["start_date"].value(), self.entries["end_date"].value())
        except FieldError as erro:
            set_field_error(self.entries[erro.field], erro.message)
            raise
        clube, turma = scope_ids(
            self.scope(), self.clubs.id_for(self.club_option.get()), self.classes.id_for(self.class_option.get())
        )
        dados.update(
            scope=self.scope(),
            competition_type=self.competition_by_label[self.competition_option.get()],
            club_id=clube,
            class_id=turma,
        )
        return dados


class OfficialTab:
    """Identificação oficial, organização, contato, prazos/taxas e regulamento de rating."""

    def __init__(self, view: Any) -> None:
        self.view = view
        self.host = view.host
        self.entries: dict[str, Any] = {}
        self.regulation_entries: dict[str, Any] = {}

    def build(self, tab: Any, settings: dict[str, Any]) -> None:
        pilha = form_of(tab)
        for titulo, campos in official_sections():
            pilha.section(titulo)
            for chave, rotulo, dica in campos:
                # Data de corte era texto livre (RGS-07): a exportação publicava o que viesse.
                entrada = pilha.date(rotulo) if chave in OFFICIAL_DATE_KEYS else pilha.text(rotulo, placeholder=dica)
                entrada.insert(0, text_value(settings.get(chave)))
                self.entries[chave] = entrada

        # O ritmo decide a LISTA de rating usada e o perfil do regulamento (FED-07).
        pilha.section(t("tournament_settings.section.rating"))
        rotulos = rating_speed_labels()
        self.speed_option = pilha.select(t("tournament_settings.field.rating_speed"), list(rotulos.values()))
        self.speed_option.set(rotulos.get(str(settings.get("rating_speed") or ""), rotulos[""]))

        # O regulamento da CBX não é publicado em formato legível pelo programa: o
        # perfil sai editável, e o relatório diz que veio daqui.
        gravados = parse_regulation_overrides(settings.get("rating_regulation")).get("cbx", {})
        pilha.section(t("tournament_settings.section.regulation"))
        for chave, rotulo, dica in rating_regulation_fields():
            entrada = pilha.text(rotulo, placeholder=dica)
            valor = gravados.get(chave)
            entrada.insert(0, "" if valor in (None, "") else str(valor))
            self.regulation_entries[chave] = entrada

    def collect(self) -> dict[str, Any]:
        rotulo_para_ritmo = {rotulo: chave for chave, rotulo in rating_speed_labels().items()}
        dados: dict[str, Any] = {chave: entrada.get() for chave, entrada in self.entries.items()}
        dados["rating_speed"] = rotulo_para_ritmo.get(self.speed_option.get(), "")
        dados["rating_regulation"] = regulation_overrides(
            {chave: entrada.get() for chave, entrada in self.regulation_entries.items()}
        )
        return dados
