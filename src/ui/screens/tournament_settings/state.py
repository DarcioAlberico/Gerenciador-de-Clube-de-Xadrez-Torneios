"""Configuração do torneio — dado puro (B-6): campos por aba, rótulos e validação.

Sem Tk, sem banco. A tela era um método de 950 linhas em que a validação
("rodadas inteiras ≥ 1", "data final depois da inicial", "aceleração
personalizada com números válidos") morava dentro de ``profile_payloads``,
misturada com a leitura de 40 widgets. A regra agora está aqui, testável com
valores, e a view só lê os campos e aplica.

Os rótulos dos campos são do catálogo e **não mudaram**: os testes de tela
acham os campos pelo texto ("Rodadas", "Organizador", "Ordem inicial"...).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from src.domain.numbers import NumberError, parse_decimal
from src.services.constants import AppError

from ...i18n import t

SCHEME_TO_KEY: dict[str, str] = {"none": "none", "classic": "accelerated", "custom": "custom", "baku": "baku"}
TEAM_SETTING_KEYS: tuple[str, ...] = (
    "team_boards_count",
    "team_match_win_points",
    "team_match_draw_points",
    "team_match_loss_points",
)
GENERAL_DATE_KEYS: frozenset[str] = frozenset({"start_date", "end_date"})
TIME_CONTROL_KEY = "time_control"
OFFICIAL_DATE_KEYS: frozenset[str] = frozenset({"cutoff_date"})


# ---- Rótulos e campos ------------------------------------------------------ #


def rating_speed_labels() -> dict[str, str]:
    """Ritmo para efeito de rating. Vazio = deduzir do campo "Ritmo" do torneio."""
    return {
        "": t("tournament_settings.rating_speed.auto"),
        "standard": t("tournament_settings.rating_speed.standard"),
        "rapid": t("tournament_settings.rating_speed.rapid"),
        "blitz": t("tournament_settings.rating_speed.blitz"),
    }


def initial_color_labels() -> dict[str, str]:
    """Cor inicial do torneio (RGS-14): a do nº 1 na mesa 1 da rodada 1."""
    return {"W": t("tournament_settings.initial_color.white"), "B": t("tournament_settings.initial_color.black")}


def rating_regulation_fields() -> tuple[tuple[str, str, str], ...]:
    """Parâmetros do regulamento de rating ajustáveis; em branco vale o perfil publicado."""
    return (
        ("k_new", t("tournament_settings.regulation.k_new"), t("tournament_settings.hint.example", value="40")),
        ("k_new_games", t("tournament_settings.regulation.k_new_games"), t("tournament_settings.hint.example", value="30")),
        ("k_youth", t("tournament_settings.regulation.k_youth"), t("tournament_settings.hint.example", value="40")),
        ("k_youth_max_rating", t("tournament_settings.regulation.k_youth_max_rating"), t("tournament_settings.hint.example", value="2300")),
        ("k_top", t("tournament_settings.regulation.k_top"), t("tournament_settings.hint.example", value="10")),
        ("k_top_rating", t("tournament_settings.regulation.k_top_rating"), t("tournament_settings.hint.example", value="2300")),
        ("k_default", t("tournament_settings.regulation.k_default"), t("tournament_settings.hint.example", value="20")),
        ("rating_floor", t("tournament_settings.regulation.rating_floor"), t("tournament_settings.hint.example", value="1400")),
        ("initial_min_games", t("tournament_settings.regulation.initial_min_games"), t("tournament_settings.hint.example", value="5")),
        ("initial_max_rating", t("tournament_settings.regulation.initial_max_rating"), t("tournament_settings.hint.example", value="2200")),
    )


Section = tuple[str, tuple[tuple[str, str, str], ...]]


def general_sections() -> tuple[Section, ...]:
    """Aba "Dados gerais": três perguntas — que torneio, quando, com que ritmo (P3-12)."""
    return (
        (
            t("tournament_settings.section.identification"),
            (
                ("name", t("tournament_settings.field.name"), t("tournament_settings.hint.name")),
                ("location", t("tournament_settings.field.location"), t("tournament_settings.hint.location")),
            ),
        ),
        (
            t("tournament_settings.section.calendar"),
            (
                ("start_date", t("tournament_settings.field.start_date"), ""),
                ("end_date", t("tournament_settings.field.end_date"), ""),
                ("rounds_count", t("tournament_settings.field.rounds_count"), t("tournament_settings.hint.example", value="7")),
                ("time_control", t("tournament_settings.field.time_control"), ""),
                ("bye_points", t("tournament_settings.field.bye_points"), t("tournament_settings.hint.example", value="0,5")),
            ),
        ),
    )


def official_sections() -> tuple[Section, ...]:
    """Aba "Dados oficiais": quatro seções, porque são tarefas de pessoas diferentes."""
    return (
        (
            t("tournament_settings.section.official_id"),
            (
                ("fide_event_id", t("tournament_settings.field.fide_event_id"), t("tournament_settings.hint.example", value="123456")),
                ("federation", t("tournament_settings.field.federation"), t("tournament_settings.hint.example", value="BRA")),
                ("state", t("tournament_settings.field.state"), t("tournament_settings.hint.example", value="SP")),
                ("categories", t("tournament_settings.field.categories"), t("tournament_settings.hint.example", value="Absoluto, Sub-18")),
            ),
        ),
        (
            t("tournament_settings.section.organization"),
            (
                ("organizer", t("tournament_settings.field.organizer"), t("tournament_settings.hint.organizer")),
                ("director", t("tournament_settings.field.director"), t("tournament_settings.hint.director")),
                ("chief_arbiter", t("tournament_settings.field.chief_arbiter"), t("tournament_settings.hint.chief_arbiter")),
                ("arbiters", t("tournament_settings.field.arbiters"), t("tournament_settings.hint.arbiters")),
            ),
        ),
        (
            t("tournament_settings.section.contact"),
            (
                ("website", t("tournament_settings.field.website"), "https://..."),
                ("contact_email", t("tournament_settings.field.contact_email"), "contato@exemplo.com"),
                ("comments", t("tournament_settings.field.comments"), t("tournament_settings.hint.comments")),
            ),
        ),
        (
            t("tournament_settings.section.fees"),
            (
                ("cutoff_date", t("tournament_settings.field.cutoff_date"), ""),
                ("late_entry_points", t("tournament_settings.field.late_entry_points"), t("tournament_settings.hint.example", value="0")),
                ("rating_fee_fide", t("tournament_settings.field.rating_fee_fide"), t("tournament_settings.hint.example", value="2,50")),
                ("rating_fee_cbx", t("tournament_settings.field.rating_fee_cbx"), t("tournament_settings.hint.example", value="3,00")),
                ("rating_fee_lbx", t("tournament_settings.field.rating_fee_lbx"), t("tournament_settings.hint.example", value="1,25")),
            ),
        ),
    )


def requested_bye_fields() -> tuple[tuple[str, str, str], ...]:
    """Política do bye SOLICITADO (ARB-04); 0 = sem limite."""
    return (
        ("max_requested_byes", t("tournament_settings.field.max_requested_byes"), t("tournament_settings.hint.no_limit")),
        ("last_requested_bye_round", t("tournament_settings.field.last_requested_bye_round"), t("tournament_settings.hint.no_limit")),
        ("late_tolerance_minutes", t("tournament_settings.field.late_tolerance_minutes"), t("tournament_settings.hint.late_tolerance")),
    )


def team_fields() -> tuple[tuple[str, str, str], ...]:
    return (
        ("team_boards_count", t("tournament_settings.field.team_boards_count"), t("tournament_settings.hint.example", value="4")),
        ("team_match_win_points", t("tournament_settings.field.team_match_win_points"), t("tournament_settings.hint.example", value="2")),
        ("team_match_draw_points", t("tournament_settings.field.team_match_draw_points"), t("tournament_settings.hint.example", value="1")),
        ("team_match_loss_points", t("tournament_settings.field.team_match_loss_points"), t("tournament_settings.hint.example", value="0")),
    )


def flag_labels() -> dict[str, str]:
    """Rótulo de cada caixa de "Permissões e visibilidade"."""
    return {
        # `disable_bye` desativa o bye ALOCADO (o PAB de quem sobra num número
        # ímpar); o bye SOLICITADO tem política própria (ARB-04).
        "disable_bye": t("tournament_settings.flag.disable_bye"),
        "round_robin_double": t("tournament_settings.flag.round_robin_double"),
        "knockout_third_place": t("tournament_settings.flag.knockout_third_place"),
        "hide_standings": t("tournament_settings.flag.hide_standings"),
        "tiebreak_strict": t("tournament_settings.flag.tiebreak_strict"),
        "archived": t("tournament_settings.flag.archived"),
    }


def flag_keys(all_flags: Iterable[str]) -> list[str]:
    """As caixas da aba Regras: todas menos "mudanças perigosas", que mora em Avançado (RGS-20)."""
    return sorted(set(all_flags) - {"allow_dangerous_changes"})


def acceleration_custom_labels() -> tuple[tuple[str, str], ...]:
    return (
        ("rounds", t("tournament_settings.acceleration.rounds")),
        ("bonus", t("tournament_settings.acceleration.bonus")),
        ("upper", t("tournament_settings.acceleration.upper")),
    )


def acceleration_defaults(spec: Mapping[str, Any]) -> dict[str, str]:
    """Os três campos da aceleração personalizada a partir da especificação gravada."""
    return {
        "rounds": str(int(spec.get("round_count", 2) or 2)),
        "bonus": _decimal_text(float(spec.get("bonus", 1.0) or 1.0)),
        "upper": _decimal_text(float(spec.get("upper_fraction", 0.5) or 0.5)),
    }


def _decimal_text(numero: float) -> str:
    """Decimal com vírgula, como o usuário digita ("0,5"); inteiro sem casas."""
    return str(int(numero)) if numero.is_integer() else f"{numero:g}".replace(".", ",")


def text_value(valor: Any) -> str:
    """O que o campo mostra: ``None`` vira vazio."""
    return "" if valor is None else str(valor)


# ---- Validação ------------------------------------------------------------- #


class FieldError(AppError):
    """Recusa ligada a um campo: a view marca o campo e mostra a mensagem.

    É ``AppError`` (a mensagem é para o usuário); não é dataclass congelada
    porque o ``raise`` grava ``__traceback__`` na exceção.
    """

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


def validate_rounds(raw: str) -> int:
    texto = raw.strip()
    if not texto.isdigit() or int(texto) < 1:
        raise FieldError("rounds_count", t("tournament_settings.error.rounds"))
    return int(texto)


def validate_bye_points(raw: str) -> None:
    """Pontos do bye: vazio passa (o serviço usa o padrão); número ≥ 0, com vírgula ou ponto."""
    try:
        pontos = parse_decimal(raw)
    except NumberError:
        pontos = -1.0
    if pontos is not None and pontos < 0:
        raise FieldError("bye_points", t("tournament_settings.error.bye_points"))


def validate_dates(start: Any, end: Any) -> None:
    """``start``/``end`` são o ``value()`` do campo de data; só compara duas datas de verdade."""
    inicio, fim = getattr(start, "valor", None), getattr(end, "valor", None)
    if inicio is not None and fim is not None and inicio > fim:
        raise FieldError("end_date", t("tournament_settings.error.end_before_start"))


def repetition_warning(pairing_method: str, active_players: int, rounds: int) -> tuple[str, str] | None:
    """(aviso no campo, toast) quando o Suíço forçaria repetir adversário; ``None`` se não.

    Só avisa: o árbitro pode ainda estar cadastrando jogadores.
    """
    if pairing_method != "swiss" or active_players < 2 or rounds <= active_players - 1:
        return None
    maximo = active_players - 1
    return (
        t("tournament_settings.warning.rounds_field", max=maximo),
        t("tournament_settings.warning.rounds_toast", players=active_players, max=maximo, rounds=rounds),
    )


def custom_acceleration(rounds: str, bonus: str, upper: str) -> str:
    """O método gravado para a aceleração personalizada.

    Lia com ``float()``: "0,5" digitado com vírgula era recusado como "número
    inválido". Agora a leitura é a decimal única (vírgula ou ponto).
    """
    try:
        rodadas_lidas = parse_decimal(rounds)
        bonus_lido = parse_decimal(bonus)
        topo_lido = parse_decimal(upper)
    except NumberError as exc:
        raise FieldError("acceleration", t("tournament_settings.error.acceleration_numbers")) from exc
    rodadas = int(rodadas_lidas or 0)
    bonus_valor = float(bonus_lido or 0.0)
    topo = float(topo_lido or 0.0)
    if rodadas < 1:
        raise FieldError("acceleration", t("tournament_settings.error.acceleration_rounds"))
    if bonus_valor <= 0:
        raise FieldError("acceleration", t("tournament_settings.error.acceleration_bonus"))
    if not 0 < topo <= 1:
        raise FieldError("acceleration", t("tournament_settings.error.acceleration_upper"))
    return f"custom:rounds={rodadas};bonus={bonus_valor};upper={topo}"


def scope_ids(scope: str, club_id: int | None, class_id: int | None) -> tuple[int | None, int | None]:
    """Clube e turma que o escopo pede; fora do escopo vão vazios (desabilitar não esvazia)."""
    clube = club_id if scope in {"club", "class"} else None
    turma = class_id if scope == "class" else None
    if scope in {"club", "class"} and not clube:
        raise FieldError("club", t("tournament_settings.error.club_required"))
    if scope == "class" and not turma:
        raise FieldError("class", t("tournament_settings.error.class_required"))
    return clube, turma


def regulation_overrides(values: Mapping[str, str]) -> dict[str, dict[str, str]]:
    """Campo em branco = vale o perfil publicado: o vazio não entra (não vira zero)."""
    return {"cbx": {chave: valor.strip() for chave, valor in values.items() if valor.strip()}}


def schedule_rounds(raw: str, fallback: Any) -> int:
    """Rodadas para "Preencher agenda": o campo, ou o gravado; texto inválido explica."""
    texto = (raw or "").strip() or str(fallback or "1")
    if not texto.isdigit() or int(texto) < 1:
        raise FieldError("rounds_count", t("tournament_settings.error.rounds"))
    return int(texto)
