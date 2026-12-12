"""Szip 的窗口界面。"""

from __future__ import annotations

import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk
import tkinter.font as tkfont

from app import __version__
from app.engine import (
    ArchiveError,
    Cancelled,
    Result,
    format_bytes,
    format_speed,
    is_archive_name,
    level_caption,
    resolve_output_dir,
    suggest_filename,
)
from app import engine
from app.i18n import get_language, load_saved_language, t
from app.paths import error_log_path, settings_path

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _Root = TkinterDnD.Tk
    _DND = True
except Exception:
    _Root = tk.Tk
    DND_FILES = None
    _DND = False


BG = "#F7F8FA"
CARD = "#ffffff"
INK = "#1D2129"
MUTED = "#666E7B"
LINE = "#DCDFE6"
HEAD = "#E8EBF0"
TEAL = "#108070"
TEAL_DARK = "#149986"
DISABLED = "#99BBB6"
WHITE = "#ffffff"
OK = "#067647"
BAD = "#b42318"
HOVER_ROW = "#E6F3F0"
FONT = ("Microsoft YaHei UI", 11)
FONT_BOLD = ("Microsoft YaHei UI", 11, "bold")
FONT_HINT = ("Microsoft YaHei UI", 10)
FONT_FOOT = ("Microsoft YaHei UI", 9)


def choose_family(root: tk.Misc) -> str:
    names = set(tkfont.families(root))
    if "Segoe UI Variable" in names:
        return "Segoe UI Variable"
    if get_language() in ("zh", "zht", "ja", "ko"):
        for name in ("Microsoft YaHei UI", "Microsoft YaHei"):
            if name in names:
                return name
    for name in ("Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei"):
        if name in names:
            return name
    return "Microsoft YaHei UI"


def apply_fonts(root: tk.Misc) -> None:
    global FONT, FONT_BOLD, FONT_HINT, FONT_FOOT
    family = choose_family(root)
    FONT = (family, 11)
    FONT_BOLD = (family, 11, "bold")
    FONT_HINT = (family, 10)
    FONT_FOOT = (family, 9)


def icon_file() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", "")) / "szip.ico"
    return Path(__file__).resolve().parent.parent / "build" / "szip.ico"


def _hwnd(widget, outer: bool) -> int:
    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetAncestor.restype = ctypes.c_void_p
    hwnd = int(widget.winfo_id())
    if outer:
        root = user32.GetAncestor(hwnd, 2)
        if root:
            return int(root)
    return hwnd


def apply_sharp_icon(widget, path: Path) -> None:
    if not path.exists():
        return
    try:
        widget.iconbitmap(default=str(path))
    except tk.TclError:
        try:
            widget.iconbitmap(str(path))
        except tk.TclError:
            pass
    user32 = ctypes.windll.user32
    user32.LoadImageW.argtypes = [
        ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.LoadImageW.restype = ctypes.c_void_p
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
    user32.SendMessageW.restype = ctypes.c_void_p
    targets = {int(widget.winfo_id()), _hwnd(widget, True)}
    big = user32.LoadImageW(None, str(path), 1, user32.GetSystemMetrics(11), user32.GetSystemMetrics(12), 0x10)
    small = user32.LoadImageW(None, str(path), 1, user32.GetSystemMetrics(49), user32.GetSystemMetrics(50), 0x10)
    for hwnd in targets:
        if big:
            user32.SendMessageW(hwnd, 0x0080, 1, big)
        if small:
            user32.SendMessageW(hwnd, 0x0080, 0, small)
            user32.SendMessageW(hwnd, 0x0080, 2, small)


def round_widget(widget, radius_dip: int, outer: bool = False) -> None:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    user32.GetDpiForWindow.restype = ctypes.c_uint
    gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
    user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowRgn.restype = ctypes.c_int
    hwnd = _hwnd(widget, outer)
    try:
        dpi = user32.GetDpiForWindow(hwnd) or 96
    except Exception:
        dpi = 96
    radius = max(8, int(radius_dip * dpi / 96))
    if outer:
        rect = ctypes.wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width = rect.right - rect.left
        height = rect.bottom - rect.top
    else:
        width = int(widget.winfo_width())
        height = int(widget.winfo_height())
    if width < 16 or height < 16:
        return
    previous = getattr(widget, "_round_size", None)
    if previous == (width, height, radius, outer):
        return
    widget._round_size = (width, height, radius, outer)
    region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, radius * 2, radius * 2)
    user32.SetWindowRgn(hwnd, region, 1)


def keep_round(widget, radius_dip: int, outer: bool = False) -> None:
    def apply(_event=None) -> None:
        round_widget(widget, radius_dip, outer)

    widget.bind("<Configure>", apply, add="+")
    widget.after(60, apply)


def own_rounded_frame(root: tk.Misc, radius_dip: int = 22) -> None:
    """Remove the square system frame and clip the window itself to a round rectangle."""
    root.overrideredirect(True)
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowPos.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    user32.GetDpiForWindow.restype = ctypes.c_uint
    gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
    user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]

    def apply(_event=None) -> None:
        if _event is not None and _event.widget is not root:
            return
        width = int(root.winfo_width())
        height = int(root.winfo_height())
        if width < 40 or height < 40:
            return
        hwnd = int(root.winfo_id())
        try:
            dpi = user32.GetDpiForWindow(hwnd) or 96
        except Exception:
            dpi = 96
        radius = max(16, int(radius_dip * dpi / 96))
        if getattr(root, "_frame_size", None) == (width, height, radius):
            return
        root._frame_size = (width, height, radius)
        region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, radius * 2, radius * 2)
        user32.SetWindowRgn(hwnd, region, 1)

    def show_on_taskbar() -> None:
        hwnd = int(root.winfo_id())
        style = user32.GetWindowLongPtrW(hwnd, -20)
        style = (style & ~0x00000080) | 0x00040000
        user32.SetWindowLongPtrW(hwnd, -20, style)
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0027)

    root._reclip = apply
    root.bind("<Configure>", apply, add="+")
    root.after(20, apply)
    root.after(60, show_on_taskbar)
    root.after(100, apply)


def _round_points(x1, y1, x2, y2, radius):
    radius = max(1, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    return [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]


class SoftButton(tk.Canvas):
    def __init__(self, parent, text, command, *, kind="ghost", font=None):
        self.kind = kind
        self.command = command
        self.label = text
        self.font = font or FONT
        self._state = "normal"
        self._hover = False
        parent_bg = parent.cget("bg")
        width = tkfont.Font(font=self.font).measure(text) + 32
        super().__init__(
            parent,
            width=max(width, 72),
            height=34,
            highlightthickness=0,
            bd=0,
            bg=parent_bg,
            cursor="hand2",
        )
        self.bind("<Button-1>", self._press)
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<Configure>", lambda _event: self._paint())
        self._paint()

    def configure(self, cnf=None, **kw):
        if cnf:
            kw.update(cnf)
        if "state" in kw:
            self._state = kw.pop("state")
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
        if "text" in kw:
            self.label = kw.pop("text")
            width = tkfont.Font(font=self.font).measure(self.label) + 32
            super().configure(width=max(width, 72))
        if kw:
            super().configure(**kw)
        self._paint()
        return None

    config = configure

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._paint()

    def _press(self, _event=None) -> None:
        if self._state == "disabled":
            return
        self.command()

    def _colors(self):
        disabled = self._state == "disabled"
        if self.kind == "primary":
            fill = DISABLED if disabled else (TEAL_DARK if self._hover else TEAL)
            return fill, fill, WHITE
        if self.kind == "accent":
            if disabled:
                return "#F7F8FA", LINE, DISABLED
            fill = "#E6F3F0" if self._hover else WHITE
            return fill, TEAL, TEAL
        if disabled:
            return "#F7F8FA", LINE, DISABLED
        fill = "#F3F5F8" if self._hover else WHITE
        outline = TEAL if self._hover else LINE
        return fill, outline, INK

    def _paint(self) -> None:
        self.delete("all")
        width = max(int(self.winfo_width()), 8)
        height = max(int(self.winfo_height()), 8)
        fill, outline, fg = self._colors()
        self.create_rectangle(1, 1, width - 2, height - 2, fill=fill, outline=outline, width=1)
        self.create_text(width / 2, height / 2, text=self.label, fill=fg, font=self.font)


class DropZone(tk.Canvas):
    def __init__(self, parent, text: str):
        super().__init__(parent, height=52, highlightthickness=0, bd=0, bg=BG)
        self.caption = text
        self._hot = False
        self.bind("<Configure>", lambda _event: self._paint())
        self._paint()

    def set_hot(self, hot: bool) -> None:
        self._hot = hot
        self._paint()

    def _paint(self) -> None:
        self.delete("all")
        width = max(int(self.winfo_width()), 8)
        height = max(int(self.winfo_height()), 8)
        outline = TEAL if self._hot else LINE
        fill = "#E6F3F0" if self._hot else CARD
        self.create_rectangle(
            2, 2, width - 3, height - 3, fill=fill, outline=outline, width=1, dash=(5, 4)
        )
        self.create_text(
            width / 2,
            height / 2,
            text=self.caption,
            fill=TEAL if self._hot else MUTED,
            font=FONT_HINT,
        )


def enable_windows_dpi() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Szip.App.1")
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.paths: dict[str, Path] = {}
        self.auto_name = ""
        self.busy = False
        self.closing = False
        self.cancel = threading.Event()
        self.events: queue.Queue = queue.Queue()
        self.job_started = 0.0
        self.last_output: Path | None = None
        self.output_dir = tk.StringVar()
        self.filename = tk.StringVar()
        self.level = tk.DoubleVar(value=3)
        self.job_action = "compress"
        self._hover_iid = None
        self.status = tk.StringVar()
        self.result_text = tk.StringVar(value="")
        self._load_settings()
        self._build()
        self._refresh_name()
        self._set_idle_status()
        self.root.after(40, self._poll)

    def _build(self) -> None:
        root = self.root
        apply_fonts(root)
        root.title(t("window_title"))
        root.configure(bg=BG)
        root.minsize(820, 480)
        root.geometry("980x640+8+8")
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        icon = icon_file()
        root.after(80, lambda: apply_sharp_icon(root, icon))
        menu = tk.Menu(root)
        help_menu = tk.Menu(menu, tearoff=0)
        help_menu.add_command(label=t("about_title"), command=self._about)
        menu.add_cascade(label=t("help"), menu=help_menu)
        root.configure(menu=menu)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Treeview",
            rowheight=30,
            font=FONT_HINT,
            borderwidth=0,
            background=CARD,
            fieldbackground=CARD,
            foreground=INK,
        )
        style.configure(
            "Treeview.Heading",
            font=FONT_HINT,
            foreground=MUTED,
            background=HEAD,
            relief="flat",
        )
        style.map(
            "Treeview",
            background=[("selected", TEAL)],
            foreground=[("selected", WHITE)],
        )
        style.map("Treeview.Heading", background=[("active", HEAD)])
        style.configure(
            "teal.Horizontal.TProgressbar",
            troughcolor=HEAD,
            background=TEAL,
            bordercolor=HEAD,
            lightcolor=TEAL,
            darkcolor=TEAL,
        )
        style.layout("level.Horizontal.TScale", style.layout("Horizontal.TScale"))
        style.configure(
            "level.Horizontal.TScale",
            background=TEAL,
            troughcolor=HEAD,
            bordercolor=TEAL,
            lightcolor=TEAL,
            darkcolor="#0C6558",
            sliderlength=18,
            gripcount=0,
        )
        style.map(
            "level.Horizontal.TScale",
            background=[("active", TEAL_DARK), ("!active", TEAL)],
            troughcolor=[("active", HEAD)],
        )

        accent = tk.Frame(root, bg=TEAL, height=4)
        accent.pack(fill="x")
        accent.pack_propagate(False)

        body = tk.Frame(root, bg=BG)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1, minsize=96)

        tools = tk.Frame(body, bg=BG)
        tools.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.add_file_btn = self._button(tools, t("add_file"), self._add_files)
        self.add_dir_btn = self._button(tools, t("add_dir"), self._add_dir)
        self.remove_btn = self._button(tools, t("remove"), self._remove_selected)
        self.clear_btn = self._button(tools, t("clear"), self._clear)
        for button in (self.add_file_btn, self.add_dir_btn, self.remove_btn, self.clear_btn):
            button.pack(side="left", padx=(0, 8))

        zone_text = t("drop_zone") if _DND else t("drop_hint_plain")
        self.drop_zone = DropZone(body, zone_text)
        self.drop_zone.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        if _DND:
            try:
                self.drop_zone.drop_target_register(DND_FILES)
                self.drop_zone.dnd_bind("<<Drop>>", self._on_drop_compress)
                self.drop_zone.dnd_bind("<<DragEnter>>", lambda _event: self.drop_zone.set_hot(True))
                self.drop_zone.dnd_bind("<<DragLeave>>", lambda _event: self.drop_zone.set_hot(False))
            except tk.TclError:
                pass

        table_wrap = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1, bd=0)
        columns = ("kind", "size", "path")
        self.tree = ttk.Treeview(
            table_wrap, columns=columns, show="headings", selectmode="extended", height=2
        )
        self.tree.heading("kind", text=t("col_kind"))
        self.tree.heading("size", text=t("col_size"))
        self.tree.heading("path", text=t("col_path"))
        self.tree.column("kind", width=90, anchor="center", stretch=False)
        self.tree.column("size", width=110, anchor="e", stretch=False)
        self.tree.column("path", width=560, anchor="w")
        self.tree.tag_configure("odd", background="#F4F6F8")
        self.tree.tag_configure("even", background=CARD)
        self.tree.tag_configure("hover", background=HOVER_ROW)
        scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll.set, xscrollcommand=xscroll.set)
        table_wrap.columnconfigure(0, weight=1)
        table_wrap.rowconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        self.empty_label = tk.Label(table_wrap, text=t("list_empty"), bg=CARD, fg=MUTED, font=FONT_HINT)
        self.tree.bind("<Delete>", lambda _event: self._remove_selected())
        self.tree.bind("<Motion>", self._on_tree_motion)
        self.tree.bind("<Leave>", lambda _event: self._on_tree_motion(None))
        self._hover_iid = None
        if _DND:
            try:
                self.tree.drop_target_register(DND_FILES)
                self.tree.dnd_bind("<<Drop>>", self._on_drop)
                table_wrap.drop_target_register(DND_FILES)
                table_wrap.dnd_bind("<<Drop>>", self._on_drop)
            except tk.TclError:
                pass

        options = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1, bd=0)
        inner = tk.Frame(options, bg=CARD)
        inner.pack(fill="x", padx=12, pady=6)

        tk.Label(inner, text=t("level"), bg=CARD, fg=INK, font=FONT).grid(row=0, column=0, sticky="w")
        self.level_scale = ttk.Scale(
            inner,
            from_=1,
            to=10,
            orient="horizontal",
            variable=self.level,
            command=self._on_level,
            style="level.Horizontal.TScale",
        )
        self.level_scale.grid(row=0, column=1, sticky="ew", padx=12)
        self.level_label = tk.Label(inner, text="", bg=CARD, fg=TEAL, font=FONT_BOLD, width=14, anchor="w")
        self.level_label.grid(row=0, column=2, sticky="w")

        tk.Label(inner, text=t("out_dir"), bg=CARD, fg=INK, font=FONT).grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.dir_entry = self._rounded_entry(inner, self.output_dir)
        self.dir_entry.grid(row=1, column=1, sticky="ew", padx=12, pady=(6, 0), ipady=4)
        self.browse_btn = self._button(inner, t("browse"), self._browse_dir)
        self.browse_btn.grid(row=1, column=2, sticky="w", pady=(6, 0))

        tk.Label(inner, text=t("out_name"), bg=CARD, fg=INK, font=FONT).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.name_entry = self._rounded_entry(inner, self.filename)
        self.name_entry.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=(6, 0), ipady=4)
        inner.columnconfigure(1, weight=1)
        self._on_level(str(self.level.get()))
        table_wrap.grid(row=2, column=0, sticky="nsew")
        options.grid(row=3, column=0, sticky="ew", pady=(8, 0))

        foot = tk.Label(
            root,
            text=t("footer", version=__version__),
            bg=BG,
            fg=MUTED,
            font=FONT_FOOT,
            anchor="e",
            padx=16,
            pady=2,
        )
        foot.pack(side="bottom", fill="x")

        actions = tk.Frame(root, bg=BG)
        actions.pack(side="bottom", fill="x")
        action_inner = tk.Frame(actions, bg=BG)
        action_inner.pack(fill="x", padx=18, pady=(4, 2))
        self.compress_btn = self._button(action_inner, t("compress"), self._start_compress, kind="primary")
        self.decompress_btn = self._button(action_inner, t("extract"), self._start_decompress, kind="accent")
        self.cancel_btn = self._button(action_inner, t("cancel"), self._cancel)
        self.open_btn = self._button(action_inner, t("reveal"), self._reveal)
        self.compress_btn.pack(side="left", padx=(0, 8))
        self.decompress_btn.pack(side="left", padx=(0, 8))
        self.cancel_btn.pack(side="left", padx=(0, 8))
        self.open_btn.pack(side="left")
        self.cancel_btn.configure(state="disabled")
        self.open_btn.configure(state="disabled")

        status_wrap = tk.Frame(root, bg=BG)
        status_wrap.pack(side="bottom", fill="x", padx=18, pady=(6, 0))
        self.bar = ttk.Progressbar(status_wrap, style="teal.Horizontal.TProgressbar", maximum=1000)
        self.bar.pack(fill="x", pady=(0, 2))
        tk.Label(status_wrap, textvariable=self.status, bg=BG, fg=INK, font=FONT, anchor="w").pack(fill="x")
        self.result_label = tk.Label(
            status_wrap,
            textvariable=self.result_text,
            bg=BG,
            fg=MUTED,
            font=FONT_HINT,
            anchor="nw",
            justify="left",
            wraplength=400,
        )
        self.result_label.bind("<Configure>", self._fit_result_wrap)

        body.pack(fill="both", expand=True, padx=18, pady=(10, 4))
        self._sync_empty()

        root.geometry("980x640+8+8")

    def _install_caption(self, root, title: str) -> None:
        bar = tk.Frame(root, bg=WHITE, height=44)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        picture = icon_file().with_name("szip-title.png")
        holders = [bar]
        if picture.exists():
            try:
                image = tk.PhotoImage(file=str(picture)).subsample(2, 2)
                root._caption_icon = image
                icon = tk.Label(bar, image=image, bg=WHITE, bd=0)
                icon.pack(side="left", padx=(16, 8))
                holders.append(icon)
            except tk.TclError:
                pass
        label = tk.Label(bar, text=title, bg=WHITE, fg=INK, font=FONT_BOLD)
        label.pack(side="left")
        holders.append(label)
        close = self._caption_button(bar, "×", self._on_close, danger=True)
        close.pack(side="right")
        minus = self._caption_button(bar, "—", self._minimize)
        minus.pack(side="right")
        help_label = tk.Label(bar, text=t("help"), bg=WHITE, fg=MUTED, font=FONT, cursor="hand2")
        help_label.pack(side="right", padx=(0, 6))
        help_label.bind("<Button-1>", lambda _event: self._about() or "break")
        help_label.bind("<Enter>", lambda _event: help_label.configure(fg=TEAL))
        help_label.bind("<Leave>", lambda _event: help_label.configure(fg=MUTED))
        for holder in holders:
            holder.bind("<Button-1>", self._drag_start)
            holder.bind("<B1-Motion>", self._drag_move)

    def _caption_button(self, parent, text, command, danger=False):
        button = tk.Label(parent, text=text, bg=WHITE, fg=INK, width=4, font=("Segoe UI", 16), cursor="hand2")

        def enter(_event) -> None:
            button.configure(bg="#E81123" if danger else HEAD, fg=WHITE if danger else INK)

        def leave(_event) -> None:
            button.configure(bg=WHITE, fg=INK)

        button.bind("<Enter>", enter)
        button.bind("<Leave>", leave)
        button.bind("<Button-1>", lambda _event: command() or "break")
        return button

    def _drag_start(self, event) -> None:
        self._drag_at = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _drag_move(self, event) -> None:
        dx, dy = self._drag_at
        self.root.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _minimize(self) -> None:
        self.root.overrideredirect(False)
        self.root.iconify()

        def restore(_event=None) -> None:
            self.root.overrideredirect(True)
            self.root._frame_size = None
            reclip = getattr(self.root, "_reclip", None)
            if reclip is not None:
                self.root.after(30, reclip)
            self.root.unbind("<Map>", token)

        token = self.root.bind("<Map>", restore, add="+")

    def _rounded_entry(self, parent, variable):
        return tk.Entry(
            parent,
            textvariable=variable,
            font=FONT,
            relief="solid",
            bd=1,
            highlightthickness=0,
            bg=WHITE,
            fg=INK,
            insertbackground=INK,
        )

    def _button(self, parent, text, command, primary=False, kind=None):
        if kind is None:
            kind = "primary" if primary else "ghost"
        font = FONT_BOLD if kind == "primary" else FONT
        return SoftButton(parent, text, command, kind=kind, font=font)

    def _on_level(self, value: str) -> None:
        level = min(10, max(1, int(round(float(value)))))
        label = getattr(self, "level_label", None)
        if label is not None:
            label.configure(text=f"{level} · {level_caption(level)}")

    def _chosen_level(self) -> int:
        return min(10, max(1, int(round(float(self.level.get())))))

    def _add_files(self) -> None:
        selected = filedialog.askopenfilenames(title=t("pick_files"))
        self._add_paths(selected)

    def _add_dir(self) -> None:
        selected = filedialog.askdirectory(title=t("pick_dir"))
        if selected:
            self._add_paths([selected])

    def _browse_dir(self) -> None:
        selected = filedialog.askdirectory(title=t("pick_out"))
        if selected:
            self.output_dir.set(selected)
            self._save_settings()

    def _on_drop(self, event) -> None:
        try:
            dropped = self.root.tk.splitlist(event.data)
        except tk.TclError:
            dropped = [event.data]
        self._add_paths(dropped)

    def _on_drop_compress(self, event) -> None:
        self.drop_zone.set_hot(False)
        if self.busy:
            return
        self._on_drop(event)
        if self._current_paths():
            self.root.after(40, self._start_compress)

    def _add_paths(self, values) -> None:
        added = False
        for value in values:
            text = str(value).strip().strip("{}")
            if not text:
                continue
            path = Path(text)
            if not path.exists():
                continue
            key = os.path.normcase(str(path.resolve()))
            if key in self.paths:
                continue
            self.paths[key] = path
            kind = t("kind_dir") if path.is_dir() else (t("kind_archive") if is_archive_name(path) else t("kind_file"))
            size = "—" if path.is_dir() else format_bytes(path.stat().st_size)
            self.tree.insert("", "end", iid=key, values=(kind, size, str(path)))
            added = True
        if added:
            self._fit_path_column()
            self._refresh_name()
            self._set_idle_status()
        self._paint_rows()

    def _fit_result_wrap(self, _event=None) -> None:
        width = int(self.result_label.winfo_width())
        if width < 80:
            return
        target = width - 8
        if int(float(self.result_label.cget("wraplength"))) != target:
            self.result_label.configure(wraplength=target)

    def _fit_path_column(self) -> None:
        font = tkfont.Font(font=FONT_HINT)
        widest = 180
        for iid in self.tree.get_children():
            values = self.tree.item(iid, "values")
            if len(values) >= 3:
                widest = max(widest, font.measure(str(values[2])) + 36)
        self.tree.column("path", width=widest, minwidth=180, stretch=True)

    def _selected_keys(self) -> list[str]:
        return list(self.tree.selection())

    def _remove_selected(self) -> None:
        if self.busy:
            return
        keys = self._selected_keys()
        if not keys:
            return
        for key in keys:
            self.paths.pop(key, None)
            if self.tree.exists(key):
                self.tree.delete(key)
        self._refresh_name()
        self._set_idle_status()
        self._paint_rows()

    def _clear(self) -> None:
        if self.busy:
            return
        self.paths.clear()
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        self.filename.set("")
        self.auto_name = ""
        self._hover_iid = None
        self._set_idle_status()
        self._paint_rows()

    def _paint_rows(self) -> None:
        hover = self._hover_iid
        for index, iid in enumerate(self.tree.get_children()):
            tags = ["odd" if index % 2 else "even"]
            if iid == hover:
                tags.append("hover")
            self.tree.item(iid, tags=tuple(tags))
        self._sync_empty()

    def _sync_empty(self) -> None:
        if self.tree.get_children():
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.62, anchor="center")

    def _on_tree_motion(self, event) -> None:
        row = None
        if event is not None:
            row = self.tree.identify_row(event.y) or None
        if row == self._hover_iid:
            return
        self._hover_iid = row
        self._paint_rows()

    def _current_paths(self) -> list[Path]:
        ordered = []
        for key in self.tree.get_children():
            path = self.paths.get(key)
            if path is not None:
                ordered.append(path)
        return ordered

    def _refresh_name(self) -> None:
        suggestion = suggest_filename(self._current_paths())
        current = self.filename.get().strip()
        if current in ("", self.auto_name):
            self.filename.set(suggestion)
            self.auto_name = suggestion

    def _set_idle_status(self) -> None:
        if self.busy:
            return
        paths = self._current_paths()
        if not paths:
            self.status.set(t("wait"))
            return
        if all(is_archive_name(path) for path in paths):
            self.status.set(t("selected_archives", count=len(paths)))
            return
        self.status.set(t("selected_items", count=len(paths)))

    def _output_directory(self) -> Path | None:
        text = self.output_dir.get().strip()
        if not text:
            return None
        return Path(text)

    def _destination(self) -> Path:
        paths = self._current_paths()
        folder = resolve_output_dir(paths, self._output_directory())
        name = self.filename.get().strip() or suggest_filename(paths)
        if Path(name).name != name or name in ("", ".", ".."):
            raise ArchiveError(t("bad_name"))
        return folder / name

    def _start_compress(self) -> None:
        if self.busy:
            return
        paths = self._current_paths()
        if not paths:
            messagebox.showinfo(t("name"), t("need_items"))
            return
        try:
            dest = self._destination()
        except ArchiveError as exc:
            messagebox.showerror(t("name"), str(exc))
            return
        if dest.exists():
            if not messagebox.askyesno(t("overwrite_title"), t("overwrite_body", path=dest)):
                return
        self._save_settings()
        self._run_job(
            "compress",
            lambda progress, cancel: engine.compress(
                paths, dest, self._chosen_level(), progress, cancel
            ),
        )

    def _start_decompress(self) -> None:
        if self.busy:
            return
        paths = self._current_paths()
        if not paths:
            messagebox.showinfo(t("name"), t("need_archive"))
            return
        if any(path.is_dir() for path in paths):
            messagebox.showinfo(t("name"), t("extract_files_only"))
            return
        if not all(is_archive_name(path) for path in paths):
            messagebox.showinfo(t("name"), t("mixed"))
            return
        try:
            folder = resolve_output_dir(paths, self._output_directory())
        except ArchiveError as exc:
            messagebox.showerror(t("name"), str(exc))
            return
        self._save_settings()
        self._run_job(
            "decompress",
            lambda progress, cancel: engine.decompress(paths, folder, progress, cancel),
        )

    def _run_job(self, action: str, work) -> None:
        self.busy = True
        self.closing = False
        self.job_action = action
        label = t("working_extract") if action == "decompress" else t("working_compress")
        self.cancel = threading.Event()
        self.job_started = __import__("time").perf_counter()
        self._set_busy(True)
        self.bar.configure(value=0)
        self.status.set(label)
        self.result_text.set("")
        self.result_label.configure(fg=MUTED)

        def runner() -> None:
            try:
                result = work(self._progress_from_thread, self.cancel)
                self.events.put(("done", result))
            except Cancelled:
                self.events.put(("cancelled", None))
            except ArchiveError as exc:
                self.events.put(("error", str(exc)))
            except Exception as exc:
                self._write_error_log()
                self.events.put(("error", f"出现意外错误：{exc}"))

        threading.Thread(target=runner, daemon=True, name="szip-job").start()

    def _progress_from_thread(self, done: int, total: int) -> None:
        self.events.put(("progress", done, total))

    def _cancel(self) -> None:
        if self.busy:
            self.cancel.set()
            self.status.set(t("working_cancel") + "…")

    def _poll(self) -> None:
        try:
            while True:
                kind, *payload = self.events.get_nowait()
                if kind == "progress":
                    self._show_progress(payload[0], payload[1])
                elif kind == "done":
                    self._finish(payload[0])
                elif kind == "error":
                    self._fail(payload[0])
                elif kind == "cancelled":
                    self._stopped()
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(40, self._poll)

    def _show_progress(self, done: int, total: int) -> None:
        if total > 0:
            fraction = min(1.0, done / total)
            self.bar.configure(value=int(fraction * 1000))
            percent = int(fraction * 100)
            amount = f"{format_bytes(done)} / {format_bytes(total)}"
        else:
            percent = 0
            amount = format_bytes(done)
        elapsed = max(__import__("time").perf_counter() - self.job_started, 0.001)
        speed = format_speed(done / elapsed) if done else "—"
        if self.cancel.is_set():
            prefix = t("working_cancel")
        elif self.job_action == "decompress":
            prefix = t("working_extract")
        else:
            prefix = t("working_compress")
        self.status.set(f"{prefix}…  {percent}%    {amount}    {speed}")

    def _finish(self, result: Result) -> None:
        self._set_busy(False)
        self.bar.configure(value=1000)
        self.last_output = result.output_path
        self.open_btn.configure(state="normal")
        if result.action == "compress":
            ratio = ""
            if result.input_bytes > 0:
                percent = result.output_bytes / result.input_bytes * 100
                ratio = t("ratio", percent=f"{percent:.1f}")
            headline = t(
                "compress_done",
                src=format_bytes(result.input_bytes),
                dst=format_bytes(result.output_bytes),
                ratio=ratio,
                seconds=f"{result.elapsed:.2f}",
                speed=format_speed(result.speed_bps),
            )
        else:
            headline = t(
                "extract_done",
                src=format_bytes(result.input_bytes),
                dst=format_bytes(result.output_bytes),
                seconds=f"{result.elapsed:.2f}",
                speed=format_speed(result.speed_bps),
            )
        self.status.set(t("done"))
        self.result_label.configure(fg=OK)
        self.result_text.set(headline + "\n" + t("output_line", path=result.output_path))
        if not self.result_label.winfo_ismapped():
            self.result_label.pack(fill="x", pady=(2, 0))
        if self.closing:
            self.root.destroy()

    def _fail(self, message: str) -> None:
        self._set_busy(False)
        self.bar.configure(value=0)
        self.status.set(t("failed"))
        self.result_label.configure(fg=BAD)
        self.result_text.set(message)
        if not self.result_label.winfo_ismapped():
            self.result_label.pack(fill="x", pady=(2, 0))
        if self.closing:
            self.root.destroy()
            return
        messagebox.showerror(t("name"), message)

    def _stopped(self) -> None:
        self._set_busy(False)
        self.bar.configure(value=0)
        self.status.set(t("cancelled"))
        self.result_label.configure(fg=MUTED)
        if not self.result_label.winfo_ismapped():
            self.result_label.pack(fill="x", pady=(2, 0))
        if self.job_action == "decompress":
            self.result_text.set(t("cancel_extract"))
        else:
            self.result_text.set(t("cancel_compress"))
        if self.closing:
            self.root.destroy()

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (
            self.add_file_btn,
            self.add_dir_btn,
            self.remove_btn,
            self.clear_btn,
            self.compress_btn,
            self.decompress_btn,
            self.browse_btn,
            self.level_scale,
            self.dir_entry,
            self.name_entry,
        ):
            try:
                widget.configure(state=state)
            except tk.TclError:
                pass
        self.cancel_btn.configure(state="normal" if busy else "disabled")
        if busy:
            self.open_btn.configure(state="disabled")

    def _reveal(self) -> None:
        path = self.last_output
        if path is None or not path.exists():
            messagebox.showinfo(t("name"), t("no_output"))
            return
        target = str(path if path.is_dir() else path.parent)
        if path.is_file():
            subprocess.Popen(["explorer", "/select,", os.path.normpath(str(path))])
            return
        os.startfile(target)  # type: ignore[attr-defined]

    def _on_close(self) -> None:
        if self.busy:
            if not messagebox.askokcancel(t("exit_title"), t("exit_body")):
                return
            self.closing = True
            self.cancel.set()
            self.status.set(t("exiting"))
            return
        self._save_settings()
        self.root.destroy()

    def _about(self) -> None:
        messagebox.showinfo(t("about_title"), __version__)

    def _load_settings(self) -> None:
        try:
            data = json.loads(settings_path().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(data.get("output_dir"), str):
            self.output_dir.set(data["output_dir"])
        level = data.get("level")
        if isinstance(level, int) and 1 <= level <= 22:
            self.level.set(min(10, level))

    def _save_settings(self) -> None:
        data = {
            "output_dir": self.output_dir.get().strip(),
            "level": self._chosen_level(),
            "language": get_language(),
        }
        try:
            settings_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _write_error_log(self) -> None:
        log = error_log_path()
        try:
            log.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass


def run(extra_paths=None) -> None:
    enable_windows_dpi()
    load_saved_language()
    root = _Root()
    app = App(root)
    if extra_paths:
        app._add_paths(extra_paths)
    root.mainloop()
