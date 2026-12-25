"""Mixin de auditoria e dados de apoio da Database.

Logs de auditoria, eventos de relógio,
snapshots de pareamento/classificacao, componentes de tiebreak, tokens
públicos e submissões de resultado. Extraído de ``src.core.database`` na
decomposição da God Class. Ver ``_database_base._DatabaseInfra``.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Mapping

from ._database_base import _DatabaseInfra
from .operator import SYSTEM_ACTOR


class AuditMixin(_DatabaseInfra):
    def create_audit_log(
        self,
        action: str,
        actor: str = "",
        role: str = "",
        entity_type: str = "",
        entity_id: int | None = None,
        description: str = "",
        metadata_json: str = "",
    ) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO audit_log (
                    actor, role, action, entity_type, entity_id, description,
                    metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    actor.strip(),
                    role.strip(),
                    action.strip(),
                    entity_type.strip(),
                    entity_id,
                    description.strip(),
                    metadata_json.strip(),
                    self.now(),
                ),
            )
            return int(cursor.lastrowid)

    def list_audit_logs(
        self,
        limit: int = 200,
        action: str = "",
        entity_type: str = "",
        start_date: str = "",
        end_date: str = "",
        actors: Sequence[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Registros do mais novo para o mais antigo. ``actors``: só estes operadores (``None``, todos)."""
        conditions = []
        params: list[Any] = []
        if action:
            conditions.append("action = ?")
            params.append(action.strip())
        if entity_type:
            conditions.append("entity_type = ?")
            params.append(entity_type.strip())
        if start_date:
            conditions.append("created_at >= ?")
            params.append(f"{start_date.strip()} 00:00:00")
        if end_date:
            conditions.append("created_at <= ?")
            params.append(f"{end_date.strip()} 23:59:59")
        if actors is not None:
            conditions.append(f"actor IN ({', '.join('?' * len(actors))})")
            params.extend(actors)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        safe_limit = max(1, min(int(limit or 200), 5000))
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM audit_log
                {where}
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                [*params, safe_limit],
            ).fetchall()
            return self.rows_to_dicts(rows)

    def list_audit_actors(self) -> list[str]:
        """Os operadores que aparecem na auditoria, sem repetir."""
        with self.connect() as connection:
            rows = connection.execute("SELECT DISTINCT actor FROM audit_log WHERE actor <> '' ORDER BY actor")
            return [str(row["actor"]) for row in rows]

    @staticmethod
    def _canonical_json(data: Mapping[str, Any] | list[Any] | None) -> str:
        return json.dumps(data or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @classmethod
    def _hash_payload(cls, data: Mapping[str, Any] | list[Any] | str | None) -> str:
        if isinstance(data, str):
            payload = data
        else:
            payload = cls._canonical_json(data)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _operator_context(self) -> tuple[str, str]:
        """Quem a auditoria registra: o operador logado, ou o sistema (RG2-43)."""
        operator = self.current_operator()
        if operator is None:
            return SYSTEM_ACTOR, ""
        return operator.name, operator.role

    def create_clock_event(
        self,
        tournament_id: int,
        event_type: str,
        round_id: int | None = None,
        pairing_id: int | None = None,
        board_number: int = 0,
        player_id: int | None = None,
        device_id: str = "",
        source: str = "manual",
        side: str = "",
        seconds_remaining: int | None = None,
        note: str = "",
        payload: Mapping[str, Any] | None = None,
        status: str = "logged",
        occurred_at: str = "",
    ) -> int:
        payload_json = self._canonical_json(payload)
        now = self.now()
        event_seed = self._canonical_json(
            {
                "tournament_id": tournament_id,
                "round_id": round_id,
                "pairing_id": pairing_id,
                "event_type": event_type,
                "device_id": device_id,
                "source": source,
                "occurred_at": occurred_at or now,
                "payload_hash": self._hash_payload(payload_json),
            }
        )
        event_id = self._hash_payload(f"{event_seed}:{datetime.now().timestamp()}")
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO clock_events (
                    event_id, tournament_id, round_id, pairing_id, board_number,
                    player_id, device_id, source, event_type, side,
                    seconds_remaining, note, payload_json, status, occurred_at,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    tournament_id,
                    round_id,
                    pairing_id,
                    int(board_number or 0),
                    player_id,
                    device_id.strip(),
                    source.strip() or "manual",
                    event_type.strip(),
                    side.strip(),
                    seconds_remaining,
                    note.strip(),
                    payload_json,
                    status.strip() or "logged",
                    occurred_at.strip() or now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def list_clock_events(
        self,
        tournament_id: int | None = None,
        round_id: int | None = None,
        pairing_id: int | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if tournament_id is not None:
            conditions.append("tournament_id = ?")
            params.append(int(tournament_id))
        if round_id is not None:
            conditions.append("round_id = ?")
            params.append(int(round_id))
        if pairing_id is not None:
            conditions.append("pairing_id = ?")
            params.append(int(pairing_id))
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        safe_limit = max(1, min(int(limit or 200), 5000))
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM clock_events
                {where}
                ORDER BY occurred_at DESC, id DESC
                LIMIT ?
                """,
                [*params, safe_limit],
            ).fetchall()
            return self.rows_to_dicts(rows)

    def create_audit_event(
        self,
        action: str,
        tournament_id: int | None = None,
        round_id: int | None = None,
        entity_type: str = "",
        entity_id: int | None = None,
        reason: str = "",
        before: Mapping[str, Any] | list[Any] | None = None,
        after: Mapping[str, Any] | list[Any] | None = None,
        metadata: Mapping[str, Any] | None = None,
        actor: str = "",
        role: str = "",
    ) -> int:
        before_json = self._canonical_json(before)
        after_json = self._canonical_json(after)
        metadata_json = self._canonical_json(metadata)
        resolved_actor, resolved_role = (actor.strip(), role.strip())
        if not resolved_actor and not resolved_role:
            resolved_actor, resolved_role = self._operator_context()
        event_seed = self._canonical_json(
            {
                "action": action,
                "tournament_id": tournament_id,
                "round_id": round_id,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "before": before,
                "after": after,
                "metadata": metadata,
                "created_at": self.now(),
            }
        )
        event_id = self._hash_payload(f"{event_seed}:{datetime.now().timestamp()}")
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO audit_events (
                    event_id, tournament_id, round_id, entity_type, entity_id,
                    action, actor, role, reason, before_hash, after_hash,
                    before_json, after_json, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    tournament_id,
                    round_id,
                    entity_type.strip(),
                    entity_id,
                    action.strip(),
                    resolved_actor,
                    resolved_role,
                    reason.strip(),
                    self._hash_payload(before_json),
                    self._hash_payload(after_json),
                    before_json,
                    after_json,
                    metadata_json,
                    self.now(),
                ),
            )
            audit_row_id = int(cursor.lastrowid)
        return audit_row_id

    def list_audit_events(
        self,
        tournament_id: int | None = None,
        limit: int = 200,
        action: str = "",
        entity_type: str = "",
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if tournament_id is not None:
            conditions.append("tournament_id = ?")
            params.append(int(tournament_id))
        if action:
            conditions.append("action = ?")
            params.append(action.strip())
        if entity_type:
            conditions.append("entity_type = ?")
            params.append(entity_type.strip())
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        safe_limit = max(1, min(int(limit or 200), 5000))
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM audit_events
                {where}
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                [*params, safe_limit],
            ).fetchall()
            return self.rows_to_dicts(rows)

    def create_pairing_snapshot(
        self,
        tournament_id: int,
        round_number: int,
        stage: str,
        snapshot: Mapping[str, Any] | list[Any],
        round_id: int | None = None,
        pairing_system: str = "",
        pairing_engine_version: str = "",
        ruleset_version: str = "",
    ) -> int:
        snapshot_json = self._canonical_json(snapshot)
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO pairing_snapshots (
                    tournament_id, round_id, round_number, stage, pairing_system,
                    pairing_engine_version, ruleset_version, snapshot_json,
                    snapshot_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(tournament_id),
                    round_id,
                    int(round_number),
                    stage.strip(),
                    pairing_system.strip(),
                    pairing_engine_version.strip(),
                    ruleset_version.strip(),
                    snapshot_json,
                    self._hash_payload(snapshot_json),
                    self.now(),
                ),
            )
            return int(cursor.lastrowid)

    def list_pairing_snapshots(
        self,
        tournament_id: int,
        round_id: int | None = None,
        round_number: int | None = None,
    ) -> list[dict[str, Any]]:
        conditions = ["tournament_id = ?"]
        params: list[Any] = [int(tournament_id)]
        if round_id is not None:
            conditions.append("round_id = ?")
            params.append(int(round_id))
        if round_number is not None:
            conditions.append("round_number = ?")
            params.append(int(round_number))
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM pairing_snapshots
                WHERE {' AND '.join(conditions)}
                ORDER BY round_number ASC, stage ASC, id ASC
                """,
                params,
            ).fetchall()
            return self.rows_to_dicts(rows)

    def create_standings_snapshot(
        self,
        tournament_id: int,
        round_id: int,
        round_number: int,
        standings: list[dict[str, Any]],
    ) -> int:
        standings_json = self._canonical_json(standings)
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO standings_snapshots (
                    tournament_id, round_id, round_number, standings_json,
                    snapshot_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(tournament_id, round_id) DO UPDATE SET
                    standings_json = excluded.standings_json,
                    snapshot_hash = excluded.snapshot_hash,
                    created_at = excluded.created_at,
                    reconcile_pending = 0,
                    reconcile_reason = ''
                """,
                (
                    int(tournament_id),
                    int(round_id),
                    int(round_number),
                    standings_json,
                    self._hash_payload(standings_json),
                    self.now(),
                ),
            )
            return int(cursor.lastrowid)

    def list_standings_snapshots(self, tournament_id: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM standings_snapshots
                WHERE tournament_id = ?
                ORDER BY round_number ASC, id ASC
                """,
                (int(tournament_id),),
            ).fetchall()
            return self.rows_to_dicts(rows)

    def supersede_standings_snapshot(
        self,
        tournament_id: int,
        round_id: int,
        reason: str,
    ) -> str:
        """Move o retrato vigente da rodada para o histórico (ARB-01).

        Devolve o hash do retrato arquivado, ou ``""`` quando não havia retrato.
        Quem chama grava o novo em seguida — e o hash devolvido e o que entra no
        `before` do evento de auditoria, para a comparação ficar registrada.
        """
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM standings_snapshots
                WHERE tournament_id = ? AND round_id = ?
                """,
                (int(tournament_id), int(round_id)),
            ).fetchone()
            if not row:
                return ""
            connection.execute(
                """
                INSERT INTO standings_snapshot_history (
                    tournament_id, round_id, round_number, standings_json,
                    snapshot_hash, created_at, superseded_at, superseded_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["tournament_id"]),
                    int(row["round_id"]),
                    int(row["round_number"]),
                    str(row["standings_json"]),
                    str(row["snapshot_hash"]),
                    str(row["created_at"]),
                    self.now(),
                    str(reason or "").strip(),
                ),
            )
            return str(row["snapshot_hash"])

    # ---- Reconciliação pendente dos retratos (RGS-10) -------------------- #

    def mark_standings_snapshots_pending(
        self,
        tournament_id: int,
        from_round_number: int,
        reason: str,
    ) -> int:
        """Marca para reconciliar os retratos das rodadas FECHADAS >= a corrigida.

        E só a marca — barata, para caber na transação da correção. Quem
        regrava e o trabalhador (`PairingService.reconcile_pending_snapshots`).
        Cada marca sobe `reconcile_generation`; uma segunda correção antes da
        reconciliação junta o motivo ao anterior, para o histórico dizer as
        duas. Devolve quantos retratos ficaram pendentes.
        """
        motivo = str(reason or "").strip()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE standings_snapshots
                SET reconcile_pending = 1,
                    reconcile_generation = reconcile_generation + 1,
                    reconcile_reason = substr(
                        CASE
                            WHEN reconcile_pending = 1
                                 AND reconcile_reason <> ''
                                 AND reconcile_reason <> :motivo
                            THEN reconcile_reason || ' | ' || :motivo
                            ELSE :motivo
                        END,
                        1, 1000
                    )
                WHERE tournament_id = :torneio
                  AND round_number >= :rodada
                  AND round_id IN (
                      SELECT id FROM rounds
                      WHERE tournament_id = :torneio AND status = 'closed'
                  )
                """,
                {
                    "motivo": motivo,
                    "torneio": int(tournament_id),
                    "rodada": int(from_round_number),
                },
            )
            return int(cursor.rowcount or 0)

    def list_pending_standings_snapshots(
        self, tournament_id: int | None = None
    ) -> list[dict[str, Any]]:
        """Retratos a reconciliar, por torneio e rodada (sem o JSON, que e grande)."""
        query = """
            SELECT id, tournament_id, round_id, round_number, snapshot_hash,
                   reconcile_reason, reconcile_generation
            FROM standings_snapshots
            WHERE reconcile_pending = 1
        """
        params: tuple[Any, ...] = ()
        if tournament_id is not None:
            query += " AND tournament_id = ?"
            params = (int(tournament_id),)
        query += " ORDER BY tournament_id ASC, round_number ASC, id ASC"
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
            return self.rows_to_dicts(rows)

    def standings_snapshot_reconcile_state(
        self, tournament_id: int, round_id: int
    ) -> dict[str, Any] | None:
        """``{"pending": 0/1, "generation": n}`` do retrato, ou None se nao existe."""
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT reconcile_pending, reconcile_generation
                FROM standings_snapshots
                WHERE tournament_id = ? AND round_id = ?
                """,
                (int(tournament_id), int(round_id)),
            ).fetchone()
        if row is None:
            return None
        return {
            "pending": int(row["reconcile_pending"] or 0),
            "generation": int(row["reconcile_generation"] or 0),
        }

    def list_superseded_standings_snapshots(
        self, tournament_id: int
    ) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM standings_snapshot_history
                WHERE tournament_id = ?
                ORDER BY round_number ASC, superseded_at ASC, id ASC
                """,
                (int(tournament_id),),
            ).fetchall()
            return self.rows_to_dicts(rows)

    # ---- Desbloqueio pontual de correção (ARB-01) ----------------------- #

    def create_correction_unlock(
        self,
        tournament_id: int,
        round_id: int,
        *,
        reason: str,
        expires_at: str,
        actor: str = "",
        role: str = "",
    ) -> int:
        resolved_actor, resolved_role = (actor.strip(), role.strip())
        if not resolved_actor and not resolved_role:
            resolved_actor, resolved_role = self._operator_context()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO correction_unlocks (
                    tournament_id, round_id, reason, actor, role,
                    granted_at, expires_at, revoked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, '')
                """,
                (
                    int(tournament_id),
                    int(round_id),
                    str(reason or "").strip(),
                    resolved_actor,
                    resolved_role,
                    self.now(),
                    str(expires_at),
                ),
            )
            return int(cursor.lastrowid)

    def list_correction_unlocks(
        self,
        tournament_id: int,
        round_id: int | None = None,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT *
            FROM correction_unlocks
            WHERE tournament_id = ?
        """
        params: list[Any] = [int(tournament_id)]
        if round_id is not None:
            query += " AND round_id = ?"
            params.append(int(round_id))
        query += " ORDER BY granted_at DESC, id DESC"
        with self.connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
            return self.rows_to_dicts(rows)

    def revoke_correction_unlocks(self, tournament_id: int, round_id: int) -> int:
        """Revoga os desbloqueios vigentes da rodada. Devolve quantos caíram."""
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE correction_unlocks
                SET revoked_at = ?
                WHERE tournament_id = ? AND round_id = ? AND revoked_at = ''
                """,
                (self.now(), int(tournament_id), int(round_id)),
            )
            return int(cursor.rowcount or 0)

    def replace_tiebreak_components(
        self,
        tournament_id: int,
        round_id: int | None,
        round_number: int,
        components: list[dict[str, Any]],
    ) -> None:
        with self.connect() as connection:
            if round_id is None:
                connection.execute(
                    "DELETE FROM tiebreak_components WHERE tournament_id = ? AND round_id IS NULL",
                    (int(tournament_id),),
                )
            else:
                connection.execute(
                    "DELETE FROM tiebreak_components WHERE tournament_id = ? AND round_id = ?",
                    (int(tournament_id), int(round_id)),
                )
            rows = [
                (
                    int(tournament_id),
                    int(round_id) if round_id is not None else None,
                    int(round_number),
                    int(item["player_id"]),
                    str(item.get("player_name", "")),
                    str(item["criterion"]),
                    item.get("value"),
                    self._canonical_json(item.get("components", {})),
                    self.now(),
                )
                for item in components
            ]
            if rows:
                connection.executemany(
                    """
                    INSERT INTO tiebreak_components (
                        tournament_id, round_id, round_number, player_id, player_name,
                        criterion, value, components_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )

    def list_tiebreak_components(
        self,
        tournament_id: int,
        player_id: int | None = None,
        round_id: int | None = None,
    ) -> list[dict[str, Any]]:
        conditions = ["tournament_id = ?"]
        params: list[Any] = [int(tournament_id)]
        if player_id is not None:
            conditions.append("player_id = ?")
            params.append(int(player_id))
        if round_id is not None:
            conditions.append("round_id = ?")
            params.append(int(round_id))
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM tiebreak_components
                WHERE {' AND '.join(conditions)}
                ORDER BY round_number DESC, player_name COLLATE NOCASE ASC, criterion ASC
                """,
                params,
            ).fetchall()
            return self.rows_to_dicts(rows)

    def create_public_token(
        self,
        token_hash: str,
        tournament_id: int,
        round_id: int,
        pairing_id: int,
        board_number: int,
        expires_at: str,
        purpose: str = "result_submission",
    ) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO public_tokens (
                    token_hash, tournament_id, round_id, pairing_id, board_number,
                    purpose, status, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)
                """,
                (
                    token_hash,
                    int(tournament_id),
                    int(round_id),
                    int(pairing_id),
                    int(board_number),
                    purpose.strip() or "result_submission",
                    expires_at,
                    self.now(),
                ),
            )
            return int(cursor.lastrowid)

    def create_public_tokens_batch(
        self,
        tokens: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not tokens:
            return []
        now = self.now()
        created = []
        with self.connect() as connection:
            for token in tokens:
                cursor = connection.execute(
                    """
                    INSERT INTO public_tokens (
                        token_hash, tournament_id, round_id, pairing_id, board_number,
                        purpose, status, expires_at, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)
                    """,
                    (
                        str(token["token_hash"]),
                        int(token["tournament_id"]),
                        int(token["round_id"]),
                        int(token["pairing_id"]),
                        int(token["board_number"]),
                        str(token.get("purpose") or "result_submission"),
                        str(token["expires_at"]),
                        now,
                    ),
                )
                created.append({**token, "id": int(cursor.lastrowid)})
        return created

    def get_public_token_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM public_tokens
                WHERE token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            return dict(row) if row else None

    def get_active_public_token_for_pairing(self, pairing_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM public_tokens
                WHERE pairing_id = ? AND status = 'active' AND expires_at > ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (int(pairing_id), self.now()),
            ).fetchone()
            return dict(row) if row else None

    def revoke_active_public_tokens(self, purpose: str) -> int:
        """Cancela todos os tokens ativos dessa finalidade; devolve quantos eram."""
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE public_tokens SET status = 'revoked', used_at = '' WHERE purpose = ? AND status = 'active'",
                (purpose,),
            )
            return int(cursor.rowcount)

    def close_active_public_tokens(self, pairing_id: int, status: str, used_at: str = "") -> int:
        """Encerra TODOS os tokens ativos da mesa com esse ``status``; devolve quantos eram."""
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE public_tokens SET status = ?, used_at = ? WHERE pairing_id = ? AND status = 'active'",
                (status.strip(), used_at, int(pairing_id)),
            )
            return int(cursor.rowcount)

    def update_public_token_status(self, token_id: int, status: str, used_at: str = "") -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE public_tokens
                SET status = ?, used_at = ?
                WHERE id = ?
                """,
                (status.strip(), used_at, int(token_id)),
            )

    def create_result_submission(
        self,
        tournament_id: int,
        round_id: int,
        pairing_id: int,
        token_id: int | None,
        board_number: int,
        submitted_result: str,
        submitter: str = "",
    ) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO result_submissions (
                    tournament_id, round_id, pairing_id, token_id, board_number,
                    submitted_result, submitter, status, submitted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'submitted', ?)
                """,
                (
                    int(tournament_id),
                    int(round_id),
                    int(pairing_id),
                    token_id,
                    int(board_number),
                    submitted_result.strip(),
                    submitter.strip(),
                    self.now(),
                ),
            )
            return int(cursor.lastrowid)

    def get_result_submission(self, submission_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    s.*,
                    r.status AS round_status,
                    p.result AS current_result
                FROM result_submissions s
                JOIN rounds r ON r.id = s.round_id
                JOIN pairings p ON p.id = s.pairing_id
                WHERE s.id = ?
                """,
                (int(submission_id),),
            ).fetchone()
            return dict(row) if row else None

    def list_result_submissions(
        self,
        tournament_id: int | None = None,
        status: str = "",
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if tournament_id is not None:
            conditions.append("s.tournament_id = ?")
            params.append(int(tournament_id))
        if status:
            conditions.append("s.status = ?")
            params.append(status.strip())
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT
                    s.*,
                    t.name AS tournament_name,
                    r.number AS round_number,
                    r.status AS round_status,
                    p.result AS current_result
                FROM result_submissions s
                JOIN tournaments t ON t.id = s.tournament_id
                JOIN rounds r ON r.id = s.round_id
                JOIN pairings p ON p.id = s.pairing_id
                {where}
                ORDER BY s.submitted_at DESC, s.id DESC
                LIMIT ?
                """,
                [*params, max(1, min(int(limit or 500), 5000))],
            ).fetchall()
            return self.rows_to_dicts(rows)

    def update_result_submission_status(
        self,
        submission_id: int,
        status: str,
        reviewer: str = "",
        reason: str = "",
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE result_submissions
                SET status = ?, reviewer = ?, reason = ?, reviewed_at = ?
                WHERE id = ?
                """,
                (status.strip(), reviewer.strip(), reason.strip(), self.now(), int(submission_id)),
            )
