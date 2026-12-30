"""Präzisions-Taschenrechner – Windows-Rechner-Optik mit einstellbarer Genauigkeit.

Start: pythonw taschenrechner.py
"""

from __future__ import annotations

import json
import shutil
import sys
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from typing import Callable, Optional

import calc_engine as ce


APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "einstellungen.json"

# Windows 11 Rechner: heller, ruhiger Look.
BG = "#f3f3f3"
WHITE = "#ffffff"
TEXT = "#1a1a1a"
MUTED = "#6b6b6b"
BORDER = "#d0d0d0"
BUTTON_BG = "#ffffff"
FUNC_BG = "#f7f7f7"
OP_BG = "#ececec"
HOVER = "#e6e6e6"
PRESSED = "#dcdcdc"
ACCENT = "#0067c0"
ACCENT_HOVER = "#005aa7"
ACCENT_LIGHT = "#dbe8f7"
ACCENT_DARK = "#004b8d"
DISABLED = "#a8a8a8"
ERROR_RED = "#a61b1b"

FONT = "Segoe UI"


def load_settings() -> dict:
    settings = {
        "decimals": ce.DEFAULT_DECIMALS,
        "angle_mode": "DEG",
        "scientific": False,
    }
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            d = int(data.get("decimals", ce.DEFAULT_DECIMALS))
            settings["decimals"] = max(ce.MIN_DECIMALS, min(ce.MAX_DECIMALS, d))
            mode = data.get("angle_mode", "DEG")
            if mode in ce.ANGLE_MODES:
                settings["angle_mode"] = mode
            settings["scientific"] = bool(data.get("scientific", False))
    except Exception:
        pass
    return settings


def save_settings(settings: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def shorten_middle(text: str, limit: int = 78) -> str:
    if len(text) <= limit:
        return text
    keep = limit - 1
    left = keep // 2
    right = keep - left
    return text[:left] + "…" + text[-right:]


def display_font_size(text: str, is_error: bool = False) -> int:
    n = len(text)
    if is_error:
        if n <= 18:
            return 18
        if n <= 40:
            return 14
        return 11
    if n <= 8:
        return 32
    if n <= 14:
        return 28
    if n <= 24:
        return 22
    if n <= 48:
        return 17
    if n <= 130:
        return 14
    if n <= 220:
        return 11
    if n <= 600:
        return 9
    if n <= 1600:
        return 8
    return 7


def round_fill(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, color: str) -> None:
    """Runder, gefüllter Rechteckbereich aus Rechtecken und Kreisen."""
    r = max(0.0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    if r <= 0:
        canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=color)
        return
    canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=color, outline=color)
    canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=color, outline=color)
    d = 2 * r
    canvas.create_oval(x1, y1, x1 + d, y1 + d, fill=color, outline=color)
    canvas.create_oval(x2 - d, y1, x2, y1 + d, fill=color, outline=color)
    canvas.create_oval(x1, y2 - d, x1 + d, y2, fill=color, outline=color)
    canvas.create_oval(x2 - d, y2 - d, x2, y2, fill=color, outline=color)


class RoundButton(tk.Canvas):
    """Canvas-Schaltfläche mit abgerundeten Ecken, Hover und Aktiv-Zustand."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]] = None,
        *,
        width: int = 80,
        height: int = 44,
        radius: int = 8,
        bg: str = BUTTON_BG,
        hover_bg: str = HOVER,
        pressed_bg: str = PRESSED,
        fg: str = TEXT,
        border: str = BORDER,
        font: tuple = (FONT, 14),
        flat: bool = False,
        parent_bg: Optional[str] = None,
        active: bool = False,
        active_bg: Optional[str] = None,
        active_fg: Optional[str] = None,
        active_border: Optional[str] = None,
        disabled_fg: str = DISABLED,
        enabled: bool = True,
        cursor: str = "hand2",
    ) -> None:
        super().__init__(parent, width=width, height=height, highlightthickness=0, bd=0,
                         bg=parent_bg if parent_bg is not None else bg)
        self._text = text
        self._command = command
        self._cw = width
        self._ch = height
        self._radius = radius
        self._bg = bg
        self._hover_bg = hover_bg
        self._pressed_bg = pressed_bg
        self._fg = fg
        self._border = border
        self._font = font
        self._flat = flat
        self._active = active
        self._active_bg = active_bg if active_bg is not None else bg
        self._active_fg = active_fg if active_fg is not None else fg
        self._active_border = active_border if active_border is not None else border
        self._disabled_fg = disabled_fg
        self._enabled = enabled
        self._hover = False
        self._pressed = False
        self.configure(cursor=cursor if enabled else "")
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._draw()

    def _on_configure(self, event: tk.Event) -> None:
        self._cw = max(1, event.width)
        self._ch = max(1, event.height)
        self._draw()

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled:
            self._hover = True
            self._draw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _event: tk.Event) -> None:
        if self._enabled:
            self._pressed = True
            self._draw()

    def _on_release(self, event: tk.Event) -> None:
        if not self._enabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        inside = 0 <= event.x <= self._cw and 0 <= event.y <= self._ch
        if self._hover or inside:
            self._hover = inside
        self._draw()
        if was_pressed and inside and self._command is not None:
            self._command()

    def _draw(self) -> None:
        self.delete("all")
        w = max(2, int(self._cw))
        h = max(2, int(self._ch))

        if not self._enabled:
            fill = self._bg if not self._flat else ""
            fg = self._disabled_fg
            border = self._border if not self._flat else ""
        elif self._active:
            fill = self._active_bg
            fg = self._active_fg
            border = self._active_border
        else:
            fill = self._bg
            fg = self._fg
            border = self._border

        if self._pressed and self._enabled:
            fill = self._pressed_bg
        elif self._hover and self._enabled:
            fill = self._hover_bg if not self._active else self._active_bg

        r = max(0, min(self._radius, w / 2, h / 2))

        if self._flat:
            if fill and ((self._hover or self._pressed) or self._active):
                round_fill(self, 0, 0, w - 1, h - 1, r, fill)
        else:
            if border:
                round_fill(self, 0, 0, w - 1, h - 1, r, border)
                round_fill(self, 1, 1, w - 2, h - 2, max(0, r - 1), fill)
            else:
                round_fill(self, 0, 0, w - 1, h - 1, r, fill)

        self.create_text(
            w / 2,
            h / 2 - 1,
            text=self._text,
            fill=fg,
            font=self._font,
            justify="center",
            anchor="center",
        )

    def set_text(self, text: str) -> None:
        self._text = text
        self._draw()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "")
        self._draw()


# ---------------------------------------------------------------------------
# Dialog: Genauigkeit
# ---------------------------------------------------------------------------

class PrecisionDialog(tk.Toplevel):
    def __init__(self, app: "CalculatorApp") -> None:
        super().__init__(app.root)
        self.app = app
        self.title("Genauigkeit")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(app.root)
        self.geometry("390x310")
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        tk.Label(self, text="Genauigkeit einstellen", bg=BG, fg=TEXT,
                 font=(FONT, 15, "bold")).pack(pady=(18, 6), padx=18, anchor="w")
        tk.Label(self, text=f"Stellen nach dem Komma ({ce.MIN_DECIMALS}–{ce.MAX_DECIMALS}):",
                 bg=BG, fg=MUTED, font=(FONT, 10)).pack(pady=(0, 4), padx=18, anchor="w")

        self.entry = tk.Entry(self, justify="center", font=(FONT, 18), width=8,
                              relief="flat", highlightthickness=1, highlightbackground=BORDER,
                              highlightcolor=ACCENT, bg=WHITE, fg=TEXT)
        self.entry.pack(pady=4, ipady=3)
        self.entry.insert(0, str(app.model.decimals))
        self.entry.bind("<Return>", self._apply)
        self.entry.bind("<Escape>", self._cancel)

        tk.Label(self, text="Schnellwahl", bg=BG, fg=MUTED,
                 font=(FONT, 10)).pack(pady=(10, 2), padx=18, anchor="w")

        presets = tk.Frame(self, bg=BG)
        presets.pack(pady=2, padx=18, fill="x")
        for value in (2, 16, 32, 200, 1000, 5000):
            btn = RoundButton(
                presets, str(value), command=lambda v=value: self._set_entry(v),
                width=56, height=28, radius=6, bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED,
                fg=TEXT, border=BORDER, font=(FONT, 9), parent_bg=BG,
            )
            btn.pack(side="left", padx=2)

        self.error_label = tk.Label(self, text="", bg=BG, fg=ERROR_RED,
                                    font=(FONT, 9))
        self.error_label.pack(pady=(4, 2))

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(pady=(8, 14), padx=18, fill="x")
        RoundButton(buttons, "Abbrechen", self._cancel, width=110, height=34,
                    bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT,
                    border=BORDER, font=(FONT, 10), parent_bg=BG).pack(side="right", padx=(6, 0))
        RoundButton(buttons, "Übernehmen", self._apply, width=124, height=34,
                    bg=ACCENT, hover_bg=ACCENT_HOVER, pressed_bg=ACCENT_HOVER, fg=WHITE,
                    border=ACCENT, font=(FONT, 10, "bold"), parent_bg=BG).pack(side="right")

        self.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - self.winfo_width()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.entry.focus_set()
        self.entry.select_range(0, tk.END)

    def _set_entry(self, value: int) -> None:
        self.entry.delete(0, tk.END)
        self.entry.insert(0, str(value))
        self.error_label.config(text="")
        self.entry.focus_set()

    def _apply(self, _event: Optional[tk.Event] = None) -> None:
        raw = self.entry.get().strip()
        try:
            value = int(raw)
        except ValueError:
            self.error_label.config(text="Bitte eine ganze Zahl eingeben.")
            return
        if value < ce.MIN_DECIMALS or value > ce.MAX_DECIMALS:
            self.error_label.config(text=f"Bitte zwischen {ce.MIN_DECIMALS} und {ce.MAX_DECIMALS}.")
            return
        self.grab_release()
        self.destroy()
        self.app.apply_decimals(value)

    def _cancel(self, _event: Optional[tk.Event] = None) -> None:
        self.grab_release()
        self.destroy()
        self.app.root.focus_set()


# ---------------------------------------------------------------------------
# Fenster: Verlauf
# ---------------------------------------------------------------------------

class HistoryWindow(tk.Toplevel):
    def __init__(self, app: "CalculatorApp") -> None:
        super().__init__(app.root)
        self.app = app
        self.title("Verlauf")
        self.configure(bg=BG)
        self.transient(app.root)
        self.geometry("460x540")
        self.protocol("WM_DELETE_WINDOW", self._close)

        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=16, pady=(12, 6))
        tk.Label(header, text="Verlauf", bg=BG, fg=TEXT,
                 font=(FONT, 15, "bold")).pack(side="left")
        RoundButton(header, "Verlauf leeren", self._clear, width=108, height=30,
                    bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
                    font=(FONT, 9), parent_bg=BG).pack(side="right")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        scroll = tk.Scrollbar(body)
        scroll.pack(side="right", fill="y")
        self.text = tk.Text(body, bg=WHITE, fg=TEXT, font=(FONT, 10), wrap="char",
                            bd=0, highlightthickness=1, highlightbackground=BORDER,
                            padx=10, pady=8, yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.text.yview)
        self.text.configure(state="normal")
        self._fill()
        self.text.configure(state="disabled")

        RoundButton(self, "Schließen", self._close, width=100, height=32,
                    bg=ACCENT, hover_bg=ACCENT_HOVER, pressed_bg=ACCENT_HOVER, fg=WHITE,
                    border=ACCENT, font=(FONT, 10, "bold"), parent_bg=BG).pack(pady=(0, 14))

        self.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - self.winfo_width()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()

    def _fill(self) -> None:
        self.text.delete("1.0", tk.END)
        entries = self.app.model.history_entries()
        if not entries:
            self.text.insert(tk.END, "Noch keine Berechnungen.\n")
            return
        for entry in reversed(entries):
            expr, result = self.app.model.format_history_entry(entry)
            self.text.insert(tk.END, expr + "\n", ("expr",))
            self.text.insert(tk.END, result + "\n\n", ("result",))
        self.text.tag_configure("expr", foreground=MUTED, font=(FONT, 9))
        self.text.tag_configure("result", foreground=TEXT, font=(FONT, 11, "bold"))

    def _clear(self) -> None:
        self.app.model.clear_history()
        self.text.configure(state="normal")
        self._fill()
        self.text.configure(state="disabled")

    def _close(self) -> None:
        self.grab_release()
        self.destroy()
        self.app.root.focus_set()


# ---------------------------------------------------------------------------
# Hauptanwendung
# ---------------------------------------------------------------------------

class CalculatorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Präzisions-Taschenrechner – Wissenschaftlich")
        self.root.configure(bg=BG)
        self.root.geometry("540x800")
        self.root.minsize(460, 680)

        settings = load_settings()
        self.model = ce.CalculatorModel(
            decimals=settings["decimals"],
            angle_mode=settings["angle_mode"],
            scientific=settings["scientific"],
        )
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(5, weight=1)

        self._build_header()
        self._build_display()
        self._build_mode_row()
        self._build_memory_row()
        self._build_dropdown_row()
        self._build_keypad()

        self.root.bind("<Key>", self._on_key)
        self._refresh()

    # -- Aufbau der Oberfläche -------------------------------------------

    def _section(self, row: int, height: int, padx: int = 12, pady: tuple = (0, 0)) -> tk.Frame:
        frame = tk.Frame(self.root, bg=BG, height=height)
        frame.grid(row=row, column=0, sticky="ew", padx=padx, pady=pady)
        frame.grid_propagate(False)
        frame.grid_columnconfigure(0, weight=1)
        return frame

    def _build_header(self) -> None:
        header = self._section(0, 56, padx=16, pady=(8, 0))
        header.grid_columnconfigure(1, weight=1)

        menu_btn = RoundButton(
            header, "☰", self._show_main_menu, width=34, height=34, radius=6,
            bg=BG, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border="",
            font=(FONT, 16), flat=True, parent_bg=BG,
        )
        menu_btn.grid(row=0, column=0, sticky="w", padx=(0, 8))

        tk.Label(header, text="Wissenschaftlich", bg=BG, fg=TEXT,
                 font=(FONT, 20, "bold")).grid(row=0, column=1, sticky="w")

        self.precision_btn = RoundButton(
            header, f"Genauigkeit: {self.model.decimals}", self._open_precision,
            width=136, height=30, radius=8, bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED,
            fg=TEXT, border=BORDER, font=(FONT, 9), parent_bg=BG,
        )
        self.precision_btn.grid(row=0, column=2, sticky="e", padx=(4, 6))

        self.history_btn = RoundButton(
            header, "Verlauf", self._open_history, width=62, height=30, radius=8,
            bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
            font=(FONT, 9), parent_bg=BG,
        )
        self.history_btn.grid(row=0, column=3, sticky="e")

    def _build_display(self) -> None:
        display = tk.Frame(self.root, bg=WHITE, height=108,
                           highlightthickness=1, highlightbackground=BORDER)
        display.grid(row=1, column=0, sticky="ew", padx=12, pady=(6, 4))
        display.grid_propagate(False)
        display.grid_columnconfigure(0, weight=1)
        display.grid_rowconfigure(1, weight=1)

        self.expr_label = tk.Label(display, text="", bg=WHITE, fg=MUTED,
                                   font=(FONT, 10), anchor="w", justify="left")
        self.expr_label.grid(row=0, column=0, sticky="ew", padx=12, pady=(4, 0))

        self.result_text = tk.Text(
            display, bg=WHITE, fg=TEXT, font=(FONT, 30), wrap="char",
            bd=0, highlightthickness=0, cursor="ibeam", state="disabled",
            padx=12, pady=2, takefocus=0,
        )
        self.result_text.grid(row=1, column=0, sticky="nsew")
        self.result_text.tag_configure("right", justify="right")
        self.result_text.bind("<MouseWheel>", self._on_display_wheel)
        self.result_text.bind("<Button-3>", self._show_copy_menu)

    def _build_mode_row(self) -> None:
        row = self._section(2, 32, padx=16, pady=(2, 0))

        self.angle_btn = RoundButton(
            row, "DEG", self._cycle_angle, width=60, height=26, radius=7,
            bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
            font=(FONT, 9), parent_bg=BG,
        )
        self.angle_btn.pack(side="left", padx=(0, 6))

        self.fe_btn = RoundButton(
            row, "F-E", self._toggle_scientific, width=58, height=26, radius=7,
            bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
            font=(FONT, 9), parent_bg=BG, active=False,
            active_bg=ACCENT_LIGHT, active_fg=ACCENT_DARK, active_border=ACCENT,
        )
        self.fe_btn.pack(side="left")

        self.memory_indicator = tk.Label(row, text="", bg=BG, fg=ACCENT_DARK,
                                         font=(FONT, 11, "bold"))
        self.memory_indicator.pack(side="right")

    def _build_memory_row(self) -> None:
        row = self._section(3, 32, padx=12, pady=(0, 0))
        row.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

        def mem_btn(text: str, command: Callable[[], None]) -> RoundButton:
            return RoundButton(
                row, text, command, width=70, height=27, radius=6,
                bg=BG, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border="",
                font=(FONT, 10), flat=True, parent_bg=BG,
            )

        self.mc_btn = mem_btn("MC", self._memory_clear)
        self.mr_btn = mem_btn("MR", self._memory_recall)
        self.mplus_btn = mem_btn("M+", self._memory_add)
        self.mminus_btn = mem_btn("M−", self._memory_subtract)
        self.ms_btn = mem_btn("MS", self._memory_store)
        self.mlist_btn = mem_btn("M∨", self._show_memory_menu)

        buttons = [self.mc_btn, self.mr_btn, self.mplus_btn, self.mminus_btn,
                   self.ms_btn, self.mlist_btn]
        for idx, btn in enumerate(buttons):
            btn.grid(row=0, column=idx, sticky="ew", padx=2)

    def _build_dropdown_row(self) -> None:
        row = self._section(4, 38, padx=12, pady=(2, 2))
        row.grid_columnconfigure((0, 1), weight=1)

        self.trig_btn = RoundButton(
            row, "Trigonometrie ⌄", self._show_trig_menu, width=240, height=34, radius=8,
            bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
            font=(FONT, 11), parent_bg=BG,
        )
        self.trig_btn.grid(row=0, column=0, sticky="ew", padx=(0, 3))

        self.func_btn = RoundButton(
            row, "Funktion ⌄", self._show_function_menu, width=240, height=34, radius=8,
            bg=WHITE, hover_bg=HOVER, pressed_bg=PRESSED, fg=TEXT, border=BORDER,
            font=(FONT, 11), parent_bg=BG,
        )
        self.func_btn.grid(row=0, column=1, sticky="ew", padx=(3, 0))

    def _build_keypad(self) -> None:
        keypad = tk.Frame(self.root, bg=BG)
        keypad.grid(row=5, column=0, sticky="nsew", padx=12, pady=(2, 12))
        keypad.grid_propagate(False)
        for r in range(7):
            keypad.grid_rowconfigure(r, weight=1)
        for c in range(5):
            keypad.grid_columnconfigure(c, weight=1)

        def digit(d: str) -> Callable[[], None]:
            return lambda: self._digit(d)

        def op(o: str) -> Callable[[], None]:
            return lambda: self._operator(o)

        def unary(f: str) -> Callable[[], None]:
            return lambda: self._unary(f)

        # (Text, Aktion, Stil, Schriftgröße)
        rows = [
            [
                ("2nd", self._toggle_second, "toggle", 12),
                ("π", lambda: self._constant("pi"), "func", 16),
                ("e", lambda: self._constant("e"), "func", 15),
                ("C", self._clear, "func", 14),
                ("⌫", self._backspace, "func", 15),
            ],
            [
                ("x²", unary("square"), "func", 13),
                ("1/x", unary("reciprocal"), "func", 13),
                ("|x|", unary("abs"), "func", 13),
                ("exp", unary("exp"), "func", 13),
                ("mod", op("mod"), "func", 13),
            ],
            [
                ("√x", unary("sqrt"), "func", 14),
                ("(", self._open_paren, "func", 16),
                (")", self._close_paren, "func", 16),
                ("n!", unary("factorial"), "func", 13),
                ("÷", op("/"), "op", 18),
            ],
            [
                ("x^y", op("^"), "func", 13),
                ("7", digit("7"), "digit", 18),
                ("8", digit("8"), "digit", 18),
                ("9", digit("9"), "digit", 18),
                ("×", op("*"), "op", 18),
            ],
            [
                ("10^x", unary("pow10"), "func", 12),
                ("4", digit("4"), "digit", 18),
                ("5", digit("5"), "digit", 18),
                ("6", digit("6"), "digit", 18),
                ("−", op("-"), "op", 18),
            ],
            [
                ("log", unary("log10"), "func", 13),
                ("1", digit("1"), "digit", 18),
                ("2", digit("2"), "digit", 18),
                ("3", digit("3"), "digit", 18),
                ("+", op("+"), "op", 18),
            ],
            [
                ("ln", unary("ln"), "func", 13),
                ("±", self._toggle_sign, "func", 15),
                ("0", digit("0"), "digit", 18),
                (",", self._decimal, "digit", 18),
                ("=", self._equals, "equals", 22),
            ],
        ]

        self.second_btn: Optional[RoundButton] = None

        for r, row_def in enumerate(rows):
            for c, (text, command, style, font_size) in enumerate(row_def):
                if style == "digit":
                    bg, hover, border, fg = WHITE, HOVER, BORDER, TEXT
                elif style == "op":
                    bg, hover, border, fg = OP_BG, PRESSED, BORDER, TEXT
                elif style == "equals":
                    bg, hover, border, fg = ACCENT, ACCENT_HOVER, ACCENT, WHITE
                elif style == "toggle":
                    bg, hover, border, fg = FUNC_BG, HOVER, BORDER, TEXT
                else:
                    bg, hover, border, fg = FUNC_BG, HOVER, BORDER, TEXT

                font_weight = "bold" if style == "equals" else "normal"
                btn = RoundButton(
                    keypad, text, command, width=90, height=44, radius=8,
                    bg=bg, hover_bg=hover, pressed_bg=PRESSED, fg=fg,
                    border=border, font=(FONT, font_size, font_weight), parent_bg=BG,
                    active=False,
                    active_bg=ACCENT_LIGHT, active_fg=ACCENT_DARK, active_border=ACCENT,
                )
                btn.grid(row=r, column=c, sticky="nsew", padx=3, pady=3)
                if text == "2nd":
                    self.second_btn = btn

    # -- Aktionen ---------------------------------------------------------

    def _digit(self, d: str) -> None:
        self.model.input_digit(d)
        self._refresh()

    def _decimal(self) -> None:
        self.model.input_decimal()
        self._refresh()

    def _operator(self, op: str) -> None:
        self.model.input_operator(op)
        self._refresh()

    def _unary(self, func: str) -> None:
        self.model.apply_unary(func)
        self._refresh()

    def _constant(self, name: str) -> None:
        self.model.insert_constant(name)
        self._refresh()

    def _equals(self) -> None:
        self.model.equals()
        self._refresh()

    def _clear(self) -> None:
        self.model.clear()
        self._refresh()

    def _backspace(self) -> None:
        self.model.backspace()
        self._refresh()

    def _toggle_sign(self) -> None:
        self.model.toggle_sign()
        self._refresh()

    def _open_paren(self) -> None:
        self.model.open_paren()
        self._refresh()

    def _close_paren(self) -> None:
        self.model.close_paren()
        self._refresh()

    def _toggle_second(self) -> None:
        self.model.toggle_second()
        if self.second_btn is not None:
            self.second_btn.set_active(self.model.second_mode)

    def _memory_clear(self) -> None:
        self.model.memory_clear()
        self._refresh()

    def _memory_recall(self) -> None:
        self.model.memory_recall()
        self._refresh()

    def _memory_add(self) -> None:
        self.model.memory_add()
        self._refresh()

    def _memory_subtract(self) -> None:
        self.model.memory_subtract()
        self._refresh()

    def _memory_store(self) -> None:
        self.model.memory_store()
        self._refresh()

    def _cycle_angle(self) -> None:
        self.model.cycle_angle_mode()
        self._refresh()
        self._save_settings()

    def _toggle_scientific(self) -> None:
        self.model.toggle_scientific()
        self._refresh()
        self._save_settings()

    def apply_decimals(self, value: int) -> None:
        try:
            self.model.set_decimals(value)
        except ce.CalcError as exc:
            self.model._set_error(str(exc))
        self._refresh()
        self._save_settings()

    def _save_settings(self) -> None:
        save_settings({
            "decimals": self.model.decimals,
            "angle_mode": self.model.angle_mode,
            "scientific": self.model.scientific,
        })

    def _on_close(self) -> None:
        self._save_settings()
        self.root.destroy()

    # -- Anzeige aktualisieren -------------------------------------------

    def _refresh(self) -> None:
        main_text = self.model.main_display_text()
        expr_text = self.model.expression_text()

        self.precision_btn.set_text(f"Genauigkeit: {self.model.decimals}")
        self.angle_btn.set_text(self.model.angle_mode)
        self.fe_btn.set_active(self.model.scientific)

        has_memory = self.model.has_memory()
        self.memory_indicator.config(text="M" if has_memory else "")
        self.mc_btn.set_enabled(has_memory)
        self.mr_btn.set_enabled(has_memory)

        is_error = self.model.has_error()
        size = display_font_size(main_text, is_error=is_error)
        self.result_text.configure(font=(FONT, size), fg=ERROR_RED if is_error else TEXT)
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", tk.END)
        self.result_text.insert("1.0", main_text, ("right",))
        self.result_text.configure(state="disabled")
        self.result_text.yview_moveto(0.0)

        self.expr_label.config(text=shorten_middle(expr_text))

    # -- Menüs / Dialoge --------------------------------------------------

    def _open_precision(self) -> None:
        PrecisionDialog(self)

    def _open_history(self) -> None:
        HistoryWindow(self)

    def _show_main_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Genauigkeit ändern…", command=self._open_precision)
        menu.add_command(label="Verlauf anzeigen", command=self._open_history)
        menu.add_command(label="Verlauf leeren", command=self.model.clear_history)
        menu.add_separator()
        menu.add_command(label="Info / Kurzdokumentation", command=self._show_info)
        menu.add_separator()
        menu.add_command(label="Beenden", command=self._on_close)
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def _show_trig_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        if self.model.second_mode:
            items = [
                ("sin⁻¹", "asin"),
                ("cos⁻¹", "acos"),
                ("tan⁻¹", "atan"),
                ("sinh⁻¹", "asinh"),
                ("cosh⁻¹", "acosh"),
                ("tanh⁻¹", "atanh"),
            ]
        else:
            items = [
                ("sin", "sin"),
                ("cos", "cos"),
                ("tan", "tan"),
                ("sinh", "sinh"),
                ("cosh", "cosh"),
                ("tanh", "tanh"),
            ]
        for label, func in items:
            menu.add_command(label=label, command=lambda f=func: self._unary(f))
        try:
            menu.tk_popup(self.trig_btn.winfo_rootx(), self.trig_btn.winfo_rooty() + self.trig_btn.winfo_height())
        finally:
            menu.grab_release()

    def _show_function_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        items = [
            ("floor (abrunden)", "floor"),
            ("ceil (aufrunden)", "ceil"),
            ("round (runden)", "round"),
            ("trunc (ganzzahlig)", "trunc"),
            ("sign (Vorzeichen)", "sign"),
        ]
        for label, func in items:
            menu.add_command(label=label, command=lambda f=func: self._unary(f))
        try:
            menu.tk_popup(self.func_btn.winfo_rootx(), self.func_btn.winfo_rooty() + self.func_btn.winfo_height())
        finally:
            menu.grab_release()

    def _show_memory_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        if self.model.has_memory():
            val = shorten_middle(self.model.memory_value_text(), 48)
            menu.add_command(label=f"Speicher: {val}", state="disabled")
            menu.add_separator()
            menu.add_command(label="Speicher einfügen", command=self._memory_recall)
            menu.add_command(label="Speicher löschen", command=self._memory_clear)
        else:
            menu.add_command(label="Speicher ist leer", state="disabled")
        try:
            menu.tk_popup(self.mlist_btn.winfo_rootx(), self.mlist_btn.winfo_rooty() + self.mlist_btn.winfo_height())
        finally:
            menu.grab_release()

    def _show_info(self) -> None:
        messagebox.showinfo(
            "Präzisions-Taschenrechner",
            "Wissenschaftlicher Taschenrechner im Windows-Rechner-Look.\n\n"
            f"Genauigkeit: {self.model.decimals} Stellen nach dem Komma.\n"
            "Die Genauigkeit lässt sich jederzeit über die Schaltfläche ändern.\n"
            "Komma ist das Dezimalzeichen; Strg+C kopiert die Anzeige.\n\n"
            "Details stehen in README.md.",
            parent=self.root,
        )

    def _show_copy_menu(self, event: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Kopieren", command=self._copy_display)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # -- Kopieren / Tastatur ---------------------------------------------

    def _copy_display(self) -> None:
        text = self.model.copy_display_text()
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()

    def _on_display_wheel(self, event: tk.Event) -> str:
        try:
            self.result_text.yview_scroll(int(-event.delta / 120), "units")
        except Exception:
            pass
        return "break"

    def _on_key(self, event: tk.Event) -> Optional[str]:
        keysym = event.keysym

        ctrl = bool(event.state & 0x4)
        if ctrl:
            if keysym.lower() in ("c", "copy"):
                self._copy_display()
            return "break"

        if keysym in ("Return", "KP_Enter"):
            self._equals()
            return "break"
        if keysym in ("BackSpace",):
            self._backspace()
            return "break"
        if keysym in ("Escape",):
            self._clear()
            return "break"
        if keysym in ("Delete",):
            self.model.clear_entry()
            self._refresh()
            return "break"

        if keysym.startswith("KP_") and len(keysym) == 4 and keysym[3].isdigit():
            self._digit(keysym[3])
            return "break"
        if keysym in tuple(str(i) for i in range(10)):
            self._digit(keysym)
            return "break"

        if keysym in ("period", "comma", "KP_Decimal", "KP_Separator") or event.char in (",", "."):
            self._decimal()
            return "break"
        if keysym in ("plus", "KP_Add") or event.char == "+":
            self._operator("+")
            return "break"
        if keysym in ("minus", "KP_Subtract") or event.char == "-":
            self._operator("-")
            return "break"
        if keysym in ("asterisk", "KP_Multiply") or event.char == "*":
            self._operator("*")
            return "break"
        if keysym in ("slash", "KP_Divide") or event.char == "/":
            self._operator("/")
            return "break"
        if keysym in ("asciicircum", "dead_circumflex", "circumflex") or event.char == "^":
            self._operator("^")
            return "break"
        if keysym in ("parenleft", "KP_Begin") or event.char == "(":
            self._open_paren()
            return "break"
        if keysym in ("parenright", "KP_End") or event.char == ")":
            self._close_paren()
            return "break"
        return None


def main() -> None:
    root = tk.Tk()
    CalculatorApp(root)
    # Fenster mittig auf dem Bildschirm platzieren.
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w, h = root.winfo_width(), root.winfo_height()
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 3)
    root.geometry(f"{w}x{h}+{x}+{y}")
    root.mainloop()


def _assets_dir() -> Path:
    """Asset-Verzeichnis (Android-Web-Assets), passend zur Laufzeitauflösung."""
    try:
        module_file = Path(__file__).resolve()
    except NameError:
        module_file = None
    bases = []
    if module_file is not None:
        bases.append(module_file.parent)
    try:
        bases.append(Path(sys.argv[0]).resolve().parent)
    except Exception:
        pass
    bases.append(APP_DIR)
    candidates = []
    for base in bases:
        candidates.append(base / "assets")
        candidates.append(base / "android" / "assets")
    for candidate in candidates:
        if (candidate / "engine.js").exists():
            return candidate
    return APP_DIR / "android" / "assets"


def run_selftest() -> int:
    """Non-GUI-Selbsttest der eingebetteten JS-Engine gegen die Vektoren."""
    import json
    import subprocess

    node = shutil.which("node")
    if not node:
        print("node.exe nicht gefunden – Selftest übersprungen (für Android nur optional).")
        return 0

    script = (
        "var test = require('" + (_assets_dir() / "selftest.js").as_posix() + "');"
        "var r = test.runSelfTest();"
        "console.log(JSON.stringify({total:r.total,passed:r.passed,failed:r.failed,"
        "failures:(r.failures||[]).slice(0,10)}));"
    )
    proc = subprocess.run(
        [node, "-e", script],
        capture_output=True,
        text=True,
        timeout=120,
    )
    out = (proc.stdout or "").strip()
    if not out:
        print("Selftest-Fehler:", proc.stderr.strip()[:500])
        return 1
    data = json.loads(out.splitlines()[-1])
    print(f"Engine-Selftest: {data['passed']}/{data['total']} mpmath-Referenzvektoren OK, {data['failed']} Abweichungen")
    for f in data.get("failures", []):
        print(" ", f.get("label"), "| GOT:", f.get("got"), "| REF:", f.get("expected"))
    return 0 if data["failed"] == 0 else 1


def _argv_selftest() -> bool:
    for arg in sys.argv[1:]:
        if arg.lower() in ("--selftest", "--self-test", "--selftest=1", "-selftest"):
            return True
        if arg.lower() in ("true", "1") and any(
            a.lower() in ("--selftest", "--self-test") for a in sys.argv[1:]
        ):
            return True
    return False


if __name__ == "__main__":
    if _argv_selftest():
        raise SystemExit(run_selftest())
    main()
