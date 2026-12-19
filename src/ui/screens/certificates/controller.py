"""Diplomas — controlador (B-6): lê o banco e fala com o ``CertificateService``. Sem Tk."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.services.constants import AppError, PLAYER_STATUSES

from ...i18n import t
from .state import categories_of, recipient_row, require_source, source_option_label


class CertificatesController:
    def __init__(self, host: Any) -> None:
        self.db = host.db
        self.certificate_service = host.certificate_service
        self.pairing_service = host.pairing_service

    # ---- Modelos e origem ------------------------------------------------- #

    def templates(self) -> list[dict[str, Any]]:
        return list(self.certificate_service.list_templates(active_only=True))

    def sources(self, context: str) -> list[tuple[str, int]]:
        """(rótulo, id) das origens do contexto; membros e ranking têm uma só."""
        if context == "tournament":
            return [(source_option_label(item, "name"), int(item["id"])) for item in self.db.list_tournaments()]
        if context == "training":
            return [
                (source_option_label(item, "title", "session_date"), int(item["id"]))
                for item in self.db.list_training_sessions()
            ]
        if context == "event":
            return [
                (source_option_label(item, "title", "event_date"), int(item["id"]))
                for item in self.db.list_club_events()
            ]
        return [(t("certificates.source.all_members"), 0)]

    def categories(self, context: str, source_id: int | None) -> list[str]:
        if context == "tournament" and source_id:
            return list(self.certificate_service.tournament_categories(source_id))
        if context == "ranking":
            return categories_of(self.db.list_members(active_only=True))
        return []

    # ---- Destinatários ---------------------------------------------------- #

    def recipient_rows(self, context: str, source_id: int | None) -> list[tuple[tuple[Any, ...], int]]:
        """(linha, id) para a tabela; equipe e falta de origem viram ``AppError`` com a explicação."""
        if context == "tournament":
            torneio_id = require_source(source_id, context)
            torneio = self.db.get_tournament(torneio_id)
            if torneio and torneio.get("competition_type") == "team":
                raise AppError(t("certificates.error.team"))
            return [
                (
                    (
                        item.get("position", ""),
                        item.get("name", ""),
                        item.get("category", ""),
                        item.get("points", 0),
                        PLAYER_STATUSES.get(item.get("player_status", "active"), PLAYER_STATUSES["active"]),
                    ),
                    int(item["player_id"]),
                )
                for item in self.pairing_service.standings(torneio_id)
            ]
        if context == "members":
            destinatarios = self.certificate_service.member_recipients()
        elif context == "training":
            destinatarios = self.certificate_service.training_recipients(
                require_source(source_id, context), present_only=False
            )
        elif context == "event":
            destinatarios = self.certificate_service.event_recipients(require_source(source_id, context))
        else:
            destinatarios = self.certificate_service.ranking_recipients(top_n=0)
        return [
            (recipient_row(context, indice, item), int(item["member_id"]))
            for indice, item in enumerate(destinatarios, start=1)
        ]

    def recipients(self, context: str, source_id: int | None, payload: dict[str, Any]) -> list[dict[str, Any]]:
        servico = self.certificate_service
        dados = dict(payload)
        if context == "tournament":
            return list(servico.tournament_recipients(require_source(source_id, context), **dados))
        if context == "members":
            return list(servico.member_recipients(**dados))
        if context == "training":
            return list(servico.training_recipients(int(dados.pop("session_id")), **dados))
        if context == "event":
            return list(servico.event_recipients(int(dados.pop("event_id")), **dados))
        if context == "ranking":
            return list(servico.ranking_recipients(**dados))
        raise AppError(t("certificates.error.invalid_context"))

    def preview_title(self, template: dict[str, Any], recipients: list[dict[str, Any]]) -> str:
        if not recipients:
            raise AppError(t("certificates.error.no_recipients"))
        return str(self.certificate_service.preview_template_recipient(template, recipients[0])["title"])

    # ---- Modelos ---------------------------------------------------------- #

    def save_template(self, template_id: int | None, payload: dict[str, Any]) -> int:
        if not template_id:
            raise AppError(t("certificates.error.select_template"))
        self.certificate_service.update_template(template_id, payload)
        return int(template_id)

    def create_template(self, payload: dict[str, Any]) -> int:
        return int(self.certificate_service.create_template(payload))

    def seed_gallery(self) -> int:
        return int(self.certificate_service.seed_gallery()["created"])

    # ---- Arquivos (fora da thread da UI) ---------------------------------- #

    def preview_pdf(self, payload: dict[str, Any], path: Path) -> Path:
        return Path(self.certificate_service.preview_template_pdf(payload, path))

    def art_guide(self, path: Path, orientation: str) -> Path:
        return Path(self.certificate_service.export_art_guide(path, orientation))

    def export(
        self, context: str, source_id: int | None, path: Path, template: dict[str, Any], payload: dict[str, Any]
    ) -> dict[str, Any]:
        servico = self.certificate_service
        dados = dict(payload)
        if context == "tournament":
            return dict(servico.export_tournament_certificates(
                require_source(source_id, context), path, template_data=template, **dados
            ))
        if context == "members":
            return dict(servico.export_member_certificates(path, template_data=template, **dados))
        if context == "training":
            return dict(servico.export_training_certificates(
                int(dados.pop("session_id")), path, template_data=template, **dados
            ))
        if context == "event":
            return dict(servico.export_event_certificates(
                int(dados.pop("event_id")), path, template_data=template, **dados
            ))
        if context == "ranking":
            return dict(servico.export_ranking_certificates(path, template_data=template, **dados))
        raise AppError(t("certificates.error.invalid_context"))

    def export_verifier(self, path: Path) -> Any:
        return self.certificate_service.export_verification_site(path)

    # ---- Histórico -------------------------------------------------------- #

    def issuances(self, limit: int = 40) -> list[dict[str, Any]]:
        return list(self.certificate_service.list_issuances(limit=limit))

    def verify(self, code: str) -> dict[str, Any]:
        if not code.strip():
            raise AppError(t("certificates.error.code_required"))
        return dict(self.certificate_service.verify_issuance(code.strip()))
