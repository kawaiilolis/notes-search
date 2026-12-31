"""SQLite storage layer for Personal Notes Search."""

from __future__ import annotations

import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, TypeAlias, cast

DATABASE_PATH = Path(__file__).with_name("notes.db")

# (id, title, content, updated_at)
Note: TypeAlias = tuple[int, str, str, str | None]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT
)
"""

_ORDER_BY = "ORDER BY COALESCE(updated_at, created_at, '') DESC, id DESC"


def normalize_text(text: str) -> str:
    """Lowercase and strip diacritics (including đ -> d) for accent-insensitive search."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def _timestamp() -> str:
    # Microseconds keep the "most recently updated first" order stable within one second.
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")


def _resolve(database_path: Path | None) -> Path:
    return DATABASE_PATH if database_path is None else Path(database_path)


def _ensure_schema(connection: sqlite3.Connection) -> None:
    connection.execute(_SCHEMA)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(notes)")}
    if "created_at" not in columns:
        connection.execute("ALTER TABLE notes ADD COLUMN created_at TEXT")
    if "updated_at" not in columns:
        connection.execute("ALTER TABLE notes ADD COLUMN updated_at TEXT")


@contextmanager
def connect(database_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    connection = sqlite3.connect(_resolve(database_path))
    try:
        connection.create_function("notes_norm", 1, normalize_text, deterministic=True)
        _ensure_schema(connection)
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def add_note(title: str, content: str, database_path: Path | None = None) -> int:
    """Insert a note and return its new id."""
    timestamp = _timestamp()
    with connect(database_path) as connection:
        cursor = connection.execute(
            "INSERT INTO notes (title, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (title, content, timestamp, timestamp),
        )
        return int(cursor.lastrowid or 0)


def update_note(
    note_id: int,
    title: str,
    content: str,
    database_path: Path | None = None,
) -> bool:
    with connect(database_path) as connection:
        cursor = connection.execute(
            "UPDATE notes SET title = ?, content = ?, updated_at = ? WHERE id = ?",
            (title, content, _timestamp(), note_id),
        )
        return cursor.rowcount > 0


def delete_note(note_id: int, database_path: Path | None = None) -> bool:
    with connect(database_path) as connection:
        cursor = connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        return cursor.rowcount > 0


def count_notes(database_path: Path | None = None) -> int:
    with connect(database_path) as connection:
        row = connection.execute("SELECT COUNT(*) FROM notes").fetchone()
        return int(row[0]) if row else 0


def _like_pattern(token: str) -> str:
    escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_notes(query: str, database_path: Path | None = None) -> list[Note]:
    """Search notes. Ignores case/diacritics, requires every word to match, treats % and _ literally."""
    tokens = normalize_text(query).split()
    if not tokens:
        return list_notes(database_path)

    conditions = " AND ".join(
        "(notes_norm(title) LIKE ? ESCAPE '\\' OR notes_norm(content) LIKE ? ESCAPE '\\')"
        for _ in tokens
    )
    parameters: list[str] = []
    for token in tokens:
        pattern = _like_pattern(token)
        parameters.extend((pattern, pattern))

    with connect(database_path) as connection:
        rows = connection.execute(
            f"SELECT id, title, content, updated_at FROM notes WHERE {conditions} {_ORDER_BY}",
            parameters,
        ).fetchall()
        return cast(list[Note], rows)


def list_notes(database_path: Path | None = None) -> list[Note]:
    with connect(database_path) as connection:
        rows = connection.execute(
            f"SELECT id, title, content, updated_at FROM notes {_ORDER_BY}"
        ).fetchall()
        return cast(list[Note], rows)


def _normalize_with_positions(text: str) -> tuple[str, list[int]]:
    chars: list[str] = []
    positions: list[int] = []
    for index, char in enumerate(text):
        for normalized in normalize_text(char):
            chars.append(normalized)
            positions.append(index)
    return "".join(chars), positions


def find_match_spans(text: str, query: str) -> list[tuple[int, int]]:
    """Return (start, end) character spans in `text` matching any query word."""
    tokens = normalize_text(query).split()
    if not tokens or not text:
        return []

    normalized, positions = _normalize_with_positions(text)
    spans: set[tuple[int, int]] = set()
    for token in tokens:
        start = 0
        while True:
            found = normalized.find(token, start)
            if found < 0:
                break
            spans.add((positions[found], positions[found + len(token) - 1] + 1))
            start = found + len(token)
    return sorted(spans)
