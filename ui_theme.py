"""Visual theme and the folder rail for Tandao File Intelligence (Tkinter only)."""
from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from pathlib import Path

# Hanging-file cabinet palette: cool enamel surfaces, dark green ink.
SURFACE = "#EDF1EF"
SHEET = "#FFFFFF"
INK = "#17251F"
MUTED = "#55645D"
LINE = "#CBD4CF"
GREEN = "#1C6B4A"
GREEN_DARK = "#14523A"
SELECTED = "#D5E8DE"
AMBER = "#8A5000"

# Plastic label colours. Each keeps white text at 4.5:1 contrast or better.
CATEGORY_COLORS = {
    "Documents": "#2F5D8C",
    "Spreadsheets": "#4B6B1F",
    "Presentations": "#A8441B",
    "Images": "#7A3E86",
    "3D models": "#4A4FA3",
    "Video": "#A02C4A",
    "Audio": "#0E6B78",
    "Archives": "#6B5433",
    "Code": "#3D4457",
    "Other": "#75600F",
}

ASSETS = Path(__file__).resolve().parent / "assets"
ICON_SIZES = (16, 20, 24, 28, 32, 40, 48)

if sys.platform == "darwin":
    BODY_FONT = "Helvetica Neue"
    LABEL_FONT = "Helvetica Neue"
elif sys.platform.startswith("linux"):
    BODY_FONT = "DejaVu Sans"
    LABEL_FONT = "DejaVu Sans"
else:
    BODY_FONT = "Segoe UI"
    LABEL_FONT = "Bahnschrift"


def enable_high_dpi() -> None:
    """Render at native resolution on scaled Windows displays. Call before Tk()."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        # Group under this app in the taskbar rather than under python.exe.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Tandao.FileIntelligence")
    except (AttributeError, OSError):
        pass


def _mix(color: str, other: str, amount: float) -> str:
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def apply_theme(root: tk.Tk, px) -> None:
    """Style ttk widgets. ``px`` converts 96-DPI pixels to device pixels."""
    root.configure(bg=SURFACE)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        ".", background=SURFACE, foreground=INK, font=(BODY_FONT, 10),
        bordercolor=LINE, lightcolor=SURFACE, darkcolor=SURFACE,
        troughcolor=SURFACE, focuscolor=GREEN, selectbackground=GREEN, selectforeground=SHEET,
    )
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Title.TLabel", font=(LABEL_FONT, 17))
    style.configure("Status.TLabel", font=(BODY_FONT, 10))
    style.configure("Sheet.TFrame", background=SHEET)
    style.configure("Empty.TLabel", background=SHEET, font=(LABEL_FONT, 16))
    style.configure("EmptyHint.TLabel", background=SHEET, foreground=MUTED)

    def button(name, bg, fg, hover, pressed, border, font, padding):
        style.configure(
            name, background=bg, foreground=fg, bordercolor=border, lightcolor=bg, darkcolor=bg,
            borderwidth=1, relief="raised", font=font, padding=padding, anchor="center",
            focuscolor=fg, focusthickness=1,
        )
        states = [("disabled", SURFACE), ("pressed", pressed), ("active", hover)]
        style.map(
            name, background=states, lightcolor=states, darkcolor=states,
            foreground=[("disabled", "#7C8982")],
            bordercolor=[("disabled", LINE), ("focus", INK)],
            relief=[("pressed", "raised")],
        )

    button("TButton", SHEET, INK, "#F4F7F5", SELECTED, "#A9B6AF",
           (BODY_FONT, 10), (px(12), px(5)))
    button("Primary.TButton", GREEN, SHEET, "#23805A", GREEN_DARK, GREEN_DARK,
           (BODY_FONT, 11, "bold"), (px(22), px(9)))

    style.configure("TNotebook", background=SURFACE, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure(
        "TNotebook.Tab", background=SURFACE, foreground=MUTED, bordercolor=SURFACE,
        lightcolor=SURFACE, padding=(px(14), px(6)), font=(BODY_FONT, 10),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", SHEET), ("active", "#E1E8E4")],
        foreground=[("selected", INK), ("active", INK)],
        bordercolor=[("selected", LINE)], lightcolor=[("selected", SHEET)],
        padding=[("selected", (px(14), px(6)))], expand=[("selected", (0, 0, 0, 0))],
    )

    style.configure(
        "Treeview", background=SHEET, fieldbackground=SHEET, foreground=INK,
        bordercolor=LINE, lightcolor=SHEET, darkcolor=SHEET, borderwidth=1,
        rowheight=px(28), font=(BODY_FONT, 10),
    )
    style.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", INK)])
    style.configure(
        "Treeview.Heading", background=SHEET, foreground=MUTED, relief="flat",
        bordercolor=LINE, lightcolor=SHEET, darkcolor=SHEET,
        font=(BODY_FONT, 9), padding=(px(2), px(6)),
    )
    style.map("Treeview.Heading", background=[("active", SHEET)])

    for name in ("TEntry", "TCombobox"):
        style.configure(
            name, fieldbackground=SHEET, background=SHEET, bordercolor="#A9B6AF",
            lightcolor=SHEET, darkcolor=SHEET, padding=px(5), arrowcolor=INK, arrowsize=px(13),
            insertcolor=INK,
        )
        style.map(
            name, fieldbackground=[("disabled", SURFACE), ("readonly", SHEET)],
            lightcolor=[("disabled", SURFACE)], darkcolor=[("disabled", SURFACE)],
            background=[("disabled", SURFACE)],
            foreground=[("disabled", "#7C8982"), ("readonly", INK)],
            arrowcolor=[("disabled", "#A9B6AF")],
            bordercolor=[("disabled", LINE), ("focus", GREEN)],
            selectbackground=[("readonly", SHEET)], selectforeground=[("readonly", INK)],
        )
    root.option_add("*TCombobox*Listbox.background", SHEET)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECTED)
    root.option_add("*TCombobox*Listbox.selectForeground", INK)
    root.option_add("*TCombobox*Listbox.font", f"{{{BODY_FONT}}} 10")

    style.configure(
        "TCheckbutton", indicatorsize=px(14), indicatormargin=(0, 0, px(8), 0),
        indicatorbackground=SHEET, indicatorforeground=SHEET, upperbordercolor="#7C8982",
        lowerbordercolor="#7C8982",
    )
    style.map(
        "TCheckbutton", background=[("active", SURFACE)],
        indicatorbackground=[("selected", GREEN), ("disabled", SURFACE)],
    )
    style.configure(
        "Vertical.TScrollbar", background="#C3CEC8", troughcolor=SHEET, bordercolor=SHEET,
        lightcolor="#C3CEC8", darkcolor="#C3CEC8", arrowcolor=MUTED, arrowsize=px(12), gripcount=0,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("disabled", SHEET), ("active", "#A9B6AF")],
        lightcolor=[("disabled", SHEET)], darkcolor=[("disabled", SHEET)],
        arrowcolor=[("disabled", SHEET)],
    )
    style.configure(
        "Horizontal.TProgressbar", background=GREEN, troughcolor=LINE, bordercolor=LINE,
        lightcolor=GREEN, darkcolor=GREEN, borderwidth=0, arrowsize=px(4), gripcount=0,
    )


def set_app_icon(root: tk.Tk) -> None:
    """Use the app's own icon in the title bar and taskbar instead of Python's."""
    try:
        if os.name == "nt":
            root.iconbitmap(default=str(ASSETS / "icon.ico"))
        else:
            root.iconphoto(True, tk.PhotoImage(master=root, file=ASSETS / "icon.png"))
    except tk.TclError:
        pass


def load_icons(root: tk.Tk, px) -> dict[str, tk.PhotoImage]:
    """Cut the icon strip nearest to the display scale into named images.

    Returns an empty dict if the assets are missing, so the app still runs.
    """
    wanted = px(16)
    size = min(ICON_SIZES, key=lambda value: abs(value - wanted))
    try:
        strip = tk.PhotoImage(master=root, file=ASSETS / f"icons-{size}.png")
        names = (ASSETS / "icons.txt").read_text(encoding="utf-8").split("\n")
    except (OSError, tk.TclError):
        return {}
    icons = {}
    for index, name in enumerate(filter(None, names)):
        # Trailing space separates the icon from text; ttk has no gap option.
        image = tk.PhotoImage(master=root, width=size + px(6), height=size)
        image.tk.call(image, "copy", strip, "-from", index * size, 0, (index + 1) * size, size, "-to", 0, 0)
        icons[name] = image
    return icons


def category_icons(root: tk.Tk, px, icons) -> dict[str, tk.PhotoImage]:
    """One icon per category, falling back to a coloured label."""
    result = {}
    for name, color in CATEGORY_COLORS.items():
        image = icons.get(name)
        if image is None:
            image = tk.PhotoImage(master=root, width=px(14), height=px(14))
            image.put(color, to=(0, 0, px(8), px(14)))
        result[name] = image
    return result


class FolderRail(tk.Canvas):
    """Destination folders hanging from a rail.

    Shows how many files each folder will receive, filters the plan when a
    folder is chosen, and fills each folder as its files are moved.
    """

    def __init__(self, parent, categories, px, command, icons=None):
        super().__init__(
            parent, height=px(112), bg=SURFACE, highlightthickness=0, takefocus=1,
        )
        self.categories = list(categories)
        self.px = px
        self.command = command
        self.icons = icons or {}
        self.selected: str | None = None
        self.enabled = True
        self._counts: dict[str, int] | None = None
        self._available: set[str] = set()
        self._fill: dict[str, float] = {}
        self._hover: int | None = None
        self._cursor = 0
        self._label_font = tkfont.Font(self, family=LABEL_FONT, size=10)
        self._small_font = tkfont.Font(self, family="Bahnschrift SemiCondensed", size=9)
        self._tiny_font = tkfont.Font(self, family="Bahnschrift Condensed", size=9)
        self._count_font = tkfont.Font(self, family=LABEL_FONT, size=20)
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<FocusIn>", lambda _e: self._draw())
        self.bind("<FocusOut>", lambda _e: self._draw())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda _e: self._set_hover(None))
        self.bind("<Button-1>", self._on_click)
        self.bind("<Left>", lambda _e: self._move_cursor(-1))
        self.bind("<Right>", lambda _e: self._move_cursor(1))
        self.bind("<space>", lambda _e: self._toggle(self._cursor))
        self.bind("<Return>", lambda _e: self._toggle(self._cursor))

    def set_plan(self, counts, available=()):
        """``counts`` of files to move, or None before a scan has completed."""
        self._counts = counts
        self._available = set(available)
        self._fill = {}
        if self.selected not in self._available:
            self.selected = None
        self._draw()

    def set_fill(self, fractions):
        self._fill = dict(fractions)
        self._draw()

    def set_enabled(self, enabled):
        if enabled != self.enabled:
            self.enabled = enabled
            self._draw()

    def _index_at(self, x):
        width = max(self.winfo_width(), 1)
        index = int(x * len(self.categories) / width)
        return index if 0 <= index < len(self.categories) else None

    def _usable(self, index):
        return self.enabled and index is not None and self.categories[index] in self._available

    def _set_hover(self, index):
        index = index if self._usable(index) else None
        if index != self._hover:
            self._hover = index
            cursor = "pointinghand" if sys.platform == "darwin" else "hand2"
            self.configure(cursor=cursor if index is not None else "")
            self._draw()

    def _on_motion(self, event):
        self._set_hover(self._index_at(event.x))

    def _on_click(self, event):
        index = self._index_at(event.x)
        if index is not None:
            self._cursor = index
            self._toggle(index)

    def _move_cursor(self, step):
        self._cursor = (self._cursor + step) % len(self.categories)
        self._draw()

    def _toggle(self, index):
        if not self._usable(index):
            return
        name = self.categories[index]
        self.selected = None if self.selected == name else name
        self._draw()
        self.command(self.selected)

    def _draw(self):
        self.delete("all")
        px, width = self.px, self.winfo_width()
        if width < 10:
            return
        slot, gap = width / len(self.categories), px(8)
        rail_y = px(10)
        self.create_rectangle(0, rail_y, width, rail_y + px(3), fill="#A9B6AF", width=0)
        focused = self.focus_get() is self if self.winfo_viewable() else False
        for index, name in enumerate(self.categories):
            count = None if self._counts is None else self._counts.get(name, 0)
            usable = name in self._available
            chosen = name == self.selected
            color = CATEGORY_COLORS[name] if usable else "#6F7D76"
            # Chosen folders are pulled down from the rail, like pulling a file out.
            drop = px(6) if chosen else 0
            left = round(index * slot + gap / 2)
            right = round((index + 1) * slot - gap / 2)
            tab_top, body_top = px(18) + drop, px(42) + drop
            bottom = px(102) + drop
            for hook in (left + px(5), right - px(8)):
                self.create_rectangle(
                    hook, rail_y - px(3), hook + px(3), body_top, fill="#A9B6AF", width=0,
                )
            outline = color if chosen or index == self._hover else LINE
            self.create_rectangle(
                left, body_top, right, bottom, fill=SHEET if usable else SURFACE,
                outline=outline, width=px(2) if chosen else 1,
            )
            fraction = min(max(self._fill.get(name, 0.0), 0.0), 1.0)
            if fraction:
                top = bottom - (bottom - body_top) * fraction
                self.create_rectangle(
                    left + 1, top, right, bottom, fill=_mix(color, SHEET, 0.72), width=0,
                )
            room = right - left - px(28)
            label_font = next(
                (f for f in (self._label_font, self._small_font) if f.measure(name) <= room),
                self._tiny_font,
            )
            pad = px(6) if label_font is self._tiny_font else px(9)
            tab_right = min(right - px(8), left + pad + px(11) + label_font.measure(name))
            self.create_polygon(
                left, body_top, left, tab_top, tab_right, tab_top, tab_right + px(8), body_top,
                fill=color,
            )
            self.create_text(
                left + pad, (tab_top + body_top) // 2, text=name, anchor="w",
                fill=SHEET, font=label_font,
            )
            if count is not None:
                self.create_text(
                    left + px(10), (body_top + bottom) // 2, text=f"{count:,}", anchor="w",
                    fill=INK if usable else "#6F7D76", font=self._count_font,
                )
            icon = self.icons.get(name if usable else f"{name}/disabled")
            if icon is not None:
                self.create_image(right - px(4), (body_top + bottom) // 2, image=icon, anchor="e")
            if focused and index == self._cursor:
                self.create_rectangle(
                    left + px(3), body_top + px(3), right - px(3), bottom - px(3),
                    outline=INK, dash=(2, 2),
                )
