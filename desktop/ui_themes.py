"""Neverklear desktop palettes. Zero network activity, no evidence preferences.

The source of truth remains Tk/ttk so forensic workflow functions are unchanged.
Themes never alter source records or case folders; only the selected theme name
is retained in per-user desktop UI preferences.
"""
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk

THEMES = {
    "Clean": {
        "bg": "#edf2f7", "panel": "#ffffff", "panel_alt": "#f5f8fb",
        "fg": "#182a3e", "muted": "#52647a", "accent": "#087f98",
        "accent_fg": "#ffffff", "border": "#c9d5df", "select": "#ccebf2",
        "select_fg": "#092f3c", "success": "#158267", "hover": "#dfedf2",
    },
    "Matrix": {
        "bg": "#060e0a", "panel": "#0c1d13", "panel_alt": "#112b1a",
        "fg": "#dbffe6", "muted": "#9cc9aa", "accent": "#39ee87",
        "accent_fg": "#07130c", "border": "#286342", "select": "#235b3b",
        "select_fg": "#eefff2", "success": "#54ffa2", "hover": "#193c28",
    },
    "Cherry Blossom": {
        "bg": "#fff5f8", "panel": "#ffffff", "panel_alt": "#fff0f5",
        "fg": "#45283b", "muted": "#72596a", "accent": "#b64979",
        "accent_fg": "#ffffff", "border": "#e7c5d3", "select": "#f8dbe8",
        "select_fg": "#50283c", "success": "#397e70", "hover": "#fce1eb",
    },
}
PREFERENCES = Path.home() / ".neverklear" / "mobile_forensics_ui.json"


def preference_theme(path=PREFERENCES):
    """Load only a recognized display theme; never retain case/phone details."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        chosen = data.get("theme")
        return chosen if chosen in THEMES else "Clean"
    except (OSError, ValueError, TypeError, AttributeError):
        return "Clean"


def save_theme(name, path=PREFERENCES):
    if name not in THEMES:
        raise ValueError("Unknown visual theme")
    settings = Path(path)
    settings.parent.mkdir(parents=True, exist_ok=True)
    pending = settings.with_suffix(".tmp")
    pending.write_text(json.dumps({"theme": name}, indent=2), encoding="utf-8")
    pending.replace(settings)


def palette(name):
    if name not in THEMES:
        raise ValueError("Unknown visual theme")
    return THEMES[name]


class ThemeController:
    def __init__(self, root):
        self.root = root
        self.style = ttk.Style(root)
        self.current = None
        self.menus = []

    def register_menu(self, menu):
        self.menus.append(menu)

    def apply(self, name, persist=True):
        colors = palette(name)
        st = self.style
        # clam is included in Tcl/Tk, independent of Windows theme engines.
        if st.theme_use() != "clam":
            st.theme_use("clam")
        bg, fg, panel = colors["bg"], colors["fg"], colors["panel"]
        border, accent = colors["border"], colors["accent"]
        st.configure(".", font=("Segoe UI", 10), background=bg, foreground=fg)
        st.configure("TFrame", background=panel)
        st.configure("Header.TFrame", background=panel)
        st.configure("TLabel", background=panel, foreground=fg)
        st.configure("Brand.TLabel", background=panel, foreground=accent,
                     font=("Segoe UI Semibold", 12))
        st.configure("Title.TLabel", background=panel, foreground=fg,
                     font=("Segoe UI Semibold", 21))
        st.configure("Subtitle.TLabel", background=panel, foreground=colors["muted"],
                     font=("Segoe UI", 10))
        st.configure("Muted.TLabel", background=panel, foreground=colors["muted"])
        st.configure("Status.TLabel", background=panel, foreground=colors["muted"])
        st.configure("Section.TLabel", background=panel, foreground=accent,
                     font=("Segoe UI Semibold", 11))
        st.configure("TLabelframe", background=panel, bordercolor=border,
                     borderwidth=1, relief="solid")
        st.configure("TLabelframe.Label", background=panel, foreground=accent,
                     font=("Segoe UI Semibold", 10))
        st.configure("TButton", padding=(13, 8), background=colors["panel_alt"],
                     foreground=fg, bordercolor=border, borderwidth=1)
        st.map("TButton",
               background=[("disabled", colors["panel_alt"]),
                           ("pressed", colors["hover"]), ("active", colors["hover"])],
               foreground=[("disabled", colors["muted"]), ("!disabled", fg)])
        st.configure("Accent.TButton", background=accent,
                     foreground=colors["accent_fg"], bordercolor=accent,
                     font=("Segoe UI Semibold", 10))
        st.map("Accent.TButton", background=[("active", accent)],
               foreground=[("!disabled", colors["accent_fg"]),
                           ("disabled", colors["muted"])])
        st.configure("TEntry", fieldbackground=panel, foreground=fg,
                     bordercolor=border, padding=6, insertcolor=fg)
        st.configure("TCombobox", fieldbackground=panel, foreground=fg,
                     background=panel, arrowcolor=accent, bordercolor=border,
                     padding=5)
        st.map("TCombobox", fieldbackground=[("readonly", panel)],
               foreground=[("readonly", fg)])
        st.configure("TCheckbutton", background=panel, foreground=fg, padding=4)
        st.map("TCheckbutton", background=[("active", panel)],
               foreground=[("active", fg)])
        st.configure("TRadiobutton", background=panel, foreground=fg)
        st.configure("Treeview", background=panel, fieldbackground=panel,
                     foreground=fg, rowheight=29, bordercolor=border,
                     font=("Segoe UI", 10))
        st.configure("Treeview.Heading", background=colors["panel_alt"],
                     foreground=fg, font=("Segoe UI Semibold", 10), padding=(7, 9))
        st.map("Treeview", background=[("selected", colors["select"])],
               foreground=[("selected", colors["select_fg"])])
        st.map("Treeview.Heading", background=[("active", colors["hover"])])
        st.configure("TNotebook", background=bg, borderwidth=0)
        st.configure("TNotebook.Tab", background=colors["panel_alt"],
                     foreground=colors["muted"], padding=(20, 12),
                     font=("Segoe UI Semibold", 10))
        st.map("TNotebook.Tab", background=[("selected", panel),
                                            ("active", colors["hover"])],
               foreground=[("selected", accent)])
        st.configure("TProgressbar", background=accent, troughcolor=colors["panel_alt"],
                     bordercolor=border)
        st.configure("TScrollbar", background=colors["panel_alt"], troughcolor=bg,
                     arrowcolor=accent)
        self.root.configure(bg=bg)
        self._native_widgets(self.root, colors)
        for menu in self.menus:
            self._native_widgets(menu, colors)
        self.current = name
        if persist:
            try:
                save_theme(name)
            except OSError:
                pass  # Themes remain usable even under restricted profiles.
        return colors

    def _native_widgets(self, parent, colors):
        for widget in (parent,) + tuple(parent.winfo_children()):
            if isinstance(widget, (tk.Text, tk.Listbox)):
                opts = dict(bg=colors["panel"], fg=colors["fg"],
                            selectbackground=colors["select"],
                            selectforeground=colors["select_fg"],
                            highlightbackground=colors["border"],
                            relief="flat", borderwidth=1)
                if isinstance(widget, tk.Text):
                    opts["insertbackground"] = colors["fg"]
                widget.configure(**opts)
            elif isinstance(widget, tk.Menu):
                widget.configure(background=colors["panel"], foreground=colors["fg"],
                                 activebackground=colors["select"],
                                 activeforeground=colors["select_fg"],
                                 tearoff=False)
            elif isinstance(widget, (tk.Frame, tk.Label)):
                widget.configure(background=colors["bg"])
        for child in parent.winfo_children():
            self._native_widgets(child, colors)
