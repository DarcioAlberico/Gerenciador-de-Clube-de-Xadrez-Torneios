import sqlite3
import json
from typing import Callable, Any
from datetime import datetime

from src.core.database import DEFAULT_LEARNING_LEVELS, DEFAULT_CERTIFICATE_TEMPLATES
from src.core.categories import competition_category_payload
from src.core.tournament_defaults import draw_initial_color


def _executar_script(connection: sqlite3.Connection, script: str) -> None:
    """Roda um script SQL instrução por instrução, dentro da transação aberta (RGS-29).

    `executescript` faz COMMIT implícito antes de começar: dentro de uma
    migração, ele gravaria pela metade a versão em curso. Aqui o script e
    cortado nos `;` e só vira instrução quando o próprio SQLite diz que ela
    é completa (`complete_statement`), o que respeita `;` dentro de texto
    e o corpo `BEGIN ... END;` de gatilho.
    """
    instrucao = ""
    for trecho in script.split(";"):
        instrucao += trecho + ";"
        if sqlite3.complete_statement(instrucao):
            connection.execute(instrucao)
            instrucao = ""
    # Sobra sem instrução (espaço, comentário, o `;` acrescentado no fim).
    resto = instrucao[:-1].strip()
    if resto and not all(linha.strip().startswith("--") for linha in resto.splitlines() if linha.strip()):
        raise sqlite3.ProgrammingError(f"Instrução SQL incompleta no script de migração: {resto[:80]!r}")



def _ja_semeado(connection: sqlite3.Connection, tabela: str, nome: str) -> bool:
    """O padrão `nome` já é no banco, com ou sem acento (v59).

    A semente antiga gravou "Basico"; a nova escreve "Básico". Num banco que
    sobe de versão antiga, as sementes da v4/v5/v8 rodam ANTES da v59 — sem
    esta checagem o padrão entraria duas vezes, uma de cada grafia.
    """
    from src.services.text_ascii import to_ascii

    return (
        connection.execute(
            f"SELECT 1 FROM {tabela} WHERE name IN (?, ?) LIMIT 1", (nome, to_ascii(nome))
        ).fetchone()
        is not None
    )


def _padroes_a_semear(connection: sqlite3.Connection, tabela: str, nomes: list[str]) -> set[str]:
    """Os padrões que este banco nunca recebeu, já anotados como recebidos.

    As migrações rodam de novo a cada abertura. Sem a anotação, o padrão que o
    usuário renomeou ("Iniciante" para "Peão") voltava na abertura seguinte. O
    padrão que uma versão futura acrescentar não está na lista, e entra.
    """
    chave = f"seeded_{tabela}"
    linha = connection.execute("SELECT value FROM app_settings WHERE key = ?", (chave,)).fetchone()
    recebidos = set(json.loads(linha[0])) if linha else set()
    novos = set(nomes) - recebidos
    if novos:
        connection.execute(
            """
            INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (chave, json.dumps(sorted(recebidos | novos), ensure_ascii=False), datetime.now().isoformat(" ", "seconds")),
        )
    return {nome for nome in novos if not _ja_semeado(connection, tabela, nome)}


class LegacyMigrations:
    def __init__(self, db) -> None:
        self.db = db
        # Verdadeiro quando as migrações rodam só para conferir um banco que já
        # passou por elas (toda abertura do programa).
        self._reabertura = False

    def _schema_migrations(self) -> dict[int, Callable[[sqlite3.Connection], None]]:
        return {
            1: self._migrate_to_v1,
            2: self._migrate_to_v2,
            3: self._migrate_to_v3,
            4: self._migrate_to_v4,
            5: self._migrate_to_v5,
            6: self._migrate_to_v6,
            7: self._migrate_to_v7,
            8: self._migrate_to_v8,
            9: self._migrate_to_v9,
            10: self._migrate_to_v10,
            11: self._migrate_to_v11,
            12: self._migrate_to_v12,
            13: self._migrate_to_v13,
            14: self._migrate_to_v14,
            15: self._migrate_to_v15,
            16: self._migrate_to_v16,
            17: self._migrate_to_v17,
            18: self._migrate_to_v18,
            19: self._migrate_to_v19,
            20: self._migrate_to_v20,
            21: self._migrate_to_v21,
            22: self._migrate_to_v22,
            23: self._migrate_to_v23,
            24: self._migrate_to_v24,
            25: self._migrate_to_v25,
            26: self._migrate_to_v26,
            27: self._migrate_to_v27,
            28: self._migrate_to_v28,
            29: self._migrate_to_v29,
            30: self._migrate_to_v30,
            31: self._migrate_to_v31,
            32: self._migrate_to_v32,
            33: self._migrate_to_v33,
            34: self._migrate_to_v34,
            35: self._migrate_to_v35,
            36: self._migrate_to_v36,
            37: self._migrate_to_v37,
            38: self._migrate_to_v38,
            39: self._migrate_to_v39,
            40: self._migrate_to_v40,
            41: self._migrate_to_v41,
            42: self._migrate_to_v42,
            43: self._migrate_to_v43,
            44: self._migrate_to_v44,
            45: self._migrate_to_v45,
            46: self._migrate_to_v46,
            47: self._migrate_to_v47,
            48: self._migrate_to_v48,
            49: self._migrate_to_v49,
            50: self._migrate_to_v50,
            51: self._migrate_to_v51,
            52: self._migrate_to_v52,
            53: self._migrate_to_v53,
            54: self._migrate_to_v54,
            55: self._migrate_to_v55,
            56: self._migrate_to_v56,
            57: self._migrate_to_v57,
            58: self._migrate_to_v58,
            59: self._migrate_to_v59,
            60: self._migrate_to_v60,
            61: self._migrate_to_v61,
            62: self._migrate_to_v62,
            63: self._migrate_to_v63,
            64: self._migrate_to_v64,
        }

    def _ensure_current_schema(self, connection: sqlite3.Connection) -> None:
        self._reabertura = True
        if self.db.SCHEMA_VERSION >= 1:
            self._migrate_to_v1(connection)
        if self.db.SCHEMA_VERSION >= 2:
            self._migrate_to_v2(connection)
        if self.db.SCHEMA_VERSION >= 3:
            self._migrate_to_v3(connection)
        if self.db.SCHEMA_VERSION >= 4:
            self._migrate_to_v4(connection)
        if self.db.SCHEMA_VERSION >= 5:
            self._migrate_to_v5(connection)
        if self.db.SCHEMA_VERSION >= 6:
            self._migrate_to_v6(connection)
        if self.db.SCHEMA_VERSION >= 7:
            self._migrate_to_v7(connection)
        if self.db.SCHEMA_VERSION >= 8:
            self._migrate_to_v8(connection)
        if self.db.SCHEMA_VERSION >= 9:
            self._migrate_to_v9(connection)
        if self.db.SCHEMA_VERSION >= 10:
            self._migrate_to_v10(connection)
        if self.db.SCHEMA_VERSION >= 11:
            self._migrate_to_v11(connection)
        if self.db.SCHEMA_VERSION >= 12:
            self._migrate_to_v12(connection)
        if self.db.SCHEMA_VERSION >= 13:
            self._migrate_to_v13(connection)
        if self.db.SCHEMA_VERSION >= 14:
            self._migrate_to_v14(connection)
        if self.db.SCHEMA_VERSION >= 15:
            self._migrate_to_v15(connection)
        if self.db.SCHEMA_VERSION >= 16:
            self._migrate_to_v16(connection)
        if self.db.SCHEMA_VERSION >= 17:
            self._migrate_to_v17(connection)
        if self.db.SCHEMA_VERSION >= 18:
            self._migrate_to_v18(connection)
        if self.db.SCHEMA_VERSION >= 19:
            self._migrate_to_v19(connection)
        if self.db.SCHEMA_VERSION >= 20:
            self._migrate_to_v20(connection)
        if self.db.SCHEMA_VERSION >= 21:
            self._migrate_to_v21(connection)
        if self.db.SCHEMA_VERSION >= 22:
            self._migrate_to_v22(connection)
        if self.db.SCHEMA_VERSION >= 23:
            self._migrate_to_v23(connection)
        if self.db.SCHEMA_VERSION >= 24:
            self._migrate_to_v24(connection)
        if self.db.SCHEMA_VERSION >= 25:
            self._migrate_to_v25(connection)
        if self.db.SCHEMA_VERSION >= 26:
            self._migrate_to_v26(connection)
        if self.db.SCHEMA_VERSION >= 27:
            self._migrate_to_v27(connection)
        if self.db.SCHEMA_VERSION >= 28:
            self._migrate_to_v28(connection)
        if self.db.SCHEMA_VERSION >= 29:
            self._migrate_to_v29(connection)
        if self.db.SCHEMA_VERSION >= 30:
            self._migrate_to_v30(connection)
        if self.db.SCHEMA_VERSION >= 31:
            self._migrate_to_v31(connection)
        if self.db.SCHEMA_VERSION >= 32:
            self._migrate_to_v32(connection)
        if self.db.SCHEMA_VERSION >= 33:
            self._migrate_to_v33(connection)
        if self.db.SCHEMA_VERSION >= 34:
            self._migrate_to_v34(connection)
        if self.db.SCHEMA_VERSION >= 35:
            self._migrate_to_v35(connection)
        if self.db.SCHEMA_VERSION >= 36:
            self._migrate_to_v36(connection)
        if self.db.SCHEMA_VERSION >= 37:
            self._migrate_to_v37(connection)
        if self.db.SCHEMA_VERSION >= 38:
            self._migrate_to_v38(connection)
        if self.db.SCHEMA_VERSION >= 39:
            self._migrate_to_v39(connection)
        if self.db.SCHEMA_VERSION >= 40:
            self._migrate_to_v40(connection)
        if self.db.SCHEMA_VERSION >= 41:
            self._migrate_to_v41(connection)
        if self.db.SCHEMA_VERSION >= 42:
            self._migrate_to_v42(connection)
        if self.db.SCHEMA_VERSION >= 43:
            self._migrate_to_v43(connection)
        if self.db.SCHEMA_VERSION >= 44:
            self._migrate_to_v44(connection)
        if self.db.SCHEMA_VERSION >= 45:
            self._migrate_to_v45(connection)
        if self.db.SCHEMA_VERSION >= 46:
            self._migrate_to_v46(connection)
        if self.db.SCHEMA_VERSION >= 47:
            self._migrate_to_v47(connection)
        if self.db.SCHEMA_VERSION >= 48:
            self._migrate_to_v48(connection)
        if self.db.SCHEMA_VERSION >= 49:
            self._migrate_to_v49(connection)
        if self.db.SCHEMA_VERSION >= 50:
            self._migrate_to_v50(connection)
        if self.db.SCHEMA_VERSION >= 51:
            self._migrate_to_v51(connection)
        if self.db.SCHEMA_VERSION >= 52:
            self._migrate_to_v52(connection)
        if self.db.SCHEMA_VERSION >= 53:
            self._migrate_to_v53(connection)
        if self.db.SCHEMA_VERSION >= 54:
            self._migrate_to_v54(connection)
        if self.db.SCHEMA_VERSION >= 55:
            self._migrate_to_v55(connection)
        if self.db.SCHEMA_VERSION >= 56:
            self._migrate_to_v56(connection)
        if self.db.SCHEMA_VERSION >= 57:
            self._migrate_to_v57(connection)
        if self.db.SCHEMA_VERSION >= 58:
            self._migrate_to_v58(connection)
        if self.db.SCHEMA_VERSION >= 59:
            self._migrate_to_v59(connection)
        if self.db.SCHEMA_VERSION >= 60:
            self._migrate_to_v60(connection)
        if self.db.SCHEMA_VERSION >= 61:
            self._migrate_to_v61(connection)
        if self.db.SCHEMA_VERSION >= 62:
            self._migrate_to_v62(connection)
        if self.db.SCHEMA_VERSION >= 63:
            self._migrate_to_v63(connection)
        if self.db.SCHEMA_VERSION >= 64:
            self._migrate_to_v64(connection)

    def _migrate_to_v1(self, connection: sqlite3.Connection) -> None:
        now = self.db.now()
        connection.execute(
            """
            INSERT OR IGNORE INTO clubs (id, name, created_at, updated_at)
            VALUES (1, '', ?, ?)
            """,
            (now, now),
        )
        club_columns = self.db._table_columns(connection, "clubs")
        club_migrations = {
            "kind": "TEXT NOT NULL DEFAULT 'club'",
            "active": "INTEGER NOT NULL DEFAULT 1",
        }
        for column, definition in club_migrations.items():
            if column not in club_columns:
                connection.execute(f"ALTER TABLE clubs ADD COLUMN {column} {definition}")

        member_columns = self.db._table_columns(connection, "members")
        member_migrations = {
            "surname": "TEXT DEFAULT ''",
            "age_category": "TEXT DEFAULT ''",
            "rating_category": "TEXT DEFAULT ''",
            "prize_tags": "TEXT DEFAULT ''",
        }
        for column, definition in member_migrations.items():
            if column not in member_columns:
                connection.execute(f"ALTER TABLE members ADD COLUMN {column} {definition}")

        tournament_columns = self.db._table_columns(connection, "tournaments")
        if "club_id" not in tournament_columns:
            connection.execute("ALTER TABLE tournaments ADD COLUMN club_id INTEGER DEFAULT 1")
            connection.execute("UPDATE tournaments SET club_id = 1 WHERE club_id IS NULL")
        if "class_id" not in tournament_columns:
            connection.execute("ALTER TABLE tournaments ADD COLUMN class_id INTEGER")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_tournaments_club ON tournaments(club_id, created_at)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_tournaments_class ON tournaments(class_id, created_at)")

        player_columns = self.db._table_columns(connection, "players")
        player_migrations = {
            "member_id": "INTEGER",
            "surname": "TEXT DEFAULT ''",
            "given_name": "TEXT DEFAULT ''",
            "title": "TEXT DEFAULT ''",
            "sex": "TEXT DEFAULT ''",
            "cbx_id": "TEXT DEFAULT ''",
            "national_rating": "INTEGER NOT NULL DEFAULT 0",
            "international_rating": "INTEGER NOT NULL DEFAULT 0",
            "player_status": "TEXT NOT NULL DEFAULT 'active'",
            "starting_points": "REAL NOT NULL DEFAULT 0.0",
            "age_category": "TEXT DEFAULT ''",
            "rating_category": "TEXT DEFAULT ''",
            "prize_tags": "TEXT DEFAULT ''",
        }
        for column, definition in player_migrations.items():
            if column not in player_columns:
                connection.execute(f"ALTER TABLE players ADD COLUMN {column} {definition}")
        connection.execute(
            """
            UPDATE players
            SET player_status = CASE WHEN active = 1 THEN 'active' ELSE 'inactive' END
            WHERE player_status IS NULL OR player_status = ''
            """
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_players_member ON players(member_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_players_official_ids ON players(fide_id, cbx_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_pairings_white_player ON pairings(white_player_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_pairings_black_player ON pairings(black_player_id)")
        # A idade do sócio muda com o ano, então a dele é refeita a cada abertura. A
        # do jogador é do torneio: `refresh_player_categories` a refaz quando o
        # edital muda, e abrir o programa não altera torneio encerrado.
        self._refresh_member_categories(connection)
        if not self._reabertura:
            self._refresh_player_categories(connection)

        for tournament in connection.execute("SELECT id, rounds_count FROM tournaments").fetchall():
            self._ensure_tournament_settings(connection, int(tournament["id"]))
            self._ensure_round_schedule(
                connection,
                int(tournament["id"]),
                int(tournament["rounds_count"] or 0),
            )

    def _migrate_to_v2(self, connection: sqlite3.Connection) -> None:
        self._ensure_team_tournament_schema(connection)

    def _migrate_to_v3(self, connection: sqlite3.Connection) -> None:
        self._ensure_team_tournament_schema(connection)

    def _migrate_to_v4(self, connection: sqlite3.Connection) -> None:
        self._ensure_learning_level_schema(connection)

    def _migrate_to_v5(self, connection: sqlite3.Connection) -> None:
        self._ensure_certificate_template_schema(connection)

    def _migrate_to_v6(self, connection: sqlite3.Connection) -> None:
        self._ensure_certificate_template_schema(connection)

    def _migrate_to_v7(self, connection: sqlite3.Connection) -> None:
        self._ensure_certificate_issuance_schema(connection)

    def _migrate_to_v8(self, connection: sqlite3.Connection) -> None:
        self._ensure_team_tournament_schema(connection)
        self._ensure_learning_level_schema(connection)
        self._ensure_certificate_template_schema(connection)
        self._ensure_certificate_issuance_schema(connection)
        self._ensure_tournament_profile_schema(connection)

    def _migrate_to_v9(self, connection: sqlite3.Connection) -> None:
        self._ensure_certificate_visual_asset_schema(connection)

    def _migrate_to_v10(self, connection: sqlite3.Connection) -> None:
        self._ensure_training_pedagogical_schema(connection)

    def _migrate_to_v11(self, connection: sqlite3.Connection) -> None:
        self._ensure_exercise_library_schema(connection)

    def _migrate_to_v12(self, connection: sqlite3.Connection) -> None:
        self._ensure_inventory_schema(connection)

    def _migrate_to_v13(self, connection: sqlite3.Connection) -> None:
        self._ensure_security_schema(connection)

    def _ensure_security_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT DEFAULT '',
                role TEXT DEFAULT '',
                action TEXT NOT NULL,
                entity_type TEXT DEFAULT '',
                entity_id INTEGER,
                description TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '',
                sent_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_audit_log_created
                ON audit_log(created_at, action);
            CREATE INDEX IF NOT EXISTS idx_audit_log_entity
                ON audit_log(entity_type, entity_id, created_at);
            """
        )

    def _ensure_inventory_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER DEFAULT 1,
                code TEXT DEFAULT '',
                name TEXT NOT NULL,
                item_type TEXT NOT NULL DEFAULT 'other',
                quantity_total INTEGER NOT NULL DEFAULT 1,
                condition_status TEXT NOT NULL DEFAULT 'good',
                storage_location TEXT DEFAULT '',
                acquisition_date TEXT DEFAULT '',
                acquisition_value REAL NOT NULL DEFAULT 0.0,
                active INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (club_id) REFERENCES clubs(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS inventory_loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                loan_date TEXT DEFAULT '',
                due_date TEXT DEFAULT '',
                return_date TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS inventory_maintenance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                opened_date TEXT DEFAULT '',
                resolved_date TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                description TEXT NOT NULL DEFAULT '',
                cost REAL NOT NULL DEFAULT 0.0,
                vendor TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_inventory_items_filters
                ON inventory_items(active, club_id, item_type, condition_status, name);
            CREATE INDEX IF NOT EXISTS idx_inventory_items_code
                ON inventory_items(code);
            CREATE INDEX IF NOT EXISTS idx_inventory_loans_item
                ON inventory_loans(item_id, status, due_date);
            CREATE INDEX IF NOT EXISTS idx_inventory_loans_member
                ON inventory_loans(member_id, status, due_date);
            CREATE INDEX IF NOT EXISTS idx_inventory_maintenance_item
                ON inventory_maintenance(item_id, status, opened_date);
            """
        )

    def _ensure_exercise_library_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS exercise_library (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER DEFAULT 1,
                learning_level_id INTEGER,
                title TEXT NOT NULL,
                theme TEXT DEFAULT '',
                difficulty TEXT NOT NULL DEFAULT 'basic',
                source TEXT DEFAULT '',
                fen TEXT DEFAULT '',
                pgn TEXT DEFAULT '',
                solution TEXT DEFAULT '',
                objective TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (club_id) REFERENCES clubs(id) ON DELETE SET NULL,
                FOREIGN KEY (learning_level_id) REFERENCES learning_levels(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS training_lists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER DEFAULT 1,
                class_id INTEGER,
                learning_level_id INTEGER,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                target_date TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'draft',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (club_id) REFERENCES clubs(id) ON DELETE SET NULL,
                FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL,
                FOREIGN KEY (learning_level_id) REFERENCES learning_levels(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS training_list_exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id INTEGER NOT NULL,
                exercise_id INTEGER NOT NULL,
                position_order INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (list_id, exercise_id),
                UNIQUE (list_id, position_order),
                FOREIGN KEY (list_id) REFERENCES training_lists(id) ON DELETE CASCADE,
                FOREIGN KEY (exercise_id) REFERENCES exercise_library(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS exercise_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exercise_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                list_id INTEGER,
                session_id INTEGER,
                attempt_date TEXT DEFAULT '',
                result TEXT NOT NULL DEFAULT 'attempted',
                score REAL NOT NULL DEFAULT 0.0,
                time_seconds INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (exercise_id) REFERENCES exercise_library(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
                FOREIGN KEY (list_id) REFERENCES training_lists(id) ON DELETE SET NULL,
                FOREIGN KEY (session_id) REFERENCES training_sessions(id) ON DELETE SET NULL
            );
            """
        )
        training_columns = self.db._table_columns(connection, "training_sessions")
        if "training_list_id" not in training_columns:
            connection.execute("ALTER TABLE training_sessions ADD COLUMN training_list_id INTEGER")
        _executar_script(connection, 
            """
            CREATE INDEX IF NOT EXISTS idx_exercise_library_filters
                ON exercise_library(active, club_id, learning_level_id, theme, difficulty);
            CREATE INDEX IF NOT EXISTS idx_exercise_library_title
                ON exercise_library(title);
            CREATE INDEX IF NOT EXISTS idx_training_lists_filters
                ON training_lists(status, club_id, class_id, learning_level_id, target_date);
            CREATE INDEX IF NOT EXISTS idx_training_list_exercises_list
                ON training_list_exercises(list_id, position_order);
            CREATE INDEX IF NOT EXISTS idx_training_sessions_training_list
                ON training_sessions(training_list_id, session_date);
            CREATE INDEX IF NOT EXISTS idx_exercise_attempts_member
                ON exercise_attempts(member_id, attempt_date);
            CREATE INDEX IF NOT EXISTS idx_exercise_attempts_exercise
                ON exercise_attempts(exercise_id, result, attempt_date);
            """
        )

    def _migrate_to_v14(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS member_presences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                presence_date TEXT NOT NULL,
                event_type TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS member_titles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                title_name TEXT NOT NULL,
                date_earned TEXT NOT NULL,
                issuer TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE
            )
            """
        )
        for col, col_type in [
            ("departure_date", "TEXT DEFAULT ''"),
            ("departure_reason", "TEXT DEFAULT ''"),
            ("transfer_notes", "TEXT DEFAULT ''"),
        ]:
            try:
                connection.execute(f"ALTER TABLE members ADD COLUMN {col} {col_type}")
            except sqlite3.OperationalError:
                pass  # silencioso: coluna já existe: a migração é idempotente (nada a tratar)

    def _migrate_to_v15(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS financial_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0.0,
                transaction_date TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT DEFAULT '',
                payment_method TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )

    def _migrate_to_v16(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS calendar_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER DEFAULT 1,
                title TEXT NOT NULL,
                date_start TEXT NOT NULL,
                date_end TEXT DEFAULT '',
                event_type TEXT NOT NULL DEFAULT 'other',
                location TEXT DEFAULT '',
                description TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (club_id) REFERENCES clubs (id) ON DELETE CASCADE
            );
            
            CREATE TABLE IF NOT EXISTS event_rsvps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (event_id) REFERENCES calendar_events (id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE,
                UNIQUE (event_id, member_id)
            );
            
            CREATE TABLE IF NOT EXISTS inventory_loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                loan_date TEXT NOT NULL,
                expected_return_date TEXT NOT NULL,
                actual_return_date TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (item_id) REFERENCES inventory_items (id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE
            );
            """
        )

    def _migrate_to_v17(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER DEFAULT 1,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                expiration_date TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (club_id) REFERENCES clubs (id) ON DELETE CASCADE
            );
            
            CREATE TABLE IF NOT EXISTS communication_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                content TEXT DEFAULT '',
                sent_at TEXT NOT NULL,
                FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE
            );
            """
        )

    def _migrate_to_v18(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS library_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                item_type TEXT NOT NULL DEFAULT 'exercise',
                phase TEXT DEFAULT 'general',
                theme TEXT DEFAULT '',
                level TEXT DEFAULT '',
                fen_pgn TEXT DEFAULT '',
                content TEXT DEFAULT '',
                solution TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                author TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_library_items_phase ON library_items(phase);
            CREATE INDEX IF NOT EXISTS idx_library_items_theme ON library_items(theme);
            CREATE INDEX IF NOT EXISTS idx_library_items_type ON library_items(item_type);
            """
        )

    def _migrate_to_v19(self, connection: sqlite3.Connection) -> None:
        """Adiciona tabelas para Coleções/Apostilas e Histórico da Biblioteca."""
        _executar_script(connection, """
            CREATE TABLE IF NOT EXISTS library_collections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS library_collection_items (
                collection_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                display_order INTEGER DEFAULT 0,
                PRIMARY KEY (collection_id, item_id),
                FOREIGN KEY(collection_id) REFERENCES library_collections(id) ON DELETE CASCADE,
                FOREIGN KEY(item_id) REFERENCES library_items(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS library_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL,
                collection_id INTEGER,
                item_id INTEGER,
                sent_date TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                FOREIGN KEY(class_id) REFERENCES classes(id) ON DELETE CASCADE,
                FOREIGN KEY(collection_id) REFERENCES library_collections(id) ON DELETE CASCADE,
                FOREIGN KEY(item_id) REFERENCES library_items(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_library_history_class ON library_history(class_id);
            CREATE INDEX IF NOT EXISTS idx_library_history_sent_date ON library_history(sent_date);
            CREATE INDEX IF NOT EXISTS idx_library_collection_items_order ON library_collection_items(collection_id, display_order);
        """)

    def _migrate_to_v20(self, connection: sqlite3.Connection) -> None:
        """Adiciona tabela para Patrocínios e Doações."""
        _executar_script(connection, """
            CREATE TABLE IF NOT EXISTS sponsors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                sponsor_type TEXT DEFAULT 'company',
                contribution_amount REAL DEFAULT 0.0,
                frequency TEXT DEFAULT 'monthly',
                benefits_notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

    def _migrate_to_v21(self, connection: sqlite3.Connection) -> None:
        """Adiciona tabela de usuários."""
        now = self.db.now()
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        user_columns = self.db._table_columns(connection, "users")
        user_migrations = {
            "username": "TEXT NOT NULL DEFAULT ''",
            "password_hash": "TEXT NOT NULL DEFAULT ''",
            "role": "TEXT NOT NULL DEFAULT 'admin'",
            "created_at": "TEXT NOT NULL DEFAULT ''",
            "updated_at": "TEXT NOT NULL DEFAULT ''",
        }
        for column, definition in user_migrations.items():
            if column not in user_columns:
                connection.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        connection.execute(
            """
            UPDATE users
            SET created_at = CASE WHEN created_at = '' THEN ? ELSE created_at END,
                updated_at = CASE WHEN updated_at = '' THEN ? ELSE updated_at END,
                role = CASE WHEN role = '' THEN 'admin' ELSE role END
            """,
            (now, now),
        )
        # Sem administrador, cria um SEM SENHA (RG2-37): senha vazia não entra,
        # e a tela de login pede para defini-la no primeiro acesso. Antes nascia
        # admin/admin, sem troca obrigatória. Banco que já passou por aqui fica
        # com a senha que tem — marcar agora trancaria o dono fora.
        cursor = connection.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
        if cursor.fetchone()[0] == 0:
            connection.execute(
                """
                INSERT INTO users (username, password_hash, role, created_at, updated_at)
                VALUES ('admin', '', 'admin', ?, ?)
                """,
                (now, now),
            )
    def _ensure_training_pedagogical_schema(self, connection: sqlite3.Connection) -> None:
        training_columns = self.db._table_columns(connection, "training_sessions")
        training_migrations = {
            "learning_level_id": "INTEGER",
            "objective": "TEXT DEFAULT ''",
            "content": "TEXT DEFAULT ''",
            "homework": "TEXT DEFAULT ''",
        }
        for column, definition in training_migrations.items():
            if column not in training_columns:
                connection.execute(f"ALTER TABLE training_sessions ADD COLUMN {column} {definition}")
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_training_sessions_level
                ON training_sessions(learning_level_id, status, session_date)
            """
        )

    def _ensure_tournament_profile_schema(self, connection: sqlite3.Connection) -> None:
        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "tournament_profile" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN tournament_profile TEXT NOT NULL DEFAULT 'free'"
            )
        connection.execute(
            """
            UPDATE tournament_settings
            SET tournament_profile = 'free'
            WHERE tournament_profile IS NULL OR tournament_profile = ''
            """
        )

    def _ensure_certificate_visual_asset_schema(self, connection: sqlite3.Connection) -> None:
        template_columns = self.db._table_columns(connection, "certificate_templates")
        template_migrations = {
            "background_image_path": "TEXT DEFAULT ''",
            "background_opacity": "REAL NOT NULL DEFAULT 0.18",
            "secondary_logo_path": "TEXT DEFAULT ''",
        }
        for column, definition in template_migrations.items():
            if column not in template_columns:
                connection.execute(f"ALTER TABLE certificate_templates ADD COLUMN {column} {definition}")
        connection.execute(
            """
            UPDATE certificate_templates
            SET background_image_path = CASE
                    WHEN background_image_path IS NULL THEN ''
                    ELSE background_image_path
                END,
                background_opacity = CASE
                    WHEN background_opacity IS NULL THEN 0.18
                    ELSE background_opacity
                END,
                secondary_logo_path = CASE
                    WHEN secondary_logo_path IS NULL THEN ''
                    ELSE secondary_logo_path
                END
            """
        )

    def _ensure_certificate_template_schema(self, connection: sqlite3.Connection) -> None:
        now = self.db.now()
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS certificate_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                certificate_type TEXT NOT NULL DEFAULT 'participation',
                title_template TEXT NOT NULL DEFAULT '',
                body_template TEXT NOT NULL DEFAULT '',
                footer_template TEXT DEFAULT '',
                orientation TEXT NOT NULL DEFAULT 'landscape',
                signature_left TEXT DEFAULT '',
                signature_right TEXT DEFAULT '',
                logo_path TEXT DEFAULT '',
                background_image_path TEXT DEFAULT '',
                background_opacity REAL NOT NULL DEFAULT 0.18,
                secondary_logo_path TEXT DEFAULT '',
                primary_color TEXT NOT NULL DEFAULT '#1E3A8A',
                accent_color TEXT NOT NULL DEFAULT '#93C5FD',
                title_font_size INTEGER NOT NULL DEFAULT 32,
                body_font_size INTEGER NOT NULL DEFAULT 18,
                footer_font_size INTEGER NOT NULL DEFAULT 10,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        template_columns = self.db._table_columns(connection, "certificate_templates")
        template_migrations = {
            "certificate_type": "TEXT NOT NULL DEFAULT 'participation'",
            "title_template": "TEXT NOT NULL DEFAULT ''",
            "body_template": "TEXT NOT NULL DEFAULT ''",
            "footer_template": "TEXT DEFAULT ''",
            "orientation": "TEXT NOT NULL DEFAULT 'landscape'",
            "signature_left": "TEXT DEFAULT ''",
            "signature_right": "TEXT DEFAULT ''",
            "logo_path": "TEXT DEFAULT ''",
            "background_image_path": "TEXT DEFAULT ''",
            "background_opacity": "REAL NOT NULL DEFAULT 0.18",
            "secondary_logo_path": "TEXT DEFAULT ''",
            "primary_color": "TEXT NOT NULL DEFAULT '#1E3A8A'",
            "accent_color": "TEXT NOT NULL DEFAULT '#93C5FD'",
            "title_font_size": "INTEGER NOT NULL DEFAULT 32",
            "body_font_size": "INTEGER NOT NULL DEFAULT 18",
            "footer_font_size": "INTEGER NOT NULL DEFAULT 10",
            "active": "INTEGER NOT NULL DEFAULT 1",
            "created_at": "TEXT NOT NULL DEFAULT ''",
            "updated_at": "TEXT NOT NULL DEFAULT ''",
        }
        for column, definition in template_migrations.items():
            if column not in template_columns:
                connection.execute(f"ALTER TABLE certificate_templates ADD COLUMN {column} {definition}")

        connection.execute(
            """
            UPDATE certificate_templates
            SET created_at = CASE WHEN created_at = '' THEN ? ELSE created_at END,
                updated_at = CASE WHEN updated_at = '' THEN ? ELSE updated_at END
            """,
            (now, now),
        )
        a_semear = _padroes_a_semear(
            connection, "certificate_templates", [str(modelo["name"]) for modelo in DEFAULT_CERTIFICATE_TEMPLATES]
        )
        for template in DEFAULT_CERTIFICATE_TEMPLATES:
            if template["name"] not in a_semear:
                continue
            connection.execute(
                """
                INSERT OR IGNORE INTO certificate_templates (
                    name, certificate_type, title_template, body_template, footer_template,
                    orientation, signature_left, signature_right, logo_path,
                    background_image_path, background_opacity, secondary_logo_path,
                    primary_color,
                    accent_color, title_font_size, body_font_size, footer_font_size,
                    active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    template["name"],
                    template["certificate_type"],
                    template["title_template"],
                    template["body_template"],
                    template["footer_template"],
                    template["orientation"],
                    template["signature_left"],
                    template["signature_right"],
                    template["logo_path"],
                    template.get("background_image_path", ""),
                    float(str(template.get("background_opacity", 0.18) or 0.18)),
                    template.get("secondary_logo_path", ""),
                    template["primary_color"],
                    template["accent_color"],
                    template["title_font_size"],
                    template["body_font_size"],
                    template["footer_font_size"],
                    now,
                    now,
                ),
            )

    def _ensure_certificate_issuance_schema(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS certificate_issuances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                verification_code TEXT NOT NULL UNIQUE,
                context_type TEXT NOT NULL DEFAULT '',
                source_id INTEGER,
                source_title TEXT DEFAULT '',
                recipient_id INTEGER,
                recipient_name TEXT NOT NULL DEFAULT '',
                recipient_category TEXT DEFAULT '',
                certificate_type TEXT NOT NULL DEFAULT '',
                template_id INTEGER,
                template_name TEXT DEFAULT '',
                file_path TEXT NOT NULL DEFAULT '',
                issued_at TEXT NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,
                revoked_at TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                payload_json TEXT DEFAULT '',
                FOREIGN KEY (template_id) REFERENCES certificate_templates(id) ON DELETE SET NULL
            )
            """
        )
        issuance_columns = self.db._table_columns(connection, "certificate_issuances")
        issuance_migrations = {
            "verification_code": "TEXT NOT NULL DEFAULT ''",
            "context_type": "TEXT NOT NULL DEFAULT ''",
            "source_id": "INTEGER",
            "source_title": "TEXT DEFAULT ''",
            "recipient_id": "INTEGER",
            "recipient_name": "TEXT NOT NULL DEFAULT ''",
            "recipient_category": "TEXT DEFAULT ''",
            "certificate_type": "TEXT NOT NULL DEFAULT ''",
            "template_id": "INTEGER",
            "template_name": "TEXT DEFAULT ''",
            "file_path": "TEXT NOT NULL DEFAULT ''",
            "issued_at": "TEXT NOT NULL DEFAULT ''",
            "revoked": "INTEGER NOT NULL DEFAULT 0",
            "revoked_at": "TEXT DEFAULT ''",
            "notes": "TEXT DEFAULT ''",
            "payload_json": "TEXT DEFAULT ''",
        }
        for column, definition in issuance_migrations.items():
            if column not in issuance_columns:
                connection.execute(f"ALTER TABLE certificate_issuances ADD COLUMN {column} {definition}")
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_certificate_issuances_code
                ON certificate_issuances(verification_code)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_certificate_issuances_context
                ON certificate_issuances(context_type, source_id, issued_at)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_certificate_issuances_recipient
                ON certificate_issuances(recipient_name, issued_at)
            """
        )

    def _ensure_learning_level_schema(self, connection: sqlite3.Connection) -> None:
        now = self.db.now()
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS learning_levels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT DEFAULT '',
                display_order INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        member_columns = self.db._table_columns(connection, "members")
        if "learning_level_id" not in member_columns:
            connection.execute("ALTER TABLE members ADD COLUMN learning_level_id INTEGER")
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_learning_levels_order
                ON learning_levels(active, display_order, name)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_members_learning_level
                ON members(learning_level_id, status, name)
            """
        )
        a_semear = _padroes_a_semear(connection, "learning_levels", [nome for nome, _ in DEFAULT_LEARNING_LEVELS])
        for index, (name, description) in enumerate(DEFAULT_LEARNING_LEVELS, start=1):
            if name not in a_semear:
                continue
            connection.execute(
                """
                INSERT OR IGNORE INTO learning_levels (
                    name, description, display_order, active, created_at, updated_at
                ) VALUES (?, ?, ?, 1, ?, ?)
                """,
                (name, description, index * 10, now, now),
            )

    def _ensure_team_tournament_schema(self, connection: sqlite3.Connection) -> None:
        tournament_columns = self.db._table_columns(connection, "tournaments")
        if "competition_type" not in tournament_columns:
            connection.execute(
                "ALTER TABLE tournaments ADD COLUMN competition_type TEXT NOT NULL DEFAULT 'individual'"
            )
        connection.execute(
            """
            UPDATE tournaments
            SET competition_type = 'individual'
            WHERE competition_type IS NULL OR competition_type = ''
            """
        )

        settings_columns = self.db._table_columns(connection, "tournament_settings")
        settings_migrations = {
            "team_boards_count": "INTEGER NOT NULL DEFAULT 4",
            "team_match_win_points": "REAL NOT NULL DEFAULT 2.0",
            "team_match_draw_points": "REAL NOT NULL DEFAULT 1.0",
            "team_match_loss_points": "REAL NOT NULL DEFAULT 0.0",
            "team_pairing_method": "TEXT NOT NULL DEFAULT 'swiss'",
            "pairing_method": "TEXT NOT NULL DEFAULT 'swiss'",
            "team_standing_primary": "TEXT NOT NULL DEFAULT 'match_points'",
            "team_standing_secondary": "TEXT NOT NULL DEFAULT 'game_points'",
            "team_fixed_board_order": "INTEGER NOT NULL DEFAULT 1",
        }
        for column, definition in settings_migrations.items():
            if column not in settings_columns:
                connection.execute(f"ALTER TABLE tournament_settings ADD COLUMN {column} {definition}")

        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                club TEXT DEFAULT '',
                captain TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (tournament_id, name),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                board_number INTEGER,
                role TEXT NOT NULL DEFAULT 'starter',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (team_id, player_id),
                UNIQUE (team_id, board_number),
                UNIQUE (player_id),
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                round_id INTEGER NOT NULL,
                match_number INTEGER NOT NULL,
                white_team_id INTEGER NOT NULL,
                black_team_id INTEGER,
                result TEXT DEFAULT '',
                white_match_points REAL NOT NULL DEFAULT 0.0,
                black_match_points REAL NOT NULL DEFAULT 0.0,
                white_game_points REAL NOT NULL DEFAULT 0.0,
                black_game_points REAL NOT NULL DEFAULT 0.0,
                is_bye INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (round_id, match_number),
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (white_team_id) REFERENCES teams(id) ON DELETE CASCADE,
                FOREIGN KEY (black_team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_boards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_match_id INTEGER NOT NULL,
                board_number INTEGER NOT NULL,
                white_player_id INTEGER,
                black_player_id INTEGER,
                result TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (team_match_id, board_number),
                FOREIGN KEY (team_match_id) REFERENCES team_matches(id) ON DELETE CASCADE,
                FOREIGN KEY (white_player_id) REFERENCES players(id) ON DELETE SET NULL,
                FOREIGN KEY (black_player_id) REFERENCES players(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_teams_tournament
                ON teams(tournament_id, active, name);

            CREATE INDEX IF NOT EXISTS idx_team_players_team
                ON team_players(team_id, board_number);

            CREATE INDEX IF NOT EXISTS idx_team_players_player
                ON team_players(player_id);

            CREATE INDEX IF NOT EXISTS idx_team_matches_round
                ON team_matches(round_id, match_number);

            CREATE INDEX IF NOT EXISTS idx_team_matches_white_team
                ON team_matches(white_team_id);

            CREATE INDEX IF NOT EXISTS idx_team_matches_black_team
                ON team_matches(black_team_id);

            CREATE INDEX IF NOT EXISTS idx_team_boards_match
                ON team_boards(team_match_id, board_number);
            """
        )

    def _ensure_tournament_settings(
        self,
        connection: sqlite3.Connection,
        tournament_id: int,
    ) -> None:
        connection.execute(
            """
            INSERT OR IGNORE INTO tournament_settings (tournament_id, updated_at)
            VALUES (?, ?)
            """,
            (tournament_id, self.db.now()),
        )

    def _ensure_round_schedule(
        self,
        connection: sqlite3.Connection,
        tournament_id: int,
        rounds_count: int,
    ) -> None:
        now = self.db.now()
        for round_number in range(1, max(rounds_count, 0) + 1):
            connection.execute(
                """
                INSERT OR IGNORE INTO round_schedule (
                    tournament_id, round_number, date, time, updated_at
                ) VALUES (?, ?, '', '', ?)
                """,
                (tournament_id, round_number, now),
            )

    def _refresh_member_categories(self, connection: sqlite3.Connection) -> None:
        member_rows = connection.execute(
            """
            SELECT m.*, c.name AS club_name, c.city AS club_city
            FROM members m
            LEFT JOIN clubs c ON c.id = m.club_id
            """
        ).fetchall()
        for member_row in member_rows:
            member = dict(member_row)
            category_payload = competition_category_payload(
                birth_date=member.get("birth_date", ""),
                rating=member.get("rating", 0),
                category=member.get("category", ""),
                city=member.get("city", ""),
                member_type=member.get("member_type", ""),
                tournament_club_name=member.get("club_name", ""),
                tournament_club_city=member.get("club_city", ""),
            )
            connection.execute(
                """
                UPDATE members
                SET category = ?, age_category = ?, rating_category = ?, prize_tags = ?
                WHERE id = ?
                """,
                (
                    category_payload["category"],
                    category_payload["age_category"],
                    category_payload["rating_category"],
                    category_payload["prize_tags"],
                    member["id"],
                ),
            )

    def _refresh_player_categories(self, connection: sqlite3.Connection) -> None:
        player_rows = connection.execute("SELECT * FROM players").fetchall()
        for player_row in player_rows:
            player = dict(player_row)
            category_payload = self.db._player_category_payload(
                connection,
                tournament_id=int(player["tournament_id"]),
                member_id=int(player.get("member_id") or 0) or None,
                birth_date=str(player.get("birth_date") or ""),
                rating=int(player.get("rating") or 0),
                national_rating=int(player.get("national_rating") or 0),
                international_rating=int(player.get("international_rating") or 0),
                category=str(player.get("category") or ""),
                sex=str(player.get("sex") or ""),
                club=str(player.get("club") or ""),
            )
            connection.execute(
                """
                UPDATE players
                SET category = ?, age_category = ?, rating_category = ?, prize_tags = ?
                WHERE id = ?
                """,
                (
                    category_payload["category"],
                    category_payload["age_category"],
                    category_payload["rating_category"],
                    category_payload["prize_tags"],
                    player["id"],
                ),
            )

    def _late_entry_starting_points(
        self,
        connection: sqlite3.Connection,
        tournament_id: int,
    ) -> float:
        settings = connection.execute(
            """
            SELECT late_entry_points
            FROM tournament_settings
            WHERE tournament_id = ?
            """,
            (tournament_id,),
        ).fetchone()
        if not settings or not float(settings["late_entry_points"] or 0):
            return 0.0
        closed_rounds = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM rounds
            WHERE tournament_id = ? AND status = 'closed'
            """,
            (tournament_id,),
        ).fetchone()
        return round(float(settings["late_entry_points"] or 0) * int(closed_rounds["total"] or 0), 2)

    def _migrate_to_v22(self, connection: sqlite3.Connection) -> None:
        member_columns = self.db._table_columns(connection, "members")
        if "lichess_username" not in member_columns:
            connection.execute("ALTER TABLE members ADD COLUMN lichess_username TEXT DEFAULT ''")
        if "chesscom_username" not in member_columns:
            connection.execute("ALTER TABLE members ADD COLUMN chesscom_username TEXT DEFAULT ''")
        if "online_blitz_rating" not in member_columns:
            connection.execute("ALTER TABLE members ADD COLUMN online_blitz_rating INTEGER DEFAULT 0")
        if "online_rapid_rating" not in member_columns:
            connection.execute("ALTER TABLE members ADD COLUMN online_rapid_rating INTEGER DEFAULT 0")

    def _migrate_to_v23(self, connection: sqlite3.Connection) -> None:
        self._ensure_arbitration_phase0_schema(connection)

    def _migrate_to_v24(self, connection: sqlite3.Connection) -> None:
        self._ensure_tiebreak_components_schema(connection)

    def _migrate_to_v25(self, connection: sqlite3.Connection) -> None:
        self._ensure_public_result_submission_schema(connection)

    def _migrate_to_v26(self, connection: sqlite3.Connection) -> None:
        self._ensure_team_lineup_schema(connection)

    def _migrate_to_v27(self, connection: sqlite3.Connection) -> None:
        self._ensure_sync_schema(connection)

    def _migrate_to_v28(self, connection: sqlite3.Connection) -> None:
        self._ensure_clock_events_schema(connection)

    def _migrate_to_v29(self, connection: sqlite3.Connection) -> None:
        """Adiciona team_rating_tolerance a tournament_settings.

        Os demais campos da policy (team_board_order_policy, team_reserve_policy,
        team_lineup_deadline, team_max_substitutions) já existem; só falta o
        threshold de tolerância de rating para a validação de ordem de força.
        """
        columns = self.db._table_columns(connection, "tournament_settings")
        if "team_rating_tolerance" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN team_rating_tolerance INTEGER NOT NULL DEFAULT 0"
            )

    def _ensure_arbitration_phase0_schema(self, connection: sqlite3.Connection) -> None:
        round_columns = self.db._table_columns(connection, "rounds")
        if "pairing_engine_version" not in round_columns:
            connection.execute(
                "ALTER TABLE rounds ADD COLUMN pairing_engine_version TEXT NOT NULL DEFAULT 'albericus-swiss-1'"
            )
        if "ruleset_version" not in round_columns:
            connection.execute(
                "ALTER TABLE rounds ADD COLUMN ruleset_version TEXT NOT NULL DEFAULT 'albericus-2026-phase0'"
            )

        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "pairing_system" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN pairing_system TEXT NOT NULL DEFAULT 'custom_authorized'"
            )
        if "acceleration_method" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN acceleration_method TEXT NOT NULL DEFAULT 'none'"
            )
        if "tiebreak_engine" not in settings_columns:
            # Torneios JÁ existentes mantém o motor próprio (classificação
            # histórica preservada); torneios novos recebem 'gacrux' via
            # _ensure_tournament_settings/default_tiebreak_engine().
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN tiebreak_engine TEXT NOT NULL DEFAULT 'albericus'"
            )

        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                tournament_id INTEGER,
                round_id INTEGER,
                entity_type TEXT NOT NULL DEFAULT '',
                entity_id INTEGER,
                action TEXT NOT NULL,
                actor TEXT DEFAULT '',
                role TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                before_hash TEXT DEFAULT '',
                after_hash TEXT DEFAULT '',
                before_json TEXT DEFAULT '',
                after_json TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS pairing_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER,
                round_number INTEGER NOT NULL,
                stage TEXT NOT NULL,
                pairing_system TEXT NOT NULL DEFAULT '',
                pairing_engine_version TEXT NOT NULL DEFAULT '',
                ruleset_version TEXT NOT NULL DEFAULT '',
                snapshot_json TEXT NOT NULL,
                snapshot_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS standings_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                standings_json TEXT NOT NULL,
                snapshot_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, round_id),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_audit_events_tournament
                ON audit_events(tournament_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_audit_events_entity
                ON audit_events(entity_type, entity_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_pairing_snapshots_round
                ON pairing_snapshots(tournament_id, round_number, stage);
            CREATE INDEX IF NOT EXISTS idx_standings_snapshots_round
                ON standings_snapshots(tournament_id, round_id);
            """
        )

    def _ensure_public_result_submission_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS public_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT NOT NULL UNIQUE,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                pairing_id INTEGER NOT NULL,
                board_number INTEGER NOT NULL DEFAULT 0,
                purpose TEXT NOT NULL DEFAULT 'result_submission',
                status TEXT NOT NULL DEFAULT 'active',
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                used_at TEXT DEFAULT '',
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (pairing_id) REFERENCES pairings(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS result_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                pairing_id INTEGER NOT NULL,
                token_id INTEGER,
                board_number INTEGER NOT NULL DEFAULT 0,
                submitted_result TEXT NOT NULL,
                submitter TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'submitted',
                submitted_at TEXT NOT NULL,
                reviewed_at TEXT DEFAULT '',
                reviewer TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (pairing_id) REFERENCES pairings(id) ON DELETE CASCADE,
                FOREIGN KEY (token_id) REFERENCES public_tokens(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_public_tokens_hash
                ON public_tokens(token_hash);
            CREATE INDEX IF NOT EXISTS idx_public_tokens_pairing
                ON public_tokens(tournament_id, round_id, pairing_id, status);
            CREATE INDEX IF NOT EXISTS idx_result_submissions_status
                ON result_submissions(tournament_id, status, submitted_at);
            CREATE INDEX IF NOT EXISTS idx_result_submissions_pairing
                ON result_submissions(pairing_id, status);
            """
        )

    def _ensure_team_lineup_schema(self, connection: sqlite3.Connection) -> None:
        settings_columns = self.db._table_columns(connection, "tournament_settings")
        additions = {
            "team_board_order_policy": "TEXT NOT NULL DEFAULT 'fixed'",
            "team_reserve_policy": "TEXT NOT NULL DEFAULT 'same_team'",
            "team_lineup_deadline": "TEXT DEFAULT ''",
            "team_max_substitutions": "INTEGER NOT NULL DEFAULT 0",
        }
        for column, definition in additions.items():
            if column not in settings_columns:
                connection.execute(f"ALTER TABLE tournament_settings ADD COLUMN {column} {definition}")

        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS team_lineups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                team_match_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'approved',
                submitted_at TEXT DEFAULT '',
                approved_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (round_id, team_match_id, team_id),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (team_match_id) REFERENCES team_matches(id) ON DELETE CASCADE,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS team_lineup_boards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lineup_id INTEGER NOT NULL,
                board_number INTEGER NOT NULL,
                player_id INTEGER,
                color TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'starter',
                created_at TEXT NOT NULL,
                UNIQUE (lineup_id, board_number),
                FOREIGN KEY (lineup_id) REFERENCES team_lineups(id) ON DELETE CASCADE,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS team_substitution_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                team_match_id INTEGER NOT NULL,
                team_board_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                board_number INTEGER NOT NULL,
                color TEXT NOT NULL,
                out_player_id INTEGER,
                in_player_id INTEGER NOT NULL,
                reason TEXT DEFAULT '',
                requires_correction INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (team_match_id) REFERENCES team_matches(id) ON DELETE CASCADE,
                FOREIGN KEY (team_board_id) REFERENCES team_boards(id) ON DELETE CASCADE,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                FOREIGN KEY (out_player_id) REFERENCES players(id) ON DELETE SET NULL,
                FOREIGN KEY (in_player_id) REFERENCES players(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_team_lineups_round
                ON team_lineups(tournament_id, round_id, team_id);
            CREATE INDEX IF NOT EXISTS idx_team_lineup_boards_lineup
                ON team_lineup_boards(lineup_id, board_number);
            CREATE INDEX IF NOT EXISTS idx_team_substitutions_round
                ON team_substitution_events(tournament_id, round_id, team_id);
            """
        )

    def _ensure_sync_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'assistant',
                status TEXT NOT NULL DEFAULT 'authorized',
                secret_hash TEXT DEFAULT '',
                last_seen_at TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sync_outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                device_id TEXT NOT NULL DEFAULT '',
                tournament_id INTEGER,
                round_id INTEGER,
                entity_type TEXT NOT NULL DEFAULT '',
                entity_id INTEGER,
                action TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                conflict_policy TEXT NOT NULL DEFAULT 'server_authoritative',
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT DEFAULT '',
                next_attempt_at TEXT DEFAULT '',
                synced_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_devices_status
                ON devices(status, role, name);
            CREATE INDEX IF NOT EXISTS idx_sync_outbox_status
                ON sync_outbox(status, next_attempt_at, created_at);
            CREATE INDEX IF NOT EXISTS idx_sync_outbox_tournament
                ON sync_outbox(tournament_id, status, created_at);
            """
        )

    def _ensure_clock_events_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS clock_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER,
                pairing_id INTEGER,
                board_number INTEGER NOT NULL DEFAULT 0,
                player_id INTEGER,
                device_id TEXT DEFAULT '',
                source TEXT NOT NULL DEFAULT 'manual',
                event_type TEXT NOT NULL,
                side TEXT DEFAULT '',
                seconds_remaining INTEGER,
                note TEXT DEFAULT '',
                payload_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'logged',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE SET NULL,
                FOREIGN KEY (pairing_id) REFERENCES pairings(id) ON DELETE SET NULL,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_clock_events_tournament
                ON clock_events(tournament_id, round_id, occurred_at);
            CREATE INDEX IF NOT EXISTS idx_clock_events_pairing
                ON clock_events(pairing_id, event_type, occurred_at);
            """
        )

    def _ensure_tiebreak_components_schema(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS tiebreak_components (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER,
                round_number INTEGER NOT NULL DEFAULT 0,
                player_id INTEGER NOT NULL,
                player_name TEXT NOT NULL DEFAULT '',
                criterion TEXT NOT NULL,
                value REAL,
                components_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, round_id, player_id, criterion),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (round_id) REFERENCES rounds(id) ON DELETE CASCADE,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_tiebreak_components_player
                ON tiebreak_components(tournament_id, player_id, criterion);
            CREATE INDEX IF NOT EXISTS idx_tiebreak_components_round
                ON tiebreak_components(tournament_id, round_id);
            """
        )

    def _migrate_to_v30(self, connection: sqlite3.Connection) -> None:
        columns = self.db._table_columns(connection, "library_items")
        if "cover_image" not in columns:
            connection.execute(
                "ALTER TABLE library_items ADD COLUMN cover_image TEXT NOT NULL DEFAULT ''"
            )

    def _migrate_to_v31(self, connection: sqlite3.Connection) -> None:
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS scheduled_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER,
                channel TEXT NOT NULL DEFAULT 'email',
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                audience_kind TEXT NOT NULL DEFAULT 'all_active',
                audience_value TEXT DEFAULT '',
                scheduled_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                result_summary TEXT DEFAULT '',
                error TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                sent_at TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_scheduled_messages_status
                ON scheduled_messages(status, scheduled_at);
            """
        )

    def _migrate_to_v32(self, connection: sqlite3.Connection) -> None:
        """LBX (Liga Brasileira de Xadrez) como fonte de rating oficial: número
        de registro próprio da LBX (ID_No) nos jogadores e árbitros, ao lado de
        fide_id/cbx_id. Aditivo e idempotente — bancos antigos só ganham a coluna
        que falta."""
        for table in ("players", "referees"):
            columns = self.db._table_columns(connection, table)
            if "lbx_id" not in columns:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN lbx_id TEXT DEFAULT ''"
                )

    def _migrate_to_v33(self, connection: sqlite3.Connection) -> None:
        """Congela o horario final das rodadas fechadas para o relogio arbitral."""
        columns = self.db._table_columns(connection, "rounds")
        if "closed_at" not in columns:
            connection.execute("ALTER TABLE rounds ADD COLUMN closed_at TEXT DEFAULT ''")
        connection.execute(
            """
            UPDATE rounds
            SET closed_at = created_at
            WHERE status = 'closed' AND (closed_at IS NULL OR closed_at = '')
            """
        )

    def _migrate_to_v34(self, connection: sqlite3.Connection) -> None:
        """Adiciona taxas locais por base para prestacao de contas de rating."""
        columns = self.db._table_columns(connection, "tournament_settings")
        for column in ("rating_fee_fide", "rating_fee_cbx", "rating_fee_lbx"):
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE tournament_settings ADD COLUMN {column} REAL NOT NULL DEFAULT 0.0"
                )

    def _migrate_to_v35(self, connection: sqlite3.Connection) -> None:
        """Sequência de desempates configurável por torneio (individual e equipes).

        Coluna vazia preserva a ordem histórica (pontos, Buchholz, Buchholz
        mediano, Sonneborn-Berger, vitórias), então bancos antigos não mudam de
        classificação.
        """
        columns = self.db._table_columns(connection, "tournament_settings")
        for column in ("tiebreak_sequence", "team_tiebreak_sequence"):
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE tournament_settings ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
                )

    def _migrate_to_v36(self, connection: sqlite3.Connection) -> None:
        """Relatório de variação de rating FIDE (Fase B) + fator K por jogador.

        Apenas adiciona a coluna opcional players.k_factor e cria a tabela de
        relatórios; não altera dados existentes nem classificações.
        """
        player_columns = self.db._table_columns(connection, "players")
        if "k_factor" not in player_columns:
            connection.execute("ALTER TABLE players ADD COLUMN k_factor INTEGER")
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS fide_rating_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                rating_type TEXT NOT NULL DEFAULT 'fide',
                ro INTEGER,
                k INTEGER,
                games_rated INTEGER,
                score REAL,
                we REAL,
                delta REAL,
                rc REAL,
                rp INTEGER,
                n_over_400 INTEGER,
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, rating_type, player_id),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_fide_rating_reports_lookup
                ON fide_rating_reports(tournament_id, rating_type);
            """
        )

    def _migrate_to_v37(self, connection: sqlite3.Connection) -> None:
        """Distribuição de prêmios (Fase C): tabela de prêmios + politica/imposto.

        Apenas adiciona colunas/ tabela novas; não altera classificações nem
        prêmios já calculados (não havia prêmios estruturados antes).
        """
        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "prize_policy" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN prize_policy TEXT NOT NULL DEFAULT 'best_only'"
            )
        if "prize_tax_percent" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN prize_tax_percent REAL NOT NULL DEFAULT 0.0"
            )
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS tournament_prizes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                kind TEXT NOT NULL DEFAULT 'overall',
                label TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT '',
                rank_from INTEGER NOT NULL DEFAULT 1,
                rank_to INTEGER NOT NULL DEFAULT 1,
                amount REAL NOT NULL DEFAULT 0,
                position INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_tournament_prizes_lookup
                ON tournament_prizes(tournament_id, position);
            """
        )

    def _migrate_to_v38(self, connection: sqlite3.Connection) -> None:
        """Layout configurável de listas (Fase F): tabela report_layouts.

        Tabela nova e opcional; sem ela, as listas usam as colunas padrão.
        """
        _executar_script(connection, 
            """
            CREATE TABLE IF NOT EXISTS report_layouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                report_key TEXT NOT NULL,
                columns_json TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE (tournament_id, report_key),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE
            );
            """
        )

    def _migrate_to_v39(self, connection: sqlite3.Connection) -> None:
        """Divisao de torneios (Fase I): vinculo opcional ao torneio de origem."""
        columns = self.db._table_columns(connection, "tournaments")
        if "parent_tournament_id" not in columns:
            connection.execute("ALTER TABLE tournaments ADD COLUMN parent_tournament_id INTEGER")

    def _migrate_to_v40(self, connection: sqlite3.Connection) -> None:
        """Grupos manuais do Scheveningen (Fase G+): players.scheveningen_group."""
        columns = self.db._table_columns(connection, "players")
        if "scheveningen_group" not in columns:
            connection.execute(
                "ALTER TABLE players ADD COLUMN scheveningen_group TEXT NOT NULL DEFAULT ''"
            )

    def _migrate_to_v41(self, connection: sqlite3.Connection) -> None:
        """Ponte Chess-Results (Fase J): tournament_settings.chess_results_url."""
        columns = self.db._table_columns(connection, "tournament_settings")
        if "chess_results_url" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN chess_results_url TEXT NOT NULL DEFAULT ''"
            )

    def _migrate_to_v42(self, connection: sqlite3.Connection) -> None:
        """Marca dedicada do Modo Livre: tournament_settings.free_mode.

        Antes o Modo Livre era inferido do perfil 'free', que é o default de
        qualquer torneio -- então todo evento comum/legado disparava as
        ferramentas do Modo Livre. A marca passa a ser gravada só pelo fluxo
        'Torneio | Modo Livre'; torneios existentes nascem com 0 (Modo Oficial).
        """
        self._ensure_free_mode_schema(connection)

    def _ensure_free_mode_schema(self, connection: sqlite3.Connection) -> None:
        columns = self.db._table_columns(connection, "tournament_settings")
        if "free_mode" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN free_mode INTEGER NOT NULL DEFAULT 0"
            )

    def _migrate_to_v43(self, connection: sqlite3.Connection) -> None:
        """Diplomas reformulados: estilo/marca d'água em certificate_templates.

        Adiciona preset visual, modo (gerado/imagem), paleta, toggles de selo e
        marca d'água, tipo/peça/imagem/opacidade da marca d'água, medalha por
        colocação e layout de campos. Modelos existentes herdam o preset
        'classic' e os padrões -- nenhum perde o que tinha.
        """
        self._ensure_certificate_style_schema(connection)

    def _ensure_certificate_style_schema(self, connection: sqlite3.Connection) -> None:
        columns = self.db._table_columns(connection, "certificate_templates")
        additions = {
            "style_preset": "TEXT NOT NULL DEFAULT 'classic'",
            "template_kind": "TEXT NOT NULL DEFAULT 'generated'",
            "palette_key": "TEXT NOT NULL DEFAULT ''",
            "seal_enabled": "INTEGER NOT NULL DEFAULT 1",
            "watermark_enabled": "INTEGER NOT NULL DEFAULT 1",
            "watermark_kind": "TEXT NOT NULL DEFAULT ''",
            "watermark_piece": "TEXT NOT NULL DEFAULT ''",
            "watermark_image_path": "TEXT DEFAULT ''",
            "watermark_opacity": "REAL NOT NULL DEFAULT 0.08",
            "medal_by_placement": "INTEGER NOT NULL DEFAULT 1",
            "field_layout_json": "TEXT NOT NULL DEFAULT ''",
        }
        for column, definition in additions.items():
            if column not in columns:
                connection.execute(f"ALTER TABLE certificate_templates ADD COLUMN {column} {definition}")

    def _migrate_to_v44(self, connection: sqlite3.Connection) -> None:
        """Largura das colunas das tabelas de tela, por usuário (B-1 / P2-9).

        Tabela nova em vez de chave em ``app_settings`` por dois motivos: o
        conjunto de tabelas é aberto (não cabe numa lista fixa de chaves
        permitidas) e a preferência é **de quem usa**, não do aplicativo — dois
        operadores no mesmo computador têm larguras diferentes.

        Sem chave estrangeira para ``users`` de propósito: ``user_id = 0`` é o
        operador padrão (o app roda sem login em algumas rotinas e nos testes),
        e esse id não existe na tabela de usuários. Preferência de largura não
        vale uma restrição que impediria o app de guardar o que o usuário fez.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS ui_column_layouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                table_key TEXT NOT NULL,
                widths_json TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE (user_id, table_key)
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_ui_column_layouts_user
                ON ui_column_layouts(user_id, table_key)
            """
        )

    def _migrate_to_v45(self, connection: sqlite3.Connection) -> None:
        """Modo estrito do motor de desempate: tournament_settings.tiebreak_strict.

        TBK-02. Nasce DESLIGADO, inclusive nos torneios existentes: ligado, uma
        falha do Gacrux passa a barrar a classificação em vez de degradar para o
        motor próprio, e essa e uma decisão do árbitro do torneio — não um padrão
        que uma migração deva impor a bases que já rodavam sem ele.
        """
        columns = self.db._table_columns(connection, "tournament_settings")
        if "tiebreak_strict" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN tiebreak_strict INTEGER NOT NULL DEFAULT 0"
            )

    def _migrate_to_v46(self, connection: sqlite3.Connection) -> None:
        """Correção em rodada fechada: desbloqueio pontual + retratos superados.

        ARB-01. Duas tabelas novas, nenhuma coluna alterada:

        - `correction_unlocks`: permissão POR RODADA, com justificativa e
          expiração, no lugar de deixar `allow_dangerous_changes` ligado no
          torneio inteiro. O interruptor global continua funcionando — não se
          tira um caminho que torneios em andamento já usam.
        - `standings_snapshot_history`: o `standings_snapshots` faz upsert por
          (torneio, rodada), então reconciliar depois de uma correção apagaria a
          prova documental. O retrato antigo vem para ca antes de ser reescrito.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS correction_unlocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT '',
                granted_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS standings_snapshot_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                standings_json TEXT NOT NULL,
                snapshot_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                superseded_at TEXT NOT NULL,
                superseded_reason TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_correction_unlocks_round
                ON correction_unlocks(tournament_id, round_id, expires_at)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_snapshot_history_round
                ON standings_snapshot_history(tournament_id, round_number, superseded_at)
            """
        )
    def _migrate_to_v47(self, connection: sqlite3.Connection) -> None:
        """Mesa adiada (ARB-02): a pendência esperada deixa de parecer esquecimento.

        Duas colunas em `pairings`, nenhuma tabela nova. `postponed` marca a mesa
        que o árbitro adiou; `postponed_note` guarda o combinado ("sabado 14h",
        "aguardando decisao de apelacao"). Antes disso, uma partida adiada e uma
        partida que ninguém lançou eram a MESMA linha em branco no painel — e a
        rodada travava nas duas do mesmo jeito, sem dizer qual era qual.

        Bases antigas ganham as colunas com o padrão "nao adiada", que é o que
        elas sempre foram.
        """
        columns = self.db._table_columns(connection, "pairings")
        if "postponed" not in columns:
            connection.execute(
                "ALTER TABLE pairings ADD COLUMN postponed INTEGER NOT NULL DEFAULT 0"
            )
        if "postponed_note" not in columns:
            connection.execute(
                "ALTER TABLE pairings ADD COLUMN postponed_note TEXT NOT NULL DEFAULT ''"
            )
    def _migrate_to_v48(self, connection: sqlite3.Connection) -> None:
        """Política de bye solicitado (ARB-04): limite e última rodada.

        Duas colunas em `tournament_settings`, ambas com padrão `0` = SEM LIMITE,
        que é exatamente o que os torneios existentes sempre tiveram. Quem quiser
        o regulamento ("no maximo 2 byes, e nenhum na ultima rodada") configura.

        Não mexe em `disable_bye`: aquela flag e do bye ALOCADO (o PAB de quem
        sobra num número ímpar), e um bye solicitado e o jogador avisando que
        faltaria. Juntar as duas quebraria o torneio que exige número par de
        presentes mas aceita ausência avisada.
        """
        columns = self.db._table_columns(connection, "tournament_settings")
        if "max_requested_byes" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN max_requested_byes INTEGER NOT NULL DEFAULT 0"
            )
        if "last_requested_bye_round" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN last_requested_bye_round INTEGER NOT NULL DEFAULT 0"
            )
    def _migrate_to_v49(self, connection: sqlite3.Connection) -> None:
        """Histórico de participação por rodada (ARB-05).

        `players.player_status` guarda o estado de AGORA e apaga o anterior:
        `withdrawn` e `absent` davam no mesmo (`active = 0`) e não sobrava rastro
        de "saiu na rodada 3, voltou na 5" — nem para a ata, nem para explicar
        por que um jogador some do pareamento no meio do evento.

        A tabela e append-only e o campo do jogador CONTINUA existindo: ele é o
        estado corrente, que o pareamento já lê. Torneio antigo começa sem
        histórico, e e o que ele de fato tem — inventar eventos retroativos seria
        escrever uma ata que ninguém assinou.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS player_status_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_player_status_events
                ON player_status_events(tournament_id, player_id, round_number)
            """
        )
    def _migrate_to_v50(self, connection: sqlite3.Connection) -> None:
        """Registro disciplinar de incidentes (ARB-03).

        Não existia módulo nenhum: celular (11.3.2), lance ilegal (7.5), atraso
        (6.7) e conduta (12.x) eram anotados no PAPEL, na tabela do manual
        operacional. `point_adjustments` existia, mas sem catálogo de infrações e
        sem vínculo com o jogador reincidente — uma dedução era um número com
        texto livre ao lado.

        Os vínculos (`adjustment_id`, `clock_event_id`, `pairing_id`) são
        OPCIONAIS de propósito: advertência não mexe em ponto nem em mesa, e
        exigir os três transformaria o registro de uma conversa em burocracia
        que ninguém preenche no meio da rodada.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL DEFAULT 0,
                board_number INTEGER NOT NULL DEFAULT 0,
                pairing_id INTEGER,
                player_id INTEGER,
                infraction TEXT NOT NULL,
                decision TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                adjustment_id INTEGER,
                clock_event_id INTEGER,
                actor TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_incidents_tournament
                ON incidents(tournament_id, round_number, id)
            """
        )

    def _migrate_to_v51(self, connection: sqlite3.Connection) -> None:
        """Calendário de rodízio persistido e returno (PAR-01).

        O todos-contra-todos recalculava o círculo a cada rodada a partir da
        lista de ATIVOS ordenada por rating: desativar um jogador — ou corrigir
        um rating — no meio do evento embaralhava os confrontos futuros de todos
        os OUTROS, e ninguém via. Os números de rodízio passam a ser atribuídos
        uma vez e guardados; a tabela de Berger sai deles.

        Torneio antigo em andamento começa sem números: eles são atribuídos na
        próxima geração de rodada, pela ordem inicial. Isso mantém o calendário
        DAQUI PARA A FRENTE estável, que é o que da para prometer — o que já foi
        jogado ficou como ficou.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS round_robin_numbers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                number INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, player_id),
                UNIQUE (tournament_id, number)
            )
            """
        )
        columns = self.db._table_columns(connection, "tournament_settings")
        if "round_robin_double" not in columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN round_robin_double INTEGER NOT NULL DEFAULT 0"
            )

    def _migrate_to_v52(self, connection: sqlite3.Connection) -> None:
        """Mata-mata com avanço registrado e escala do Scheveningen (PAR-03).

        No mata-mata, empate/dupla ausencia/mesa em branco promoviam o melhor
        número inicial EM SILÊNCIO — não havia onde registrar que houve um blitz
        de desempate, um armagedom ou uma decisão arbitral. A tabela nova e o
        lugar disso, e a chave passa a explicar cada avanço.

        No Scheveningen, a escala era recalculada a cada rodada a partir da lista
        de ativos: uma desistência deslocava os confrontos que ainda faltavam. O
        número dentro do grupo passa a morar no jogador, ao lado do grupo que já
        morava lá.

        Torneio antigo começa sem escala (número 0) e sem avanço registrado, que
        é o que ele de fato tem: a escala e montada na próxima geração de rodada,
        e nenhum avanço passado e inventado.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS knockout_advancements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                pairing_id INTEGER NOT NULL,
                player_id INTEGER NOT NULL,
                criterion TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, pairing_id)
            )
            """
        )
        columns = self.db._table_columns(connection, "players")
        if "scheveningen_number" not in columns:
            connection.execute(
                "ALTER TABLE players ADD COLUMN scheveningen_number INTEGER NOT NULL DEFAULT 0"
            )
        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "knockout_third_place" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN knockout_third_place INTEGER NOT NULL DEFAULT 0"
            )

    def _migrate_to_v53(self, connection: sqlite3.Connection) -> None:
        """Rating por ritmo, partidas já ratadas e regulamento editável (FED-07).

        O jogador do torneio tinha UM rating, enquanto o snapshot da lista
        oficial já guardava standard, rápido e blitz: um torneio de rápidas
        calculava a variação contra a lista de standard e ninguém via.

        `games_played` e o número que faltava para a regra do jogador novo
        (K = 40 até 30 partidas) disparar alguma vez. Começa em `0`, que aqui
        significa DESCONHECIDO — não estreante: tratar o plantel inteiro como
        estreante daria K = 40 a todo mundo, que é pior do que não aplicar.

        No torneio, `rating_speed` guarda o ritmo declarado (vazio = deduzir do
        campo de ritmo de jogo) e `rating_regulation` guarda, em JSON por base,
        os ajustes do regulamento — e assim o regulamento da CBX, que não esta
        publicado em lugar que o programa consiga ler, e preenchido pelo árbitro
        em vez de inventado pelo código.
        """
        player_columns = self.db._table_columns(connection, "players")
        for column in ("rapid_rating", "blitz_rating", "games_played"):
            if column not in player_columns:
                connection.execute(
                    f"ALTER TABLE players ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0"
                )

        settings_columns = self.db._table_columns(connection, "tournament_settings")
        for column in ("rating_speed", "rating_regulation"):
            if column not in settings_columns:
                connection.execute(
                    f"ALTER TABLE tournament_settings ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
                )

    def _migrate_to_v54(self, connection: sqlite3.Connection) -> None:
        """Categorias configuráveis por torneio (ORG-01).

        As faixas eram constantes no código — Sub-08 a Sub-20, S50+/S65+ e
        cortes de 1400/1800/2200. Um edital com Sub-07/09/11/13, Veterano 60+ ou
        cortes de 1600/2000 não tinha onde caber, e "Feminino" era tag de prêmio
        e não categoria, então não existia classificação feminina.

        Torneio antigo começa SEM linha nenhuma, e isso é proposital: o motor
        trata "nenhuma categoria cadastrada" como "use o conjunto padrao", que
        reproduz exatamente as faixas de antes. Semear as treze linhas em cada
        torneio existente encheria o banco de dado que ninguém pediu e faria a
        tela de configuração parecer que o árbitro escolheu aquilo.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tournament_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'open',
                min_value INTEGER NOT NULL DEFAULT 0,
                max_value INTEGER NOT NULL DEFAULT 0,
                sex TEXT NOT NULL DEFAULT '',
                tag TEXT NOT NULL DEFAULT '',
                reference_date TEXT NOT NULL DEFAULT '',
                awards INTEGER NOT NULL DEFAULT 1,
                position INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                UNIQUE (tournament_id, name),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE
            )
            """
        )
        player_columns = self.db._table_columns(connection, "players")
        if "categories" not in player_columns:
            connection.execute("ALTER TABLE players ADD COLUMN categories TEXT DEFAULT ''")

        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "category_reference_date" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN category_reference_date TEXT NOT NULL DEFAULT ''"
            )

    def _migrate_to_v55(self, connection: sqlite3.Connection) -> None:
        """Premiação por edital e agenda estruturada (ORG-02 e ORG-03).

        No prêmio: `cumulative` e a política POR PRÊMIO — quase todo edital soma
        o prêmio Feminino ao geral, e até aqui a política era só do torneio
        inteiro. `currency` estava previsto na spec E4 e nunca existiu.

        No torneio: `prize_tie_split` escolhe como o bolo e repartido entre
        EMPATADOS. Atenção ao `hort` antigo — ele vivia em `prize_policy` e
        combinava geral com categoria, o que **não e** o Sistema Hort. O Hort de
        verdade reparte entre empatados (50% do prêmio da própria posição no
        desempate + 50% do bolo por igual), e e para ca que ele veio. Torneio
        que estava em `prize_policy = 'hort'` passa a `best_only` com
        `prize_tie_split = 'hort'`: e a leitura mais fiel da intenção de quem
        escolheu "Sistema Hort" — e agora ele de fato o e.

        Na agenda: local, ritmo e dia de descanso por rodada. Dia de descanso e
        LINHA da agenda; sem ele a data seguinte parece rodada atrasada.
        """
        prize_columns = self.db._table_columns(connection, "tournament_prizes")
        if "cumulative" not in prize_columns:
            connection.execute(
                "ALTER TABLE tournament_prizes ADD COLUMN cumulative INTEGER NOT NULL DEFAULT 0"
            )
        if "currency" not in prize_columns:
            connection.execute(
                "ALTER TABLE tournament_prizes ADD COLUMN currency TEXT NOT NULL DEFAULT ''"
            )

        schedule_columns = self.db._table_columns(connection, "round_schedule")
        for column, tipo in (
            ("venue", "TEXT NOT NULL DEFAULT ''"),
            ("time_control", "TEXT NOT NULL DEFAULT ''"),
            ("rest_day", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if column not in schedule_columns:
                connection.execute(f"ALTER TABLE round_schedule ADD COLUMN {column} {tipo}")

        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "prize_tie_split" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN prize_tie_split TEXT NOT NULL DEFAULT 'equal'"
            )
        if "prize_exclude_withdrawn" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN prize_exclude_withdrawn INTEGER NOT NULL DEFAULT 0"
            )
        if "late_tolerance_minutes" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings "
                "ADD COLUMN late_tolerance_minutes INTEGER NOT NULL DEFAULT 0"
            )

        # O "hort" antigo não era o Sistema Hort; mudar de lugar preserva a
        # intenção de quem o escolheu. A checagem da coluna não é paranoia: o
        # `_ensure_current_schema` roda esta função sobre bases sintéticas de
        # versões antigas, onde `prize_policy` (v37) ainda não existe.
        if "prize_policy" in self.db._table_columns(connection, "tournament_settings"):
            connection.execute(
                "UPDATE tournament_settings SET prize_tie_split = 'hort', prize_policy = 'best_only' "
                "WHERE prize_policy = 'hort'"
            )

    def _migrate_to_v56(self, connection: sqlite3.Connection) -> None:
        """Correção atômica e retrato só com dados até a rodada (RGS-10).

        Nos retratos: `reconcile_pending` e a marca que a correção grava na
        mesma transação do resultado; o trabalhador em segundo plano regrava o
        retrato e baixa a marca. `reconcile_reason` guarda o motivo que vai
        para o histórico e `reconcile_generation` sobe a cada marca, para o
        trabalhador não baixar uma pendência que chegou enquanto ele calculava.

        No jogador: `entry_round`, a primeira rodada que ele podia jogar. O
        banco antigo não sabe disso; a melhor leitura e "a seguinte a última
        rodada criada ANTES da inscrição". O relógio tem resolução de segundos,
        e por isso a comparação e estrita: inscrição no mesmo segundo da
        rodada conta como anterior a ela — na duvida o jogador entra no
        retrato, que era o comportamento de antes.
        """
        snapshot_columns = self.db._table_columns(connection, "standings_snapshots")
        for column, definition in (
            ("reconcile_pending", "INTEGER NOT NULL DEFAULT 0"),
            ("reconcile_reason", "TEXT NOT NULL DEFAULT ''"),
            ("reconcile_generation", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if column not in snapshot_columns:
                connection.execute(
                    f"ALTER TABLE standings_snapshots ADD COLUMN {column} {definition}"
                )

        player_columns = self.db._table_columns(connection, "players")
        if "entry_round" not in player_columns:
            connection.execute(
                "ALTER TABLE players ADD COLUMN entry_round INTEGER NOT NULL DEFAULT 0"
            )
            # Base sintética antiga sem as datas: fica 0 (desconhecida = entra).
            if "created_at" not in player_columns or "created_at" not in self.db._table_columns(
                connection, "rounds"
            ):
                return
            connection.execute(
                """
                UPDATE players
                SET entry_round = 1 + (
                    SELECT COALESCE(MAX(r.number), 0)
                    FROM rounds r
                    WHERE r.tournament_id = players.tournament_id
                      AND r.created_at < players.created_at
                )
                """
            )

    def _migrate_to_v57(self, connection: sqlite3.Connection) -> None:
        """Cor inicial gravada no torneio (RGS-14).

        Torneio sem rodada recebe o sorteio agora — e o que aconteceria se ele
        nascesse hoje. Torneio que já tem rodada fica com a coluna vazia: a cor
        já aconteceu na R1 e e lida dela (`pairing/initial_color.py`); sortear
        aqui poderia contradizer o que é no tabuleiro.
        """
        settings_columns = self.db._table_columns(connection, "tournament_settings")
        if "initial_color" not in settings_columns:
            connection.execute(
                "ALTER TABLE tournament_settings ADD COLUMN initial_color TEXT NOT NULL DEFAULT ''"
            )
        sem_cor = connection.execute(
            """
            SELECT s.tournament_id
            FROM tournament_settings s
            WHERE COALESCE(s.initial_color, '') = ''
              AND NOT EXISTS (SELECT 1 FROM rounds r WHERE r.tournament_id = s.tournament_id)
            """
        ).fetchall()
        for linha in sem_cor:
            connection.execute(
                "UPDATE tournament_settings SET initial_color = ? WHERE tournament_id = ?",
                (draw_initial_color(), int(linha[0])),
            )

    def _migrate_to_v58(self, connection: sqlite3.Connection) -> None:
        """TPN gravado da equipe e rodada de entrada (EQ-01, E6; RGS-30).

        `pairing_number` (TPN) e `seed_rating` são atribuídos na geração da R1
        e não mudam mais. Torneio em andamento: o TPN sai da ORDEM DA R1 JÁ
        GERADA (`tpn_from_first_round`), sem recalcular — o rating de hoje pode
        não ser o daquela rodada. A semente usada fica vazia (não se sabe qual
        era); quem precisa dela cai na conta de sempre (`team_seed`).

        `entry_round` da equipe: a mesma leitura do jogador na v56 — a
        seguinte a última rodada criada ANTES da inscrição.
        """
        team_columns = self.db._table_columns(connection, "teams")
        for column, definition in (
            ("pairing_number", "INTEGER"),
            ("seed_rating", "INTEGER"),
        ):
            if column not in team_columns:
                connection.execute(f"ALTER TABLE teams ADD COLUMN {column} {definition}")
        if "entry_round" not in team_columns:
            connection.execute(
                "ALTER TABLE teams ADD COLUMN entry_round INTEGER NOT NULL DEFAULT 0"
            )
            if "created_at" in team_columns:
                connection.execute(
                    """
                    UPDATE teams
                    SET entry_round = 1 + (
                        SELECT COALESCE(MAX(r.number), 0)
                        FROM rounds r
                        WHERE r.tournament_id = teams.tournament_id
                          AND r.created_at < teams.created_at
                    )
                    """
                )
        self._fill_team_pairing_numbers_from_r1(connection)

    def _fill_team_pairing_numbers_from_r1(self, connection: sqlite3.Connection) -> None:
        """TPN de quem ja jogou a R1, lido dela. So mexe em torneio SEM nenhum TPN."""
        from src.services.pairing.team_swiss import tpn_from_first_round

        if not self.db._table_columns(connection, "team_matches"):
            return
        # Base sintética antiga pode não ter a coluna do método: e o Suíço.
        metodo = (
            "COALESCE(s.team_pairing_method, 'swiss')"
            if "team_pairing_method" in self.db._table_columns(connection, "tournament_settings")
            else "'swiss'"
        )
        rodadas = connection.execute(
            f"""
            SELECT r.id, r.tournament_id,
                   {metodo} AS method
            FROM rounds r
            LEFT JOIN tournament_settings s ON s.tournament_id = r.tournament_id
            WHERE r.number = 1
              AND EXISTS (SELECT 1 FROM team_matches tm WHERE tm.round_id = r.id)
              AND NOT EXISTS (
                  SELECT 1 FROM teams t
                  WHERE t.tournament_id = r.tournament_id AND t.pairing_number IS NOT NULL
              )
            """
        ).fetchall()
        for round_id, tournament_id, method in rodadas:
            matches = [
                {
                    "match_number": row[0],
                    "white_team_id": row[1],
                    "black_team_id": row[2],
                    "is_bye": row[3],
                    "result": row[4],
                }
                for row in connection.execute(
                    """
                    SELECT match_number, white_team_id, black_team_id, is_bye, result
                    FROM team_matches WHERE round_id = ?
                    """,
                    (int(round_id),),
                ).fetchall()
            ]
            for team_id, number in tpn_from_first_round(matches, str(method)).items():
                connection.execute(
                    "UPDATE teams SET pairing_number = ? WHERE id = ? AND tournament_id = ?",
                    (int(number), int(team_id), int(tournament_id)),
                )

    def _migrate_to_v59(self, connection: sqlite3.Connection) -> None:
        """Textos semeados com acento: níveis e modelos de certificado.

        As sementes (`DEFAULT_LEARNING_LEVELS`, `DEFAULT_CERTIFICATE_TEMPLATES`
        e a assinatura da galeria) eram gravadas sem acento e chegam a tela e
        ao certificado impresso. O padrão antigo não fica guardado em lugar
        nenhum: ele é o novo dobrado para ASCII (`to_ascii`). Cada campo só e
        trocado se o valor gravado e EXATAMENTE esse padrão antigo; o que o
        usuário editou fica como esta. Repetir não muda nada.

        Referencias: nível e modelo são ligados por id (membro, turma, aula,
        emissão), e o nome só aparece copiado em `certificate_issuances.
        template_name` — que acompanha o modelo quando ainda é o nome antigo.
        Caminho de imagem de fundo não muda.
        """
        from src.services.certificates.gallery import build_gallery, model_to_template

        niveis = [{"name": nome, "description": descricao} for nome, descricao in DEFAULT_LEARNING_LEVELS]
        modelos = [*DEFAULT_CERTIFICATE_TEMPLATES, *(model_to_template(m) for m in build_gallery(50))]
        for padrao in niveis:
            self._acentuar_semeado(connection, "learning_levels", padrao)
        for padrao in modelos:
            self._acentuar_semeado(connection, "certificate_templates", padrao)

    def _migrate_to_v60(self, connection: sqlite3.Connection) -> None:
        """Sexo no cadastro de membro (RG2-47).

        A inscrição a partir do cadastro (e o Modo Livre, que inscreve turmas
        inteiras) criava o jogador sem sexo, e a categoria Feminino saía vazia.
        Banco antigo ganha a coluna vazia: nada muda na classificação até
        alguém preencher.
        """
        if "sex" not in self.db._table_columns(connection, "members"):
            connection.execute("ALTER TABLE members ADD COLUMN sex TEXT NOT NULL DEFAULT ''")

    def _migrate_to_v61(self, connection: sqlite3.Connection) -> None:
        """A sincronização com dispositivos sai inteira (RG2-38, D5).

        Cada evento de auditoria gravava uma linha em ``sync_outbox`` — 416
        pendentes no banco real, com a sincronização desligada. Saem as duas
        tabelas (os índices vão com elas) e as chaves de configuração. Os
        eventos ``sync_*``/``device_*`` já gravados em ``audit_events`` ficam:
        são história.
        """
        connection.execute("DROP TABLE IF EXISTS sync_outbox")
        connection.execute("DROP TABLE IF EXISTS devices")
        connection.execute(
            "DELETE FROM app_settings WHERE key IN ('local_device_id', 'sync_enabled', 'sync_server_url')"
        )

    def _migrate_to_v62(self, connection: sqlite3.Connection) -> None:
        """Categoria "aceita quem está abaixo" (RG2-18, D2).

        Banco antigo ganha a coluna desligada: cada jogador continua com as
        mesmas categorias até o árbitro ligar a opção no edital.
        """
        if "accepts_below" not in self.db._table_columns(connection, "tournament_categories"):
            connection.execute(
                "ALTER TABLE tournament_categories ADD COLUMN accepts_below INTEGER NOT NULL DEFAULT 0"
            )

    def _migrate_to_v63(self, connection: sqlite3.Connection) -> None:
        """Um envio pendente por mesa (RG2-40).

        Antes do índice ``UNIQUE(pairing_id) WHERE status = 'submitted'``, dois
        celulares podiam deixar dois pendentes da mesma mesa. Fica o mais antigo
        (o primeiro que chegou); os outros viram "rejected", com o motivo, e
        continuam no histórico. O índice é criado depois, por ``_create_indexes``.
        """
        if "result_submissions" not in {
            str(row[0]) for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }:
            return
        connection.execute(
            """
            UPDATE result_submissions
            SET status = 'rejected',
                reviewer = 'sistema',
                reviewed_at = ?,
                reason = 'Envio duplicado da mesma mesa: ficou o primeiro (RG2-40).'
            WHERE status = 'submitted'
              AND id NOT IN (
                  SELECT MIN(id) FROM result_submissions
                  WHERE status = 'submitted'
                  GROUP BY pairing_id
              )
            """,
            (self.db.now(),),
        )

    def _migrate_to_v64(self, connection: sqlite3.Connection) -> None:
        """Quem já recebeu cada mensagem agendada, gravado na hora da entrega.

        ``communication_logs`` não serve: não guarda de qual agendamento veio.
        """
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scheduled_message_deliveries (
                message_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                sent_at TEXT NOT NULL,
                PRIMARY KEY (message_id, member_id),
                FOREIGN KEY (message_id) REFERENCES scheduled_messages(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
            )
            """
        )

    def _acentuar_semeado(
        self, connection: sqlite3.Connection, tabela: str, padrao: dict[str, Any]
    ) -> None:
        """Troca, na linha semeada de `padrao`, cada texto que ainda e o antigo."""
        from src.services.text_ascii import to_ascii

        colunas = self.db._table_columns(connection, tabela)
        campos = [
            campo
            for campo, valor in padrao.items()
            if campo in colunas and isinstance(valor, str) and to_ascii(valor) != valor
        ]
        nome = str(padrao["name"])
        if not campos:
            return
        linhas = connection.execute(
            f"SELECT id, {', '.join(campos)} FROM {tabela} WHERE name IN (?, ?)",
            (nome, to_ascii(nome)),
        ).fetchall()
        # Nome acentuado já tomado (o usuário criou "Básico" à mão ao lado do
        # "Basico" semeado): o semeado fica com o nome antigo — trocar violaria
        # o UNIQUE, e apagar um dos dois não é decisão de migração.
        nome_ja_tomado = "name" in campos and any(
            tuple(linha)[1 + campos.index("name")] == nome for linha in linhas
        )
        for linha in linhas:
            linha_id = int(linha[0])
            atual = dict(zip(campos, tuple(linha)[1:]))
            novos = {
                campo: str(padrao[campo])
                for campo in campos
                if atual[campo] == to_ascii(str(padrao[campo]))
            }
            if "name" in novos and nome_ja_tomado:
                del novos["name"]
            if not novos:
                continue
            atribuicoes = ", ".join(f"{campo} = ?" for campo in novos)
            connection.execute(
                f"UPDATE {tabela} SET {atribuicoes} WHERE id = ?", (*novos.values(), linha_id)
            )
            if (
                tabela == "certificate_templates"
                and "name" in novos
                and "template_name" in self.db._table_columns(connection, "certificate_issuances")
            ):
                connection.execute(
                    """
                    UPDATE certificate_issuances SET template_name = ?
                    WHERE template_id = ? AND template_name = ?
                    """,
                    (nome, linha_id, atual["name"]),
                )
