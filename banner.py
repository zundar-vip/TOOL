# banner.py
"""Startup UI banner — ZUNDAR, ocean palette, static (no animation)."""
from __future__ import annotations

import os
import sys
from datetime import datetime

# ── palette (ocean) ──────────────────────────────────────────────────
SEA_DEEP  = (  8,  38,  82)
SEA_MID   = ( 26, 108, 190)
SEA_LIGHT = ( 72, 196, 224)
LABEL     = (110, 176, 214)
FAINT     = ( 52,  78, 104)
BONE      = (226, 240, 250)

_ANSI = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None

# ── color helpers ────────────────────────────────────────────────────
def _fg(rgb, s):
    if not _ANSI:
        return s
    r, g, b = rgb
    return f"\x1b[38;2;{r};{g};{b}m{s}\x1b[0m"

def _lerp(a, b, t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))

def _grad(t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    if t < 0.5:
        return _lerp(SEA_DEEP, SEA_MID, t * 2.0)
    return _lerp(SEA_MID, SEA_LIGHT, (t - 0.5) * 2.0)

def _paint(text):
    if not _ANSI or not text:
        return text
    span = max(len(text) - 1, 1)
    return "".join(_fg(_grad(i / span), ch) for i, ch in enumerate(text))

# ── logo glyphs (ANSI Shadow, 8 wide + 1 sep = 9) ────────────────────
_GLYPHS = {
    "Z": ["██████╗ ", "╚══██╔╝ ", "  ██╔╝  ", " ██╔╝   ", "██████╗ ", "╚═════╝ "],
    "U": ["██╗  ██╗ ", "██║  ██║ ", "██║  ██║ ", "██║  ██║ ", "╚████╔╝ ", " ╚══╝   "],
    "N": ["███╗ ██╗ ", "████╗██║ ", "██╔████║ ", "██║╚███║ ", "██║ ╚██║ ", "╚═╝  ╚═╝ "],
    "D": ["██████╗ ", "██╔══██╗ ", "██║  ██║ ", "██║  ██║ ", "██████╔╝ ", "╚═════╝ "],
    "A": ["█████╗   ", "██╔══██╗ ", "███████║ ", "██╔══██║ ", "██║  ██║ ", "╚═╝  ╚═╝ "],
    "R": ["██████╗ ", "██╔══██╗ ", "██████╔╝ ", "██╔══██╗ ", "██║  ██║ ", "╚═╝  ╚═╝ "],
}

_WORD   = "ZUNDAR"
_LOGO_W = len(_WORD) * 9

def _logo():
    rows = [""] * 6
    for ch in _WORD:
        g = _GLYPHS.get(ch)
        if not g:
            continue
        for i in range(6):
            rows[i] += g[i]
    return [r.ljust(_LOGO_W)[:_LOGO_W] for r in rows]

# ── box helpers ──────────────────────────────────────────────────────
def _border(top=True):
    left, right = ("╭", "╮") if top else ("╰", "╯")
    return _paint(left + "─" * _LOGO_W + right)

def _box_line(plain, colored=None):
    colored = colored if colored is not None else plain
    pad = _LOGO_W - 2 - len(plain)
    if pad < 0:
        plain = plain[:_LOGO_W - 2]
        colored = plain
        pad = 0
    return _fg(FAINT, "│") + " " + colored + " " * pad + " " + _fg(FAINT, "│")

# ── public API ───────────────────────────────────────────────────────
def show(
    *,
    webhook_port: int = 8443,
    webhook_path: str = "/webhook/sepay",
    health_path: str = "/health",
    admin_count: int = 0,
):
    logo = _logo()
    started = datetime.now().strftime("%H:%M:%S")
    w = sys.stdout.write

    w("\n")
    for line in logo:
        w(_paint(line) + "\n")

    tag = "· zundar runtime ·"
    pad = max((_LOGO_W - len(tag)) // 2, 0)
    w(" " * pad + _fg(FAINT, tag) + "\n\n")

    w(_border(True) + "\n")
    w(_box_line(" " * (_LOGO_W - 2)) + "\n")

    rows = [
        ("bots",    "dual runtime · 2 online"),
        ("sepay",   f"POST {webhook_path}"),
        ("webhook", f"0.0.0.0:{webhook_port}"),
        ("health",  f"GET  {health_path}"),
        ("admins",  f"{admin_count} seeded"),
        ("started", started),
    ]
    last = max(len(rows) - 1, 1)
    for i, (label, value) in enumerate(rows):
        plain = f"  ● {label:<8} {value}"
        colored = (
            "  " + _fg(_grad(i / last), "●") + " "
            + _fg(LABEL, f"{label:<8}") + " "
            + _fg(BONE, value)
        )
        w(_box_line(plain, colored) + "\n")

    w(_box_line(" " * (_LOGO_W - 2)) + "\n")
    w(_border(False) + "\n\n")