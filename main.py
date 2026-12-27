import argparse
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, TypeAlias, cast


DATABASE_PATH = Path(__file__).with_name("notes.db")
Note: TypeAlias = tuple[int, str, str]


@contextmanager
def connect(database_path: Path = DATABASE_PATH) -> Generator[sqlite3.Connection, None, None]:
    connection = sqlite3.connect(database_path)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                content TEXT NOT NULL
            )
            """
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def add_note(title: str, content: str, database_path: Path = DATABASE_PATH) -> None:
    with connect(database_path) as connection:
        connection.execute(
            "INSERT INTO notes (title, content) VALUES (?, ?)",
            (title, content),
        )


def update_note(
    note_id: int,
    title: str,
    content: str,
    database_path: Path = DATABASE_PATH,
) -> bool:
    with connect(database_path) as connection:
        cursor = connection.execute(
            "UPDATE notes SET title = ?, content = ? WHERE id = ?",
            (title, content, note_id),
        )
        return cursor.rowcount > 0


def delete_note(note_id: int, database_path: Path = DATABASE_PATH) -> bool:
    with connect(database_path) as connection:
        cursor = connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        return cursor.rowcount > 0


def search_notes(query: str, database_path: Path = DATABASE_PATH) -> list[Note]:
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, title, content
            FROM notes
            WHERE title LIKE ? OR content LIKE ?
            ORDER BY id DESC
            """,
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
        return cast(list[Note], rows)


def list_notes(database_path: Path = DATABASE_PATH) -> list[Note]:
    with connect(database_path) as connection:
        rows = connection.execute(
            "SELECT id, title, content FROM notes ORDER BY id DESC"
        ).fetchall()
        return cast(list[Note], rows)


def print_notes(notes: list[Note]) -> None:
    if not notes:
        print("No notes found.")
        return

    for note_id, title, content in notes:
        print(f"\n[{note_id}] {title}\n{content}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Save and search your notes.")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Create the local notes database")

    add_command = commands.add_parser("add", help="Save a note")
    add_command.add_argument("title", help="A short title for the note")
    add_command.add_argument("content", help="The note text")

    search_command = commands.add_parser("search", help="Search note titles and text")
    search_command.add_argument("query", help="Text to search for")

    commands.add_parser("list", help="Show all saved notes")

    args = parser.parse_args()

    if args.command == "init":
        with connect():
            pass
        print(f"Notes database ready: {DATABASE_PATH}")
    elif args.command == "add":
        add_note(args.title, args.content)
        print("Note saved.")
    elif args.command == "search":
        print_notes(search_notes(args.query))
    elif args.command == "list":
        print_notes(list_notes())


if __name__ == "__main__":
    main()
