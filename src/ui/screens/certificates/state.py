"""Diplomas — dado puro (B-6): contextos, modos de destinatário, payloads e mensagens.

Sem Tk, sem banco. A tela era um método de 950 linhas com cinco dicionários
de contexto montados dentro dele e a decisão "que destinatários vão para o
PDF" espalhada em três closures. Agora a decisão é ``tournament_payload`` e
``context_payload``, testáveis com valores.

Os contextos e os modos de destinatário são **chaves**; o rótulo de tela vem
do catálogo e a volta é ``context_key``/``mode_key``. Tipo e orientação do
diploma seguem rótulos de ``constants`` (o que vai ao banco é a chave).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from src.services.constants import AppError

from ...i18n import t

# Cores PADRÃO do modelo de diploma: são DADO do template (vão para o banco e
# para o PDF), não cor da interface — por isso não seguem o tema.
DIPLOMA_COR_PRIMARIA_PADRAO = "#1E3A8A"
DIPLOMA_COR_DESTAQUE_PADRAO = "#93C5FD"
DEFAULT_OPACITY = "0.18"
DEFAULT_TOP_N = "3"
DEFAULT_FONT_SIZES = {"title_font_size": 32, "body_font_size": 18, "footer_font_size": 10}

CONTEXTS: tuple[str, ...] = ("tournament", "members", "training", "event", "ranking")
DEFAULT_TYPE_BY_CONTEXT: dict[str, str] = {
    "tournament": "participation",
    "members": "member_certificate",
    "training": "training_participation",
    "event": "event_participation",
    "ranking": "internal_ranking",
}

ALL, TOP_N, TOP_N_BY_CATEGORY, SELECTED = "all", "top_n", "top_n_by_category", "selected"
MODES_BY_CONTEXT: dict[str, tuple[str, ...]] = {
    "tournament": (ALL, TOP_N, TOP_N_BY_CATEGORY, SELECTED),
    "members": (ALL, SELECTED),
    "training": (ALL, SELECTED),
    "event": (ALL, SELECTED),
    "ranking": (ALL, TOP_N, SELECTED),
}


# ---- Rótulos --------------------------------------------------------------- #


def context_labels() -> dict[str, str]:
    return {
        "tournament": t("certificates.context.tournament"),
        "members": t("certificates.context.members"),
        "training": t("certificates.context.training"),
        "event": t("certificates.context.event"),
        "ranking": t("certificates.context.ranking"),
    }


def context_key(label: str) -> str:
    return next((chave for chave, rotulo in context_labels().items() if rotulo == label), "tournament")


def source_caption(context: str) -> str:
    """Rótulo do menu de origem, que muda com o contexto."""
    return {
        "tournament": t("certificates.source.tournament"),
        "training": t("certificates.source.training"),
        "event": t("certificates.source.event"),
    }.get(context, t("certificates.source.other"))


def history_context_label(context: Any) -> str:
    rotulos = {
        "tournament": t("certificates.history.context.tournament"),
        "members": t("certificates.history.context.members"),
        "training": t("certificates.history.context.training"),
        "event": t("certificates.history.context.event"),
        "ranking": t("certificates.history.context.ranking"),
    }
    chave = "" if context is None else str(context)
    return rotulos.get(chave, chave)


def mode_labels() -> dict[str, str]:
    return {
        ALL: t("certificates.mode.all"),
        TOP_N: t("certificates.mode.top_n"),
        TOP_N_BY_CATEGORY: t("certificates.mode.top_n_by_category"),
        SELECTED: t("certificates.mode.selected"),
    }


def mode_key(label: str) -> str:
    return next((chave for chave, rotulo in mode_labels().items() if rotulo == label), ALL)


def modes_for(context: str) -> list[str]:
    """Rótulos dos modos de destinatário do contexto, na ordem da tela."""
    rotulos = mode_labels()
    return [rotulos[modo] for modo in MODES_BY_CONTEXT.get(context, (ALL, SELECTED))]


def default_mode(context: str, certificate_type: str) -> str:
    """O modo que o tipo de diploma pede: participação → todos, premiação → top N."""
    if context == "tournament":
        if certificate_type == "participation":
            return ALL
        if certificate_type == "overall_award":
            return TOP_N
        return TOP_N_BY_CATEGORY
    if context == "ranking":
        return TOP_N
    return MODES_BY_CONTEXT.get(context, (ALL,))[0]


def table_headings(context: str) -> tuple[str, str, str, str, str]:
    """Títulos das cinco colunas da tabela de destinatários, por contexto."""
    pos, numero, nome = t("certificates.heading.pos"), t("certificates.heading.number"), t("certificates.heading.name")
    status, categoria = t("certificates.heading.status"), t("certificates.heading.category")
    turma, rating = t("certificates.heading.class"), t("certificates.heading.rating")
    return {
        "tournament": (pos, nome, categoria, t("certificates.heading.points"), status),
        "members": (numero, nome, turma, rating, status),
        "training": (numero, nome, turma, t("certificates.heading.presence"), status),
        "event": (numero, nome, t("certificates.heading.club"), categoria, status),
        "ranking": (pos, nome, categoria, rating, t("certificates.heading.games")),
    }.get(context, (pos, nome, categoria, t("certificates.heading.points"), status))


def all_categories_label() -> str:
    return t("certificates.category.all")


# ---- Origem e linhas ------------------------------------------------------- #


def source_option_label(record: Mapping[str, Any], title_key: str, date_key: str = "") -> str:
    titulo = str(record.get(title_key) or t("certificates.source.record", id=record.get("id")))
    data = str(record.get(date_key) or "").strip() if date_key else ""
    return f"{data} - {titulo} (#{record.get('id')})" if data else f"{titulo} (#{record.get('id')})"


def recipient_row(context: str, index: int, recipient: Mapping[str, Any]) -> tuple[Any, ...]:
    """As cinco colunas da tabela de destinatários para o contexto."""
    g = recipient.get
    if context == "members":
        return (index, g("name", ""), g("class_name", ""), g("rating", ""), g("status", ""))
    if context == "training":
        return (index, g("name", ""), g("class_name", ""), g("status", ""), g("type_label", ""))
    if context == "event":
        return (index, g("name", ""), g("club", ""), g("category", ""), g("status", ""))
    return (g("position", ""), g("name", ""), g("category", ""), g("rating", ""), g("games", ""))


def issuance_status(issuance: Mapping[str, Any]) -> str:
    return t("certificates.history.revoked") if issuance.get("revoked") else t("certificates.history.valid")


def issuance_row(issuance: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        issuance.get("issued_at", ""),
        issuance.get("recipient_name", ""),
        history_context_label(issuance.get("context_type")),
        issuance.get("verification_code", ""),
        issuance_status(issuance),
    )


def verification_message(issuance: Mapping[str, Any]) -> str:
    return t(
        "certificates.verify.found",
        code=issuance.get("verification_code", ""),
        status=issuance_status(issuance),
        recipient=issuance.get("recipient_name", ""),
        context=history_context_label(issuance.get("context_type")),
        source=issuance.get("source_title") or "",
        file=issuance.get("file_path") or "",
    )


def export_message(result: Mapping[str, Any]) -> str:
    codigos = [str(code) for code in (result.get("verification_codes") or [])]
    previa = ", ".join(codigos[:3]) + ("..." if len(codigos) > 3 else "")
    mensagem = t("certificates.export.done", count=result.get("exported", 0), path=result.get("path", ""))
    return mensagem + ("\n" + t("certificates.export.codes", codes=previa) if previa else "")


# ---- Destinatários --------------------------------------------------------- #


def tournament_payload(
    certificate_type: str, mode: str, category: str, top_n: str, selected_ids: list[int]
) -> dict[str, Any]:
    """O que vai para ``tournament_recipients``/``export_tournament_certificates``."""
    base: dict[str, Any] = {
        "certificate_type": certificate_type,
        "category": "",
        "top_n": 0,
        "player_ids": None,
        "by_category": False,
    }
    if mode == ALL:
        return base
    if mode == TOP_N:
        return {**base, "top_n": top_n}
    if mode == TOP_N_BY_CATEGORY:
        return {**base, "category": category, "top_n": top_n, "by_category": True}
    if not selected_ids:
        raise AppError(t("certificates.error.select_recipients"))
    return {**base, "player_ids": list(selected_ids)}


def context_payload(
    context: str, mode: str, selected_ids: list[int], source_id: int | None, category: str, top_n: str
) -> dict[str, Any]:
    """O que vai para os ``*_recipients``/``export_*_certificates`` dos outros contextos."""
    escolhidos = list(selected_ids) if mode == SELECTED else None
    if mode == SELECTED and not escolhidos:
        raise AppError(t("certificates.error.select_recipients"))
    if context == "members":
        return {"member_ids": escolhidos, "class_id": None}
    if context == "training":
        return {"session_id": require_source(source_id, context), "member_ids": escolhidos, "present_only": False}
    if context == "event":
        return {"event_id": require_source(source_id, context), "member_ids": escolhidos}
    if context == "ranking":
        return {
            "member_ids": escolhidos,
            "category": "" if escolhidos else category,
            "top_n": 0 if mode == ALL or escolhidos else top_n,
        }
    raise AppError(t("certificates.error.invalid_context"))


def require_source(source_id: int | None, context: str) -> int:
    if not source_id:
        raise AppError(
            {
                "tournament": t("certificates.error.select_tournament"),
                "training": t("certificates.error.select_training"),
                "event": t("certificates.error.select_event"),
            }.get(context, t("certificates.error.select_source"))
        )
    return int(source_id)


def categories_of(members: Iterable[Mapping[str, Any]]) -> list[str]:
    return sorted(
        {str(m.get("category") or "").strip() for m in members if str(m.get("category") or "").strip()},
        key=str.casefold,
    )


# ---- Modelo ---------------------------------------------------------------- #


TEXT_FIELDS: tuple[str, ...] = (
    "name",
    "title_template",
    "footer_template",
    "signature_left",
    "signature_right",
    "logo_path",
    "background_image_path",
    "background_opacity",
    "secondary_logo_path",
    "primary_color",
    "accent_color",
    "title_font_size",
    "body_font_size",
    "footer_font_size",
)


@dataclass(frozen=True)
class TemplateForm:
    texts: Mapping[str, str]
    body: str = ""
    certificate_type: str = "participation"
    orientation: str = "landscape"
    style: Mapping[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        """O que vai para ``create_template``/``update_template``/a prévia (o serviço valida)."""
        dados: dict[str, Any] = {chave: str(self.texts.get(chave, "")).strip() for chave in TEXT_FIELDS}
        dados.update(
            certificate_type=self.certificate_type,
            orientation=self.orientation,
            body_template=self.body.strip(),
            active=1,
        )
        dados.update(self.style)
        return dados


def template_texts(template: Mapping[str, Any]) -> dict[str, str]:
    """O modelo gravado como os campos mostram, com os padrões no lugar do vazio."""
    padroes: dict[str, Any] = {
        "background_opacity": DEFAULT_OPACITY,
        "primary_color": DIPLOMA_COR_PRIMARIA_PADRAO,
        "accent_color": DIPLOMA_COR_DESTAQUE_PADRAO,
        **DEFAULT_FONT_SIZES,
    }
    textos = {}
    for chave in TEXT_FIELDS:
        valor = template.get(chave, padroes.get(chave, ""))
        textos[chave] = "" if valor is None else str(valor)
    return textos


def template_for_type(templates: Sequence[dict[str, Any]], certificate_type: str) -> dict[str, Any] | None:
    """O primeiro modelo do tipo; sem nenhum do tipo, o primeiro da lista."""
    return next((m for m in templates if m.get("certificate_type") == certificate_type), templates[0] if templates else None)


@dataclass
class CertificatesState:
    """O que a tela lembra entre um clique e outro."""

    template_id: int | None = None
    templates: list[dict[str, Any]] = field(default_factory=list)
    sources: dict[str, int] = field(default_factory=dict)  # rótulo → id da origem
    recipients: dict[str, int] = field(default_factory=dict)  # linha da árvore → destinatário
    history: dict[str, dict[str, Any]] = field(default_factory=dict)  # linha da árvore → emissão

    def template_by_name(self, name: str) -> dict[str, Any] | None:
        return next((m for m in self.templates if str(m.get("name")) == name), None)
