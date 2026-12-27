"""SQLite database layer for Kitap Takip."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.config import BACKUPS_DIR, DB_PATH


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def backup_database(target_dir: Path | None = None) -> Path:
    """Create a consistent timestamped SQLite backup using the online backup API."""
    dest_dir = Path(target_dir) if target_dir is not None else BACKUPS_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = dest_dir / f"kitap_takip_{ts}.db"
    with sqlite3.connect(DB_PATH, timeout=10.0) as src, sqlite3.connect(dest_path) as dst:
        src.backup(dst)
    return dest_path


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS series (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                publisher TEXT DEFAULT '',
                adapter TEXT DEFAULT 'manual',
                source_url TEXT DEFAULT '',
                excel_path TEXT DEFAULT '',
                sheet_name TEXT DEFAULT '',
                auto_update INTEGER DEFAULT 0,
                is_static INTEGER DEFAULT 0,
                edition_filter TEXT DEFAULT 'paperback', -- paperback | hardcover | all
                last_checked_at TEXT,
                last_error TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(excel_path, sheet_name, name)
            );

            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                series_id INTEGER NOT NULL REFERENCES series(id) ON DELETE CASCADE,
                order_no INTEGER,
                title TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                author TEXT DEFAULT '',
                publisher TEXT DEFAULT '',
                translator TEXT DEFAULT '',
                pages TEXT DEFAULT '',
                pub_year TEXT DEFAULT '',
                isbn TEXT DEFAULT '',
                description TEXT DEFAULT '',
                cover_url TEXT DEFAULT '',
                cover_local TEXT DEFAULT '',
                source_url TEXT DEFAULT '',
                edition TEXT DEFAULT 'paperback', -- paperback | hardcover
                extra_info TEXT DEFAULT '',
                -- Personal tracking
                owned INTEGER DEFAULT 0,
                read_status TEXT DEFAULT 'unread', -- unread | reading | read | wishlist
                rating INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                -- Sync metadata
                excel_row INTEGER,
                is_new INTEGER DEFAULT 0,
                added_at TEXT NOT NULL,
                details_fetched_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_books_series ON books(series_id);
            CREATE INDEX IF NOT EXISTS idx_books_norm ON books(series_id, normalized_title);

            CREATE TABLE IF NOT EXISTS update_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                series_id INTEGER REFERENCES series(id) ON DELETE CASCADE,
                series_name TEXT NOT NULL,
                checked_at TEXT NOT NULL,
                new_count INTEGER DEFAULT 0,
                total_remote INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ok',
                message TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        # Safe additive migrations for existing DBs
        series_cols = {r["name"] for r in conn.execute("PRAGMA table_info(series)").fetchall()}
        if "edition_filter" not in series_cols:
            conn.execute("ALTER TABLE series ADD COLUMN edition_filter TEXT DEFAULT 'paperback'")
        book_cols = {r["name"] for r in conn.execute("PRAGMA table_info(books)").fetchall()}
        if "edition" not in book_cols:
            conn.execute("ALTER TABLE books ADD COLUMN edition TEXT DEFAULT 'paperback'")
        if "tags" not in book_cols:
            conn.execute("ALTER TABLE books ADD COLUMN tags TEXT DEFAULT ''")
        # Backfill accurate edition tags for any previously imported/fetched Ciltli or Sert Kapak books
        conn.execute(
            """
            UPDATE books
            SET edition = 'sert_kapak'
            WHERE edition != 'sert_kapak'
              AND (LOWER(title) LIKE '%sert kapak%' OR LOWER(source_url) LIKE '%sert-kapak%')
            """
        )
        conn.execute(
            """
            UPDATE books
            SET edition = 'hardcover'
            WHERE edition = 'paperback'
              AND (LOWER(title) LIKE '%ciltli%' OR LOWER(source_url) LIKE '%-ciltli%')
            """
        )


def get_setting(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def list_series_with_stats() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                s.*,
                COUNT(b.id) AS total_books,
                SUM(CASE WHEN b.owned = 1 THEN 1 ELSE 0 END) AS owned_count,
                SUM(CASE WHEN b.read_status = 'read' THEN 1 ELSE 0 END) AS read_count,
                SUM(CASE WHEN b.is_new = 1 THEN 1 ELSE 0 END) AS new_count,
                SUM(CASE WHEN b.edition = 'paperback' THEN 1 ELSE 0 END) AS paperback_count,
                SUM(CASE WHEN b.edition = 'hardcover' THEN 1 ELSE 0 END) AS hardcover_count,
                SUM(CASE WHEN b.edition = 'sert_kapak' THEN 1 ELSE 0 END) AS sert_kapak_count
            FROM series s
            LEFT JOIN books b ON b.series_id = s.id
            GROUP BY s.id
            ORDER BY s.auto_update DESC, s.id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_series(series_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
        return dict(row) if row else None


def upsert_series(
    name: str,
    publisher: str = "",
    adapter: str = "manual",
    source_url: str = "",
    excel_path: str = "",
    sheet_name: str = "",
    auto_update: bool = False,
    is_static: bool = False,
    edition_filter: str = "paperback",
) -> int:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM series WHERE excel_path = ? AND sheet_name = ? AND name = ?",
            (excel_path, sheet_name, name),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE series
                SET publisher = COALESCE(NULLIF(?, ''), publisher),
                    adapter = CASE WHEN adapter = 'manual' AND ? != 'manual' THEN ? ELSE adapter END,
                    source_url = CASE WHEN source_url = '' AND ? != '' THEN ? ELSE source_url END,
                    auto_update = CASE WHEN auto_update = 0 AND ? = 1 THEN 1 ELSE auto_update END
                WHERE id = ?
                """,
                (publisher, adapter, adapter, source_url, source_url, int(auto_update), existing["id"]),
            )
            return int(existing["id"])
        cur = conn.execute(
            """
            INSERT INTO series (name, publisher, adapter, source_url, excel_path, sheet_name, auto_update, is_static, edition_filter, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, publisher, adapter, source_url, excel_path, sheet_name, int(auto_update), int(is_static), edition_filter, _now_iso()),
        )
        return int(cur.lastrowid)


def update_series_meta(series_id: int, fields: dict[str, Any]) -> None:
    allowed = {"name", "publisher", "adapter", "source_url", "excel_path", "sheet_name", "auto_update", "is_static", "edition_filter", "last_checked_at", "last_error"}
    clean = {k: v for k, v in fields.items() if k in allowed}
    if not clean:
        return
    sets = ", ".join(f"{k} = ?" for k in clean)
    with get_conn() as conn:
        conn.execute(f"UPDATE series SET {sets} WHERE id = ?", (*clean.values(), series_id))


def delete_series(series_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM series WHERE id = ?", (series_id,))


def list_books(
    series_id: int | None = None,
    q: str = "",
    status: str = "",
    owned: str = "",
    edition: str = "",
    tag: str = "",
    only_new: bool = False,
) -> list[dict[str, Any]]:
    clauses = []
    params: list[Any] = []
    if series_id is not None:
        clauses.append("b.series_id = ?")
        params.append(series_id)
    if q:
        clauses.append("(b.title LIKE ? OR b.author LIKE ? OR b.publisher LIKE ? OR b.notes LIKE ? OR COALESCE(b.tags, '') LIKE ? OR b.isbn LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like, like, like, like])
    if status:
        clauses.append("b.read_status = ?")
        params.append(status)
    if owned == "1":
        clauses.append("b.owned = 1")
    elif owned == "0":
        clauses.append("b.owned = 0")
    if edition in ("paperback", "hardcover", "sert_kapak"):
        clauses.append("b.edition = ?")
        params.append(edition)
    if tag:
        clauses.append("LOWER(COALESCE(b.tags, '')) LIKE ?")
        params.append(f"%{tag.strip().lower()}%")
    if only_new:
        clauses.append("b.is_new = 1")

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
        SELECT b.*, s.name AS series_name, s.publisher AS series_publisher
        FROM books b
        JOIN series s ON s.id = b.series_id
        {where}
        ORDER BY b.series_id ASC, COALESCE(b.order_no, 999999) ASC, b.id ASC
    """
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_book(book_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT b.*, s.name AS series_name, s.publisher AS series_publisher, s.adapter AS series_adapter, s.is_static AS series_is_static
            FROM books b
            JOIN series s ON s.id = b.series_id
            WHERE b.id = ?
            """,
            (book_id,),
        ).fetchone()
        return dict(row) if row else None


def update_book(book_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {
        "order_no", "title", "normalized_title", "author", "publisher", "translator",
        "pages", "pub_year", "isbn", "description", "cover_url", "cover_local",
        "source_url", "edition", "extra_info", "owned", "read_status", "rating", "notes",
        "tags", "excel_row", "is_new", "details_fetched_at",
    }
    clean = {k: v for k, v in fields.items() if k in allowed}
    if clean:
        sets = ", ".join(f"{k} = ?" for k in clean)
        with get_conn() as conn:
            conn.execute(f"UPDATE books SET {sets} WHERE id = ?", (*clean.values(), book_id))
    return get_book(book_id)


def add_book(
    series_id: int,
    title: str,
    normalized_title: str,
    author: str = "",
    order_no: int | None = None,
    publisher: str = "",
    translator: str = "",
    pages: str = "",
    pub_year: str = "",
    isbn: str = "",
    description: str = "",
    cover_url: str = "",
    source_url: str = "",
    edition: str = "paperback",
    extra_info: str = "",
    excel_row: int | None = None,
    is_new: bool = False,
    read_status: str = "unread",
    owned: int = 0,
    notes: str = "",
    tags: str = "",
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO books (
                series_id, order_no, title, normalized_title, author, publisher,
                translator, pages, pub_year, isbn, description, cover_url, source_url,
                edition, extra_info, excel_row, is_new, added_at, read_status, owned, notes, tags
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                series_id, order_no, title, normalized_title, author, publisher,
                translator, pages, pub_year, isbn, description, cover_url, source_url,
                edition, extra_info, excel_row, int(is_new), _now_iso(), read_status, owned, notes, tags,
            ),
        )
        return int(cur.lastrowid)


def add_update_log(
    series_id: int | None,
    series_name: str,
    new_count: int,
    total_remote: int,
    status: str = "ok",
    message: str = "",
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO update_logs (series_id, series_name, checked_at, new_count, total_remote, status, message)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (series_id, series_name, _now_iso(), new_count, total_remote, status, message),
        )


def list_update_logs(limit: int = 30) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM update_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_dashboard_stats() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM series) AS total_series,
                (SELECT COUNT(*) FROM series WHERE auto_update = 1) AS active_series,
                COUNT(*) AS total_books,
                SUM(CASE WHEN owned = 1 THEN 1 ELSE 0 END) AS owned_books,
                SUM(CASE WHEN read_status = 'read' THEN 1 ELSE 0 END) AS read_books,
                SUM(CASE WHEN read_status = 'reading' THEN 1 ELSE 0 END) AS reading_books,
                SUM(CASE WHEN read_status = 'wishlist' THEN 1 ELSE 0 END) AS wishlist_books,
                SUM(CASE WHEN is_new = 1 THEN 1 ELSE 0 END) AS new_books,
                SUM(CASE WHEN author IS NULL OR TRIM(author) = '' THEN 1 ELSE 0 END) AS missing_author_books,
                SUM(CASE WHEN (cover_url IS NULL OR TRIM(cover_url) = '') AND (cover_local IS NULL OR TRIM(cover_local) = '') THEN 1 ELSE 0 END) AS missing_cover_books
            FROM books
            """
        ).fetchone()
        return {k: (row[k] or 0) for k in row.keys()}
