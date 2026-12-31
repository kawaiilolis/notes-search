"""Tests for the SQLite storage layer."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

import notes_db
from notes_db import (
    add_note,
    count_notes,
    delete_note,
    find_match_spans,
    list_notes,
    normalize_text,
    search_notes,
    update_note,
)


class NotesDbTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.db = Path(self._temp.name) / "test_notes.db"

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_add_and_list_roundtrip(self) -> None:
        first = add_note("First", "hello", self.db)
        second = add_note("Second", "world", self.db)
        self.assertGreater(second, first)

        notes = list_notes(self.db)
        self.assertEqual([note[0] for note in notes], [second, first])
        self.assertEqual(notes[0][1], "Second")
        self.assertEqual(notes[0][2], "world")
        self.assertIsNotNone(notes[0][3])
        self.assertEqual(count_notes(self.db), 2)

    def test_update_moves_note_to_top_and_changes_timestamp(self) -> None:
        first = add_note("First", "old text", self.db)
        second = add_note("Second", "other", self.db)

        with notes_db.connect(self.db) as connection:
            connection.execute(
                "UPDATE notes SET updated_at = '2000-01-01 00:00:00' WHERE id = ?",
                (first,),
            )

        self.assertTrue(update_note(first, "First edited", "new text", self.db))
        self.assertFalse(update_note(9999, "x", "y", self.db))

        notes = list_notes(self.db)
        self.assertEqual([note[0] for note in notes], [first, second])
        self.assertEqual(notes[0][1], "First edited")
        self.assertEqual(notes[0][2], "new text")
        self.assertNotEqual(notes[0][3], "2000-01-01 00:00:00")

    def test_delete(self) -> None:
        note_id = add_note("Temp", "remove me", self.db)
        self.assertTrue(delete_note(note_id, self.db))
        self.assertFalse(delete_note(note_id, self.db))
        self.assertEqual(list_notes(self.db), [])

    def test_normalize_text(self) -> None:
        self.assertEqual(normalize_text("ĐI Thư Viện"), "di thu vien")
        self.assertEqual(normalize_text("KẾ HOẠCH"), "ke hoach")

    def test_search_ignores_case_and_diacritics(self) -> None:
        add_note("Kế hoạch cuối tuần", "Đi thư viện và đọc sách", self.db)
        add_note("Mua sắm", "Sữa, trứng, bánh mì", self.db)

        for query in ("ke hoach", "KẾ HOẠCH", "cuoi tuan", "di thu vien", "thu vien"):
            results = search_notes(query, self.db)
            self.assertEqual(len(results), 1, query)
            self.assertEqual(results[0][1], "Kế hoạch cuối tuần")

        self.assertEqual(len(search_notes("KE HOACH DI THU VIEN", self.db)), 1)
        self.assertEqual(search_notes("khong co ket qua", self.db), [])
        self.assertEqual(len(search_notes("", self.db)), 2)
        self.assertEqual(len(search_notes("   ", self.db)), 2)

    def test_search_requires_all_words(self) -> None:
        add_note("Kế hoạch cuối tuần", "Đi thư viện", self.db)
        add_note("Kế hoạch tuần sau", "Đi bơi", self.db)
        results = search_notes("ke hoach thu vien", self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1], "Kế hoạch cuối tuần")

    def test_search_treats_wildcards_literally(self) -> None:
        add_note("Sale 100% off", "big sale", self.db)
        add_note("Sale 1000 off", "bigger sale", self.db)
        results = search_notes("100%", self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1], "Sale 100% off")

        add_note("a_b", "underscore", self.db)
        add_note("axb", "no underscore", self.db)
        results = search_notes("a_b", self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1], "a_b")
        # SQLite LIKE would also match "axb" for "a_b" if the underscore was not escaped.
        titles = [row[1] for row in search_notes("axb", self.db)]
        self.assertEqual(titles, ["axb"])

    def test_migrates_old_schema(self) -> None:
        connection = sqlite3.connect(self.db)
        connection.execute(
            "CREATE TABLE notes (id INTEGER PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO notes (title, content) VALUES (?, ?)", ("Old note", "kept")
        )
        connection.commit()
        connection.close()

        notes = list_notes(self.db)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0][1:3], ("Old note", "kept"))
        self.assertIsNone(notes[0][3])

        new_id = add_note("New note", "fresh", self.db)
        self.assertEqual(count_notes(self.db), 2)
        self.assertEqual(list_notes(self.db)[0][0], new_id)
        self.assertEqual(len(search_notes("old", self.db)), 1)

    def test_find_match_spans_with_diacritics(self) -> None:
        text = "Kế hoạch: đi thư viện"
        spans = find_match_spans(text, "ke hoach")
        self.assertEqual([text[start:end] for start, end in spans], ["Kế", "hoạch"])

        spans = find_match_spans(text, "THU VIEN")
        self.assertEqual([text[start:end] for start, end in spans], ["thư", "viện"])

        spans = find_match_spans(text, "di")
        self.assertEqual([text[start:end] for start, end in spans], ["đi"])

        self.assertEqual(find_match_spans(text, "khong co"), [])
        self.assertEqual(find_match_spans(text, ""), [])
        self.assertEqual(find_match_spans("", "abc"), [])

    def test_find_match_spans_repeated_words(self) -> None:
        text = "note one, note two, note three"
        spans = find_match_spans(text, "note")
        self.assertEqual(len(spans), 3)
        self.assertEqual([text[start:end] for start, end in spans], ["note"] * 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
