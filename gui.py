"""Personal Notes Search - dark-themed Tkinter desktop app."""

from __future__ import annotations

import ctypes
import sqlite3
import sys
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from functools import partial
from tkinter import ttk
from typing import Literal, cast

from notes_db import (
    Note,
    add_note,
    count_notes,
    delete_note,
    find_match_spans,
    list_notes,
    search_notes,
    update_note,
)

ThemeName = Literal["dark", "light"]

THEMES: dict[ThemeName, dict[str, str]] = {
    "dark": {
        "bg": "#15171b",
        "field": "#1f2329",
        "row_odd": "#262b34",
        "border": "#333a45",
        "text": "#e7eaef",
        "muted": "#8f98a6",
        "accent": "#3a7bf2",
        "accent_hover": "#5a93ff",
        "accent_text": "#ffffff",
        "select": "#2b4b80",
        "select_text": "#f2f6ff",
        "danger": "#ff7b72",
        "danger_hover": "#ff9c95",
        "match": "#7a5f00",
        "match_text": "#fff3c4",
        "button": "#262b33",
        "button_hover": "#323945",
        "scroll": "#3c4552",
        "scroll_hover": "#4d5868",
    },
    "light": {
        "bg": "#f1f4f8",
        "field": "#ffffff",
        "row_odd": "#f2f5fa",
        "border": "#c9d1dc",
        "text": "#18202c",
        "muted": "#5f6b7a",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_text": "#ffffff",
        "select": "#cfe0ff",
        "select_text": "#0f2552",
        "danger": "#c0392b",
        "danger_hover": "#992d22",
        "match": "#ffe289",
        "match_text": "#1b1f24",
        "button": "#e4e9f0",
        "button_hover": "#d3dae4",
        "scroll": "#b9c3d1",
        "scroll_hover": "#9aa8bb",
    },
}

SEARCH_DELAY_MS = 160


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _set_dark_titlebar(window: tk.Misc, dark: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        value = ctypes.c_int(1 if dark else 0)
        # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE (Win10 2004+), 19 = older builds.
        for attribute in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)
            )
        flags = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # redraw frame only
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, flags)
    except Exception:
        pass


def _configure_optional(widget: tk.Misc, **options: str) -> None:
    try:
        widget.configure(**options)
    except tk.TclError:
        pass


class NotesApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root: tk.Tk = root
        self.root.title("Personal Notes Search")
        self.root.geometry("1060x720")
        self.root.minsize(820, 560)

        self.theme: ThemeName = "dark"
        self.notes: list[Note] = []
        self.current_note_id: int | None = None
        self.editing_note_id: int | None = None
        self._edit_snapshot: tuple[str, str] | None = None
        self._search_after_id: str | None = None
        self._detail_wraplength = 380
        self._note_font = tkfont.Font(family="Segoe UI", size=11)
        self._title_text_width = 0
        self._title_column_width = 220
        self._list_viewport_width = 300

        self.search_var: tk.StringVar = tk.StringVar()
        self.selected_title: tk.StringVar = tk.StringVar(value="Select a note")
        self.meta_var: tk.StringVar = tk.StringVar(value="")
        self.status_var: tk.StringVar = tk.StringVar(value="Ready")
        self.theme_button_var: tk.StringVar = tk.StringVar(value="Light theme")

        self.build_interface()
        self.apply_theme("dark")
        self.search_var.trace_add("write", self._on_search_changed)
        self._update_placeholder()
        self.refresh_notes()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.title_entry.focus_set()

    # ------------------------------------------------------------------ layout
    def build_interface(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        # Header
        header = ttk.Frame(container)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.columnconfigure(0, weight=1)
        title_box = ttk.Frame(header)
        title_box.grid(row=0, column=0, sticky="w")
        ttk.Label(title_box, text="Personal Notes Search", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            title_box,
            text="Quick notes, searchable in an instant",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))
        self.theme_button = ttk.Button(
            header,
            textvariable=self.theme_button_var,
            command=self.toggle_theme,
        )
        self.theme_button.grid(row=0, column=1, sticky="e")

        # Search bar
        search_bar = ttk.Frame(container)
        search_bar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        search_bar.columnconfigure(0, weight=1)
        self.search_entry = ttk.Entry(
            search_bar, textvariable=self.search_var, style="Search.TEntry"
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search_entry.bind("<Return>", self.search_on_enter)
        self.search_entry.bind("<Escape>", self._search_escape)
        self.placeholder_label = ttk.Label(
            self.search_entry,
            text="Search notes by title or content…  (Ctrl+F)",
            style="Placeholder.TLabel",
            cursor="xterm",
            takefocus=0,
        )
        self.placeholder_label.bind("<Button-1>", self._focus_search_click)
        ttk.Button(search_bar, text="Show all", command=self.show_all).grid(
            row=0, column=1
        )

        # Notes area
        notes_area = ttk.Frame(container)
        notes_area.grid(row=2, column=0, sticky="nsew", pady=(0, 12))
        # uniform="panes" keeps the 2:3 split stable even when a long note title widens the list column.
        notes_area.columnconfigure(0, weight=2, minsize=290, uniform="panes")
        notes_area.columnconfigure(1, weight=3, minsize=360, uniform="panes")
        notes_area.rowconfigure(0, weight=1)

        list_frame = ttk.LabelFrame(notes_area, text="Notes", padding=10)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.note_list = ttk.Treeview(
            list_frame,
            columns=("number", "title"),
            show="",
            selectmode="browse",
            style="Notes.Treeview",
            height=8,
        )
        self.note_list.column(
            "number", width=46, minwidth=46, stretch=False, anchor="center"
        )
        self.note_list.column(
            "title", width=self._title_column_width, minwidth=160, stretch=False, anchor="w"
        )
        self.note_list.grid(row=0, column=0, sticky="nsew")
        self.note_list.bind("<<TreeviewSelect>>", self.show_selected_note)
        self.note_list.bind("<Double-Button-1>", self._on_list_double_click)
        self.note_list.bind("<Delete>", self._on_delete_key)
        self.note_list.bind("<Configure>", self._resize_title_column)
        list_vscroll = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.note_list.yview
        )
        list_vscroll.grid(row=0, column=1, sticky="ns")
        list_hscroll = ttk.Scrollbar(
            list_frame, orient="horizontal", command=self.note_list.xview
        )
        list_hscroll.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.note_list.configure(
            yscrollcommand=list_vscroll.set, xscrollcommand=list_hscroll.set
        )

        detail_frame = ttk.LabelFrame(notes_area, text="Note details", padding=10)
        detail_frame.grid(row=0, column=1, sticky="nsew")
        detail_frame.rowconfigure(1, weight=1)
        detail_frame.columnconfigure(0, weight=1)

        detail_header = ttk.Frame(detail_frame)
        detail_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        detail_header.columnconfigure(0, weight=1)
        header_title_box = ttk.Frame(detail_header)
        header_title_box.grid(row=0, column=0, sticky="ew")
        header_title_box.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(
            header_title_box,
            textvariable=self.selected_title,
            style="Heading.TLabel",
            justify="left",
            wraplength=self._detail_wraplength,
        )
        self.title_label.grid(row=0, column=0, sticky="w")
        self.meta_label = ttk.Label(
            header_title_box,
            textvariable=self.meta_var,
            style="Meta.TLabel",
            justify="left",
            wraplength=self._detail_wraplength,
        )
        self.meta_label.grid(row=1, column=0, sticky="w", pady=(1, 0))
        self.detail_buttons = ttk.Frame(detail_header)
        self.detail_buttons.grid(row=0, column=1, sticky="ne", padx=(8, 0))
        self.copy_button = ttk.Button(
            self.detail_buttons, text="Copy", command=self.copy_selected
        )
        self.copy_button.grid(row=0, column=0)
        self.edit_button = ttk.Button(
            self.detail_buttons, text="Edit", command=self.edit_selected
        )
        self.edit_button.grid(row=0, column=1, padx=(6, 0))
        self.delete_button = ttk.Button(
            self.detail_buttons,
            text="Delete",
            style="Danger.TButton",
            command=self.delete_selected,
        )
        self.delete_button.grid(row=0, column=2, padx=(6, 0))
        detail_header.bind("<Configure>", self._resize_detail_header)

        self.detail_text = tk.Text(
            detail_frame,
            wrap="word",
            height=10,
            state="disabled",
            font=("Segoe UI", 11),
            relief="flat",
            borderwidth=0,
            padx=12,
            pady=10,
            spacing2=3,
            spacing3=2,
            highlightthickness=1,
        )
        self.detail_text.grid(row=1, column=0, sticky="nsew")
        detail_scrollbar = ttk.Scrollbar(
            detail_frame,
            orient="vertical",
            command=partial(self.scroll_widget, self.detail_text, "y"),
        )
        detail_scrollbar.grid(row=1, column=1, sticky="ns")
        self.detail_text.configure(yscrollcommand=detail_scrollbar.set)

        # Add / edit form
        self.add_frame = ttk.LabelFrame(container, text="Add a note", padding=12)
        self.add_frame.grid(row=3, column=0, sticky="ew")
        self.add_frame.columnconfigure(0, weight=1)
        form = ttk.Frame(self.add_frame)
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="Title", style="Field.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 10)
        )
        self.title_entry = ttk.Entry(form, style="Field.TEntry")
        self.title_entry.grid(row=0, column=1, sticky="ew")
        self.title_entry.bind("<Return>", self._title_enter)
        ttk.Label(form, text="Note", style="Field.TLabel").grid(
            row=1, column=0, sticky="nw", padx=(0, 10), pady=(8, 0)
        )
        self.new_note_text = tk.Text(
            form,
            height=4,
            wrap="word",
            font=("Segoe UI", 11),
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
            spacing2=2,
            highlightthickness=1,
            undo=True,
        )
        self.new_note_text.grid(row=1, column=1, sticky="ew", pady=(8, 0))
        self.new_note_text.bind("<Control-Return>", self.save_note)
        self.new_note_text.bind("<Control-s>", self.save_note)

        form_footer = ttk.Frame(form)
        form_footer.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        form_footer.columnconfigure(0, weight=1)
        ttk.Label(
            form_footer,
            text="Ctrl+S or Ctrl+Enter to save  ·  Esc to cancel",
            style="Hint.TLabel",
        ).grid(row=0, column=0, sticky="w")
        form_buttons = ttk.Frame(form_footer)
        form_buttons.grid(row=0, column=1, sticky="e")
        self.save_button = ttk.Button(
            form_buttons, text="Save note", style="Accent.TButton", command=self.save_note
        )
        self.save_button.grid(row=0, column=0)
        self.cancel_edit_button = ttk.Button(
            form_buttons, text="Cancel edit", command=self.cancel_edit
        )

        # Status bar
        status_bar = ttk.Frame(container)
        status_bar.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        status_bar.columnconfigure(0, weight=1)
        ttk.Label(
            status_bar, textvariable=self.status_var, style="Status.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            status_bar,
            text="Ctrl+N new  ·  Ctrl+F search  ·  Ctrl+E edit  ·  Ctrl+S save",
            style="Status.TLabel",
        ).grid(row=0, column=1, sticky="e")

        self._set_detail_actions_enabled(False)

    def _resize_title_column(self, event: tk.Event[tk.Misc] | None = None) -> None:
        """Fit the title column to the widest title so long titles can be scrolled into view."""
        width = event.width if event is not None else self.note_list.winfo_width()
        if width > 1:
            self._list_viewport_width = width
        number_width = 46
        viewport_width = self._list_viewport_width - number_width - 2
        wanted = max(viewport_width, self._title_text_width + 36, 160)
        if wanted != self._title_column_width:
            self._title_column_width = wanted
            self.note_list.column("title", width=wanted)

    def _resize_detail_header(self, event: tk.Event[tk.Misc]) -> None:
        available = max(
            140, event.width - self.detail_buttons.winfo_reqwidth() - 14
        )
        if available != self._detail_wraplength:
            self._detail_wraplength = available
            self.title_label.configure(wraplength=available)
            self.meta_label.configure(wraplength=available)

    # ------------------------------------------------------------------ theme
    def apply_theme(self, theme: ThemeName) -> None:
        self.theme = theme
        p = THEMES[theme]
        style = ttk.Style(self.root)
        style.theme_use("clam")
        base_font = ("Segoe UI", 10)

        style.configure(
            ".",
            background=p["bg"],
            foreground=p["text"],
            font=base_font,
            bordercolor=p["border"],
            darkcolor=p["bg"],
            lightcolor=p["bg"],
            troughcolor=p["field"],
            focuscolor=p["accent"],
            selectbackground=p["select"],
            selectforeground=p["select_text"],
            fieldbackground=p["field"],
            insertcolor=p["text"],
        )
        style.configure("TFrame", background=p["bg"])
        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 18, "bold"),
            background=p["bg"],
            foreground=p["text"],
        )
        style.configure(
            "Subtitle.TLabel",
            font=("Segoe UI", 9),
            background=p["bg"],
            foreground=p["muted"],
        )
        style.configure(
            "Heading.TLabel",
            font=("Segoe UI", 13, "bold"),
            background=p["bg"],
            foreground=p["text"],
        )
        style.configure(
            "Meta.TLabel",
            font=("Segoe UI", 9),
            background=p["bg"],
            foreground=p["muted"],
        )
        style.configure(
            "Field.TLabel",
            font=("Segoe UI", 10, "bold"),
            background=p["bg"],
            foreground=p["text"],
        )
        style.configure(
            "Hint.TLabel",
            font=("Segoe UI", 9),
            background=p["bg"],
            foreground=p["muted"],
        )
        style.configure(
            "Status.TLabel",
            font=("Segoe UI", 9),
            background=p["bg"],
            foreground=p["muted"],
        )
        style.configure(
            "Placeholder.TLabel",
            background=p["field"],
            foreground=p["muted"],
            font=("Segoe UI", 11),
        )
        style.configure(
            "TLabelframe",
            background=p["bg"],
            bordercolor=p["border"],
            lightcolor=p["bg"],
            darkcolor=p["bg"],
            relief="solid",
            borderwidth=1,
        )
        style.configure(
            "TLabelframe.Label",
            background=p["bg"],
            foreground=p["accent"],
            font=("Segoe UI", 9, "bold"),
        )

        style.configure(
            "TButton",
            background=p["button"],
            foreground=p["text"],
            bordercolor=p["border"],
            lightcolor=p["button"],
            darkcolor=p["button"],
            relief="flat",
            padding=(12, 6),
            font=base_font,
        )
        style.map(
            "TButton",
            background=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            lightcolor=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            darkcolor=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            foreground=[("disabled", p["muted"])],
            bordercolor=[("focus", p["accent"])],
        )
        style.configure(
            "Accent.TButton",
            background=p["accent"],
            foreground=p["accent_text"],
            bordercolor=p["accent"],
            lightcolor=p["accent"],
            darkcolor=p["accent"],
        )
        style.map(
            "Accent.TButton",
            background=[
                ("disabled", p["field"]),
                ("pressed", p["accent_hover"]),
                ("active", p["accent_hover"]),
            ],
            lightcolor=[
                ("disabled", p["field"]),
                ("pressed", p["accent_hover"]),
                ("active", p["accent_hover"]),
            ],
            darkcolor=[
                ("disabled", p["field"]),
                ("pressed", p["accent_hover"]),
                ("active", p["accent_hover"]),
            ],
            foreground=[
                ("disabled", p["muted"]),
                ("active", p["accent_text"]),
                ("pressed", p["accent_text"]),
            ],
            bordercolor=[("disabled", p["border"]), ("focus", p["text"])],
        )
        style.configure(
            "Danger.TButton", background=p["button"], foreground=p["danger"]
        )
        style.map(
            "Danger.TButton",
            background=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            lightcolor=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            darkcolor=[
                ("disabled", p["field"]),
                ("pressed", p["select"]),
                ("active", p["button_hover"]),
            ],
            foreground=[
                ("disabled", p["muted"]),
                ("active", p["danger_hover"]),
                ("pressed", p["danger_hover"]),
            ],
            bordercolor=[("focus", p["accent"])],
        )

        style.configure(
            "TEntry",
            fieldbackground=p["field"],
            foreground=p["text"],
            insertcolor=p["text"],
            bordercolor=p["border"],
            lightcolor=p["field"],
            darkcolor=p["field"],
            padding=(9, 6),
            relief="flat",
        )
        style.map(
            "TEntry",
            fieldbackground=[("disabled", p["bg"])],
            foreground=[("disabled", p["muted"])],
            bordercolor=[("focus", p["accent"])],
            lightcolor=[("focus", p["accent"])],
            darkcolor=[("focus", p["accent"])],
        )
        style.configure("Field.TEntry", padding=(10, 7), font=("Segoe UI", 11))
        style.configure("Search.TEntry", padding=(12, 8), font=("Segoe UI", 11))

        for orient in ("Vertical", "Horizontal"):
            name = f"{orient}.TScrollbar"
            style.configure(
                name,
                troughcolor=p["field"],
                background=p["scroll"],
                bordercolor=p["field"],
                lightcolor=p["scroll"],
                darkcolor=p["scroll"],
                arrowcolor=p["muted"],
                gripcount=0,
                relief="flat",
                arrowsize=12,
            )
            style.map(
                name,
                background=[
                    ("pressed", p["scroll_hover"]),
                    ("active", p["scroll_hover"]),
                ],
                lightcolor=[
                    ("pressed", p["scroll_hover"]),
                    ("active", p["scroll_hover"]),
                ],
                darkcolor=[
                    ("pressed", p["scroll_hover"]),
                    ("active", p["scroll_hover"]),
                ],
                arrowcolor=[("pressed", p["text"]), ("active", p["text"])],
            )

        # Numbered, roomy note rows: no tree column, no border, alternating row shading.
        style.layout("Notes.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure(
            "Notes.Treeview",
            background=p["field"],
            fieldbackground=p["field"],
            foreground=p["text"],
            bordercolor=p["field"],
            lightcolor=p["field"],
            darkcolor=p["field"],
            borderwidth=0,
            relief="flat",
            rowheight=38,
            font=("Segoe UI", 11),
        )
        style.map(
            "Notes.Treeview",
            background=[("selected", p["select"])],
            foreground=[("selected", p["select_text"])],
        )
        self.note_list.tag_configure("even", background=p["field"])
        self.note_list.tag_configure("odd", background=p["row_odd"])

        # Classic tk widgets do not follow ttk styles.
        self.root.configure(bg=p["bg"])
        for widget, focus_color in (
            (self.detail_text, p["border"]),
            (self.new_note_text, p["accent"]),
        ):
            widget.configure(
                background=p["field"],
                foreground=p["text"],
                insertbackground=p["text"],
                selectbackground=p["select"],
                selectforeground=p["select_text"],
                highlightbackground=p["border"],
                highlightcolor=focus_color,
                highlightthickness=1,
                relief="flat",
                borderwidth=0,
            )
            _configure_optional(widget, inactiveselectbackground=p["select"])
        self.detail_text.tag_configure(
            "match", background=p["match"], foreground=p["match_text"]
        )
        self.detail_text.tag_configure("placeholder", foreground=p["muted"])

        self.theme_button_var.set("Light theme" if theme == "dark" else "Dark theme")
        _set_dark_titlebar(self.root, theme == "dark")

    def toggle_theme(self) -> None:
        self.apply_theme("light" if self.theme == "dark" else "dark")

    # ------------------------------------------------------------------ dialogs
    def _dialog(
        self,
        title: str,
        message: str,
        *,
        confirm_text: str = "OK",
        cancel_text: str | None = None,
        danger: bool = False,
    ) -> bool:
        p = THEMES[self.theme]
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title(title)
        dialog.configure(bg=p["bg"])
        dialog.resizable(False, False)
        dialog.transient(self.root)

        state = {"confirmed": False, "closed": False}

        def close(confirmed: bool) -> None:
            if state["closed"]:
                return
            state["closed"] = True
            state["confirmed"] = confirmed
            try:
                dialog.grab_release()
            except tk.TclError:
                pass
            dialog.destroy()

        body = ttk.Frame(dialog, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=title, style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            body, text=message, style="TLabel", wraplength=400, justify="left"
        ).pack(anchor="w", pady=(8, 18))
        actions = ttk.Frame(body)
        actions.pack(anchor="e")
        primary = ttk.Button(
            actions,
            text=confirm_text,
            style="Danger.TButton" if danger else "Accent.TButton",
            command=lambda: close(True),
        )
        primary.pack(side="right")
        cancel_button: ttk.Button | None = None
        if cancel_text is not None:
            cancel_button = ttk.Button(
                actions, text=cancel_text, command=lambda: close(False)
            )
            cancel_button.pack(side="right", padx=(0, 8))

        def on_return(_event: tk.Event[tk.Misc]) -> str:
            if cancel_button is not None and dialog.focus_get() is cancel_button:
                close(False)
            else:
                close(True)
            return "break"

        primary.bind("<Return>", on_return)
        primary.bind("<KP_Enter>", on_return)
        if cancel_button is not None:
            cancel_button.bind("<Return>", on_return)
            cancel_button.bind("<KP_Enter>", on_return)
        dialog.bind("<Return>", on_return)
        dialog.bind("<KP_Enter>", on_return)
        dialog.bind("<Escape>", lambda _event: close(False))
        dialog.protocol("WM_DELETE_WINDOW", lambda: close(False))

        dialog.update_idletasks()
        width = max(440, dialog.winfo_reqwidth())
        height = dialog.winfo_reqheight()
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - height) // 3)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.deiconify()
        _set_dark_titlebar(dialog, self.theme == "dark")
        try:
            dialog.wait_visibility()
            dialog.grab_set()
        except tk.TclError:
            pass
        primary.focus_set()
        self.root.wait_window(dialog)
        return state["confirmed"]

    def _info(self, title: str, message: str) -> None:
        self._dialog(title, message, confirm_text="OK")

    def _error(self, title: str, message: str) -> None:
        self._dialog(title, message, confirm_text="OK")

    def _confirm(
        self,
        title: str,
        message: str,
        *,
        confirm_text: str = "OK",
        cancel_text: str = "Cancel",
        danger: bool = False,
    ) -> bool:
        return self._dialog(
            title,
            message,
            confirm_text=confirm_text,
            cancel_text=cancel_text,
            danger=danger,
        )

    # ------------------------------------------------------------------ search
    def _update_placeholder(self) -> None:
        if self.search_var.get():
            self.placeholder_label.place_forget()
        else:
            self.placeholder_label.place(x=13, rely=0.5, anchor="w")

    def _on_search_changed(self, *_args: str) -> None:
        self._update_placeholder()
        if self._search_after_id is not None:
            self.root.after_cancel(self._search_after_id)
        self._search_after_id = self.root.after(SEARCH_DELAY_MS, self.search)

    def _set_query(self, value: str) -> None:
        self.search_var.set(value)
        if self._search_after_id is not None:
            self.root.after_cancel(self._search_after_id)
            self._search_after_id = None

    def current_query(self) -> str:
        return self.search_var.get().strip()

    def search(self) -> None:
        self._search_after_id = None
        self.refresh_notes(self.current_query())

    def search_now(self) -> None:
        if self._search_after_id is not None:
            self.root.after_cancel(self._search_after_id)
            self._search_after_id = None
        self.refresh_notes(self.current_query())

    def search_on_enter(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.search_now()
        return "break"

    def show_all(self) -> None:
        self._set_query("")
        self.refresh_notes("")

    def _search_escape(self, _event: tk.Event[tk.Misc]) -> str | None:
        if self.current_query():
            self.show_all()
            return "break"
        return None

    def _focus_search_click(self, _event: tk.Event[tk.Misc]) -> str:
        self.search_entry.focus_set()
        return "break"

    def _focus_search(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)
        return "break"

    # ------------------------------------------------------------------ notes list
    def refresh_notes(
        self,
        query: str = "",
        select_id: int | None = None,
        select_index: int | None = None,
        status: str | None = None,
    ) -> None:
        keep_id = select_id if select_id is not None else self.current_note_id
        try:
            self.notes = search_notes(query) if query else list_notes()
            total = count_notes() if query else len(self.notes)
        except sqlite3.Error as error:
            self._error("Could not load notes", str(error))
            return

        self.note_list.delete(*self.note_list.get_children())
        title_widths: list[int] = []
        for index, note in enumerate(self.notes):
            number = f"{index + 1:02d}" if index < 99 else str(index + 1)
            title = note[1].replace("\n", " ")
            title_widths.append(self._note_font.measure(title))
            self.note_list.insert(
                "",
                "end",
                iid=str(index),
                values=(number, title),
                tags=("odd" if index % 2 else "even",),
            )
        self._title_text_width = max(title_widths, default=0)
        self._resize_title_column()
        self.note_list.xview_moveto(0.0)

        target_index: int | None = None
        if keep_id is not None:
            for index, note in enumerate(self.notes):
                if note[0] == keep_id:
                    target_index = index
                    break
        if target_index is None and self.notes:
            # Auto-select the first visible note (newest, or best search result).
            fallback = 0 if select_index is None else select_index
            target_index = max(0, min(fallback, len(self.notes) - 1))

        if target_index is not None:
            iid = str(target_index)
            self.note_list.selection_set(iid)
            self.note_list.focus(iid)
            self.note_list.see(iid)
            self.show_selected_note()
        else:
            placeholder_title, placeholder_text = self._empty_state(query)
            self.clear_details(placeholder_text, placeholder_title)

        if status is not None:
            self.status_var.set(status)
        elif query:
            self.status_var.set(
                f"{len(self.notes)} of {total} notes match “{self._shorten(query, 32)}”"
            )
        else:
            count = len(self.notes)
            self.status_var.set("1 note" if count == 1 else f"{count} notes")

    @staticmethod
    def _shorten(text: str, limit: int) -> str:
        return text if len(text) <= limit else text[: limit - 1] + "…"

    def _empty_state(self, query: str) -> tuple[str, str]:
        if query:
            return (
                "No matches",
                f"No notes match “{query}”.\nTry another keyword, or press “Show all”.",
            )
        if not self.notes:
            return (
                "No notes yet",
                "Write your first note in the form below, then press “Save note”.",
            )
        return ("Select a note", "Select a note from the list to read it here.")

    def scroll_widget(self, widget: tk.Widget, axis: str, *arguments: str) -> None:
        self.root.tk.call(widget, f"{axis}view", *arguments)

    def selected_note_indices(self) -> tuple[int, ...]:
        selection = cast(tuple[str, ...], self.note_list.selection())
        return tuple(
            int(iid)
            for iid in selection
            if iid.isdigit() and 0 <= int(iid) < len(self.notes)
        )

    def show_selected_note(self, event: tk.Event[tk.Misc] | None = None) -> None:
        if event is not None and event.widget is not self.note_list:
            return
        selection = self.selected_note_indices()
        if not selection:
            return

        note = self.notes[selection[0]]
        note_id, title, content, updated_at = note
        self.current_note_id = note_id
        self.selected_title.set(title)
        self.meta_var.set(self._note_meta(content, updated_at))

        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", tk.END)
        if content.strip():
            self.detail_text.insert("1.0", content)
            for start, end in find_match_spans(content, self.current_query()):
                self.detail_text.tag_add("match", f"1.0+{start}c", f"1.0+{end}c")
        else:
            self.detail_text.insert("1.0", "This note is empty.", ("placeholder",))
        self.detail_text.configure(state="disabled")
        self.detail_text.yview_moveto(0.0)
        self._set_detail_actions_enabled(True)

    @staticmethod
    def _note_meta(content: str, updated_at: str | None) -> str:
        words = len(content.split())
        characters = len(content)
        parts: list[str] = []
        if updated_at:
            parts.append(f"Updated {updated_at[:16]}")
        parts.append("1 word" if words == 1 else f"{words} words")
        parts.append("1 character" if characters == 1 else f"{characters} characters")
        return " · ".join(parts)

    def _set_detail_actions_enabled(self, enabled: bool) -> None:
        for button in (self.copy_button, self.edit_button, self.delete_button):
            button.state(["!disabled"] if enabled else ["disabled"])

    def clear_details(
        self, placeholder: str | None = None, title: str = "Select a note"
    ) -> None:
        self.current_note_id = None
        self.selected_title.set(title)
        self.meta_var.set("")
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", tk.END)
        if placeholder is not None:
            self.detail_text.insert("1.0", placeholder, ("placeholder",))
        self.detail_text.configure(state="disabled")
        self._set_detail_actions_enabled(False)

    def _on_list_double_click(self, _event: tk.Event[tk.Misc]) -> str:
        self.edit_selected()
        return "break"

    def _on_delete_key(self, _event: tk.Event[tk.Misc]) -> str:
        self.delete_selected()
        return "break"

    def copy_selected(self) -> None:
        selection = self.selected_note_indices()
        if not selection:
            self._info("Select a note", "Choose a note to copy first.")
            return
        content = self.notes[selection[0]][2]
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.status_var.set("Copied note to clipboard")

    # ------------------------------------------------------------------ form
    def _form_values(self) -> tuple[str, str]:
        return self.title_entry.get(), self.new_note_text.get("1.0", "end-1c")

    def _form_dirty(self) -> bool:
        title, content = self._form_values()
        if self.editing_note_id is not None:
            return self._edit_snapshot is not None and (title, content) != self._edit_snapshot
        return bool(title.strip() or content.strip())

    def _reset_form(self) -> None:
        self.editing_note_id = None
        self._edit_snapshot = None
        self.add_frame.configure(text="Add a note")
        self.title_entry.delete(0, tk.END)
        self.new_note_text.delete("1.0", tk.END)
        self.new_note_text.edit_reset()
        self.save_button.configure(text="Save note")
        self.cancel_edit_button.grid_remove()

    def _title_enter(self, _event: tk.Event[tk.Misc]) -> str:
        self.new_note_text.focus_set()
        return "break"

    def edit_selected(self) -> None:
        selection = self.selected_note_indices()
        if not selection:
            self._info("Select a note", "Choose a note to edit first.")
            return
        note_id, title, content, _ = self.notes[selection[0]]
        if self._form_dirty() and not self._confirm(
            "Discard unsaved text",
            "The form has unsaved text. Discard it and edit the selected note?",
            confirm_text="Discard",
            danger=True,
        ):
            return

        self.editing_note_id = note_id
        self._edit_snapshot = (title, content)
        self.add_frame.configure(text=f"Edit note #{note_id}")
        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, title)
        self.new_note_text.delete("1.0", tk.END)
        self.new_note_text.insert("1.0", content)
        self.new_note_text.edit_reset()
        self.save_button.configure(text="Update note")
        self.cancel_edit_button.grid(row=0, column=1, padx=(8, 0))
        self.status_var.set(f"Editing note #{note_id}: {self._shorten(title, 40)}")
        self.title_entry.focus_set()
        self.title_entry.icursor(tk.END)

    def cancel_edit(self) -> None:
        was_editing = self.editing_note_id is not None
        if was_editing and self._form_dirty() and not self._confirm(
            "Discard changes",
            "Discard the changes you made to this note?",
            confirm_text="Discard",
            danger=True,
        ):
            return
        self._reset_form()
        self.status_var.set("Edit cancelled" if was_editing else "Ready")
        self.title_entry.focus_set()

    def new_note(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        if self._form_dirty() and not self._confirm(
            "Discard unsaved text",
            "The form already has text. Clear it and start a new note?",
            confirm_text="Discard",
            danger=True,
        ):
            return "break"
        self._reset_form()
        self.status_var.set("New note")
        self.title_entry.focus_set()
        return "break"

    def delete_selected(self) -> None:
        selection = self.selected_note_indices()
        if not selection:
            self._info("Select a note", "Choose a note to delete first.")
            return
        index = selection[0]
        note_id, title = self.notes[index][0], self.notes[index][1]
        confirmed = self._confirm(
            "Delete note",
            f"Delete “{title}”?\nThis cannot be undone.",
            confirm_text="Delete",
            danger=True,
        )
        if not confirmed:
            return

        try:
            deleted = delete_note(note_id)
        except sqlite3.Error as error:
            self._error("Could not delete note", str(error))
            return

        if self.editing_note_id == note_id:
            self._reset_form()
        if not deleted:
            self._info(
                "Note not found",
                "This note no longer exists. The list will be refreshed.",
            )
            self.refresh_notes(self.current_query(), status="Notes refreshed")
            return
        self.refresh_notes(self.current_query(), select_index=index, status="Note deleted")

    def save_note(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        title = self.title_entry.get().strip()
        content = self.new_note_text.get("1.0", "end-1c")
        if not title:
            self._info("Title required", "Please enter a title for your note.")
            self.title_entry.focus_set()
            return "break"
        if not content.strip():
            self._info("Note text required", "Please enter some text for your note.")
            self.new_note_text.focus_set()
            return "break"

        was_editing = self.editing_note_id is not None
        updated = False
        saved_id: int | None = None
        try:
            if self.editing_note_id is None:
                saved_id = add_note(title, content)
            else:
                saved_id = self.editing_note_id
                updated = update_note(saved_id, title, content)
        except sqlite3.Error as error:
            self._error("Could not save note", str(error))
            return "break"

        self._reset_form()
        if was_editing and not updated:
            self._info(
                "Note not found",
                "This note no longer exists. The list will be refreshed.",
            )
            self.refresh_notes(self.current_query(), status="Notes refreshed")
            return "break"

        self.refresh_notes(self.current_query(), select_id=saved_id)
        if saved_id is not None and self.current_note_id != saved_id:
            # The saved note is hidden by the active filter: clear it so the note stays visible.
            self._set_query("")
            self.refresh_notes("", select_id=saved_id)
        self.status_var.set("Note updated" if was_editing else "Note saved")
        self.title_entry.focus_set()
        return "break"

    # ------------------------------------------------------------------ exit & shortcuts
    def on_close(self) -> None:
        if self._form_dirty() and not self._confirm(
            "Exit Personal Notes Search",
            "You have unsaved text in the form. Exit without saving it?",
            confirm_text="Exit",
            danger=True,
        ):
            return
        self.root.destroy()

    def on_escape(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        if self.editing_note_id is not None:
            self.cancel_edit()
        else:
            self.on_close()
        return "break"

    def _bind_ctrl(
        self, key: str, handler: Callable[[tk.Event[tk.Misc]], object]
    ) -> None:
        self.root.bind(f"<Control-{key.lower()}>", handler)
        self.root.bind(f"<Control-{key.upper()}>", handler)

    def _bind_shortcuts(self) -> None:
        self._bind_ctrl("f", self._focus_search)
        self._bind_ctrl("n", self.new_note)
        self._bind_ctrl("s", self.save_note)
        self._bind_ctrl("e", self._edit_shortcut)
        self.root.bind("<Escape>", self.on_escape)
        self.root.bind("<F5>", self._refresh_shortcut)

    def _edit_shortcut(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.edit_selected()
        return "break"

    def _refresh_shortcut(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.refresh_notes(self.current_query())
        return "break"


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    NotesApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
