from __future__ import annotations

from functools import partial
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from typing import cast

from main import Note, add_note, delete_note, list_notes, search_notes, update_note


class NotesApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root: tk.Tk = root
        self.root.title("Personal Notes Search")
        self.root.geometry("1050x700")
        self.root.minsize(800, 550)
        self.notes: list[Note] = []
        self.editing_note_id: int | None = None
        self.search_var: tk.StringVar = tk.StringVar()
        self.selected_title: tk.StringVar = tk.StringVar(value="Select a note")
        self.status_var: tk.StringVar = tk.StringVar(value="Ready")
        self.note_list: tk.Listbox
        self.detail_text: tk.Text
        self.add_frame: ttk.LabelFrame
        self.title_entry: ttk.Entry
        self.new_note_text: tk.Text
        self.save_button: ttk.Button
        self.cancel_edit_button: ttk.Button

        self.build_interface()
        self.refresh_notes()
        self.root.bind("<Escape>", self.confirm_exit)
        self.root.protocol("WM_DELETE_WINDOW", self.confirm_exit)

    def build_interface(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        ttk.Label(
            container,
            text="Personal Notes Search",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        search_bar = ttk.Frame(container)
        search_bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        search_bar.columnconfigure(0, weight=1)

        search_entry = ttk.Entry(search_bar, textvariable=self.search_var)
        search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        search_entry.bind("<Return>", self.search_on_enter)
        ttk.Button(search_bar, text="Search", command=self.search).grid(
            row=0, column=1, padx=(0, 8)
        )
        ttk.Button(search_bar, text="Show all", command=self.show_all).grid(
            row=0, column=2
        )

        notes_area = ttk.Frame(container)
        notes_area.grid(row=2, column=0, sticky="nsew", pady=(0, 12))
        notes_area.columnconfigure(0, weight=2, minsize=300)
        notes_area.columnconfigure(1, weight=3)
        notes_area.rowconfigure(0, weight=1)

        list_frame = ttk.LabelFrame(notes_area, text="Notes", padding=8)
        list_frame.configure(width=300)
        list_frame.grid_propagate(False)
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.note_list = tk.Listbox(
            list_frame, activestyle="dotbox", width=34, selectmode=tk.BROWSE
        )
        self.note_list.grid(row=0, column=0, sticky="nsew")
        self.note_list.bind("<<ListboxSelect>>", self.show_selected_note)
        vertical_scrollbar = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=partial(self.scroll_widget, self.note_list, "y"),
        )
        vertical_scrollbar.grid(row=0, column=1, sticky="ns")
        horizontal_scrollbar = ttk.Scrollbar(
            list_frame,
            orient="horizontal",
            command=partial(self.scroll_widget, self.note_list, "x"),
        )
        horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
        self.note_list.configure(
            yscrollcommand=vertical_scrollbar.set,
            xscrollcommand=horizontal_scrollbar.set,
        )

        detail_frame = ttk.LabelFrame(notes_area, text="Note details", padding=8)
        detail_frame.grid(row=0, column=1, sticky="nsew")
        detail_frame.rowconfigure(1, weight=1)
        detail_frame.columnconfigure(0, weight=1)
        detail_header = ttk.Frame(detail_frame)
        detail_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        detail_header.columnconfigure(0, weight=1)
        ttk.Label(
            detail_header,
            textvariable=self.selected_title,
            font=("Segoe UI", 12, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(detail_header, text="Edit", command=self.edit_selected).grid(
            row=0, column=1, padx=(8, 0)
        )
        ttk.Button(detail_header, text="Delete", command=self.delete_selected).grid(
            row=0, column=2, padx=(8, 0)
        )
        self.detail_text = tk.Text(detail_frame, wrap="word", height=10, state="disabled")
        self.detail_text.grid(row=1, column=0, sticky="nsew")
        detail_scrollbar = ttk.Scrollbar(
            detail_frame,
            orient="vertical",
            command=partial(self.scroll_widget, self.detail_text, "y"),
        )
        detail_scrollbar.grid(row=1, column=1, sticky="ns")
        self.detail_text.configure(yscrollcommand=detail_scrollbar.set)

        self.add_frame = ttk.LabelFrame(container, text="Add a note", padding=10)
        add_frame = self.add_frame
        add_frame.grid(row=3, column=0, sticky="ew")
        add_frame.columnconfigure(0, weight=1)
        ttk.Label(add_frame, text="Title").grid(row=0, column=0, sticky="w")
        self.title_entry = ttk.Entry(add_frame)
        self.title_entry.grid(row=1, column=0, sticky="ew", pady=(4, 8))
        ttk.Label(add_frame, text="Note").grid(row=2, column=0, sticky="w")
        self.new_note_text = tk.Text(add_frame, height=4, wrap="word")
        self.new_note_text.grid(row=3, column=0, sticky="ew", pady=(4, 8))
        form_actions = ttk.Frame(add_frame)
        form_actions.grid(row=4, column=0, sticky="e")
        self.save_button = ttk.Button(
            form_actions, text="Save note", command=self.save_note
        )
        self.save_button.grid(row=0, column=0)
        self.cancel_edit_button = ttk.Button(
            form_actions, text="Cancel edit", command=self.cancel_edit
        )

        ttk.Label(container, textvariable=self.status_var).grid(
            row=4, column=0, sticky="w", pady=(8, 0)
        )

    def refresh_notes(self, query: str = "", select_id: int | None = None) -> None:
        try:
            self.notes = search_notes(query) if query else list_notes()
        except sqlite3.Error as error:
            messagebox.showerror("Could not load notes", str(error), parent=self.root)
            return

        self.note_list.delete(0, tk.END)
        for note in self.notes:
            self.note_list.insert(tk.END, f"[{note[0]}] {note[1]}")

        self.clear_details()
        if select_id is not None:
            for index, note in enumerate(self.notes):
                if note[0] == select_id:
                    self.note_list.selection_set(index)
                    self.note_list.see(index)
                    self.show_selected_note()
                    break
        self.status_var.set(f"{len(self.notes)} note(s) found")

    def search_on_enter(self, event: tk.Event[tk.Misc]) -> str:
        if event.keysym == "Return":
            self.search()
        return "break"

    def scroll_widget(self, widget: tk.Widget, axis: str, *arguments: str) -> None:
        self.root.tk.call(widget, f"{axis}view", *arguments)

    def selected_note_indices(self) -> tuple[int, ...]:
        selection = cast(
            tuple[str, ...], self.root.tk.call(self.note_list, "curselection")
        )
        return tuple(int(index) for index in selection)

    def search(self) -> None:
        self.refresh_notes(self.search_var.get().strip())

    def show_all(self) -> None:
        self.search_var.set("")
        self.refresh_notes()

    def show_selected_note(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        if _event is not None and _event.widget is not self.note_list:
            return
        selection = self.selected_note_indices()
        if not selection:
            return

        note = self.notes[selection[0]]
        self.selected_title.set(note[1])
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", tk.END)
        self.detail_text.insert("1.0", note[2])
        self.detail_text.configure(state="disabled")

    def edit_selected(self) -> None:
        selection = self.selected_note_indices()
        if not selection:
            messagebox.showinfo(
                "Select a note", "Choose a note to edit.", parent=self.root
            )
            return

        note_id, title, content = self.notes[selection[0]]
        self.editing_note_id = note_id
        self.add_frame.configure(text="Edit note")
        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, title)
        self.new_note_text.delete("1.0", tk.END)
        self.new_note_text.insert("1.0", content)
        self.save_button.configure(text="Update note")
        self.cancel_edit_button.grid(row=0, column=1, padx=(8, 0))
        self.status_var.set(f"Editing: {title}")
        self.title_entry.focus_set()

    def cancel_edit(self) -> None:
        self.editing_note_id = None
        self.add_frame.configure(text="Add a note")
        self.title_entry.delete(0, tk.END)
        self.new_note_text.delete("1.0", tk.END)
        self.save_button.configure(text="Save note")
        self.cancel_edit_button.grid_remove()
        self.status_var.set("Edit cancelled")

    def delete_selected(self) -> None:
        selection = self.selected_note_indices()
        if not selection:
            messagebox.showinfo(
                "Select a note", "Choose a note to delete.", parent=self.root
            )
            return

        note = self.notes[selection[0]]
        note_id, title = note[0], note[1]
        confirmed = messagebox.askyesno(
            "Delete note",
            f"Delete '{title}'? This cannot be undone.",
            parent=self.root,
        )
        if not confirmed:
            return

        try:
            deleted = delete_note(note_id)
        except sqlite3.Error as error:
            messagebox.showerror("Could not delete note", str(error), parent=self.root)
            return

        if not deleted:
            messagebox.showwarning(
                "Note not found",
                "This note no longer exists. The list will be refreshed.",
                parent=self.root,
            )
        if self.editing_note_id == note_id:
            self.cancel_edit()
        self.refresh_notes(self.search_var.get().strip())
        self.status_var.set("Note deleted" if deleted else "Notes refreshed")

    def clear_details(self) -> None:
        self.selected_title.set("Select a note")
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", tk.END)
        self.detail_text.configure(state="disabled")

    def save_note(self) -> None:
        title = self.title_entry.get().strip()
        content = self.new_note_text.get("1.0", "end-1c")
        if not title:
            messagebox.showwarning(
                "Title required", "Please enter a title for your note.", parent=self.root
            )
            self.title_entry.focus_set()
            return
        if not content.strip():
            messagebox.showwarning(
                "Note text required",
                "Please enter some text for your note.",
                parent=self.root,
            )
            self.new_note_text.focus_set()
            return

        was_editing = self.editing_note_id is not None
        updated = False
        saved_note_id: int | None = None
        try:
            if self.editing_note_id is None:
                add_note(title, content)
            else:
                saved_note_id = self.editing_note_id
                updated = update_note(saved_note_id, title, content)
        except sqlite3.Error as error:
            messagebox.showerror("Could not save note", str(error), parent=self.root)
            return

        self.cancel_edit()
        self.search_var.set("")
        if was_editing and not updated:
            messagebox.showwarning(
                "Note not found",
                "This note no longer exists. The list will be refreshed.",
                parent=self.root,
            )
        self.refresh_notes(select_id=saved_note_id if was_editing and updated else None)
        if was_editing:
            self.status_var.set("Note updated" if updated else "Notes refreshed")
        else:
            self.status_var.set("Note saved")
        self.title_entry.focus_set()

    def confirm_exit(self, event: tk.Event[tk.Misc] | None = None) -> str:
        if event is not None and event.keysym != "Escape":
            return "break"
        should_exit = messagebox.askyesno(
            "Exit Personal Notes Search",
            "Are you sure you want to exit?",
            parent=self.root,
        )
        if should_exit:
            self.root.destroy()
        return "break"


def main() -> None:
    root = tk.Tk()
    NotesApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
