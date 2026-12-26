from __future__ import annotations
import html
import json
import logging
import math
import re
import secrets
import shutil
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Mapping, TYPE_CHECKING
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from src.core.database import BASE_DIR, DEFAULT_CERTIFICATE_TEMPLATES, Database
from src.services.access_export import access_driver_available, write_accdb, write_csv_bundle
from src.services.constants import *
from src.services.spreadsheet_safety import unguard_csv_cell
from src.services.text_files import LINE_ERROR, csv_records, download_text, line_error, one_line, read_text_file
from src.services.import_headers import normalize_key, normalize_text, suggest_mapping
from src.services.numeric_fields import rating_cell
from src.services.fide_norms import build_norm_report
from src.services.fide_rating import build_fide_report_rows
from src.services.list_layouts import STANDINGS_COLUMNS, resolve_column_specs, resolve_columns
from src.services.prizes import PRIZE_KINDS, PRIZE_POLICIES, allocate_prizes
from src.domain.dates import DataInvalida, parse_date, storage_text
from src.services.trf_import import TrfError, build_trf_rounds, parse_trf
from src.services.transactions import atomic
from src.services.permissions import requires

if TYPE_CHECKING:
    from src.services.club_service import ClubService
    from src.services.member_service import MemberService, GuardianService
    from src.services.tournament_service import TournamentService, RefereeService, TeamService
    from src.services.pairing_service import PairingService
    from src.services.finance_service import FinanceService
    from src.services.event_service import EventService, CalendarService
    from src.services.education_service import TrainingService, ExerciseService, LibraryService, LearningLevelService
    from src.services.inventory_service import InventoryService
    from src.services.security_service import SecurityService
    from src.services.export_service import ExportService, ImportService, CertificateService
    from src.services.rating_service import OfficialRatingService, InternalRatingService
    from src.services.dashboard_service import DashboardService, CommunicationService

logger = logging.getLogger(__name__)


# Campos canônicos de inscrição usados pelo assistente de importação com
# mapeamento de colunas (REG-02) e pelo gerador de formulário padronizado
# (REG-01). Os sinônimos são os que ``_online_registration_payload`` aceita;
# a primeira chave de cada campo coincide com a chave canônica usada no payload,
# de modo que mapear uma coluna para ``key`` a torna reconhecível por ``_pick``.
REGISTRATION_IMPORT_FIELDS: list[dict[str, Any]] = [
    {"key": "name", "label": "Nome completo", "required": True, "type": "text",
     "synonyms": ["name", "nome", "jogador", "nome completo", "nome completo do jogador",
                  "nome do jogador", "nome do atleta", "atleta", "participante", "full name"]},
    {"key": "surname", "label": "Sobrenome", "required": False, "type": "text",
     "synonyms": ["surname", "sobrenome", "last name"]},
    {"key": "given_name", "label": "Nome próprio", "required": False, "type": "text",
     "synonyms": ["given_name", "nome proprio", "nome_proprio", "first name", "primeiro nome"]},
    {"key": "birth_date", "label": "Data de nascimento", "required": False, "type": "date",
     "synonyms": ["birth_date", "nascimento", "data nascimento", "data de nascimento",
                  "data nasc", "dt nascimento", "data de nasc"]},
    {"key": "age", "label": "Idade", "required": False, "type": "integer",
     "synonyms": ["age", "idade", "anos"]},
    {"key": "sex", "label": "Sexo", "required": False, "type": "choice", "choices": ["M", "F"],
     "synonyms": ["sex", "sexo", "genero", "gênero", "genero do jogador"]},
    {"key": "club", "label": "Clube/Cidade", "required": False, "type": "text",
     "synonyms": ["club", "clube", "cidade", "clube cidade", "clube / cidade", "clube/cidade", "municipio"]},
    {"key": "category", "label": "Categoria", "required": False, "type": "text",
     "synonyms": ["category", "categoria", "categoria pretendida"]},
    {"key": "rating", "label": "Rating", "required": False, "type": "integer",
     "synonyms": ["rating", "rating principal", "elo", "rtg"]},
    {"key": "national_rating", "label": "Rating nacional (CBX)", "required": False, "type": "integer",
     "synonyms": ["national_rating", "rating nacional", "rating_nacional", "elo nacional",
                  "elo_nacional", "cbx_rating", "rating cbx"]},
    {"key": "international_rating", "label": "Rating internacional (FIDE)", "required": False, "type": "integer",
     "synonyms": ["international_rating", "rating internacional", "rating_internacional",
                  "elo fide", "elo_fide", "fide_rating", "rating fide"]},
    {"key": "fide_id", "label": "ID FIDE", "required": False, "type": "text",
     "synonyms": ["fide_id", "fide", "id fide", "id_fide", "fide id"]},
    {"key": "cbx_id", "label": "ID CBX", "required": False, "type": "text",
     "synonyms": ["cbx_id", "cbx", "id cbx", "id_cbx", "cbx id"]},
    {"key": "lbx_id", "label": "ID LBX", "required": False, "type": "text",
     "synonyms": ["lbx_id", "lbx", "id lbx", "id_lbx", "lbx id"]},
    {"key": "federation_id", "label": "ID federação", "required": False, "type": "text",
     "synonyms": ["federation_id", "id federacao", "id_federacao", "federacao"]},
    {"key": "title", "label": "Título FIDE", "required": False, "type": "text",
     "synonyms": ["title", "titulo", "titulo fide"]},
]

# Cabeçalhos aceitos por campo, e os campos copiados como texto.
FIELD_SYNONYMS: dict[str, list[str]] = {field["key"]: field["synonyms"] for field in REGISTRATION_IMPORT_FIELDS}
TEXT_FIELDS = (
    "club", "category", "federation_id", "fide_id", "cbx_id", "lbx_id", "surname", "given_name", "title", "sex",
)

# Perguntas do formulário de inscrição padronizado (REG-01). Os títulos são
# escolhidos para que o CSV de respostas seja reconhecido por
# ``_online_registration_payload`` sem mapeamento manual.
REGISTRATION_FORM_QUESTIONS: list[dict[str, Any]] = [
    {"title": "Nome completo do jogador", "type": "text", "required": True},
    {"title": "Data de nascimento", "type": "date", "required": False},
    {"title": "Sexo", "type": "choice", "required": False, "choices": ["M", "F"]},
    {"title": "Clube/Cidade", "type": "text", "required": False},
    {"title": "Categoria", "type": "text", "required": False},
    {"title": "Rating", "type": "integer", "required": False},
    {"title": "FIDE ID", "type": "text", "required": False},
    {"title": "CBX ID", "type": "text", "required": False},
    {"title": "LBX ID", "type": "text", "required": False},
    {"title": "E-mail", "type": "text", "required": False},
    {"title": "Telefone/WhatsApp", "type": "text", "required": False},
]


class _RowRefused(Exception):
    """A linha não entra; cada argumento é um motivo."""


class ImportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def preview_online_registrations_csv(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        return self.preview_online_registrations(tournament_id, file_path)

    def preview_online_registrations(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        tournament = self.db.get_tournament(tournament_id)
        if not tournament:
            raise AppError("Selecione um torneio válido.")

        rows = self._online_registration_rows(tournament_id, file_path)
        summary = {
            "total": len(rows),
            "ready": sum(1 for row in rows if row["status"] == "ready"),
            "duplicate": sum(1 for row in rows if row["status"] == "duplicate"),
            "error": sum(1 for row in rows if row["status"] == "error"),
        }
        return {"rows": rows, **summary}

    @requires("tournament_write")
    def import_online_registrations_csv(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        return self.import_online_registrations(tournament_id, file_path)

    @requires("tournament_write")
    def import_online_registrations(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        preview = self.preview_online_registrations(tournament_id, file_path)
        result = self._persist_ready_rows(tournament_id, preview)
        logger.info(
            "%s inscricoes online importadas de %s para o torneio %s; %s ignoradas",
            result["imported"],
            file_path,
            tournament_id,
            result["skipped"],
        )
        return result

    @atomic
    def _persist_ready_rows(self, tournament_id: int, preview: dict[str, Any]) -> dict[str, Any]:
        """Grava as inscrições prontas, todas ou nenhuma: uma falha no meio desfaz as anteriores."""
        imported = 0
        skipped = 0
        imported_player_ids: list[int] = []
        errors: list[str] = []
        for row in preview["rows"]:
            if row["status"] != "ready":
                skipped += 1
                if row["status"] == "error":
                    errors.append(f"Linha {row['line']}: {row['message']}")
                continue
            payload = row["payload"]
            imported_player_ids.append(self.db.create_player(tournament_id=tournament_id, **payload))
            imported += 1
        return {
            **preview,
            "imported": imported,
            "skipped": skipped,
            "errors": errors,
            "player_ids": imported_player_ids,
        }

    # --- REG-02: importação com mapeamento de colunas ---------------------

    def inspect_source(self, source: str | Path, sample_size: int = 5) -> dict[str, Any]:
        """Lê um arquivo/URL tabular e devolve cabeçalhos, amostra e palpite de
        mapeamento por heurística para o assistente de importação."""
        tabular = self._read_tabular(source)
        headers = tabular["headers"]
        sample_rows = [dict(row) for _, row in tabular["rows"][: max(0, int(sample_size))]]
        fields = [
            {
                "key": field["key"],
                "label": field["label"],
                "required": field["required"],
                "type": field["type"],
                "choices": list(field.get("choices", [])),
            }
            for field in REGISTRATION_IMPORT_FIELDS
        ]
        return {
            "headers": headers,
            "sample_rows": sample_rows,
            "fields": fields,
            "suggested_mapping": self._suggest_mapping(headers),
            "total_rows": len(tabular["rows"]),
        }

    def _suggest_mapping(self, headers: list[str]) -> dict[str, str]:
        return suggest_mapping(headers, REGISTRATION_IMPORT_FIELDS)

    def _apply_mapping(self, row: dict[str, Any], mapping: Mapping[str, str]) -> dict[str, Any]:
        # A linha recusada na leitura continua recusada: o mapeamento só troca colunas.
        mapped: dict[str, Any] = {LINE_ERROR: row[LINE_ERROR]} if LINE_ERROR in row else {}
        for field_key, header in mapping.items():
            if not header or header not in row:
                continue
            mapped[field_key] = row.get(header, "")

        age_value = str(mapped.pop("age", "") or "").strip()
        if age_value and not str(mapped.get("birth_date") or "").strip():
            birth_year = self._birth_year_from_age(age_value)
            if birth_year:
                mapped["birth_date"] = birth_year

        name = str(mapped.get("name") or "").strip()
        if name and "," in name and not str(mapped.get("surname") or "").strip():
            surname, _, given = name.partition(",")
            surname = surname.strip()
            given = given.strip()
            if surname and given:
                mapped["surname"] = surname
                if not str(mapped.get("given_name") or "").strip():
                    mapped["given_name"] = given
                mapped["name"] = f"{given} {surname}"
        return mapped

    @staticmethod
    def _birth_year_from_age(value: str) -> str:
        try:
            age = int(float(str(value).strip()))
        except (ValueError, TypeError):  # silencioso: idade ilegível não vira ano de nascimento (o jogador entra sem nascimento)
            return ""
        if age <= 0 or age > 120:
            return ""
        return str(date.today().year - age)

    def preview_mapped_registrations(
        self, tournament_id: int, source: str | Path, mapping: Mapping[str, str]
    ) -> dict[str, Any]:
        tournament = self.db.get_tournament(tournament_id)
        if not tournament:
            raise AppError("Selecione um torneio válido.")
        name_header = mapping.get("name", "")
        if not name_header:
            raise AppError("Mapeie a coluna do nome do jogador antes de importar.")

        tabular = self._read_tabular(source)
        source_rows = [(line, self._apply_mapping(row, mapping)) for line, row in tabular["rows"]]
        rows = self._build_registration_rows(tournament_id, source_rows)
        summary = {
            "total": len(rows),
            "ready": sum(1 for row in rows if row["status"] == "ready"),
            "duplicate": sum(1 for row in rows if row["status"] == "duplicate"),
            "error": sum(1 for row in rows if row["status"] == "error"),
        }
        return {"rows": rows, **summary}

    @requires("tournament_write")
    def import_mapped_registrations(
        self, tournament_id: int, source: str | Path, mapping: Mapping[str, str]
    ) -> dict[str, Any]:
        preview = self.preview_mapped_registrations(tournament_id, source, mapping)
        result = self._persist_ready_rows(tournament_id, preview)
        logger.info(
            "%s inscricoes importadas com mapeamento de %s para o torneio %s; %s ignoradas",
            result["imported"],
            source,
            tournament_id,
            result["skipped"],
        )
        return result

    # --- REG-02: perfis de mapeamento reutilizáveis -----------------------

    MAPPING_PROFILES_SETTING = "import_mapping_profiles"

    def list_mapping_profiles(self) -> dict[str, dict[str, str]]:
        """Perfis de mapeamento gravados; ilegíveis listam vazio e avisam no log (RG2-32)."""
        profiles, legivel = self._stored_mapping_profiles()
        if not legivel:
            logger.warning("Perfis de mapeamento (%s) ilegiveis; nenhum listado.", self.MAPPING_PROFILES_SETTING)
        return profiles

    def _stored_mapping_profiles(self) -> tuple[dict[str, dict[str, str]], bool]:
        raw = str(self.db.get_app_settings().get(self.MAPPING_PROFILES_SETTING) or "").strip()
        if not raw:
            return {}, True
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {}, False
        if not isinstance(data, dict):
            return {}, False
        profiles: dict[str, dict[str, str]] = {}
        for name, mapping in data.items():
            if isinstance(mapping, dict):
                profiles[str(name)] = {str(k): str(v) for k, v in mapping.items() if v}
        return profiles, True

    def _writable_mapping_profiles(self) -> dict[str, dict[str, str]]:
        """Os perfis gravados, para regravar; recusa se ilegíveis — regravar apagaria todos."""
        profiles, legivel = self._stored_mapping_profiles()
        if not legivel:
            raise AppError(
                "Os perfis de mapeamento gravados estão ilegíveis. Nada foi gravado, para não apagar "
                "os perfis existentes; restaure um backup ou peça suporte."
            )
        return profiles

    @requires("tournament_write")
    def save_mapping_profile(self, name: str, mapping: Mapping[str, str]) -> None:
        name = str(name or "").strip()
        if not name:
            raise AppError("Informe um nome para o perfil de mapeamento.")
        profiles = self._writable_mapping_profiles()
        profiles[name] = {str(k): str(v) for k, v in mapping.items() if v}
        self.db.save_app_settings(
            {self.MAPPING_PROFILES_SETTING: json.dumps(profiles, ensure_ascii=False)}
        )

    @requires("tournament_write")
    def delete_mapping_profile(self, name: str) -> None:
        profiles = self._writable_mapping_profiles()
        if str(name) in profiles:
            del profiles[str(name)]
            self.db.save_app_settings(
                {self.MAPPING_PROFILES_SETTING: json.dumps(profiles, ensure_ascii=False)}
            )

    @requires("tournament_write")
    def import_players_csv(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        path = Path(file_path)
        rows = self._player_rows_from_csv(path)
        result = self._import_player_rows(tournament_id, rows, path)
        logger.info("%s jogadores importados de %s para o torneio %s", result["imported"], path, tournament_id)
        return result

    @requires("tournament_write")
    def import_trf(self, file_path: str | Path) -> dict[str, Any]:
        """Cria um novo torneio a partir de um arquivo TRF (FIDE/Swiss-Manager).

        Importa cabeçalho, árbitros, calendário, jogadores, rodadas e equipes
        (FED-04). O que o arquivo não tem — clube, categoria, inscrição — fica
        vazio; o round-trip promete o que o TRF carrega, e não mais do que isso.
        """
        path = Path(file_path)
        parsed = self._read_trf(path)

        name = parsed["name"] or f"Torneio importado ({path.stem})"
        rounds_count = parsed["rounds_count"] if parsed["rounds_count"] > 0 else 7
        # RGS-08: torneio, ajustes, agenda, jogadores, equipes e rodadas entram
        # juntos ou nada entra. Antes, uma falha no meio deixava um torneio
        # pela metade na lista (sem rodadas, ou com metade dos jogadores).
        with self.db.transaction():
            tournament_id = self.db.create_tournament(
                name=name,
                location=parsed["location"],
                rounds_count=rounds_count,
                time_control=parsed["time_control"],
                start_date=parsed["start_date"],
                end_date=parsed["end_date"],
            )
            # Federação, árbitros e calendário vinham no arquivo e eram descartados
            # (FED-04): o torneio importado nascia sem árbitro e sem datas, e o TRF
            # que ele exportava depois já não era o mesmo arquivo.
            ajustes = {
                chave: valor
                for chave, valor in (
                    ("federation", parsed["federation"]),
                    ("chief_arbiter", parsed.get("chief_arbiter", "")),
                    ("arbiters", "\n".join(parsed.get("deputy_arbiters") or [])),
                )
                if valor
            }
            if ajustes:
                settings = self.db.get_tournament_settings(tournament_id) or {}
                settings.update(ajustes)
                self.db.save_tournament_settings(tournament_id, settings)

            agenda = [
                {"round_number": numero, "date": data, "time": ""}
                for numero, data in enumerate(parsed.get("round_dates") or [], start=1)
                if data
            ]
            if agenda:
                self.db.save_round_schedule(tournament_id, agenda)

            rank_to_id: dict[int, int] = {}
            for player in parsed["players"]:
                player_id = self.db.create_player(
                    tournament_id=tournament_id,
                    name=player["name"],
                    surname=player["surname"],
                    given_name=player["given_name"],
                    title=player["title"],
                    sex=player["sex"],
                    rating=player["rating"],
                    international_rating=player["rating"],
                    federation_id=player["federation_id"],
                    fide_id=player["fide_id"],
                    birth_date=player["birth_date"],
                )
                rank_to_id[int(player["start_rank"])] = player_id

            equipes = self._create_imported_teams(tournament_id, parsed.get("teams") or [], rank_to_id)
            rounds = build_trf_rounds(parsed["players"], rank_to_id)
            open_rounds = 0
            for round_number, pairings in rounds:
                round_id = self.db.create_round_with_pairings(
                    tournament_id,
                    round_number,
                    pairings,
                    pairing_engine_version="trf-import",
                    ruleset_version="trf-import",
                )
                # RG2-13 (D8): só fecha a rodada com todas as mesas decididas;
                # a pareada e ainda sem resultado entra aberta, para continuar.
                if all(pairing["result"] in FINAL_RESULTS for pairing in pairings):
                    self.db.close_round(round_id)
                else:
                    open_rounds += 1

        logger.info(
            "TRF importado de %s: torneio %s com %s jogadores e %s rodadas",
            path,
            tournament_id,
            len(parsed["players"]),
            len(rounds),
        )
        return {
            "tournament_id": tournament_id,
            "name": name,
            "players_imported": len(parsed["players"]),
            "rounds_imported": len(rounds),
            "open_rounds": open_rounds,
            "rounds_count": rounds_count,
            "teams_imported": equipes,
            "warnings": list(parsed["warnings"]),
        }

    def preview_trf(self, file_path: str | Path) -> dict[str, Any]:
        """O que ``import_trf`` vai criar, e os avisos, sem gravar nada (RG2-13)."""
        path = Path(file_path)
        parsed = self._read_trf(path)
        return {
            "name": parsed["name"] or f"Torneio importado ({path.stem})",
            "players": len(parsed["players"]),
            "rounds_count": parsed["rounds_count"],
            "warnings": list(parsed["warnings"]),
        }

    @staticmethod
    def _read_trf(path: Path) -> dict[str, Any]:
        """Lê e interpreta o TRF; erro de formato vira ``AppError`` com a linha."""
        try:
            parsed = parse_trf(read_text_file(path))
        except TrfError as exc:
            # Data impossível (RGS-07) ou rank ilegível/repetido (RG2-13): nada é
            # criado, e a mensagem diz a linha para o árbitro corrigir o TRF.
            raise AppError(f"{exc} Corrija o arquivo e importe de novo.") from exc
        if not parsed["players"]:
            raise AppError("Arquivo TRF sem jogadores reconhecíveis (linhas 001).")
        return parsed

    def _create_imported_teams(
        self,
        tournament_id: int,
        teams: list[dict[str, Any]],
        rank_to_id: dict[int, int],
    ) -> int:
        """Recria a seção de equipes do TRF (registros 013/310) — FED-04.

        O tabuleiro sai da ORDEM em que os start-ranks aparecem na linha, que e
        como o TRF declara a ordem de forca da equipe. Jogador que a linha cita e
        o arquivo não traz e ignorado: melhor uma equipe menor do que uma equipe
        com um jogador inventado.
        """
        criadas = 0
        for equipe in teams:
            membros = [
                rank_to_id[int(rank)] for rank in equipe.get("start_ranks", []) if int(rank) in rank_to_id
            ]
            if not membros:
                continue
            team_id = self.db.create_team(tournament_id, str(equipe["name"]))
            for tabuleiro, player_id in enumerate(membros, start=1):
                self.db.add_player_to_team(team_id, player_id, board_number=tabuleiro)
            criadas += 1
        return criadas

    @requires("tournament_write")
    def import_players(self, tournament_id: int, file_path: str | Path) -> dict[str, Any]:
        path = Path(file_path)
        extension = path.suffix.lower()
        if extension == ".csv":
            return self.import_players_csv(tournament_id, path)
        if extension in {".xls", ".xlsx"}:
            rows = self._player_rows_from_spreadsheet(path)
            result = self._import_player_rows(tournament_id, rows, path)
            logger.info("%s jogadores importados de %s para o torneio %s", result["imported"], path, tournament_id)
            return result
        raise AppError("Formato não suportado. Use .csv, .xls ou .xlsx.")

    @requires("member_write")
    def import_members(self, file_path: str | Path) -> dict[str, Any]:
        path = Path(file_path)
        extension = path.suffix.lower()
        if extension == ".csv":
            rows = self._player_rows_from_csv(path)
        elif extension in {".xls", ".xlsx"}:
            rows = self._player_rows_from_spreadsheet(path)
        else:
            raise AppError("Formato não suportado. Use .csv, .xls ou .xlsx.")

        result = self._import_member_rows(rows)
        logger.info("%s membros importados de %s", result["imported"], path)
        return result

    def _import_member_rows(self, rows: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
        from src.services.member_service import MemberService

        member_service = MemberService(self.db)
        imported = 0
        skipped = 0
        errors: list[str] = []
        existing_members = self.db.list_members(active_only=False)
        seen_keys: set[tuple[str, str]] = set()

        for line_number, row in rows:
            try:
                # A escola e a turma que a linha cria só ficam se o membro entrar.
                with self.db.transaction():
                    payload, row_errors, row_warnings = self._member_payload_from_row(row)
                    if row_errors:
                        raise _RowRefused(*row_errors)
                    duplicate_key = self._member_duplicate_key(payload)
                    if duplicate_key in seen_keys or self._matches_existing_member(payload, existing_members):
                        raise _RowRefused("membro duplicado ignorado.")
                    member_id = member_service.create_member(payload)
            except Exception as exc:
                skipped += 1
                reasons = exc.args if isinstance(exc, _RowRefused) else (exc,)
                errors.extend(f"Linha {line_number}: {reason}" for reason in reasons)
                continue
            errors.extend(f"Linha {line_number}: {aviso}" for aviso in row_warnings)

            created = self.db.get_member(member_id)
            if created:
                existing_members.append(created)
            seen_keys.add(duplicate_key)
            imported += 1

        return {"imported": imported, "skipped": skipped, "errors": errors}

    def _member_payload_from_row(self, row: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
        """``(payload, erros, avisos)``: erro recusa a linha; aviso a importa e fica na lista."""
        errors: list[str] = []
        warnings: list[str] = []
        if problem := line_error(row):
            return {}, [problem], []
        full_name = one_line(self._pick(row, "name", "nome", "membro", "aluno", "jogador", "nome completo"))
        surname = one_line(self._pick(row, "surname", "sobrenome"))
        name = full_name
        if not surname and "," in full_name:
            surname, name = [part.strip() for part in full_name.split(",", maxsplit=1)]
        if not name:
            errors.append("nome vazio")

        rating = self._rating(row, errors, "rating", "rating", "elo", "rtg")

        # Clube recusado é ``None``: a turma não é procurada nem criada (a linha já não entra).
        club_id, club_error = self._resolve_club_id(
            self._pick(row, "club_id", "id_clube", "id escola", "id_escola"),
            self._pick(row, "club", "clube", "escola", "unidade"),
        )
        if club_error:
            errors.append(club_error)

        class_id, class_error = self._resolve_class_id(
            club_id,
            self._pick(row, "class_id", "id_turma", "turma_id"),
            self._pick(row, "class", "turma", "sala"),
        )
        if class_error:
            errors.append(class_error)

        learning_level_id, level_warning = self._resolve_learning_level_id(
            self._pick(row, "learning_level_id", "nivel_id", "id_nivel"),
            self._pick(row, "learning_level", "nivel", "nivel de aprendizagem"),
        )
        if level_warning:
            warnings.append(level_warning)
        member_birth_date, birth_error = self._pick_date(
            row, "birth_date", "nascimento", "data nascimento", "data de nascimento", label="data de nascimento"
        )
        if birth_error:
            errors.append(birth_error)
        member_type = self._normalize_member_type(self._pick(row, "member_type", "tipo", "vinculo"))
        status = self._normalize_member_status(self._pick(row, "status", "situacao"))

        payload = {
            "name": name,
            "surname": surname,
            "sex": self._pick(row, "sex", "sexo", "genero", "gênero"),
            "club_id": club_id,
            "class_id": class_id,
            "learning_level_id": learning_level_id,
            "city": self._pick(row, "city", "cidade"),
            "phone": self._pick(row, "phone", "telefone", "celular", "whatsapp"),
            "email": self._pick(row, "email", "e-mail"),
            "document": self._pick(row, "document", "documento", "cpf", "rg"),
            "birth_date": member_birth_date,
            "rating": rating,
            "category": self._pick(row, "category", "categoria"),
            "member_type": member_type,
            "status": status,
            "guardian_name": self._pick(row, "guardian_name", "responsavel", "responsável", "nome responsavel"),
            "guardian_phone": self._pick(row, "guardian_phone", "telefone responsavel", "telefone responsável"),
            "notes": self._pick(row, "notes", "observacoes", "observações"),
            "lichess_username": self._pick(row, "lichess", "lichess_username", "usuario lichess"),
            "chesscom_username": self._pick(row, "chesscom", "chesscom_username", "usuario chess.com"),
            "online_blitz_rating": self._rating(
                row, errors, "rating blitz online", "online_blitz_rating", "blitz online", "rating blitz"
            ),
            "online_rapid_rating": self._rating(
                row, errors, "rating rápido online", "online_rapid_rating", "rapid online", "rating rapid"
            ),
        }
        return payload, errors, warnings

    def _resolve_club_id(self, raw_id: str, raw_name: str) -> tuple[int | None, str]:
        """``(clube, erro)`` da linha: pelo ID, pelo nome (criando a escola que falta) ou o clube principal.

        ID ilegível ou de clube que não existe recusa a linha, e o clube sai ``None``.
        """
        if raw_id:
            club_id = self._reference_id(raw_id)
            if club_id is None:
                return None, "id do clube/escola inválido"
            if not self.db.get_club(club_id):
                return None, "clube/escola não encontrado"
            return club_id, ""
        if raw_name:
            club_id = self._id_by_name(self.db.list_clubs(active_only=False), raw_name)
            if club_id is None:
                club_id = self.db.save_club(name=raw_name, kind="school", active=1, club_id=None)
            return club_id, ""
        return 1, ""

    def _resolve_class_id(self, club_id: int | None, raw_id: str, raw_name: str) -> tuple[int | None, str]:
        """``(turma, erro)`` da linha, dentro do clube já resolvido; sem clube não há turma.

        Pelo ID, a turma tem de existir e ser do clube; pelo nome, a turma do
        clube que casa sem caixa nem acento, ou uma nova nesse clube.
        """
        if club_id is None:
            return None, ""
        if raw_id:
            class_id = self._reference_id(raw_id)
            if class_id is None:
                return None, "id da turma inválido"
            class_data = self.db.get_class(class_id)
            if not class_data:
                return None, "turma não encontrada"
            if int(class_data["club_id"]) != club_id:
                return None, "turma não pertence ao clube/escola informado"
            return class_id, ""
        if raw_name:
            class_id = self._id_by_name(self.db.list_classes(club_id=club_id, active_only=False), raw_name)
            if class_id is None:
                class_id = self.db.create_class(club_id=club_id, name=raw_name, active=1)
            return class_id, ""
        return None, ""

    def _resolve_learning_level_id(self, raw_id: str, raw_name: str) -> tuple[int | None, str]:
        """``(id, aviso)``: nível que não existe importa o membro sem nível e diz qual (RG2-32)."""
        if raw_id:
            level_id = self._reference_id(raw_id)
            if level_id is None:
                return None, f"nível de aprendizagem “{raw_id}” ilegível; membro importado sem nível."
            if self.db.get_learning_level(level_id):
                return level_id, ""
            return None, f"nível de aprendizagem {level_id} não existe; membro importado sem nível."
        if raw_name:
            level_id = self._id_by_name(self.db.list_learning_levels(active_only=False), raw_name)
            if level_id is None:
                return None, f"nível de aprendizagem “{raw_name}” não existe; membro importado sem nível."
            return level_id, ""
        return None, ""

    @staticmethod
    def _reference_id(raw_id: str) -> int | None:
        """O ID que a planilha traz para clube, turma ou nível; ``None`` se não for um número inteiro."""
        try:
            return int(raw_id)
        except ValueError:  # silencioso: ID ilegível vira None (quem chama recusa a linha ou avisa "ilegível")
            return None

    @classmethod
    def _id_by_name(cls, records: list[dict[str, Any]], raw_name: str) -> int | None:
        """O ID do primeiro registro cujo nome casa com ``raw_name`` sem caixa nem acento."""
        wanted = cls._normalize_text(raw_name)
        for record in records:
            if cls._normalize_text(str(record.get("name") or "")) == wanted:
                return int(record["id"])
        return None

    @classmethod
    def _matches_existing_member(cls, payload: dict[str, Any], existing_members: list[dict[str, Any]]) -> bool:
        candidate_key = cls._member_duplicate_key(payload)
        for member in existing_members:
            if candidate_key == cls._member_duplicate_key(member):
                return True
        return False

    @staticmethod
    def _member_duplicate_key(payload: dict[str, Any]) -> tuple[str, str]:
        document = ImportService._normalize_text(str(payload.get("document") or ""))
        if document:
            return "document", document
        email = ImportService._normalize_text(str(payload.get("email") or ""))
        if email:
            return "email", email
        name = ImportService._normalize_text(str(payload.get("name") or ""))
        surname = ImportService._normalize_text(str(payload.get("surname") or ""))
        birth_date = str(payload.get("birth_date") or "").strip()
        return "name_birth", f"{surname}|{name}|{birth_date}"

    @staticmethod
    def _normalize_member_type(value: str) -> str:
        normalized = ImportService._normalize_text(value)
        mapping = {
            "": "aluno",
            "aluno": "aluno",
            "socio": "socio",
            "sócio": "socio",
            "convidado": "convidado",
            "visitante": "visitante",
        }
        return mapping.get(normalized, normalized if normalized in MEMBER_TYPES else "aluno")

    @staticmethod
    def _normalize_member_status(value: str) -> str:
        normalized = ImportService._normalize_text(value)
        mapping = {
            "": "active",
            "ativo": "active",
            "active": "active",
            "inativo": "inactive",
            "inactive": "inactive",
            "visitante": "visitor",
            "visitor": "visitor",
            "convidado": "guest",
            "guest": "guest",
            "desistente": "withdrawn",
            "withdrawn": "withdrawn",
        }
        return mapping.get(normalized, normalized if normalized in MEMBER_STATUSES else "active")

    def _import_player_rows(
        self,
        tournament_id: int,
        rows: list[tuple[int, dict[str, Any]]],
        path: Path,
    ) -> dict[str, Any]:
        """Lê todas as linhas antes de gravar: a transação não segura o banco durante a leitura."""
        payloads: list[dict[str, Any]] = []
        errors: list[str] = []

        for line_number, row in rows:
            parsed = self._online_registration_payload(row)
            if parsed["errors"]:
                errors.extend(f"Linha {line_number}: {error}." for error in parsed["errors"])
                continue
            payloads.append(parsed["payload"])

        self._create_players(tournament_id, payloads)
        return {"imported": len(payloads), "errors": errors}

    @atomic
    def _create_players(self, tournament_id: int, payloads: list[dict[str, Any]]) -> None:
        """Grava os jogadores, todos ou nenhum: uma falha no meio desfaz os anteriores."""
        for payload in payloads:
            self.db.create_player(tournament_id=tournament_id, **payload)

    def _read_tabular(self, source: str | Path) -> dict[str, Any]:
        """Lê CSV/XLS/XLSX (arquivo ou URL CSV publicada) e devolve
        ``{"headers": [...], "rows": [(linha, {coluna: valor})]}``."""
        source_text = str(source).strip()
        if self._is_url(source_text):
            return self._tabular_from_url(source_text)
        path = Path(source)
        extension = path.suffix.lower()
        if extension == ".csv":
            return self._tabular_from_csv_text(read_text_file(path))
        if extension in {".xls", ".xlsx"}:
            return self._tabular_from_spreadsheet(path)
        raise AppError("Formato não suportado. Use .csv, .xls, .xlsx ou link CSV do Google Sheets.")

    def _tabular_from_csv_text(self, content: str) -> dict[str, Any]:
        headers, records = csv_records(content)
        # RG2-20: o CSV exportado pelo Albericus protege fórmula com "'"; aqui
        # ele sai, e o texto volta igual ao que foi exportado.
        rows = [
            (line_number, {chave: unguard_csv_cell(valor) for chave, valor in row.items()})
            for line_number, row in records
        ]
        return {"headers": headers, "rows": rows}

    def _tabular_from_url(self, url: str) -> dict[str, Any]:
        content = download_text(self._google_sheets_csv_url(url), timeout=20, label="a planilha")
        return self._tabular_from_csv_text(content)

    def _tabular_from_spreadsheet(self, path: Path) -> dict[str, Any]:
        try:
            import pandas as pd
        except ImportError as exc:
            raise AppError("Importação Excel indisponível. Instale pandas, openpyxl e xlrd.") from exc

        try:
            dataframe = pd.read_excel(path, sheet_name=0, dtype=object)
        except Exception as exc:
            raise AppError(f"Não foi possível ler a planilha: {exc}") from exc

        if dataframe.columns.empty:
            raise AppError("Planilha sem cabeçalho.")

        headers = [str(column) for column in dataframe.columns]
        rows: list[tuple[int, dict[str, Any]]] = []
        for index, row in dataframe.iterrows():
            parsed = {str(column): self._clean_spreadsheet_cell(value) for column, value in row.items()}
            rows.append((int(index) + 2, parsed))
        return {"headers": headers, "rows": rows}

    def _player_rows_from_csv(self, path: Path) -> list[tuple[int, dict[str, Any]]]:
        return self._tabular_from_csv_text(read_text_file(path))["rows"]

    def _player_rows_from_spreadsheet(self, path: Path) -> list[tuple[int, dict[str, Any]]]:
        return self._tabular_from_spreadsheet(path)["rows"]

    @staticmethod
    def _clean_spreadsheet_cell(value: Any) -> Any:
        try:
            import pandas as pd

            if pd.isna(value):
                return ""
        except Exception:
            pass  # silencioso: pandas ausente ou valor não escalar: a célula segue como veio (o leitor da linha valida o campo)
        return value

    def _online_registration_rows(self, tournament_id: int, file_path: str | Path) -> list[dict[str, Any]]:
        source_rows = self._read_tabular(file_path)["rows"]
        return self._build_registration_rows(tournament_id, source_rows)

    def _build_registration_rows(
        self, tournament_id: int, source_rows: list[tuple[int, dict[str, Any]]]
    ) -> list[dict[str, Any]]:
        existing_players = self.db.list_players(tournament_id, active_only=False)
        rows = []
        seen_keys: set[tuple[str, str]] = set()

        for line_number, row in source_rows:
            parsed = self._online_registration_payload(row)
            status = "ready"
            status_label = "Pronto"
            message = "Pronto para importar"
            payload = parsed.get("payload") or {}

            if parsed["errors"]:
                status = "error"
                status_label = "Erro"
                message = "; ".join(parsed["errors"])
            else:
                duplicate_key = self._registration_duplicate_key(payload)
                if self._matches_existing_player(payload, existing_players):
                    status = "duplicate"
                    status_label = "Duplicado"
                    message = "Já existe jogador equivalente no torneio"
                elif duplicate_key in seen_keys:
                    status = "duplicate"
                    status_label = "Duplicado"
                    message = "Inscrição repetida no próprio arquivo"
                else:
                    seen_keys.add(duplicate_key)

            rows.append(
                {
                    "line": line_number,
                    "status": status,
                    "status_label": status_label,
                    "message": message,
                    "name": payload.get("name", parsed.get("name", "")),
                    "birth_date": payload.get("birth_date", ""),
                    "rating": payload.get("rating", ""),
                    "club": payload.get("club", ""),
                    "category": payload.get("category", ""),
                    "fide_id": payload.get("fide_id", ""),
                    "cbx_id": payload.get("cbx_id", ""),
                    "payload": payload,
                }
            )
        return rows

    @staticmethod
    def _is_url(value: str) -> bool:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

    @staticmethod
    def _google_sheets_csv_url(url: str) -> str:
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        if "docs.google.com" not in parsed.netloc or "/spreadsheets/" not in parsed.path:
            return url
        if query.get("output", [""])[0].lower() == "csv":
            return url

        parts = parsed.path.strip("/").split("/")
        try:
            sheet_id = parts[parts.index("d") + 1]
        except (ValueError, IndexError):
            return url

        fragment_query = parse_qs(parsed.fragment)
        gid = (query.get("gid") or fragment_query.get("gid") or ["0"])[0]
        export_query = urlencode({"format": "csv", "gid": gid})
        return urlunparse((parsed.scheme, parsed.netloc, f"/spreadsheets/d/{sheet_id}/export", "", export_query, ""))

    def _online_registration_payload(self, row: dict[str, Any]) -> dict[str, Any]:
        """Jogador de uma linha, com os cabeçalhos de ``REGISTRATION_IMPORT_FIELDS``.

        Um leitor para as três importações (simples, online e mapeada): a simples
        conhecia menos cabeçalhos e descartava a coluna sem avisar.
        """
        errors: list[str] = []
        name = one_line(self._pick(row, *FIELD_SYNONYMS["name"]))
        if problem := line_error(row):
            return {"name": name, "payload": {}, "errors": [problem]}
        if not name:
            return {"name": "", "payload": {}, "errors": ["nome vazio"]}

        national_rating = self._rating(row, errors, "rating nacional", *FIELD_SYNONYMS["national_rating"])
        international_rating = self._rating(
            row, errors, "rating internacional", *FIELD_SYNONYMS["international_rating"]
        )
        rating = self._rating(row, errors, "rating", *FIELD_SYNONYMS["rating"])
        if not self._pick(row, *FIELD_SYNONYMS["rating"]):
            rating = max(national_rating, international_rating)

        birth_date, birth_error = self._pick_date(row, *FIELD_SYNONYMS["birth_date"], label="data de nascimento")
        if birth_error:
            errors.append(birth_error)
        payload = {
            "name": name,
            "rating": rating,
            "birth_date": birth_date,
            "national_rating": national_rating,
            "international_rating": international_rating,
            **{field: one_line(self._pick(row, *FIELD_SYNONYMS[field])) for field in TEXT_FIELDS},
        }
        return {"name": name, "payload": payload, "errors": errors}

    @staticmethod
    def _registration_duplicate_key(payload: dict[str, Any]) -> tuple[str, str]:
        fide_id = str(payload.get("fide_id") or "").strip()
        if fide_id:
            return "fide", fide_id.casefold()
        cbx_id = str(payload.get("cbx_id") or "").strip()
        if cbx_id:
            return "cbx", cbx_id.casefold()
        lbx_id = str(payload.get("lbx_id") or "").strip()
        if lbx_id:
            return "lbx", lbx_id.casefold()
        name = ImportService._normalize_text(str(payload.get("name") or ""))
        birth_date = str(payload.get("birth_date") or "").strip()
        if birth_date:
            return "name_birth", f"{name}|{birth_date}"
        club = ImportService._normalize_text(str(payload.get("club") or ""))
        return "name_club", f"{name}|{club}"

    @classmethod
    def _matches_existing_player(
        cls,
        payload: dict[str, Any],
        existing_players: list[dict[str, Any]],
    ) -> bool:
        candidate_key = cls._registration_duplicate_key(payload)
        for player in existing_players:
            player_key = cls._registration_duplicate_key(player)
            if candidate_key == player_key:
                return True
        return False

    @staticmethod
    def _pick(row: dict[str, Any], *keys: str) -> str:
        normalized = {ImportService._normalize_key(key): value for key, value in row.items()}
        for key in keys:
            value = normalized.get(ImportService._normalize_key(key))
            if value is not None:
                return str(value).strip()
        return ""

    @classmethod
    def _pick_date(cls, row: dict[str, Any], *keys: str, label: str = "data") -> tuple[str, str]:
        """Data de planilha/CSV/Google Forms pela regra única (RGS-07).

        Devolve ``(valor_gravavel, erro)``. O valor sai em ISO (ou o ano, que a
        lista da FIDE publica); o erro cita a coluna, para o árbitro achar a
        célula. Célula de data do Excel chega como ``2010-05-12 00:00:00`` e e
        aceita: a hora e descartada.
        """
        normalized = {cls._normalize_key(key): (key, value) for key, value in row.items()}
        for key in keys:
            achado = normalized.get(cls._normalize_key(key))
            if achado is None or achado[1] is None:
                continue
            coluna, valor = achado
            resultado = parse_date(cls._clean_spreadsheet_cell(valor), permite_ano=True)
            if isinstance(resultado, DataInvalida):
                return "", f'{label} inválida na coluna "{coluna}": "{resultado.texto}" ({resultado.motivo})'
            return storage_text(resultado), ""
        return "", ""

    _normalize_key = staticmethod(normalize_key)
    _normalize_text = staticmethod(normalize_text)

    def _rating(self, row: dict[str, Any], errors: list[str], rotulo: str, *keys: str) -> int:
        """Rating da célula (RG2-14): vazio é 0; inválido vai para ``errors``, nunca vira 0 calado."""
        rating, erro = rating_cell(self._pick(row, *keys), rotulo)
        if erro:
            errors.append(erro)
        return rating
