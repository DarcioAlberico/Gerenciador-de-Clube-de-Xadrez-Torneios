from __future__ import annotations

import base64
import ctypes
import logging
import os
import re
import shutil
import sqlite3
import sys
import threading
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .database_certificates import CertificateMixin
from .database_club_events import ClubEventMixin
from .database_clubs import ClubMixin
from .database_education import EducationMixin
from .database_finance import FinanceMixin
from .database_guardians import GuardianMixin
from .database_inventory import InventoryMixin
from .database_learning_levels import LearningLevelMixin
from .database_members import MemberMixin
from .database_referees import RefereesMixin
from .database_schema import CREATE_INDEXES_SQL, CREATE_TABLES_SQL
from .database_sync_audit import AuditMixin
from .database_tournament_core import TournamentCoreMixin
from .database_ui_prefs import UiPrefsMixin
from .operator import Operator

logger = logging.getLogger(__name__)

DEFAULT_LEARNING_LEVELS = (
    (
        "Iniciante",
        "Conhece o tabuleiro, movimento das peças, xeque, xeque-mate e empates básicos.",
    ),
    (
        "Básico",
        "Joga uma partida completa, conhece regras especiais, valor das peças e mates simples.",
    ),
    (
        "Intermediário",
        "Reconhece táticas, aplica princípios de abertura, finais básicos, relógio e anotação.",
    ),
    (
        "Avançado",
        "Entende planos estratégicos, analisa partidas e conhece finais essenciais.",
    ),
    (
        "Competitivo",
        "Participa de torneios, conhece regras de competição e representa clube ou turma.",
    ),
)

CERTIFICATE_BACKGROUND_PRESETS = (
    ("Tabuleiro sutil", "assets/certificates/backgrounds/tabuleiro_sutil.png", 0.18),
    ("Xadrez clássico", "assets/certificates/backgrounds/xadrez_classico.png", 0.16),
    ("Xadrez escolar", "assets/certificates/backgrounds/xadrez_escolar.png", 0.20),
    ("Xadrez premium", "assets/certificates/backgrounds/xadrez_premium.png", 0.12),
    ("Peças marca d'água", "assets/certificates/backgrounds/pecas_marca_dagua.png", 0.18),
)

DEFAULT_CERTIFICATE_TEMPLATES = (
    {
        "name": "Participação padrão",
        "certificate_type": "participation",
        "title_template": "Certificado de Participação",
        "body_template": (
            "participou do torneio {torneio}, "
            "obtendo {pontos} ponto(s) e a {posicao} colocação na classificação."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Premiação geral padrão",
        "certificate_type": "overall_award",
        "title_template": "Certificado de Premiação",
        "body_template": (
            "conquistou a {posicao} colocação geral "
            "no torneio {torneio}, com {pontos} ponto(s)."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Premiação por categoria padrão",
        "certificate_type": "category_award",
        "title_template": "Certificado de Premiação",
        "body_template": (
            "conquistou a {posicao_categoria} colocação "
            "na categoria {categoria} do torneio {torneio}, com {pontos} ponto(s)."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Membro aluno padrão",
        "certificate_type": "member_certificate",
        "title_template": "Certificado",
        "body_template": (
            "integra as atividades do clube {clube}, "
            "na turma {turma}, categoria {categoria}."
        ),
        "footer_template": "{local} - {data}",
        "orientation": "landscape",
        "signature_left": "Coordenação",
        "signature_right": "Professor / Instrutor",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Aula turma padrão",
        "certificate_type": "training_participation",
        "title_template": "Certificado de Participação",
        "body_template": (
            "participou da atividade {aula}, "
            "realizada em {data}, na turma {turma}."
        ),
        "footer_template": "{clube} - {local}",
        "orientation": "landscape",
        "signature_left": "Coordenação",
        "signature_right": "Professor / Instrutor",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Evento padrão",
        "certificate_type": "event_participation",
        "title_template": "Certificado de Participação",
        "body_template": "participou do evento {evento}, realizado em {data}.",
        "footer_template": "{clube} - {local}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Coordenação",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Ranking interno padrão",
        "certificate_type": "internal_ranking",
        "title_template": "Certificado de Destaque",
        "body_template": (
            "obteve a {posicao} colocação no ranking interno, "
            "com rating {rating}."
        ),
        "footer_template": "{clube} - {data}",
        "orientation": "landscape",
        "signature_left": "Coordenação",
        "signature_right": "Direção",
        "logo_path": "",
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Xadrez clássico - Participação",
        "certificate_type": "participation",
        "title_template": "Certificado de Participação",
        "body_template": (
            "participou do torneio {torneio}, "
            "obtendo {pontos} ponto(s) e a {posicao} colocação na classificação."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "background_image_path": CERTIFICATE_BACKGROUND_PRESETS[1][1],
        "background_opacity": CERTIFICATE_BACKGROUND_PRESETS[1][2],
        "primary_color": "#1E3A8A",
        "accent_color": "#C8A24A",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Xadrez escolar - Membro aluno",
        "certificate_type": "member_certificate",
        "title_template": "Certificado",
        "body_template": (
            "integra as atividades do clube {clube}, "
            "na turma {turma}, categoria {categoria}."
        ),
        "footer_template": "{local} - {data}",
        "orientation": "landscape",
        "signature_left": "Coordenação",
        "signature_right": "Professor / Instrutor",
        "logo_path": "",
        "background_image_path": CERTIFICATE_BACKGROUND_PRESETS[2][1],
        "background_opacity": CERTIFICATE_BACKGROUND_PRESETS[2][2],
        "primary_color": "#0F766E",
        "accent_color": "#F59E0B",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Xadrez premium - Premiação geral",
        "certificate_type": "overall_award",
        "title_template": "Certificado de Premiação",
        "body_template": (
            "conquistou a {posicao} colocação geral "
            "no torneio {torneio}, com {pontos} ponto(s)."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "background_image_path": CERTIFICATE_BACKGROUND_PRESETS[3][1],
        "background_opacity": CERTIFICATE_BACKGROUND_PRESETS[3][2],
        "primary_color": "#0F172A",
        "accent_color": "#B8860B",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Tabuleiro sutil - Premiação por categoria",
        "certificate_type": "category_award",
        "title_template": "Certificado de Premiação",
        "body_template": (
            "conquistou a {posicao_categoria} colocação "
            "na categoria {categoria} do torneio {torneio}, com {pontos} ponto(s)."
        ),
        "footer_template": "{local} - {periodo}",
        "orientation": "landscape",
        "signature_left": "Organização",
        "signature_right": "Arbitragem / Direção",
        "logo_path": "",
        "background_image_path": CERTIFICATE_BACKGROUND_PRESETS[0][1],
        "background_opacity": CERTIFICATE_BACKGROUND_PRESETS[0][2],
        "primary_color": "#1E3A8A",
        "accent_color": "#93C5FD",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
    {
        "name": "Peças marca d'água - Ranking interno",
        "certificate_type": "internal_ranking",
        "title_template": "Certificado de Destaque",
        "body_template": (
            "obteve a {posicao} colocação no ranking interno, "
            "com rating {rating}."
        ),
        "footer_template": "{clube} - {data}",
        "orientation": "landscape",
        "signature_left": "Coordenação",
        "signature_right": "Direção",
        "logo_path": "",
        "background_image_path": CERTIFICATE_BACKGROUND_PRESETS[4][1],
        "background_opacity": CERTIFICATE_BACKGROUND_PRESETS[4][2],
        "primary_color": "#334155",
        "accent_color": "#94A3B8",
        "title_font_size": 32,
        "body_font_size": 18,
        "footer_font_size": 10,
    },
)


APP_NAME = "Albericus"
APP_DATA_DIR_ENV_VAR = "ALBERICUS_DATA_DIR"
# Quanto uma conexão espera pelo bloqueio de escrita de outra (RGS-08).
BUSY_TIMEOUT_MS = 5000


def _base_dir() -> Path:
    """Pasta de DADOS legados (``data/``, ``backups/``...) ao lado do executável.

    Ao lado do `.exe` de propósito (instalação portátil): é dado do usuário e
    precisa sobreviver ao processo. Recurso EMPACOTADO (textos, ícones, Gacrux)
    é outra pasta — ``src.core.resources.bundled_resource`` (RGS-02).
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resolve_app_data_dir(
    environ: Mapping[str, str] | None = None,
    platform: str | None = None,
    home: Path | None = None,
) -> Path:
    environment = os.environ if environ is None else environ
    override = str(environment.get(APP_DATA_DIR_ENV_VAR, "")).strip()
    if override:
        return Path(override).expanduser()

    current_platform = platform or sys.platform
    home_dir = Path.home() if home is None else Path(home)
    if current_platform.startswith("win"):
        root = str(environment.get("LOCALAPPDATA") or environment.get("APPDATA") or "").strip()
        if root:
            return Path(root) / APP_NAME
        return home_dir / "AppData" / "Local" / APP_NAME
    if current_platform == "darwin":
        return home_dir / "Library" / "Application Support" / APP_NAME

    xdg_data_home = str(environment.get("XDG_DATA_HOME", "")).strip()
    if xdg_data_home:
        return Path(xdg_data_home) / APP_NAME
    return home_dir / ".local" / "share" / APP_NAME


def app_data_dir() -> Path:
    return resolve_app_data_dir()


def default_data_dir() -> Path:
    return app_data_dir() / "data"


def default_db_path() -> Path:
    return default_data_dir() / "albericus.db"


def default_backup_dir() -> Path:
    return app_data_dir() / "backups"


def default_export_dir() -> Path:
    return app_data_dir() / "exports"


def default_logs_dir() -> Path:
    return app_data_dir() / "logs"


BASE_DIR = _base_dir()
APP_DATA_DIR = app_data_dir()
DATA_DIR = default_data_dir()
BACKUP_DIR = default_backup_dir()
EXPORTS_DIR = default_export_dir()
LOGS_DIR = default_logs_dir()
DB_PATH = default_db_path()
LEGACY_DATA_DIR = BASE_DIR / "data"
LEGACY_DB_PATH = LEGACY_DATA_DIR / "albericus.db"
LEGACY_BACKUP_DIR = BASE_DIR / "backups"

# Retratos de segurança (RG2-01): ficam fora da cota comum da retenção, com uma
# cota própria. São o caminho de volta de uma migração, de uma restauração e
# da normalização de datas — os únicos que ninguém recria depois.
SAFETY_BACKUP_REASONS = frozenset(
    {"before_schema_migration", "before_restore", "before_normalizar_datas"}
)
SAFETY_BACKUP_KEEP = 3
LEGACY_EXPORTS_DIR = BASE_DIR / "exports"
LEGACY_LOGS_DIR = BASE_DIR / "logs"


def _copy_database(source_path: Path | str, target_path: Path | str) -> None:
    """Copia um banco pela API de backup do SQLite.

    Em WAL (RGS-08) o estado gravado mora no `.db` MAIS o `-wal`; a API de
    backup lê os dois de forma consistente, mesmo com outra conexão aberta.
    """
    source = sqlite3.connect(source_path, timeout=BUSY_TIMEOUT_MS / 1000)
    try:
        target = sqlite3.connect(target_path, timeout=BUSY_TIMEOUT_MS / 1000)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


APP_SETTING_KEYS: frozenset[str] = frozenset({
    "appearance_mode",
    "color_theme",
    "accent_preset",
    "bg_preset",
    "frame_bg_preset",
    "curated_theme",
    "default_export_dir",
    "backup_dir",
    "cloud_sync_dir",
    "operator_name",
    "operator_role",
    "backup_retention_count",
    "ui_scale_percent",
    "local_result_server_url",
    "device_integrations_enabled",
    "notifications_enabled",
    "live_portal_notice",
    "live_portal_mode",
    "smtp_server",
    "smtp_port",
    "smtp_user",
    "smtp_password",
    "ftp_host",
    "ftp_port",
    "ftp_user",
    "ftp_password",
    "ftp_remote_dir",
    "ftp_use_tls",
    "ftp_passive",
    "foreign_rating_federations",
    "arbitration_auto_refresh_enabled",
    "arbitration_refresh_interval_seconds",
    "arbitration_inline_tables_limit",
    "free_mode_notice_hidden",
    "import_mapping_profiles",
    "registration_form_prefill_base",
    "registration_form_tournament_entry",
    # RG2-41: chave que assina os QR de resultado e quando ela nasceu.
    "qr_hmac_key",
    "qr_hmac_key_created_at",
})

# Gravadas protegidas pela DPAPI; lidas já decifradas (RG2-41).
SECRET_SETTING_KEYS: frozenset[str] = frozenset({"smtp_password", "ftp_password", "qr_hmac_key"})
"""As chaves de ``app_settings`` que o programa grava (RG2-26). Chave nova entra aqui."""


class Database(
    CertificateMixin,
    MemberMixin,
    TournamentCoreMixin,
    AuditMixin,
    EducationMixin,
    ClubMixin,
    ClubEventMixin,
    FinanceMixin,
    GuardianMixin,
    LearningLevelMixin,
    InventoryMixin,
    RefereesMixin,
    UiPrefsMixin,
):
    SCHEMA_VERSION = 63

    def __init__(
        self,
        db_path: Path | str | None = None,
        backup_dir: Path | str | None = None,
    ) -> None:
        using_default_db_path = db_path is None
        self.db_path = default_db_path() if db_path is None else Path(db_path)
        self.backup_dir = Path(backup_dir) if backup_dir else default_backup_dir()
        # Resultado da última copia de backup para a nuvem (pasta sincronizada).
        # Preenchido por backup(); lido pela UI/SecurityService para reportar
        # status sem repetir a copia. Inicializado antes de qualquer backup de
        # migração disparado no __init__.
        self.last_cloud_backup: dict[str, str] | None = None
        # Conexão da transação aberta em CADA thread (RGS-08): nunca e
        # compartilhada, entre threads, porque o sqlite3 não permite.
        self._thread_state = threading.local()
        # RG2-43: quem opera. Definido pelo login; None é o sistema.
        self._operator: Operator | None = None
        if using_default_db_path:
            self._copy_legacy_default_database_if_needed()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if self.db_path.exists():
            self._backup_before_schema_migration_if_needed()
        self.initialize()

    def _copy_legacy_default_database_if_needed(self) -> None:
        if self.db_path.exists() or not LEGACY_DB_PATH.exists():
            return
        if self.db_path.resolve() == LEGACY_DB_PATH.resolve():
            return
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LEGACY_DB_PATH, self.db_path)
        self._copy_legacy_default_backups_if_needed()

    def _copy_legacy_default_backups_if_needed(self) -> None:
        if not LEGACY_BACKUP_DIR.exists():
            return
        if self.backup_dir.resolve() == LEGACY_BACKUP_DIR.resolve():
            return
        if self.backup_dir.exists() and any(self.backup_dir.glob(f"*{self.db_path.suffix}")):
            return
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        for backup_path in LEGACY_BACKUP_DIR.glob(f"*{self.db_path.suffix}"):
            target_path = self.backup_dir / backup_path.name
            if not target_path.exists():
                shutil.copy2(backup_path, target_path)

    def _open_connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        # RGS-08: com WAL, a thread de reconciliação (RGS-10) e o result_server
        # gravam enquanto a UI lê; quem esbarra no bloqueio de escrita ESPERA até
        # 5 s em vez de falhar na hora com "database is locked".
        connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        return connection

    def _active_connection(self) -> sqlite3.Connection | None:
        return getattr(self._thread_state, "connection", None)

    @contextmanager
    def connect(self):
        """Conexão para um bloco de leitura/gravacao.

        Sem transação aberta nesta thread: o comportamento de sempre — conexão
        própria, commit na saída, rollback na exceção, fechada no fim. Dentro de
        ``transaction()``: a conexão da transação, num SAVEPOINT, para que o
        bloco continue atômico por si (uma falha desfaz só a parte dele) e nada
        chegue ao arquivo antes da saída da transação mais externa (RGS-08).
        """
        active = self._active_connection()
        if active is not None:
            with self._savepoint(active):
                yield active
            return
        connection = self._open_connection()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def set_operator(self, operator: Operator | None) -> None:
        """Define quem opera (RG2-43). Só o login e o logout chamam; ``None`` = sistema."""
        self._operator = operator

    def current_operator(self) -> Operator | None:
        """O operador logado, ou ``None`` para os fluxos do sistema."""
        return self._operator

    @contextmanager
    def transaction(self):
        """Tudo o que esta thread gravar no bloco entra junto, ou nada entra (RGS-08).

        Reentrante: uma transação dentro de outra vira SAVEPOINT da externa, e
        só a saída da mais externa grava (commit); uma exceção que atravessa a
        externa desfaz tudo. Enquanto ela é aberta, todo ``db.*`` chamado
        NESTA thread reutiliza a mesma conexão. Outras threads seguem com
        conexão própria: leem o ultimo estado gravado (WAL) e, para gravar,
        esperam a saída desta (``busy_timeout``).
        """
        active = self._active_connection()
        if active is not None:
            with self._savepoint(active):
                yield active
            return
        connection = self._open_connection()
        # IMMEDIATE: reserva a escrita já na abertura. Uma transação que só
        # pedisse o bloqueio na primeira gravação poderia falhar na hora
        # (SQLITE_BUSY sem espera) se outra thread gravasse no meio.
        connection.execute("BEGIN IMMEDIATE")
        self._thread_state.connection = connection
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            self._thread_state.connection = None
            connection.close()

    @contextmanager
    def _savepoint(self, connection: sqlite3.Connection):
        """Trecho aninhado da transacao: a falha desfaz so ele e segue subindo."""
        self._thread_state.savepoints = getattr(self._thread_state, "savepoints", 0) + 1
        name = f"albericus_sp_{self._thread_state.savepoints}"
        connection.execute(f"SAVEPOINT {name}")
        try:
            yield
        except BaseException:
            # Se o próprio SQLite já desfez a transação inteira (disco cheio,
            # ON CONFLICT ROLLBACK), o savepoint não existe mais: a exceção que
            # sobe e a original, não a do ROLLBACK TO.
            with suppress(sqlite3.Error):
                connection.execute(f"ROLLBACK TO {name}")
                connection.execute(f"RELEASE {name}")
            raise
        connection.execute(f"RELEASE {name}")

    @staticmethod
    def _create_indexes(connection: sqlite3.Connection) -> None:
        connection.executescript(CREATE_INDEXES_SQL)

    def initialize(self) -> None:
        with self.connect() as connection:
            self._ensure_supported_schema_version(connection)
            # RGS-08: leitor não espera escritor (UI x thread de reconciliação x
            # result_server). O modo fica gravado no arquivo; repetir e inócuo.
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(CREATE_TABLES_SQL)
            from src.core.migration_engine import MigrationEngine
            MigrationEngine(self).run_migrations(connection)
            self._create_indexes(connection)

    @staticmethod
    def now() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _table_columns(connection: sqlite3.Connection, table_name: str) -> set[str]:
        rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {str(row["name"]) for row in rows}

    @staticmethod
    def _schema_user_version(connection: sqlite3.Connection) -> int:
        return int(connection.execute("PRAGMA user_version").fetchone()[0])

    def _ensure_supported_schema_version(self, connection: sqlite3.Connection) -> None:
        current_version = self._schema_user_version(connection)
        if current_version > self.SCHEMA_VERSION:
            raise RuntimeError(
                "Banco criado por uma versão mais nova do Albericus. "
                "Atualize o aplicativo antes de abrir este arquivo."
            )

    def _backup_before_schema_migration_if_needed(self) -> None:
        connection = sqlite3.connect(self.db_path)
        try:
            schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if 0 < schema_version < self.SCHEMA_VERSION:
                self.backup("before_schema_migration")
                return

            players_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'players'
                """
            ).fetchone()
            if not players_table:
                return
            columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(players)").fetchall()}
            club_columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(clubs)").fetchall()}
            member_columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(members)").fetchall()}
            tournament_columns = {
                str(row[1]) for row in connection.execute("PRAGMA table_info(tournaments)").fetchall()
            }
            round_columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(rounds)").fetchall()}
            settings_columns = {
                str(row[1]) for row in connection.execute("PRAGMA table_info(tournament_settings)").fetchall()
            }
            required_player_columns = {
                "member_id",
                "surname",
                "given_name",
                "title",
                "sex",
                "cbx_id",
                "national_rating",
                "international_rating",
                "player_status",
                "starting_points",
                "age_category",
                "rating_category",
                "prize_tags",
                "k_factor",
                "scheveningen_group",
            }
            required_club_columns = {"kind", "active"}
            required_member_columns = {
                "surname",
                "age_category",
                "rating_category",
                "prize_tags",
                "learning_level_id",
            }
            required_tournament_columns = {"club_id", "class_id", "competition_type"}
            required_round_columns = {"pairing_engine_version", "ruleset_version", "closed_at"}
            required_settings_columns = {
                "tournament_profile",
                "team_boards_count",
                "team_match_win_points",
                "team_match_draw_points",
                "team_match_loss_points",
                "team_pairing_method",
                "team_standing_primary",
                "team_standing_secondary",
                "team_fixed_board_order",
                "team_board_order_policy",
                "team_reserve_policy",
                "team_lineup_deadline",
                "team_rating_tolerance",
                "team_max_substitutions",
                "rating_fee_fide",
                "rating_fee_cbx",
                "rating_fee_lbx",
                "pairing_system",
                "acceleration_method",
                "tiebreak_sequence",
                "team_tiebreak_sequence",
                "prize_policy",
                "prize_tax_percent",
            }
            settings_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'tournament_settings'
                """
            ).fetchone()
            schedule_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'round_schedule'
                """
            ).fetchone()
            official_snapshots_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'official_rating_snapshots'
                """
            ).fetchone()
            official_players_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'official_players'
                """
            ).fetchone()
            internal_rating_history_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'internal_rating_history'
                """
            ).fetchone()
            app_settings_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'app_settings'
                """
            ).fetchone()
            audit_log_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'audit_log'
                """
            ).fetchone()
            audit_events_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'audit_events'
                """
            ).fetchone()
            pairing_snapshots_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'pairing_snapshots'
                """
            ).fetchone()
            standings_snapshots_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'standings_snapshots'
                """
            ).fetchone()
            tiebreak_components_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'tiebreak_components'
                """
            ).fetchone()
            public_tokens_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'public_tokens'
                """
            ).fetchone()
            result_submissions_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'result_submissions'
                """
            ).fetchone()
            clock_events_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'clock_events'
                """
            ).fetchone()
            classes_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'classes'
                """
            ).fetchone()
            enrollments_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'member_class_enrollments'
                """
            ).fetchone()
            guardians_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'guardians'
                """
            ).fetchone()
            member_guardians_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'member_guardians'
                """
            ).fetchone()
            learning_levels_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'learning_levels'
                """
            ).fetchone()
            training_sessions_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'training_sessions'
                """
            ).fetchone()
            training_session_columns = (
                {str(row[1]) for row in connection.execute("PRAGMA table_info(training_sessions)").fetchall()}
                if training_sessions_table
                else set()
            )
            exercise_library_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'exercise_library'
                """
            ).fetchone()
            training_lists_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'training_lists'
                """
            ).fetchone()
            training_list_exercises_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'training_list_exercises'
                """
            ).fetchone()
            exercise_attempts_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'exercise_attempts'
                """
            ).fetchone()
            attendance_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'attendance'
                """
            ).fetchone()
            membership_plans_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'membership_plans'
                """
            ).fetchone()
            payments_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'payments'
                """
            ).fetchone()
            club_events_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'club_events'
                """
            ).fetchone()
            inventory_items_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'inventory_items'
                """
            ).fetchone()
            inventory_loans_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'inventory_loans'
                """
            ).fetchone()
            inventory_maintenance_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'inventory_maintenance'
                """
            ).fetchone()
            teams_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'teams'
                """
            ).fetchone()
            team_players_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_players'
                """
            ).fetchone()
            team_matches_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_matches'
                """
            ).fetchone()
            team_boards_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_boards'
                """
            ).fetchone()
            team_lineups_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_lineups'
                """
            ).fetchone()
            team_lineup_boards_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_lineup_boards'
                """
            ).fetchone()
            team_substitution_events_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'team_substitution_events'
                """
            ).fetchone()
            certificate_templates_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'certificate_templates'
                """
            ).fetchone()
            certificate_issuances_table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'certificate_issuances'
                """
            ).fetchone()
            certificate_template_columns = (
                {str(row[1]) for row in connection.execute("PRAGMA table_info(certificate_templates)").fetchall()}
                if certificate_templates_table
                else set()
            )
            required_certificate_template_columns = {
                "logo_path",
                "background_image_path",
                "background_opacity",
                "secondary_logo_path",
                "primary_color",
                "accent_color",
                "title_font_size",
                "body_font_size",
                "footer_font_size",
            }
            required_training_session_columns = {
                "training_list_id",
                "learning_level_id",
                "objective",
                "content",
                "homework",
            }
            if (
                not required_player_columns.issubset(columns)
                or not required_club_columns.issubset(club_columns)
                or not required_member_columns.issubset(member_columns)
                or not required_tournament_columns.issubset(tournament_columns)
                or not required_round_columns.issubset(round_columns)
                or not required_settings_columns.issubset(settings_columns)
                or not settings_table
                or not schedule_table
                or not official_snapshots_table
                or not official_players_table
                or not internal_rating_history_table
                or not app_settings_table
                or not audit_log_table
                or not audit_events_table
                or not pairing_snapshots_table
                or not standings_snapshots_table
                or not tiebreak_components_table
                or not public_tokens_table
                or not result_submissions_table
                or not clock_events_table
                or not classes_table
                or not enrollments_table
                or not guardians_table
                or not member_guardians_table
                or not learning_levels_table
                or not exercise_library_table
                or not training_lists_table
                or not training_list_exercises_table
                or not training_sessions_table
                or not attendance_table
                or not exercise_attempts_table
                or not membership_plans_table
                or not payments_table
                or not club_events_table
                or not inventory_items_table
                or not inventory_loans_table
                or not inventory_maintenance_table
                or not teams_table
                or not team_players_table
                or not team_matches_table
                or not team_boards_table
                or not team_lineups_table
                or not team_lineup_boards_table
                or not team_substitution_events_table
                or not certificate_templates_table
                or not certificate_issuances_table
                or not required_certificate_template_columns.issubset(certificate_template_columns)
                or not required_training_session_columns.issubset(training_session_columns)
            ):
                self.backup("before_schema_migration")
        finally:
            connection.close()

    def backup(self, reason: str = "manual") -> Path:
        if not self.db_path.exists():
            raise FileNotFoundError(f"Banco não encontrado: {self.db_path}")

        safe_reason = "".join(
            character.lower() if character.isalnum() else "_"
            for character in reason.strip()
        ).strip("_")
        safe_reason = safe_reason or "manual"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = self._unique_backup_path(f"{self.db_path.stem}_{safe_reason}_{timestamp}")
        _copy_database(self.db_path, backup_path)

        self.last_cloud_backup = self.copy_backup_to_cloud(backup_path)
        return backup_path

    def _unique_backup_path(self, stem: str) -> Path:
        """Nome livre na pasta de backups (RGS-11).

        O carimbo tem resolução de segundos: dois backups no mesmo segundo
        gravavam no MESMO arquivo, e o segundo apagava o primeiro.
        """
        suffix = self.db_path.suffix
        candidate = self.backup_dir / f"{stem}{suffix}"
        counter = 2
        while candidate.exists():
            candidate = self.backup_dir / f"{stem}_{counter}{suffix}"
            counter += 1
        return candidate

    def copy_backup_to_cloud(self, backup_path: Path | str) -> dict[str, str]:
        """Copia um backup para a pasta de nuvem configurada (`cloud_sync_dir`),
        no estilo Dropbox/OneDrive/Drive desktop. Nunca levanta exceção — o
        backup local já foi gravado, então uma falha de nuvem e registrada e
        reportada, mas não interrompe o fluxo. Devolve `{status, path}` com
        status em {`success`, `not_configured`, `invalid_directory`,
        `error: <msg>`}."""
        try:
            cloud_dir_str = (self.get_app_settings().get("cloud_sync_dir") or "").strip()
        except Exception:
            # Cedo no __init__ (backup de migração) as settings podem não existir.
            return {"status": "not_configured", "path": ""}
        if not cloud_dir_str:
            return {"status": "not_configured", "path": ""}
        cloud_dir = Path(cloud_dir_str)
        if not (cloud_dir.exists() and cloud_dir.is_dir()):
            logger.warning("Pasta de nuvem invalida para backup: %s", cloud_dir_str)
            return {"status": "invalid_directory", "path": ""}
        try:
            target = cloud_dir / Path(backup_path).name
            shutil.copy2(backup_path, target)
            return {"status": "success", "path": str(target)}
        except Exception as exc:
            logger.error("Falha ao copiar backup para nuvem %s: %s", cloud_dir_str, exc)
            return {"status": f"error: {exc}", "path": ""}

    def backup_before(
        self,
        action: str,
        tournament_id: int | None = None,
        round_id: int | None = None,
    ) -> Path:
        parts = ["before", action.strip() or "action"]
        if tournament_id is not None:
            parts.append(f"t{int(tournament_id)}")
        if round_id is not None:
            parts.append(f"r{int(round_id)}")
        backup_path = self.backup("_".join(parts))
        self.create_audit_event(
            action="backup_created",
            tournament_id=tournament_id,
            round_id=round_id,
            entity_type="backup",
            reason=f"Backup automático antes de {action}.",
            after={"path": str(backup_path), "reason": "_".join(parts)},
        )
        return backup_path

    def _own_backup_name(self) -> re.Pattern[str]:
        """O nome que ``backup`` escreve: ``{stem}_{motivo}_{AAAAMMDD_HHMMSS}[_n]{sufixo}``."""
        return re.compile(
            rf"^{re.escape(self.db_path.stem)}_(?P<reason>[a-z0-9_]+?)_(?P<stamp>\d{{8}}_\d{{6}})"
            rf"(?:_(?P<counter>\d+))?{re.escape(self.db_path.suffix)}$",
            re.IGNORECASE,
        )

    def list_backups(self) -> list[dict[str, Any]]:
        """Os backups do Albericus nesta pasta, do mais novo ao mais antigo (RG2-01).

        Só o nome que ``backup`` escreve, e nunca o banco vivo: com a pasta de
        backups apontada para a pasta do banco, qualquer ``.db`` dali entrava
        na lista — e a retenção apagava o banco de trabalho. A ordem é por
        ``st_mtime_ns`` (a de texto tinha resolução de segundo) e, no empate,
        pelo carimbo e pelo contador do nome: o último criado vem primeiro.
        """
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        padrao = self._own_backup_name()
        vivo = self.db_path.resolve()
        backups = []
        for path in self.backup_dir.glob(f"*{self.db_path.suffix}"):
            achado = padrao.match(path.name)
            if achado is None or not path.is_file() or path.resolve() == vivo:
                continue
            stat = path.stat()
            backups.append(
                {
                    "name": path.name,
                    "path": str(path),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "reason": achado.group("reason").lower(),
                    "_order": (
                        stat.st_mtime_ns,
                        achado.group("stamp"),
                        int(achado.group("counter") or 1),
                    ),
                }
            )
        backups.sort(key=lambda item: item["_order"], reverse=True)
        for item in backups:
            del item["_order"]
        return backups

    def prune_backups(self, keep_count: int) -> list[Path]:
        """Aplica a retenção: ``keep_count`` comuns e ``SAFETY_BACKUP_KEEP`` de segurança.

        Os retratos de segurança (antes de migração, de restauração e da
        normalização de datas) têm cota própria: um torneio de 9 rodadas gera
        mais de 18 backups comuns, e o único retrato pré-migração sumia no
        primeiro dia (RG2-01).
        """
        keep = max(1, int(keep_count or 1))
        comuns: list[dict[str, Any]] = []
        seguranca: list[dict[str, Any]] = []
        for backup in self.list_backups():
            (seguranca if backup["reason"] in SAFETY_BACKUP_REASONS else comuns).append(backup)
        deleted: list[Path] = []
        for backup in comuns[keep:] + seguranca[SAFETY_BACKUP_KEEP:]:
            path = Path(str(backup["path"]))
            if path.exists() and path.is_file() and path.resolve() != self.db_path.resolve():
                path.unlink()
                deleted.append(path)
        return deleted

    def restore_backup(self, backup_path: Path | str) -> Path:
        source_path = Path(backup_path).resolve()
        backup_root = self.backup_dir.resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Backup não encontrado: {source_path}")
        if not source_path.is_file() or source_path.suffix.lower() != self.db_path.suffix.lower():
            raise ValueError("Selecione um arquivo de backup válido.")
        if source_path != backup_root and backup_root not in source_path.parents:
            raise ValueError("Por segurança, restaure apenas arquivos da pasta de backups configurada.")

        safety_backup = self.backup("before_restore")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            _copy_database(source_path, self.db_path)
            self.initialize()
        except Exception:
            # Pela API de backup, não por copia de arquivo: em WAL, copiar só o
            # `.db` por cima deixaria o `-wal` antigo ser aplicado ao arquivo novo.
            _copy_database(safety_backup, self.db_path)
            self.initialize()
            raise
        return safety_backup

    def get_app_settings(self) -> dict[str, Any]:
        defaults = {
            "appearance_mode": "System",
            "accent_preset": "blue",
            "bg_preset": "slate",
            "frame_bg_preset": "slate",
            "curated_theme": "",
            "default_export_dir": str(default_export_dir()),
            "backup_dir": str(self.backup_dir),
            "operator_name": "Administrador",
            "operator_role": "admin",
            "backup_retention_count": "10",
            "ui_scale_percent": "120",
            "arbitration_auto_refresh_enabled": "1",
            "arbitration_refresh_interval_seconds": "15",
            "arbitration_inline_tables_limit": "20",
            # "1" quando o operador marcou "Nao mostrar novamente" no aviso do
            # Modo Livre: o menu passa direto para a criação do torneio.
            "free_mode_notice_hidden": "0",
        }
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT key, value
                FROM app_settings
                """
            ).fetchall()
            settings = defaults.copy()
            settings.update({str(row["key"]): row["value"] for row in rows})
        for secret_key in SECRET_SETTING_KEYS:
            if secret_key in settings:
                gravado = str(settings.get(secret_key) or "")
                settings[secret_key] = self._unprotect_secret(gravado)
                if gravado.startswith("dpapi$") and not settings[secret_key]:
                    # RG2-41: a senha que não se decifra (outro usuário do
                    # Windows, perfil refeito) aparece em branco — e fica no log.
                    logger.warning("Senha %s nao pode ser decifrada pela DPAPI; aparece em branco", secret_key)
        settings = self._normalize_legacy_app_settings(settings)
        if settings.get("backup_dir"):
            self.backup_dir = Path(str(settings["backup_dir"]))
        return settings

    def ensure_secret_setting(self, key: str, new_value: Callable[[], str]) -> tuple[str, str]:
        """O segredo ``key``, criado uma vez só com ``new_value()``; devolve (valor, criado em) — RG2-41.

        Duas threads que chegam juntas gravam uma vez: o segundo ``INSERT`` não
        faz nada e as duas leem a mesma linha.
        """
        if key not in SECRET_SETTING_KEYS:
            raise ValueError(f"Segredo desconhecido: {key}.")
        criado_em_chave = f"{key}_created_at"
        with self.connect() as connection:
            linha = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            if linha is None:
                agora = self.now()
                for chave, valor in ((key, self._protect_secret(new_value())), (criado_em_chave, agora)):
                    connection.execute(
                        "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) "
                        "ON CONFLICT(key) DO NOTHING",
                        (chave, valor, agora),
                    )
                linha = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            criado = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?", (criado_em_chave,)
            ).fetchone()
        valor = self._unprotect_secret(str(linha["value"]))
        if not valor:
            raise ValueError(
                "A chave de assinatura dos QR de resultado não pode ser lida neste usuário do Windows. "
                "Abra o Albericus com o usuário que o configurou."
            )
        return valor, str(criado["value"]) if criado else ""

    @staticmethod
    def _normalize_legacy_app_settings(settings: dict[str, Any]) -> dict[str, Any]:
        normalized = settings.copy()
        if Database._same_path(str(normalized.get("default_export_dir") or ""), LEGACY_EXPORTS_DIR):
            normalized["default_export_dir"] = str(default_export_dir())
        if Database._same_path(str(normalized.get("backup_dir") or ""), LEGACY_BACKUP_DIR):
            normalized["backup_dir"] = str(default_backup_dir())
        return normalized

    @staticmethod
    def _same_path(left: str, right: Path) -> bool:
        if not left:
            return False
        try:
            return Path(left).expanduser().resolve() == right.expanduser().resolve()
        except OSError:
            return Path(left).expanduser() == right.expanduser()

    @staticmethod
    def _protect_secret(value: str) -> str:
        if not value or value.startswith("dpapi$"):
            return value
        if not sys.platform.startswith("win"):
            logger.warning("Sem DPAPI fora do Windows: senha gravada sem protecao")
            return value

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", ctypes.c_uint), ("pbData", ctypes.POINTER(ctypes.c_char))]

        data = value.encode("utf-8")
        buffer = ctypes.create_string_buffer(data)
        in_blob = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        out_blob = DataBlob()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            0,
            ctypes.byref(out_blob),
        ):
            # RG2-41: devolver o valor gravaria a senha em claro, calado.
            raise ValueError(
                "Não foi possível proteger a senha com a criptografia do Windows (DPAPI). "
                "A senha não foi gravada."
            )
        try:
            encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return "dpapi$" + base64.b64encode(encrypted).decode("ascii")
        finally:
            kernel32.LocalFree(out_blob.pbData)

    @staticmethod
    def _unprotect_secret(value: str) -> str:
        if not value.startswith("dpapi$"):
            return value
        if not sys.platform.startswith("win"):
            return ""

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", ctypes.c_uint), ("pbData", ctypes.POINTER(ctypes.c_char))]

        try:
            encrypted = base64.b64decode(value.removeprefix("dpapi$"))
        except ValueError:  # silencioso: segredo protegido ilegível lê como vazio, como a recusa do DPAPI logo abaixo (RG2-41, frente de segredos)
            return ""
        buffer = ctypes.create_string_buffer(encrypted)
        in_blob = DataBlob(len(encrypted), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        out_blob = DataBlob()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if not crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            0,
            ctypes.byref(out_blob),
        ):
            return ""
        try:
            decrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return decrypted.decode("utf-8")
        finally:
            kernel32.LocalFree(out_blob.pbData)

    def save_app_settings(self, settings: dict[str, Any]) -> None:
        desconhecidas = sorted(set(settings) - APP_SETTING_KEYS)
        if desconhecidas:
            # RG2-26: chave fora da lista era descartada calada — o perfil de
            # importação "salvava" e sumia. É erro de programação: aparece no teste.
            raise ValueError(f"Configuração desconhecida: {', '.join(desconhecidas)}.")
        pasta = str(settings.get("backup_dir") or "").strip()
        if pasta and Path(pasta).resolve() == self.db_path.parent.resolve():
            # RG2-01: na pasta do banco, backup e banco de trabalho se misturam
            # — e foi assim que a retenção chegou a apagar o banco vivo.
            raise ValueError(
                "A pasta de backups não pode ser a mesma pasta do banco de dados. "
                "Escolha outra pasta (por exemplo, uma subpasta \"backups\")."
            )
        now = self.now()
        rows = [
            (key, self._protect_secret(str(value)) if key in SECRET_SETTING_KEYS else str(value), now)
            for key, value in settings.items()
        ]
        if not rows:
            return
        with self.connect() as connection:
            connection.executemany(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                rows,
            )
        if "backup_dir" in settings:
            self.backup_dir = Path(str(settings["backup_dir"]))

    @staticmethod
    def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
        return [dict(row) for row in rows]

    def _fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connect() as conn:
            return self.rows_to_dicts(conn.execute(query, params).fetchall())

    def _fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(query, params).fetchone()
            return dict(row) if row else None

    def _insert(self, table: str, values: Mapping[str, Any]) -> int:
        if not values:
            raise ValueError("Informe ao menos um campo para inserir.")
        columns = list(values.keys())
        placeholders = ", ".join("?" for _ in columns)
        column_sql = ", ".join(columns)
        with self.connect() as conn:
            cursor = conn.execute(
                f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders})",
                tuple(values[column] for column in columns),
            )
            return int(cursor.lastrowid)

    def _update(self, table: str, row_id: int, values: Mapping[str, Any]) -> None:
        if not values:
            return
        columns = list(values.keys())
        assignments = ", ".join(f"{column} = ?" for column in columns)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE {table} SET {assignments} WHERE id = ?",
                [*(values[column] for column in columns), row_id],
            )

    def _delete(self, table: str, row_id: int) -> None:
        with self.connect() as conn:
            conn.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))

    def _get_by_id(self, table: str, row_id: int) -> dict[str, Any] | None:
        """A linha inteira pelo id, ou None. ``table`` é constante do chamador."""
        return self._fetch_one(f"SELECT * FROM {table} WHERE id = ?", (row_id,))

    def _set_active(self, table: str, row_id: int, active: int) -> None:
        """Ativa (1) ou inativa (0) um cadastro e carimba ``updated_at``."""
        self._update(table, row_id, {"active": int(active), "updated_at": self.now()})

    def _get_connection(self):
        return self.connect()
