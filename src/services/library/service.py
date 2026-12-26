"""Acervo, apostilas e histórico de envio da biblioteca pedagógica."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from src.core.database import Database
from src.services.chess_validation import ChessValidationService
from src.services.constants import AppError
from src.services.library.diagram import is_pgn
from src.services.library.html import collection_page, item_page
from src.services.library.pgn_items import items_from_pgn
from src.services.permissions import requires
from src.services.transactions import atomic

# Item enviado à turma há menos de um semestre conta como repetido.
REPETITION_DAYS = 183

_FILTERS = {
    "phase": "phase = ?",
    "theme": "theme = ?",
    "level": "level = ?",
    "item_type": "item_type = ?",
}


class LibraryService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ---- Acervo ----------------------------------------------------------- #

    @requires("education_write")
    def save_item(self, data: dict[str, Any], item_id: int | None = None) -> int:
        _validate_position(str(data.get("fen_pgn", "")).strip())
        now = self.db.now()
        payload = {
            "title": data.get("title", "").strip(),
            "item_type": data.get("item_type", "exercise"),
            "phase": data.get("phase", "general"),
            "theme": data.get("theme", ""),
            "level": data.get("level", ""),
            "fen_pgn": data.get("fen_pgn", ""),
            "content": data.get("content", ""),
            "solution": data.get("solution", ""),
            "tags": data.get("tags", ""),
            "author": data.get("author", ""),
            "cover_image": data.get("cover_image", "").strip(),
            "updated_at": now,
        }
        with self.db.connect() as conn:
            if item_id:
                cols = ", ".join(f"{column}=?" for column in payload)
                conn.execute(f"UPDATE library_items SET {cols} WHERE id=?", (*payload.values(), item_id))
                return item_id
            payload["created_at"] = now
            cols = ", ".join(payload)
            marks = ", ".join("?" for _ in payload)
            cursor = conn.execute(f"INSERT INTO library_items ({cols}) VALUES ({marks})", tuple(payload.values()))
            return int(cursor.lastrowid or 0)

    def list_items(
        self, phase: str = "", theme: str = "", level: str = "", item_type: str = "", search: str = ""
    ) -> list[dict[str, Any]]:
        wanted = {"phase": phase, "theme": theme, "level": level, "item_type": item_type}
        conditions = [_FILTERS[field] for field, value in wanted.items() if value]
        params = [value for value in wanted.values() if value]
        if search:
            conditions.append("(title LIKE ? OR tags LIKE ?)")
            params += [f"%{search}%"] * 2
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db._fetch_all(f"SELECT * FROM library_items {where} ORDER BY title ASC", tuple(params))

    @requires("education_write")
    def delete_item(self, item_id: int) -> None:
        with self.db.connect() as conn:
            conn.execute("DELETE FROM library_items WHERE id = ?", (item_id,))

    def export_to_html(self, item_id: int, export_dir: Path) -> Path:
        item = self.db._get_by_id("library_items", item_id)
        if not item:
            raise AppError("Item não encontrado.")
        file_path = export_dir / f"{_file_stem(item['title'])}_{item_id}.html"
        file_path.write_text(item_page(item), encoding="utf-8")
        return file_path

    @requires("education_write")
    @atomic
    def import_pgn(self, pgn_content: str) -> int:
        """Guarda no acervo as posições do PGN; tudo ou nada. Devolve quantas entraram."""
        return sum(1 for item in items_from_pgn(pgn_content) if self.save_item(item))

    # ---- Apostilas -------------------------------------------------------- #

    def list_collections(self) -> list[dict[str, Any]]:
        return self.db._fetch_all(
            "SELECT id, name, description, created_at, updated_at FROM library_collections ORDER BY id DESC"
        )

    def get_collection(self, collection_id: int) -> dict[str, Any] | None:
        collection = self.db._get_by_id("library_collections", collection_id)
        if not collection:
            return None
        return {**collection, "items": [item["id"] for item in self._collection_items(collection_id)]}

    def _collection_items(self, collection_id: int) -> list[dict[str, Any]]:
        return self.db._fetch_all(
            """
            SELECT i.* FROM library_collection_items ci
            JOIN library_items i ON i.id = ci.item_id
            WHERE ci.collection_id = ? ORDER BY ci.display_order
            """,
            (collection_id,),
        )

    @requires("education_write")
    def save_collection(self, payload: dict[str, Any], collection_id: int | None = None) -> None:
        now = self.db.now()
        with self.db.connect() as conn:
            if collection_id:
                conn.execute(
                    "UPDATE library_collections SET name=?, description=?, updated_at=? WHERE id=?",
                    (payload["name"], payload.get("description", ""), now, collection_id),
                )
            else:
                cursor = conn.execute(
                    "INSERT INTO library_collections (name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (payload["name"], payload.get("description", ""), now, now),
                )
                collection_id = int(cursor.lastrowid or 0)
            conn.execute("DELETE FROM library_collection_items WHERE collection_id = ?", (collection_id,))
            conn.executemany(
                "INSERT INTO library_collection_items (collection_id, item_id, display_order) VALUES (?, ?, ?)",
                [(collection_id, item_id, order) for order, item_id in enumerate(payload.get("items", []))],
            )

    @requires("education_write")
    def delete_collection(self, collection_id: int) -> None:
        """Apaga a apostila e guarda, item a item, o que cada turma recebeu por ela.

        O histórico da apostila cai com ela (``ON DELETE CASCADE``); sem as linhas
        por item, a turma perdia o registro e o aviso de repetição.
        """
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO library_history (class_id, item_id, sent_date, notes)
                SELECT h.class_id, ci.item_id, h.sent_date,
                       'Apostila: ' || c.name || CASE WHEN COALESCE(h.notes, '') = '' THEN '' ELSE '. ' || h.notes END
                FROM library_history h
                JOIN library_collections c ON c.id = h.collection_id
                JOIN library_collection_items ci ON ci.collection_id = h.collection_id
                WHERE h.collection_id = ?
                ORDER BY h.id, ci.display_order
                """,
                (collection_id,),
            )
            conn.execute("DELETE FROM library_collections WHERE id = ?", (collection_id,))

    def export_collection_html(self, collection_id: int, export_dir: Path, for_student: bool = True) -> Path:
        collection, items = self._collection_to_export(collection_id)
        file_path = _collection_path(export_dir, collection, for_student, "html")
        file_path.write_text(collection_page(collection, items, for_student=for_student), encoding="utf-8")
        return file_path

    def export_collection_pdf(self, collection_id: int, export_dir: Path, for_student: bool = True) -> Path:
        try:
            from src.services.library.pdf import write_collection_pdf  # lazy: reportlab é pesado e opcional
        except ImportError as exc:
            raise AppError("Instale reportlab e svglib para gerar PDF nativo.") from exc
        collection, items = self._collection_to_export(collection_id)
        file_path = _collection_path(export_dir, collection, for_student, "pdf")
        write_collection_pdf(file_path, collection, items, for_student=for_student)
        return file_path

    def _collection_to_export(self, collection_id: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        collection = self.get_collection(collection_id)
        if not collection:
            raise AppError("Apostila não encontrada.")
        items = self._collection_items(collection_id)
        if not items:
            raise AppError("Apostila vazia.")
        return collection, items

    # ---- Histórico de envio ------------------------------------------------ #

    @requires("education_write")
    def record_history(
        self, class_id: int, collection_id: int | None = None, item_id: int | None = None, notes: str = ""
    ) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO library_history (class_id, collection_id, item_id, sent_date, notes) VALUES (?, ?, ?, ?, ?)",
                (class_id, collection_id, item_id, self.db.now()[:10], notes),
            )

    def list_history(self) -> list[dict[str, Any]]:
        return self.db._fetch_all(
            """
            SELECT h.*, c.name AS class_name, col.name AS collection_name, i.title AS item_name
            FROM library_history h
            LEFT JOIN classes c ON h.class_id = c.id
            LEFT JOIN library_collections col ON h.collection_id = col.id
            LEFT JOIN library_items i ON h.item_id = i.id
            ORDER BY h.id DESC
            """
        )

    def check_repetition(
        self, class_id: int, collection_id: int | None = None, item_id: int | None = None
    ) -> list[str]:
        """Títulos dos itens que a turma já recebeu nos últimos ``REPETITION_DAYS`` dias, avulsos ou em apostila."""
        items = [self.db._get_by_id("library_items", item_id)] if item_id else self._collection_items(collection_id or 0)
        since = (date.today() - timedelta(days=REPETITION_DAYS)).isoformat()
        return [item["title"] or f"Item {item['id']}" for item in items if item and self._sent(item["id"], class_id, since)]

    def _sent(self, item_id: int, class_id: int, since: str) -> bool:
        return bool(
            self.db._fetch_one(
                """
                SELECT 1 FROM library_history h
                WHERE h.class_id = ? AND h.sent_date >= ?
                  AND (h.item_id = ? OR h.collection_id IN (
                      SELECT collection_id FROM library_collection_items WHERE item_id = ?))
                """,
                (class_id, since, item_id, item_id),
            )
        )


def _validate_position(fen_pgn: str) -> None:
    """Recusa o que não é posição: FEN ilegal não entra; PGN com erro entra, como sempre."""
    if not fen_pgn:
        return
    if is_pgn(fen_pgn):
        ChessValidationService.parse_pgn(fen_pgn, strict=False)
    else:
        ChessValidationService.validate_fen(fen_pgn)


def _file_stem(title: str) -> str:
    return "".join(char if char.isalnum() else "_" for char in title)


def _collection_path(export_dir: Path, collection: dict[str, Any], for_student: bool, extension: str) -> Path:
    audience = "Aluno" if for_student else "Professor"
    return export_dir / f"Apostila_{_file_stem(collection['name'])}_{audience}_{collection['id']}.{extension}"
