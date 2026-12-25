from __future__ import annotations

import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any
from urllib.parse import urlencode

from src.core.database import Database
from src.core.dpapi import SecretRefusedError, SecretUnavailableError
from src.services.constants import AppError, FINAL_RESULTS, UNRATED_RESULTS
from src.services.transactions import atomic
from src.services.permissions import requires

# RG2-40: o nome de quem enviou vem do formulário público, sem limite.
SUBMITTER_MAX_LENGTH = 80
# RG2-41: a chave que assina os QR, aleatória e por instalação.
QR_KEY_SETTING = "qr_hmac_key"


class QRResultService:
    PURPOSE = "result_submission"

    def __init__(self, db: Database, pairing_service: Any | None = None) -> None:
        self.db = db
        self.pairing_service = pairing_service

    @requires("tournament_write")
    @atomic
    def result_url_for_pairing(
        self,
        tournament_id: int,
        pairing_id: int,
        base_url: str = "http://localhost:8765",
        expires_minutes: int = 480,
        *,
        revoke_previous: bool = True,
    ) -> dict[str, Any]:
        """Um QR novo para a mesa.

        O link pedido na tela cancela os anteriores: é a saída para o QR vazado.
        A exportação passa ``revoke_previous=False``: imprimir o boletim não pode
        matar o cartão que já está na mesa. O token não é reaproveitado porque o
        banco só guarda o hash dele.
        """
        pairing = self._open_pairing(tournament_id, pairing_id)
        revoked = self.db.close_active_public_tokens(pairing_id, "revoked") if revoke_previous else 0
        token = self._new_signed_token(tournament_id, pairing)
        token_hash = self._token_hash(token)
        expires_at = (datetime.now() + timedelta(minutes=max(1, int(expires_minutes or 480)))).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        token_id = self.db.create_public_token(
            token_hash=token_hash,
            tournament_id=tournament_id,
            round_id=int(pairing["round_id"]),
            pairing_id=pairing_id,
            board_number=int(pairing.get("board_number") or 0),
            expires_at=expires_at,
            purpose=self.PURPOSE,
        )
        token_row = self.db.get_public_token_by_hash(token_hash) or {"id": token_id, **pairing}
        token_row["token_marker"] = token
        self.db.create_audit_event(
            action="public_result_token_created",
            tournament_id=tournament_id,
            round_id=int(pairing["round_id"]),
            entity_type="pairing",
            entity_id=pairing_id,
            after={
                "board_number": int(pairing.get("board_number") or 0),
                "expires_at": expires_at,
                "revoked_previous_tokens": revoked,
            },
        )
        return self._token_payload(token_row, token, base_url)

    @requires("tournament_write")
    @atomic
    def result_urls_for_pairings(
        self,
        tournament_id: int,
        pairings: list[dict[str, Any]],
        base_url: str = "http://localhost:8765",
        expires_minutes: int = 480,
    ) -> dict[int, str]:
        """Os QR de uma exportação. Os já impressos seguem valendo."""
        if not pairings:
            return {}
        expires_at = (datetime.now() + timedelta(minutes=max(1, int(expires_minutes or 480)))).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        secret = self._signing_secret()
        tokens = []
        for pairing in pairings:
            self._assert_open_pairing_payload(tournament_id, pairing)
            token = self._new_signed_token(tournament_id, pairing, secret=secret)
            tokens.append(
                {
                    "token": token,
                    "token_hash": self._token_hash(token),
                    "tournament_id": int(tournament_id),
                    "round_id": int(pairing["round_id"]),
                    "pairing_id": int(pairing["id"]),
                    "board_number": int(pairing.get("board_number") or 0),
                    "expires_at": expires_at,
                    "purpose": self.PURPOSE,
                }
            )
        created = self.db.create_public_tokens_batch(tokens)
        first = created[0]
        self.db.create_audit_event(
            action="public_result_tokens_created",
            tournament_id=tournament_id,
            round_id=int(first["round_id"]),
            entity_type="round",
            entity_id=int(first["round_id"]),
            after={
                "tokens_count": len(created),
                "board_numbers": [int(token["board_number"]) for token in created],
                "expires_at": expires_at,
            },
        )
        return {
            int(token["pairing_id"]): str(self._token_payload(token, str(token["token"]), base_url)["url"])
            for token in created
        }

    @atomic
    def submit_result(self, token: str, result: str, submitter: str = "") -> dict[str, Any]:
        # Resultado por DECISÃO DO ÁRBITRO (`W`/`D`/`L`, ARB-02) não entra por
        # aqui: quem o lança e quem decidiu. O QR e para o que os jogadores
        # observaram na mesa — placar e ausência —, e mesmo isso o árbitro
        # aprova antes de valer.
        if result not in FINAL_RESULTS or result == "BYE" or result in UNRATED_RESULTS:
            raise AppError("Resultado inválido para envio por QR.")
        token_row = self._validate_token(token)
        pairing = self._open_pairing(int(token_row["tournament_id"]), int(token_row["pairing_id"]))
        if int(pairing["round_id"]) != int(token_row["round_id"]):
            raise AppError("Token não pertence a esta rodada.")
        if str(pairing.get("result") or "") in FINAL_RESULTS:
            raise AppError("Mesa já possui resultado registrado no desktop.")
        if self._has_pending_submission(token_row):
            raise AppError("Já existe envio pendente para esta mesa.")
        submitter = str(submitter or "").strip()[:SUBMITTER_MAX_LENGTH]
        try:
            submission_id = self.db.create_result_submission(
                tournament_id=int(token_row["tournament_id"]),
                round_id=int(token_row["round_id"]),
                pairing_id=int(token_row["pairing_id"]),
                token_id=int(token_row["id"]),
                board_number=int(token_row.get("board_number") or pairing.get("board_number") or 0),
                submitted_result=result,
                submitter=submitter,
            )
        except sqlite3.IntegrityError as exc:
            # RG2-40: o índice UNIQUE barra o segundo pendente da mesma mesa
            # (outro processo, outra conexão) — a mesma mensagem da conferência.
            raise AppError("Já existe envio pendente para esta mesa.") from exc
        self.db.create_audit_event(
            action="result_submitted",
            tournament_id=int(token_row["tournament_id"]),
            round_id=int(token_row["round_id"]),
            entity_type="result_submission",
            entity_id=submission_id,
            after={"pairing_id": int(token_row["pairing_id"]), "result": result, "submitter": submitter},
        )
        return self.db.get_result_submission(submission_id) or {"id": submission_id}

    def pending_submissions(self, tournament_id: int) -> list[dict[str, Any]]:
        return self.db.list_result_submissions(tournament_id=tournament_id, status="submitted")

    @requires("tournament_write")
    @atomic
    def approve_submission(self, submission_id: int, reviewer: str = "", reason: str = "") -> None:
        submission = self._pending_submission(submission_id)
        if submission.get("round_status") == "closed":
            raise AppError("Não é possível aprovar envio de rodada fechada.")
        current_result = str(submission.get("current_result") or "")
        if current_result and current_result != str(submission["submitted_result"]):
            raise AppError("A mesa já possui outro resultado registrado no desktop.")
        if self.pairing_service is None:
            raise AppError("Serviço de emparceiramento indisponível para aprovar resultado.")
        before = dict(submission)
        self.pairing_service.update_result(
            int(submission["tournament_id"]),
            int(submission["pairing_id"]),
            str(submission["submitted_result"]),
        )
        self.db.update_result_submission_status(submission_id, "approved", reviewer=reviewer, reason=reason)
        if submission.get("token_id"):
            self.db.update_public_token_status(int(submission["token_id"]), "used", used_at=self.db.now())
        # A mesa pode ter vários QR impressos: resolvida por um, os outros também acabaram.
        self.db.close_active_public_tokens(int(submission["pairing_id"]), "used", used_at=self.db.now())
        self.db.create_audit_event(
            action="result_submission_approved",
            tournament_id=int(submission["tournament_id"]),
            round_id=int(submission["round_id"]),
            entity_type="result_submission",
            entity_id=submission_id,
            reason=reason,
            before=before,
            after={"status": "approved", "result": submission["submitted_result"], "reviewer": reviewer},
        )

    @requires("tournament_write")
    @atomic
    def reject_submission(self, submission_id: int, reviewer: str = "", reason: str = "") -> None:
        submission = self._pending_submission(submission_id)
        self.db.update_result_submission_status(submission_id, "rejected", reviewer=reviewer, reason=reason)
        self.db.create_audit_event(
            action="result_submission_rejected",
            tournament_id=int(submission["tournament_id"]),
            round_id=int(submission["round_id"]),
            entity_type="result_submission",
            entity_id=submission_id,
            reason=reason,
            before=submission,
            after={"status": "rejected", "reviewer": reviewer},
        )

    @requires("tournament_write")
    @atomic
    def invalidate_pairings(self, tournament_id: int, round_id: int, pairing_ids: list[int], reason: str) -> None:
        """A mesa mudou de cores ou de jogador: nenhum QR impresso nem o envio valem mais.

        O envio diz "1-0" sem dizer de quem: aprovado depois da troca, dava a
        vitória ao adversário. A súmula nova traz um QR novo.
        """
        motivo = f"A mesa mudou depois do envio: {reason}"
        for submission in self.db.list_result_submissions(tournament_id, status="submitted", limit=5000):
            if int(submission["pairing_id"]) in pairing_ids:
                self.reject_submission(int(submission["id"]), reason=motivo)
        revogadas = []
        for pairing_id in pairing_ids:
            if self.db.close_active_public_tokens(pairing_id, "revoked"):
                revogadas.append(int(pairing_id))
        if revogadas:
            self.db.create_audit_event(
                action="public_result_tokens_revoked",
                tournament_id=tournament_id,
                round_id=round_id,
                entity_type="round",
                entity_id=round_id,
                reason=reason,
                after={"pairing_ids": revogadas},
            )

    def _pending_submission(self, submission_id: int) -> dict[str, Any]:
        submission = self.db.get_result_submission(submission_id)
        if not submission:
            raise AppError("Envio de resultado não encontrado.")
        if submission.get("status") != "submitted":
            raise AppError("Este envio já foi revisado.")
        return submission

    def _has_pending_submission(self, token_row: dict[str, Any]) -> bool:
        pairing_id = int(token_row["pairing_id"])
        token_id = int(token_row["id"])
        for submission in self.db.list_result_submissions(
            tournament_id=int(token_row["tournament_id"]),
            status="submitted",
        ):
            if int(submission.get("pairing_id") or 0) == pairing_id or int(submission.get("token_id") or 0) == token_id:
                return True
        return False

    def _validate_token(self, token: str) -> dict[str, Any]:
        legacy = self._assert_signed_token_shape(token)
        token_hash = self._token_hash(token)
        token_row = self.db.get_public_token_by_hash(token_hash)
        if not token_row:
            raise AppError("Token de resultado inválido.")
        if legacy and str(token_row.get("created_at") or "") > self._secret_created_at():
            # RG2-41: só a súmula impressa antes da chave nova vale com a antiga.
            raise AppError("Assinatura do token inválida.")
        if token_row.get("status") != "active":
            raise AppError("Token de resultado já utilizado ou cancelado.")
        if str(token_row.get("expires_at") or "") <= self.db.now():
            raise AppError("Token de resultado expirado.")
        if not hmac.compare_digest(token_hash, self._token_hash(token)):
            raise AppError("Assinatura do token inválida.")
        return token_row

    def _open_pairing(self, tournament_id: int, pairing_id: int) -> dict[str, Any]:
        pairing = self.db.get_pairing(pairing_id)
        if not pairing or int(pairing["tournament_id"]) != int(tournament_id):
            raise AppError("Mesa não encontrada para este torneio.")
        if pairing.get("is_bye"):
            raise AppError("Mesa com bye não recebe resultado por QR.")
        if pairing.get("round_status") == "closed":
            raise AppError("Token não funciona para rodada fechada.")
        return pairing

    @staticmethod
    def _assert_open_pairing_payload(tournament_id: int, pairing: dict[str, Any]) -> None:
        if int(pairing.get("tournament_id") or 0) != int(tournament_id):
            raise AppError("Mesa não encontrada para este torneio.")
        if pairing.get("is_bye"):
            raise AppError("Mesa com bye não recebe resultado por QR.")
        if pairing.get("round_status") == "closed":
            raise AppError("Token não funciona para rodada fechada.")

    def _new_signed_token(
        self,
        tournament_id: int,
        pairing: dict[str, Any],
        secret: bytes | None = None,
    ) -> str:
        nonce = secrets.token_urlsafe(18)
        payload = f"{int(tournament_id)}:{int(pairing['round_id'])}:{int(pairing['id'])}:{nonce}"
        signature = hmac.new(secret or self._signing_secret(), payload.encode("utf-8"), sha256).hexdigest()[:32]
        return f"{payload}:{signature}"

    def _assert_signed_token_shape(self, token: str) -> bool:
        """Confere a assinatura; True quando ela é da chave antiga (súmula de antes do RG2-41)."""
        parts = token.split(":")
        if len(parts) != 5:
            raise AppError("Token de resultado inválido.")
        payload = ":".join(parts[:4]).encode("utf-8")
        try:
            secret = self._secret()
        except SecretUnavailableError as exc:
            raise AppError("Este QR não pode ser conferido neste computador. Peça ao árbitro um QR novo.") from exc
        if hmac.compare_digest(hmac.new(secret, payload, sha256).hexdigest()[:32], parts[4]):
            return False
        if hmac.compare_digest(hmac.new(self._legacy_secret(), payload, sha256).hexdigest()[:32], parts[4]):
            return True
        raise AppError("Assinatura do token inválida.")

    def _secret(self) -> bytes:
        """32 bytes aleatórios criados uma vez por instalação, guardados pela DPAPI (RG2-41)."""
        valor, _criado_em = self.db.ensure_secret_setting(QR_KEY_SETTING, lambda: secrets.token_hex(32))
        return bytes.fromhex(valor)

    def _signing_secret(self) -> bytes:
        """A chave para assinar um QR novo; a que não abre neste computador é trocada.

        Só quem gera QR troca a chave: o envio, que vem da rede, apenas é
        recusado. Falha passageira do Windows sobe, e a chave gravada fica.
        """
        try:
            return self._secret()
        except SecretRefusedError:
            return self._renew_secret()

    def _renew_secret(self) -> bytes:
        with self.db.transaction():
            try:
                return self._secret()  # outra thread acabou de trocar
            except SecretRefusedError as exc:
                motivo = str(exc)
            self.db.save_app_settings(
                {QR_KEY_SETTING: secrets.token_hex(32), f"{QR_KEY_SETTING}_created_at": self.db.now()}
            )
            cancelados = self.db.revoke_active_public_tokens(self.PURPOSE)
            self.db.create_audit_event(
                action="qr_key_renewed",
                entity_type="app_settings",
                reason=motivo,
                after={"revoked_tokens": cancelados},
            )
        self.db.notices.add(
            "Este banco veio de outro computador ou usuário do Windows, e os QR já impressos "
            "não valem mais aqui: imprima de novo os das rodadas abertas."
        )
        return self._secret()

    def _secret_created_at(self) -> str:
        return self.db.ensure_secret_setting(QR_KEY_SETTING, lambda: secrets.token_hex(32))[1]

    def _legacy_secret(self) -> bytes:
        """A chave de antes do RG2-41 (nome do operador + caminho): só lê súmula já impressa."""
        settings = self.db.get_app_settings()
        seed = str(settings.get("operator_name") or "albericus") + str(self.db.db_path)
        return sha256(seed.encode("utf-8")).digest()

    @staticmethod
    def _token_hash(token: str) -> str:
        return sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _token_payload(token_row: dict[str, Any], token: str, base_url: str) -> dict[str, Any]:
        clean_base = base_url.rstrip("/")
        url = f"{clean_base}/resultado?{urlencode({'token': token})}"
        return {
            "token": token,
            "url": url,
            "token_id": int(token_row.get("id") or 0),
            "expires_at": token_row.get("expires_at", ""),
            "board_number": int(token_row.get("board_number") or 0),
        }
