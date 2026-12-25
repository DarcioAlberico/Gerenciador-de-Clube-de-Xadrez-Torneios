"""Membros — dado puro (B-6): campos, colunas, filtros, linhas e mensagens.

Sem Tk, sem banco. Os rótulos de tipo e status do membro moram em
``ui/support.py`` (que carrega Tk), então as funções que traduzem recebem o
mapa como argumento — este módulo continua importável sem janela.

O filtro da lista era uma cascata de seis ``if rótulo != "Todos ..."``
comparando texto da tela; agora a view resolve os menus para valores
(``MemberFilters``) e ``member_matches`` decide com dado.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from src.domain.numbers import format_brl

from ...i18n import t

DEFAULT_TYPE = "socio"
DEFAULT_STATUS = "active"
DEFAULT_CLUB_ID = 1

DATE_FIELDS: frozenset[str] = frozenset({"birth_date"})
CATEGORY_FIELD = "category"
SEX_FIELD = "sex"
SEX_VALUES: tuple[str, ...] = ("", "F", "M")

SEARCH_KEYS: tuple[str, ...] = (
    "name",
    "surname",
    "club_name",
    "active_class_name",
    "learning_level_name",
    "phone",
    "email",
    "category",
    "age_category",
    "rating_category",
    "prize_tags",
    "member_type",
    "status",
)


def member_fields() -> tuple[tuple[str, str], ...]:
    """Campos da aba "Dados pessoais", na ordem da tela: chave e rótulo."""
    return (
        ("name", t("members.field.name")),
        ("surname", t("members.field.surname")),
        ("rating", t("members.field.rating")),
        ("category", t("members.field.category")),
        ("city", t("members.field.city")),
        ("phone", t("members.field.phone")),
        ("email", t("members.field.email")),
        ("document", t("members.field.document")),
        ("birth_date", t("members.field.birth_date")),
        ("sex", t("members.field.sex")),
        ("guardian_name", t("members.field.guardian_name")),
        ("guardian_phone", t("members.field.guardian_phone")),
        ("notes", t("members.field.notes")),
    )


def online_fields() -> tuple[tuple[str, str], ...]:
    """Campos da aba "Integração" — vão no mesmo cadastro do membro."""
    return (
        ("lichess_username", t("members.online.field.lichess")),
        ("chesscom_username", t("members.online.field.chesscom")),
        ("online_blitz_rating", t("members.online.field.blitz")),
        ("online_rapid_rating", t("members.online.field.rapid")),
    )


def member_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("members.column.id"), 55),
        ("name", t("members.column.name"), 170),
        ("surname", t("members.column.surname"), 150),
        ("club", t("members.column.club"), 160),
        ("class", t("members.column.class"), 140),
        ("learning_level", t("members.column.learning_level"), 140),
        ("type", t("members.column.type"), 90),
        ("status", t("members.column.status"), 80),
        ("rating", t("members.column.rating"), 70),
        ("category", t("members.column.category"), 110),
        ("age_category", t("members.column.age_category"), 85),
        ("rating_category", t("members.column.rating_category"), 95),
        ("tags", t("members.column.tags"), 150),
        ("phone", t("members.column.phone"), 120),
        ("email", t("members.column.email"), 180),
    )


def history_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("tournament", t("members.history.column.tournament"), 260),
        ("status", t("members.history.column.status"), 90),
        ("points", t("members.history.column.points"), 60),
        ("position", t("members.history.column.position"), 55),
        ("rounds", t("members.history.column.rounds"), 75),
        ("record", t("members.history.column.record"), 90),
        ("last", t("members.history.column.last"), 90),
    )


def presence_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("members.presence.column.id"), 30),
        ("date", t("members.presence.column.date"), 80),
        ("event", t("members.presence.column.event"), 120),
    )


def title_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("members.title.column.id"), 30),
        ("title", t("members.title.column.title"), 120),
        ("date", t("members.title.column.date"), 80),
    )


def loan_columns() -> tuple[tuple[str, str, int], ...]:
    return (
        ("id", t("members.loan.column.id"), 40),
        ("item", t("members.loan.column.item"), 180),
        ("qty", t("members.loan.column.qty"), 40),
        ("loan", t("members.loan.column.loan"), 90),
        ("due", t("members.loan.column.due"), 90),
        ("status", t("members.loan.column.status"), 90),
    )


# ---- Filtros --------------------------------------------------------------- #


@dataclass(frozen=True)
class MemberFilters:
    """Os filtros da lista já resolvidos para valor (``None`` = todos)."""

    query: str = ""
    member_type: str | None = None
    status: str | None = None
    category: str | None = None
    club_id: int | None = None
    class_id: int | None = None
    learning_level_id: int | None = None


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def member_matches(member: Mapping[str, Any], filtros: MemberFilters) -> bool:
    if filtros.member_type is not None and member.get("member_type") != filtros.member_type:
        return False
    if filtros.status is not None and member.get("status") != filtros.status:
        return False
    if filtros.category is not None and member.get("category") != filtros.category:
        return False
    if filtros.club_id is not None and member.get("club_id") != filtros.club_id:
        return False
    if filtros.class_id is not None and member.get("active_class_id") != filtros.class_id:
        return False
    if filtros.learning_level_id is not None and member.get("learning_level_id") != filtros.learning_level_id:
        return False
    alvo = filtros.query.strip().casefold()
    if not alvo:
        return True
    return alvo in " ".join(_texto(member.get(chave)) for chave in SEARCH_KEYS).casefold()


def categories(members: Iterable[Mapping[str, Any]]) -> list[str]:
    """Categorias em uso, sem repetição e em ordem, para o filtro."""
    return sorted({_texto(m.get("category")).strip() for m in members if _texto(m.get("category")).strip()})


def member_row(
    member: Mapping[str, Any], type_labels: Mapping[str, str], status_labels: Mapping[str, str]
) -> tuple[Any, ...]:
    tipo = _texto(member.get("member_type"))
    status = _texto(member.get("status"))
    return (
        member["id"],
        member.get("name") or "",
        member.get("surname") or "",
        member.get("club_name") or "",
        member.get("active_class_name") or "",
        member.get("learning_level_name") or "",
        type_labels.get(tipo, tipo),
        status_labels.get(status, status),
        member.get("rating") or "",
        member.get("category") or "",
        member.get("age_category") or "",
        member.get("rating_category") or "",
        member.get("prize_tags") or "",
        member.get("phone") or "",
        member.get("email") or "",
    )


def form_texts(member: Mapping[str, Any]) -> dict[str, str]:
    """O cadastro gravado como a tela mostra para editar (``None`` vira vazio)."""
    chaves = [chave for chave, _ in member_fields()] + [chave for chave, _ in online_fields()]
    return {chave: _texto(member.get(chave)) for chave in chaves}


# ---- Histórico, finanças, contato ------------------------------------------ #


def history_row(item: Mapping[str, Any]) -> tuple[Any, ...]:
    # Torneio por equipes vem com os números em branco: não há campanha a mostrar.
    rodadas = item.get("rounds_played", 0)
    campanha = "" if rodadas == "" else "/".join(str(item.get(k, 0)) for k in ("wins", "draws", "losses", "byes"))
    return (
        item.get("name") or "",
        item.get("status") or "",
        item.get("points") if item.get("points") is not None else "",
        item.get("position") or "",
        rodadas,
        campanha,
        item.get("last_result") or "",
    )


def history_detail_lines(results: Iterable[Mapping[str, Any]]) -> list[str]:
    """Uma linha por rodada do membro no torneio, para o duplo clique no histórico."""
    linhas = []
    for result in results:
        pontos = "" if result.get("points") is None else t("members.history.points", points=f"{result['points']:g}")
        linhas.append(
            t(
                "members.history.line",
                round=result.get("round_number", ""),
                board=result.get("board_number", ""),
                color=result.get("color", ""),
                opponent=result.get("opponent", ""),
                result=result.get("result") or t("members.history.pending"),
                outcome=result.get("outcome", ""),
                points=f", {pontos}" if pontos else "",
            )
        )
    return linhas


def financial_alert(status: Mapping[str, Any]) -> str:
    """Texto do alerta de inadimplência; vazio quando não há atraso.

    Era ``"ÔÜá INADIMPLENTE: R$ 12.50"`` — o "⚠" salvo em UTF-8 e relido como
    cp850 (mojibake), e o valor em formato americano.
    """
    if status.get("status") != "late":
        return ""
    return t("members.alert.late", amount=format_brl(status.get("late_amount")))


def whatsapp_url(phone: str) -> str | None:
    """Link do WhatsApp para o telefone (com 55 do Brasil se faltar); ``None`` sem dígitos."""
    numero = "".join(ch for ch in phone if ch.isdigit())
    if not numero:
        return None
    if not numero.startswith("55"):
        numero = "55" + numero
    return f"https://wa.me/{numero}"


def mailto_url(email: str) -> str | None:
    endereco = email.strip()
    return f"mailto:{endereco}" if endereco else None


def best_online_ratings(*ratings: Mapping[str, int]) -> tuple[int, int]:
    """O maior blitz e o maior rápido entre as plataformas consultadas."""
    blitz = max((int(r.get("blitz") or 0) for r in ratings), default=0)
    rapido = max((int(r.get("rapid") or 0) for r in ratings), default=0)
    return blitz, rapido


# ---- Formulário ------------------------------------------------------------ #


@dataclass(frozen=True)
class MemberForm:
    texts: Mapping[str, str]
    member_type: str = DEFAULT_TYPE
    status: str = DEFAULT_STATUS
    club_id: int | None = DEFAULT_CLUB_ID
    class_id: int | None = None
    learning_level_id: int | None = None

    def payload(self) -> dict[str, Any]:
        """O que vai para ``MemberService.create_member``/``update_member`` (o serviço valida)."""
        dados: dict[str, Any] = dict(self.texts)
        dados.update(
            member_type=self.member_type,
            status=self.status,
            club_id=self.club_id or DEFAULT_CLUB_ID,
            class_id=self.class_id,
            learning_level_id=self.learning_level_id,
        )
        return dados


@dataclass
class MembersState:
    """O que a tela lembra entre um clique e outro."""

    member_id: int | None = None
    history_tournaments: dict[str, int] = field(default_factory=dict)  # linha da árvore → torneio

    def select_member(self, member_id: int | None) -> None:
        self.member_id = member_id
        self.history_tournaments = {}
