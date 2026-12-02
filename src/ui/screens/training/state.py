"""Aulas e presenças — dado puro (B-6): campos, colunas, linhas, busca e menus.

Sem Tk, sem banco. Antes, a tela era um método de 500 linhas com a seleção em
``{"value": None}`` e cada menu (clube, turma, nível, lista) repetindo o mesmo
laço "monta rótulo → guarda id → escolhe o selecionado". O laço agora é
``OptionMenuState``, testável com listas.

Tipos e status são rótulos de ``constants`` (o que vai ao banco é a chave), por
isso não entram no catálogo: traduzir o rótulo sem traduzir o mapa de volta
quebraria a leitura do menu.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from src.services.constants import ATTENDANCE_STATUSES, TRAINING_SESSION_STATUSES, TRAINING_SESSION_TYPES

from ...i18n import t

DEFAULT_TYPE = "aula"
DEFAULT_STATUS = "planned"
DEFAULT_ATTENDANCE = "present"
DEFAULT_CLUB_ID = 1

SEARCHABLE_KEYS: tuple[str, ...] = (
    "title",
    "club_name",
    "class_name",
    "learning_level_name",
    "training_list_name",
    "instructor",
    "location",
    "objective",
    "content",
    "homework",
)


def session_fields() -> tuple[tuple[str, str], ...]:
    """Campos de texto da aula, na ordem da tela: chave e rótulo."""
    return (
        ("title", t("training.field.title")),
        ("session_date", t("training.field.session_date")),
        ("start_time", t("training.field.start_time")),
        ("end_time", t("training.field.end_time")),
        ("instructor", t("training.field.instructor")),
        ("location", t("training.field.location")),
        ("objective", t("training.field.objective")),
        ("content", t("training.field.content")),
        ("homework", t("training.field.homework")),
        ("notes", t("training.field.notes")),
    )


DATE_FIELDS: frozenset[str] = frozenset({"session_date"})


def session_columns() -> tuple[tuple[str, str, int], ...]:
    """Colunas da tabela de aulas: código, título e largura."""
    return (
        ("id", t("training.column.id"), 55),
        ("title", t("training.column.title"), 220),
        ("date", t("training.column.date"), 95),
        ("time", t("training.column.time"), 105),
        ("club", t("training.column.club"), 150),
        ("class", t("training.column.class"), 140),
        ("level", t("training.column.level"), 120),
        ("training_list", t("training.column.training_list"), 160),
        ("type", t("training.column.type"), 80),
        ("status", t("training.column.status"), 90),
        ("present", t("training.column.present"), 60),
        ("absent", t("training.column.absent"), 60),
    )


def attendance_columns() -> tuple[tuple[str, str, int], ...]:
    """Colunas da chamada: código, título e largura."""
    return (
        ("id", t("training.attendance.column.id"), 55),
        ("name", t("training.attendance.column.name"), 240),
        ("class", t("training.attendance.column.class"), 150),
        ("category", t("training.attendance.column.category"), 100),
        ("status", t("training.attendance.column.status"), 110),
        ("notes", t("training.attendance.column.notes"), 220),
    )


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor)


def session_matches(session: Mapping[str, Any], query: str) -> bool:
    """A busca da tela: ``query`` (já sem espaços nas pontas) contido em algum campo, sem caixa."""
    alvo = query.strip().casefold()
    if not alvo:
        return True
    return alvo in " ".join(_texto(session.get(chave)) for chave in SEARCHABLE_KEYS).casefold()


def session_row(session: Mapping[str, Any]) -> tuple[Any, ...]:
    horario = f"{_texto(session.get('start_time'))} - {_texto(session.get('end_time'))}".strip(" -")
    tipo = session.get("session_type")
    status = session.get("status")
    return (
        session["id"],
        session.get("title") or "",
        session.get("session_date") or "",
        horario,
        session.get("club_name") or "",
        session.get("class_name") or "",
        session.get("learning_level_name") or "",
        session.get("training_list_name") or "",
        TRAINING_SESSION_TYPES.get(str(tipo), _texto(tipo)),
        TRAINING_SESSION_STATUSES.get(str(status), _texto(status)),
        session.get("present_count") or 0,
        session.get("absent_count") or 0,
    )


def attendance_row(member: Mapping[str, Any]) -> tuple[Any, ...]:
    status = str(member.get("attendance_status") or "")
    return (
        member["id"],
        member.get("name") or "",
        member.get("active_class_name") or "",
        member.get("category") or "",
        ATTENDANCE_STATUSES.get(status, t("training.attendance.not_marked")),
        member.get("attendance_notes") or "",
    )


@dataclass
class OptionMenuState:
    """Um menu de escolha que guarda o id por trás de cada rótulo.

    ``none_label`` é a opção "sem X" (vale ``None``); sem ela o menu precisa de
    ao menos um item — e, se a lista vier vazia, mostra ``fallback``.
    """

    none_label: str | None = None
    fallback: tuple[str, int] | None = None
    ids: dict[str, int | None] = field(default_factory=dict)

    def load(self, items: Iterable[Mapping[str, Any]], label: Callable[[Mapping[str, Any]], str]) -> list[str]:
        self.ids = {}
        if self.none_label is not None:
            self.ids[self.none_label] = None
        for item in items:
            self.ids[label(item)] = int(item["id"])
        if not self.ids and self.fallback is not None:
            self.ids[self.fallback[0]] = self.fallback[1]
        return list(self.ids)

    def label_for(self, selected_id: Any) -> str:
        """O rótulo do id escolhido; se ele não está no menu, o primeiro item."""
        alvo = None if selected_id in (None, "") else int(selected_id)
        for rotulo, item_id in self.ids.items():
            if item_id == alvo:
                return rotulo
        return next(iter(self.ids), "")

    def id_for(self, label: str) -> int | None:
        return self.ids.get(label)


def id_name_label(item: Mapping[str, Any]) -> str:
    return f"{item['id']} - {item['name']}"


def club_label(club: Mapping[str, Any], kind_labels: Mapping[str, str]) -> str:
    kind = str(club.get("kind") or "club")
    return f"{club['id']} - {club['name']} ({kind_labels.get(kind, kind)})"


@dataclass(frozen=True)
class SessionForm:
    """O formulário da aula como a tela o leu (texto) mais as escolhas já em id/chave."""

    texts: Mapping[str, str]
    session_type: str = DEFAULT_TYPE
    status: str = DEFAULT_STATUS
    club_id: int | None = DEFAULT_CLUB_ID
    class_id: int | None = None
    learning_level_id: int | None = None
    training_list_id: int | None = None

    def payload(self) -> dict[str, Any]:
        """O que vai para ``TrainingService.save_session`` (o serviço valida)."""
        dados: dict[str, Any] = {chave: self.texts.get(chave, "") for chave, _ in session_fields()}
        dados.update(
            session_type=self.session_type,
            status=self.status,
            club_id=self.club_id or DEFAULT_CLUB_ID,
            class_id=self.class_id,
            learning_level_id=self.learning_level_id,
            training_list_id=self.training_list_id,
        )
        return dados


@dataclass
class TrainingState:
    """O que a tela lembra entre um clique e outro."""

    session_id: int | None = None
    attendance_members: dict[str, int] = field(default_factory=dict)  # linha da árvore → membro

    def select_session(self, session_id: int | None) -> None:
        self.session_id = session_id
        self.attendance_members = {}
