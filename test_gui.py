"""Smoke tests for the Tkinter GUI (a window may flash briefly)."""

from __future__ import annotations

import tempfile
import tkinter as tk
import unittest
from pathlib import Path

import gui
import notes_db


class GuiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self._old_db = notes_db.DATABASE_PATH
        notes_db.DATABASE_PATH = Path(self._temp.name) / "gui_test.db"
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = gui.NotesApp(self.root)
        self.app._info = lambda title, message: None  # type: ignore[method-assign]
        self.app._error = lambda title, message: None  # type: ignore[method-assign]
        self.confirm_answer = True
        self.confirm_calls: list[tuple[str, str]] = []

        def fake_confirm(title: str, message: str, **_kwargs: object) -> bool:
            self.confirm_calls.append((title, message))
            return self.confirm_answer

        self.app._confirm = fake_confirm  # type: ignore[method-assign]
        self.root.update_idletasks()

    def tearDown(self) -> None:
        try:
            if self.root.winfo_exists():
                self.root.destroy()
        except tk.TclError:
            pass
        notes_db.DATABASE_PATH = self._old_db
        self._temp.cleanup()

    def fill_form(self, title: str, content: str) -> None:
        self.app.title_entry.delete(0, tk.END)
        self.app.title_entry.insert(0, title)
        self.app.new_note_text.delete("1.0", tk.END)
        self.app.new_note_text.insert("1.0", content)

    def test_add_note_selects_it_and_clears_form(self) -> None:
        self.assertEqual(self.app.selected_title.get(), "No notes yet")
        self.fill_form("First note", "Hello world")
        self.app.save_note()

        self.assertEqual(len(self.app.notes), 1)
        self.assertEqual(self.app.current_note_id, self.app.notes[0][0])
        self.assertEqual(self.app.selected_title.get(), "First note")
        self.assertEqual(self.app.detail_text.get("1.0", "end-1c"), "Hello world")
        self.assertEqual(self.app.note_list.selection(), ("0",))
        self.assertEqual(self.app.status_var.get(), "Note saved")
        self.assertEqual(self.app.title_entry.get(), "")
        self.assertEqual(self.app.new_note_text.get("1.0", "end-1c"), "")

    def test_validation_blocks_empty_fields(self) -> None:
        self.fill_form("", "content")
        self.app.save_note()
        self.assertEqual(notes_db.count_notes(), 0)
        self.fill_form("title", "   ")
        self.app.save_note()
        self.assertEqual(notes_db.count_notes(), 0)

    def test_live_search_filters_highlights_and_clears(self) -> None:
        notes_db.add_note("Kế hoạch cuối tuần", "Đi thư viện và học Python")
        notes_db.add_note("Mua sắm", "Sữa và bánh mì")
        self.app.refresh_notes()
        self.assertEqual(len(self.app.notes), 2)

        self.app.search_var.set("ke hoach")
        self.app.search_now()
        self.assertEqual(len(self.app.notes), 1)
        self.assertEqual(self.app.selected_title.get(), "Kế hoạch cuối tuần")
        self.assertIn("1 of 2 notes match", self.app.status_var.get())
        self.assertEqual(self.app.detail_text.tag_ranges("match"), ())

        self.app.search_var.set("thu vien")
        self.app.search_now()
        self.assertEqual(len(self.app.notes), 1)
        highlight = self.app.detail_text.tag_ranges("match")
        self.assertEqual(len(highlight), 4)
        self.assertEqual(
            self.app.detail_text.get(highlight[0], highlight[1]), "thư"
        )
        self.assertEqual(
            self.app.detail_text.get(highlight[2], highlight[3]), "viện"
        )

        self.app.search_var.set("khong co gi")
        self.app.search_now()
        self.assertEqual(self.app.notes, [])
        self.assertEqual(self.app.selected_title.get(), "No matches")
        self.assertIn("0 of 2 notes match", self.app.status_var.get())
        self.assertTrue(self.app.copy_button.instate(["disabled"]))
        self.assertTrue(self.app.edit_button.instate(["disabled"]))
        self.assertTrue(self.app.delete_button.instate(["disabled"]))

        self.app.show_all()
        self.assertEqual(self.app.search_var.get(), "")
        self.assertEqual(len(self.app.notes), 2)
        self.assertEqual(self.app.selected_title.get(), "Mua sắm")
        self.assertEqual(str(self.app.placeholder_label.winfo_manager()), "place")

    def test_show_all_keeps_current_selection_when_possible(self) -> None:
        first = notes_db.add_note("Alpha", "a")
        second = notes_db.add_note("Beta", "b")
        self.app.refresh_notes()
        self.assertEqual(self.app.current_note_id, second)  # newest auto-selected

        self.app.search_var.set("alpha")
        self.app.search_now()
        self.assertEqual(self.app.current_note_id, first)  # only match auto-selected

        self.app.show_all()
        self.assertEqual(self.app.current_note_id, first)  # kept even though Beta is on top
        self.assertEqual(self.app.selected_title.get(), "Alpha")
        self.assertEqual([note[0] for note in self.app.notes], [second, first])
        self.assertEqual(self.app.note_list.selection(), ("1",))

    def test_edit_keeps_filter_and_updates_note(self) -> None:
        note_id = notes_db.add_note("Alpha", "original content")
        notes_db.add_note("Beta", "other")
        self.app.refresh_notes()
        self.app.search_var.set("alp")
        self.app.search_now()
        self.assertEqual(len(self.app.notes), 1)
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()

        self.app.edit_selected()
        self.assertEqual(self.app.editing_note_id, note_id)
        self.assertEqual(self.app.title_entry.get(), "Alpha")
        self.assertEqual(self.app.save_button["text"], "Update note")
        self.assertEqual(str(self.app.cancel_edit_button.winfo_manager()), "grid")

        self.app.new_note_text.insert("end", " plus more")
        self.app.save_note()
        self.assertEqual(self.app.current_query(), "alp")
        self.assertEqual(self.app.status_var.get(), "Note updated")
        self.assertEqual(self.app.current_note_id, note_id)
        self.assertEqual(self.app.detail_text.get("1.0", "end-1c"), "original content plus more")
        self.assertEqual(self.app.save_button["text"], "Save note")
        self.assertIsNone(self.app.editing_note_id)
        stored = next(note for note in notes_db.list_notes() if note[0] == note_id)
        self.assertEqual(stored[2], "original content plus more")

    def test_add_while_filtered_clears_filter_if_needed(self) -> None:
        notes_db.add_note("Alpha", "a")
        self.app.refresh_notes()
        self.app.search_var.set("alp")
        self.app.search_now()
        self.fill_form("Zeta", "brand new")
        self.app.save_note()
        self.assertEqual(self.app.current_query(), "")
        self.assertEqual(self.app.current_note_id, notes_db.list_notes()[0][0])
        self.assertEqual(self.app.status_var.get(), "Note saved")
        self.assertIsNone(self.app._search_after_id)

    def test_edit_with_unsaved_form_asks_to_discard(self) -> None:
        notes_db.add_note("Alpha", "a")
        notes_db.add_note("Beta", "b")
        self.app.refresh_notes()
        self.fill_form("Draft", "unsaved")
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()

        self.confirm_answer = False
        self.app.edit_selected()
        self.assertEqual(self.confirm_calls[-1][0], "Discard unsaved text")
        self.assertIsNone(self.app.editing_note_id)
        self.assertEqual(self.app.title_entry.get(), "Draft")

        self.confirm_answer = True
        self.app.edit_selected()
        self.assertIsNotNone(self.app.editing_note_id)
        self.assertEqual(self.app.title_entry.get(), self.app.notes[0][1])

    def test_delete_selects_neighbour(self) -> None:
        notes_db.add_note("Alpha", "a")
        notes_db.add_note("Beta", "b")
        notes_db.add_note("Gamma", "c")
        self.app.refresh_notes()
        self.assertEqual([note[1] for note in self.app.notes], ["Gamma", "Beta", "Alpha"])
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()
        self.confirm_answer = True
        self.app.delete_selected()

        self.assertEqual(self.app.status_var.get(), "Note deleted")
        self.assertEqual([note[1] for note in self.app.notes], ["Beta", "Alpha"])
        self.assertEqual(self.app.current_note_id, self.app.notes[0][0])
        self.assertEqual(self.app.selected_title.get(), "Beta")

    def test_notes_are_numbered_and_alternate_rows(self) -> None:
        notes_db.add_note("Alpha", "a")
        notes_db.add_note("Beta", "b")
        notes_db.add_note("Gamma", "c")
        self.app.refresh_notes()

        children = self.app.note_list.get_children()
        self.assertEqual(children, ("0", "1", "2"))
        self.assertEqual(
            [self.app.note_list.item(iid, "values") for iid in children],
            [("01", "Gamma"), ("02", "Beta"), ("03", "Alpha")],
        )
        self.assertEqual(
            [tuple(self.app.note_list.item(iid, "tags")) for iid in children],
            [("even",), ("odd",), ("even",)],
        )
        self.assertEqual(self.app.note_list.item("0", "text"), "")

        # Row numbers restart from 01 for the filtered result list.
        self.app.search_var.set("beta")
        self.app.search_now()
        self.assertEqual(
            [self.app.note_list.item(iid, "values") for iid in self.app.note_list.get_children()],
            [("01", "Beta")],
        )

    def test_long_title_gets_horizontal_scroll_room(self) -> None:
        notes_db.add_note("Short", "a")
        self.app.refresh_notes()
        short_width = int(self.app.note_list.column("title", "width"))
        self.assertTrue(str(self.app.note_list.cget("xscrollcommand")))

        long_title = "Một tiêu đề rất dài cần thanh cuộn ngang để đọc hết " * 3
        notes_db.add_note(long_title, "b")
        self.app.refresh_notes()
        long_width = int(self.app.note_list.column("title", "width"))
        self.assertGreater(long_width, short_width)
        self.assertGreater(long_width, 500)
        self.assertEqual(int(self.app.note_list.column("number", "width")), 46)
        self.assertFalse(self.app.note_list.column("title", "stretch"))

        # Removing the long note shrinks the column back to the viewport width.
        notes_db.delete_note(notes_db.list_notes()[0][0])
        self.app.refresh_notes()
        self.assertEqual(int(self.app.note_list.column("title", "width")), short_width)

    def test_wide_title_column_does_not_squeeze_detail_pane(self) -> None:
        notes_db.add_note("Short", "a")
        self.root.deiconify()
        self.root.geometry("1060x700+40+40")
        self.root.update()
        self.app.refresh_notes()
        self.root.update()
        list_width_before = self.app.note_list.winfo_width()
        detail_before = self.app.detail_text.winfo_width()

        notes_db.add_note("Một tiêu đề rất dài cần thanh cuộn ngang để đọc hết " * 3, "b")
        self.app.refresh_notes()
        self.root.update()
        self.assertGreater(
            int(self.app.note_list.column("title", "width")), list_width_before
        )
        self.assertAlmostEqual(
            self.app.note_list.winfo_width(), list_width_before, delta=2
        )
        self.assertAlmostEqual(self.app.detail_text.winfo_width(), detail_before, delta=2)
        self.assertGreater(self.app.detail_text.winfo_width(), 300)

    def test_delete_cancelled_keeps_note(self) -> None:
        notes_db.add_note("Alpha", "a")
        self.app.refresh_notes()
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()
        self.confirm_answer = False
        self.app.delete_selected()
        self.assertEqual(len(self.app.notes), 1)
        self.assertEqual(self.app.status_var.get(), "1 note")

    def test_copy_selected(self) -> None:
        notes_db.add_note("Alpha", "copy this text")
        self.app.refresh_notes()
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()
        self.app.copy_selected()
        self.assertEqual(self.root.clipboard_get(), "copy this text")
        self.assertEqual(self.app.status_var.get(), "Copied note to clipboard")

    def test_theme_toggle(self) -> None:
        self.assertEqual(self.app.theme, "dark")
        self.assertEqual(self.root.cget("bg"), gui.THEMES["dark"]["bg"])
        self.assertEqual(self.app.theme_button_var.get(), "Light theme")
        style = gui.ttk.Style(self.root)
        self.assertEqual(
            style.lookup("Notes.Treeview", "background"), gui.THEMES["dark"]["field"]
        )
        self.assertEqual(
            style.lookup("Notes.Treeview", "rowheight"), 38
        )

        self.app.toggle_theme()
        self.assertEqual(self.app.theme, "light")
        self.assertEqual(self.root.cget("bg"), gui.THEMES["light"]["bg"])
        self.assertEqual(self.app.theme_button_var.get(), "Dark theme")
        self.assertEqual(
            str(self.app.new_note_text.cget("background")), gui.THEMES["light"]["field"]
        )
        self.assertEqual(
            style.lookup("Accent.TButton", "background"), gui.THEMES["light"]["accent"]
        )
        self.assertEqual(
            style.lookup("Notes.Treeview", "background"), gui.THEMES["light"]["field"]
        )
        self.assertEqual(
            str(self.app.note_list.tag_configure("odd", "background")),
            gui.THEMES["light"]["row_odd"],
        )

        self.app.toggle_theme()
        self.assertEqual(self.app.theme, "dark")
        self.assertEqual(
            style.lookup("Search.TEntry", "fieldbackground"), gui.THEMES["dark"]["field"]
        )

    def test_close_with_unsaved_text_asks_first(self) -> None:
        self.fill_form("Draft", "text")
        self.confirm_answer = False
        self.app.on_close()
        self.assertEqual(self.confirm_calls[-1][0], "Exit Personal Notes Search")
        self.assertTrue(self.root.winfo_exists())

    def test_escape_cancels_edit(self) -> None:
        notes_db.add_note("Alpha", "a")
        self.app.refresh_notes()
        self.app.note_list.selection_set("0")
        self.app.show_selected_note()
        self.app.edit_selected()
        self.app.on_escape()
        self.assertIsNone(self.app.editing_note_id)
        self.assertEqual(self.app.status_var.get(), "Edit cancelled")
        self.assertEqual(self.app.title_entry.get(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
