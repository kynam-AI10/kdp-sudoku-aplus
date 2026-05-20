#!/usr/bin/env python3
"""Generate KDP A+ Content image assets for sudoku books.

Renders the 5 image-bearing modules referenced in `listings.a_plus_modules`
(modules 1, 2, 4, 5, 6 — modules 0/3/7 are text-only). Reuses color schemes,
typography, and grid renderers from `generate_cover.py` so the A+ assets
visually match the cover and reinforce the brand.

Output paths:
    output/{theme}/aplus/module_1_header.png        1464 x 600
    output/{theme}/aplus/module_2_highlight_{1..4}.png  970 x 600 each
    output/{theme}/aplus/module_4_inside.png        970 x 600
    output/{theme}/aplus/module_5_*.png             970 x 300
    output/{theme}/aplus/module_6_*.png             970 x 300

Usage:
    python3 scripts/generate_aplus.py --theme extra_large_print_sudoku
    python3 scripts/generate_aplus.py --theme sudoku_for_kids_8_12
    python3 scripts/generate_aplus.py --all-sudoku   # batch all sudoku books
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import subprocess
import sys
from pathlib import Path

import io
import base64

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent

# ── Optional: pdf2image (cần cài poppler riêng trên Windows) ──────────────────
try:
    from pdf2image import convert_from_path as _pdf2img
    _PDF2IMAGE_OK = True
except ImportError:
    _pdf2img = None          # type: ignore
    _PDF2IMAGE_OK = False

# ── Optional: Gemini AI image generation ─────────────────────────────────────
try:
    from google import genai as _genai
    from google.genai import types as _genai_types
    _GEMINI_OK = True
except ImportError:
    _genai = None            # type: ignore
    _genai_types = None      # type: ignore
    _GEMINI_OK = False
sys.path.insert(0, str(HERE))
import config  # noqa: E402
from generate_cover import (  # noqa: E402
    SUDOKU_FRONT_COLOR_SCHEMES,
    _hex_to_rgb,
    _heavy_font,
    _wrap_text,
)


def _get_listing_aplus(book_id: int) -> list[dict]:
    """Pull a_plus_modules JSON from the listings table for this book."""
    out = subprocess.run(
        [sys.executable, str(HERE / "db.py"), "listings", "list", "--book_id", str(book_id)],
        capture_output=True, text=True, check=True,
    )
    rows = json.loads(out.stdout)
    if not rows:
        raise SystemExit(f"No listings row for book_id={book_id}")
    return rows[0].get("a_plus_modules") or []


def _get_book_id_from_theme(theme: str) -> int:
    out = subprocess.run(
        [sys.executable, str(HERE / "db.py"), "books", "list"],
        capture_output=True, text=True, check=True,
    )
    rows = json.loads(out.stdout)
    for r in rows:
        if r.get("theme_key") == theme:
            return r["id"]
    raise SystemExit(f"No book row for theme_key={theme}")


def _get_module(modules: list[dict], module_id: int) -> dict | None:
    for m in modules:
        if m.get("module_id") == module_id:
            return m
    return None


def _get_module_by_type(modules: list[dict], mtype: str, idx: int = 0) -> dict | None:
    """Get N-th module of a given type (0-indexed)."""
    matches = [m for m in modules if m.get("module_type") == mtype]
    return matches[idx] if idx < len(matches) else None


# ──────────────────────────────────────────────────────────
# Icon primitives (programmatic — fonts can't reliably render emoji)
# ──────────────────────────────────────────────────────────

def _icon_gift(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Gift box: square + ribbon cross + bow."""
    half = size // 2
    box_top = cy - half // 2
    # Box
    d.rectangle([cx - half, box_top, cx + half, cy + half], fill=color)
    # Ribbon vertical
    rw = max(3, size // 12)
    d.rectangle([cx - rw, box_top, cx + rw, cy + half], fill=(255, 255, 255))
    # Ribbon horizontal
    d.rectangle([cx - half, box_top + half // 2 - rw, cx + half, box_top + half // 2 + rw], fill=(255, 255, 255))
    # Bow loops
    bow_r = size // 6
    d.ellipse([cx - bow_r - rw, box_top - bow_r * 2, cx - rw, box_top], fill=color)
    d.ellipse([cx + rw, box_top - bow_r * 2, cx + bow_r + rw, box_top], fill=color)


def _icon_calendar(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Calendar with header bar + date star."""
    half = size // 2
    d.rectangle([cx - half, cy - half + 4, cx + half, cy + half], fill=color)
    # Header bar
    d.rectangle([cx - half, cy - half + 4, cx + half, cy - half + 14], fill=(255, 255, 255))
    # Star center (date)
    star_r = size // 4
    pts = []
    import math as _m
    for i in range(10):
        a = -_m.pi / 2 + i * _m.pi / 5
        rr = star_r if i % 2 == 0 else star_r * 0.4
        pts.append((cx + rr * _m.cos(a), cy + 4 + rr * _m.sin(a)))
    d.polygon(pts, fill=(255, 255, 255))


def _icon_heart(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Heart shape using two ellipses + triangle."""
    r = size // 3
    # Two top circles
    d.ellipse([cx - r * 2, cy - r, cx, cy + r], fill=color)
    d.ellipse([cx, cy - r, cx + r * 2, cy + r], fill=color)
    # Bottom triangle
    d.polygon([(cx - r * 2, cy + r // 2),
               (cx + r * 2, cy + r // 2),
               (cx, cy + r * 2)], fill=color)


def _icon_flower(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """5-petal flower."""
    import math as _m
    petal_r = size // 4
    for i in range(5):
        a = -_m.pi / 2 + i * 2 * _m.pi / 5
        px = cx + (size // 4) * _m.cos(a)
        py = cy + (size // 4) * _m.sin(a)
        d.ellipse([px - petal_r, py - petal_r, px + petal_r, py + petal_r], fill=color)
    # Center
    cr = size // 8
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(255, 255, 255))


def _icon_umbrella(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Umbrella: half-circle dome + handle."""
    half = size // 2
    # Dome
    d.pieslice([cx - half, cy - half, cx + half, cy + half // 2],
               start=180, end=360, fill=color)
    # Handle
    handle_w = max(3, size // 14)
    d.rectangle([cx - handle_w, cy, cx + handle_w, cy + half], fill=color)
    # Handle hook (curve at bottom)
    hook_r = size // 8
    d.ellipse([cx - hook_r * 2 - handle_w, cy + half - hook_r,
               cx - handle_w, cy + half + hook_r], fill=color)


def _icon_book(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Open book silhouette."""
    half = size // 2
    # Book pages (V-shape, two halves)
    # Left page
    d.polygon([(cx - half, cy - half // 2),
               (cx, cy - half // 3),
               (cx, cy + half // 2),
               (cx - half, cy + half // 2)], fill=color)
    # Right page
    d.polygon([(cx + half, cy - half // 2),
               (cx, cy - half // 3),
               (cx, cy + half // 2),
               (cx + half, cy + half // 2)], fill=color)
    # Center fold line
    d.line([(cx, cy - half // 3), (cx, cy + half // 2)], fill=(255, 255, 255), width=2)


def _icon_plane(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Paper plane."""
    half = size // 2
    # Body — triangle pointing right
    d.polygon([(cx - half, cy + half // 4),
               (cx + half, cy),
               (cx - half, cy - half // 4),
               (cx - half // 4, cy)], fill=color)
    # Inner fold line
    d.line([(cx - half, cy), (cx - half // 4, cy)], fill=(255, 255, 255), width=2)


def _icon_brain(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Stylized brain — 4 overlapping ellipses (lobes) + central groove."""
    half = size // 2
    lobe_r = size // 3
    # 4 lobes
    d.ellipse([cx - half, cy - lobe_r, cx, cy + lobe_r // 2], fill=color)            # back-left
    d.ellipse([cx, cy - lobe_r, cx + half, cy + lobe_r // 2], fill=color)             # back-right
    d.ellipse([cx - lobe_r, cy - lobe_r - 8, cx + lobe_r // 2, cy + lobe_r // 4], fill=color)   # top-left
    d.ellipse([cx - lobe_r // 2, cy - lobe_r - 8, cx + lobe_r, cy + lobe_r // 4], fill=color)   # top-right
    # Central groove (white wave line)
    d.line([(cx, cy - lobe_r), (cx, cy + lobe_r // 3)], fill=(255, 255, 255), width=3)


def _icon_eye(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Stylized eye — almond outline + iris."""
    half = size // 2
    # Almond outline (two arcs forming eye shape)
    d.ellipse([cx - half, cy - half // 2, cx + half, cy + half // 2], outline=color, width=4, fill=None)
    # Iris (filled circle center)
    iris_r = size // 4
    d.ellipse([cx - iris_r, cy - iris_r, cx + iris_r, cy + iris_r], fill=color)
    # Pupil highlight (white dot)
    pup_r = max(2, iris_r // 4)
    d.ellipse([cx - pup_r - 2, cy - pup_r - 2, cx + pup_r - 2, cy + pup_r - 2], fill=(255, 255, 255))


def _icon_check(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple) -> None:
    """Checkmark stroke (used for inline list items)."""
    s = size
    w = max(3, s // 6)
    d.line([(cx - s // 2, cy + s // 8), (cx - s // 8, cy + s // 2 - 2)], fill=color, width=w)
    d.line([(cx - s // 8, cy + s // 2 - 2), (cx + s // 2, cy - s // 2 + 4)], fill=color, width=w)


ICON_RENDERERS = {
    "gift": _icon_gift,
    "calendar": _icon_calendar,
    "heart": _icon_heart,
    "flower": _icon_flower,
    "umbrella": _icon_umbrella,
    "book": _icon_book,
    "plane": _icon_plane,
    "brain": _icon_brain,
    "eye": _icon_eye,
    "check": _icon_check,
}


# ──────────────────────────────────────────────────────────
# v2 helpers — grid background, verified stamp, difficulty card
# ──────────────────────────────────────────────────────────

def _draw_grid_bg(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int,
                  cell: int = 60, line_color: tuple = (255, 255, 255), opacity: int = 22) -> None:
    """Draw a 9x9-ish grid texture overlay onto an existing canvas region.

    `opacity` is the alpha (0-255) — caller should ensure draw is on RGBA layer
    if true alpha is needed. For simplicity we draw faint gray lines on RGB
    canvases by mixing line_color toward bg manually (caller passes pre-mixed).
    """
    # Vertical lines
    x = x0
    while x <= x1:
        draw.line([(x, y0), (x, y1)], fill=line_color + (opacity,) if len(line_color) == 3 and isinstance(line_color, tuple) and False else line_color, width=1)
        x += cell
    # Horizontal lines
    y = y0
    while y <= y1:
        draw.line([(x0, y), (x1, y)], fill=line_color, width=1)
        y += cell


def _grid_overlay(canvas: Image.Image, cell: int = 60, alpha: int = 28,
                  thick_every: int = 3, thick_alpha: int = 55) -> Image.Image:
    """Composite a sudoku-style grid overlay onto canvas. Returns new RGB image.

    Uses a transparent RGBA layer so alpha is honored even on RGB base.
    """
    W, H = canvas.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Thin lines
    x = 0
    i = 0
    while x <= W:
        a = thick_alpha if i % thick_every == 0 else alpha
        w = 2 if i % thick_every == 0 else 1
        od.line([(x, 0), (x, H)], fill=(255, 255, 255, a), width=w)
        x += cell
        i += 1
    y = 0
    i = 0
    while y <= H:
        a = thick_alpha if i % thick_every == 0 else alpha
        w = 2 if i % thick_every == 0 else 1
        od.line([(0, y), (W, y)], fill=(255, 255, 255, a), width=w)
        y += cell
        i += 1
    base = canvas.convert("RGBA")
    base.alpha_composite(overlay)
    return base.convert("RGB")


def _draw_verified_stamp(canvas: Image.Image, cx: int, cy: int, radius: int = 65,
                          rotation: int = 10,
                          ring_color: tuple = (245, 200, 66),
                          fill_color: tuple = (200, 32, 46),
                          text_color: tuple = (255, 255, 255)) -> Image.Image:
    """Render a circular 'VERIFIED BY HAND' stamp and paste it onto canvas."""
    d = radius * 2 + 12
    stamp = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    # Outer ring
    sd.ellipse([0, 0, d - 1, d - 1], fill=ring_color)
    # Inner red fill
    inner = 8
    sd.ellipse([inner, inner, d - 1 - inner, d - 1 - inner], fill=fill_color)
    # White text band — "VERIFIED" top arc, "BY HAND" bottom (we draw straight stacked for legibility)
    f1 = _heavy_font(max(14, radius // 3))
    f2 = _heavy_font(max(11, radius // 4))
    t1 = "VERIFIED"
    t2 = "BY HAND"
    b1 = sd.textbbox((0, 0), t1, font=f1)
    b2 = sd.textbbox((0, 0), t2, font=f2)
    sd.text((d // 2 - (b1[2] - b1[0]) // 2 - b1[0],
             d // 2 - (b1[3] - b1[1]) - 4 - b1[1]),
            t1, font=f1, fill=text_color)
    sd.text((d // 2 - (b2[2] - b2[0]) // 2 - b2[0],
             d // 2 + 4 - b2[1]),
            t2, font=f2, fill=text_color)
    # Star top + star bottom
    star_r = max(4, radius // 8)
    import math as _m
    for star_cx, star_cy in [(d // 2, 14), (d // 2, d - 14)]:
        pts = []
        for j in range(10):
            a = -_m.pi / 2 + j * _m.pi / 5
            rr = star_r if j % 2 == 0 else star_r * 0.45
            pts.append((star_cx + rr * _m.cos(a), star_cy + rr * _m.sin(a)))
        sd.polygon(pts, fill=text_color)
    if rotation:
        stamp = stamp.rotate(rotation, expand=True, resample=Image.BICUBIC)
    base = canvas.convert("RGBA")
    base.alpha_composite(stamp, (cx - stamp.size[0] // 2, cy - stamp.size[1] // 2))
    return base.convert("RGB")


def _draw_difficulty_card(canvas: Image.Image, x: int, y: int, w: int, h: int,
                           card_color: tuple, ink_color: tuple,
                           level_label: str, count_text: str, footer_text: str,
                           clues: list[list[int]] | None,
                           shadow: bool = True) -> None:
    """Big colored difficulty card with header band + mini sudoku grid + footer."""
    d = ImageDraw.Draw(canvas)
    if shadow:
        sh = Image.new("RGBA", (w + 30, h + 30), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rectangle([10, 10, w + 20, h + 20], fill=(0, 0, 0, 90))
        canvas_rgba = canvas.convert("RGBA")
        canvas_rgba.alpha_composite(sh, (x - 10, y - 5))
        # Re-render base
        canvas.paste(canvas_rgba.convert("RGB"))
        d = ImageDraw.Draw(canvas)
    # Card body
    d.rectangle([x, y, x + w, y + h], fill=card_color)
    # Header band — level label
    band_h = int(h * 0.18)
    f = _heavy_font(int(band_h * 0.65))
    bb = d.textbbox((0, 0), level_label, font=f)
    d.text((x + w // 2 - (bb[2] - bb[0]) // 2 - bb[0],
            y + band_h // 2 - (bb[3] - bb[1]) // 2 - bb[1]),
           level_label, font=f, fill=ink_color)
    # Mini grid area
    grid_top = y + band_h + 10
    grid_bottom = y + h - int(h * 0.22)  # leave room for footer
    grid_size = min(w - 30, grid_bottom - grid_top)
    grid_x = x + (w - grid_size) // 2
    cell = grid_size / 9
    # White card under grid for readability
    d.rectangle([grid_x - 6, grid_top - 6, grid_x + grid_size + 6, grid_top + grid_size + 6],
                fill=(255, 255, 255))
    # Grid lines
    for i in range(10):
        lw = 2 if i % 3 == 0 else 1
        d.line([(grid_x, grid_top + round(i * cell)),
                (grid_x + grid_size, grid_top + round(i * cell))],
               fill=(20, 20, 20), width=lw)
        d.line([(grid_x + round(i * cell), grid_top),
                (grid_x + round(i * cell), grid_top + grid_size)],
               fill=(20, 20, 20), width=lw)
    if clues:
        nf = _heavy_font(max(8, int(cell * 0.55)))
        for r in range(9):
            for c in range(9):
                n = clues[r][c]
                if not n:
                    continue
                cxn = grid_x + round(c * cell + cell / 2)
                cyn = grid_top + round(r * cell + cell / 2)
                nbb = d.textbbox((0, 0), str(n), font=nf)
                d.text((cxn - (nbb[2] - nbb[0]) // 2 - nbb[0],
                        cyn - (nbb[3] - nbb[1]) // 2 - nbb[1]),
                       str(n), fill=(20, 20, 20), font=nf)
    # Count badge top-right
    if count_text:
        bf = _heavy_font(16)
        bw = d.textbbox((0, 0), count_text, font=bf)
        bw_w = bw[2] - bw[0] + 16
        bw_h = bw[3] - bw[1] + 10
        bx = x + w - bw_w - 10
        by = y + 10
        d.rectangle([bx, by, bx + bw_w, by + bw_h], fill=(255, 255, 255))
        d.text((bx + 8 - bw[0], by + 5 - bw[1]), count_text, font=bf, fill=card_color)
    # Footer text band
    foot_h = int(h * 0.18)
    foot_y = y + h - foot_h
    ff = _heavy_font(int(foot_h * 0.55))
    fbb = d.textbbox((0, 0), footer_text, font=ff)
    while (fbb[2] - fbb[0]) > w - 20 and ff.size > 12:
        ff = _heavy_font(ff.size - 2)
        fbb = d.textbbox((0, 0), footer_text, font=ff)
    d.text((x + w // 2 - (fbb[2] - fbb[0]) // 2 - fbb[0],
            foot_y + foot_h // 2 - (fbb[3] - fbb[1]) // 2 - fbb[1]),
           footer_text, font=ff, fill=ink_color)


# ──────────────────────────────────────────────────────────
# Watermark helper (subtler than cover — A+ bg should breathe)
# ──────────────────────────────────────────────────────────

def _draw_digit_watermark(draw, x0, y0, x1, y1, color, seed: int, density: int = 25):
    rng = random.Random(seed ^ 0xA1F5)
    font = _heavy_font(int(0.40 * config.DPI))
    for _ in range(density):
        x = rng.randint(x0, x1 - 60)
        y = rng.randint(y0, y1 - 60)
        d = str(rng.randint(1, 9))
        draw.text((x, y), d, font=font, fill=color)


# ──────────────────────────────────────────────────────────
# Sudoku mini-grid renderer (white card with header bar)
# ──────────────────────────────────────────────────────────

def _draw_sudoku_card(
    canvas: Image.Image,
    x: int, y: int, w: int, h: int,
    clues: list[list[int]],
    diff_label: str,
    bg_color: tuple,
    title_color: tuple,
    pad: int = 12,
    shadow: bool = True,
    header_prefix: str = "SUDOKU",
) -> None:
    """Render a single white 'page card' with a colored header + sudoku grid.

    Set header_prefix="" to show only the difficulty label (useful when card
    is narrow and "SUDOKU MEDIUM" would overflow / collide with adjacent cards).
    """
    d = ImageDraw.Draw(canvas)
    # Drop shadow
    if shadow:
        d.rectangle([x + 6, y + 6, x + w + 6, y + h + 6], fill=(0, 0, 0, 60) if canvas.mode == "RGBA" else (180, 180, 180))
    # Card bg
    d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255))
    # Header bar
    header_h = int(h * 0.13)
    d.rectangle([x, y, x + w, y + header_h], fill=bg_color)
    # Header text — auto-shrink to fit so wider headers don't bleed into
    # neighbor cards when these are pasted close together with rotation
    hf_size = max(14, int(header_h * 0.55))
    hf = _heavy_font(hf_size)
    ht = f"{header_prefix}  {diff_label.upper()}".strip()
    hbb = d.textbbox((0, 0), ht, font=hf)
    while (hbb[2] - hbb[0]) > w - 16 and hf_size > 10:
        hf_size -= 2
        hf = _heavy_font(hf_size)
        hbb = d.textbbox((0, 0), ht, font=hf)
    d.text(
        (x + (w - (hbb[2] - hbb[0])) // 2 - hbb[0],
         y + (header_h - (hbb[3] - hbb[1])) // 2 - hbb[1]),
        ht, font=hf, fill=title_color,
    )
    # Grid area
    grid_top = y + header_h + pad
    grid_bottom = y + h - pad - int(h * 0.06)  # leave room for tiny page-num
    grid_size = min(w - 2 * pad, grid_bottom - grid_top)
    grid_x = x + (w - grid_size) // 2
    cell = grid_size / 9
    line_color = (20, 20, 20)
    for i in range(10):
        lw = max(2, int(cell * 0.07)) if i % 3 == 0 else 1
        d.line([(grid_x, grid_top + round(i * cell)),
                (grid_x + grid_size, grid_top + round(i * cell))],
               fill=line_color, width=lw)
        d.line([(grid_x + round(i * cell), grid_top),
                (grid_x + round(i * cell), grid_top + grid_size)],
               fill=line_color, width=lw)
    nf = _heavy_font(max(10, int(cell * 0.55)))
    for r in range(9):
        for c in range(9):
            n = clues[r][c]
            if not n:
                continue
            cxn = grid_x + round(c * cell + cell / 2)
            cyn = grid_top + round(r * cell + cell / 2)
            nbb = d.textbbox((0, 0), str(n), font=nf)
            d.text(
                (cxn - (nbb[2] - nbb[0]) // 2 - nbb[0],
                 cyn - (nbb[3] - nbb[1]) // 2 - nbb[1]),
                str(n), fill=line_color, font=nf,
            )


def _pick_sample_puzzles(puzzles_path: Path, want: list[str]) -> list[tuple[str, list[list[int]]]]:
    """Return one (difficulty, grid) per requested difficulty if available."""
    out = []
    try:
        puzzles = json.loads(puzzles_path.read_text())
    except Exception:
        return out
    seen_ids = set()
    def _grid(p):
        return p.get("puzzle") or p.get("grid")

    for diff in want:
        for p in puzzles:
            g = _grid(p)
            if (p.get("difficulty") == diff
                    and isinstance(g, list)
                    and len(g) == 9
                    and p.get("id") not in seen_ids):
                out.append((diff, g))
                seen_ids.add(p.get("id"))
                break
    # Pad with whatever's available
    while len(out) < len(want) and puzzles:
        added = False
        for p in puzzles:
            g = _grid(p)
            if (isinstance(g, list)
                    and len(g) == 9
                    and p.get("id") not in seen_ids):
                out.append((p.get("difficulty", "easy"), g))
                seen_ids.add(p.get("id"))
                added = True
                break
        if not added:
            break
    return out


# ──────────────────────────────────────────────────────────
# Module renderers
# ──────────────────────────────────────────────────────────

def render_module_1_header(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 1464x600 hero — dark grid bg + 3D mockup + yellow heading + verified stamp + bottom strip."""
    W, H = 1464, 600
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])  # red
    accent_ink = _hex_to_rgb(scheme["puzzle_pill_ink"])  # white
    label_yellow = _hex_to_rgb(scheme["label_color"])  # F5C842 — bestseller yellow

    img = Image.new("RGB", (W, H), bg)
    # Apply sudoku-grid texture overlay first
    img = _grid_overlay(img, cell=58, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    # Right-side cream panel for text (slightly translucent feel — solid cream is fine on print)
    panel_w = int(W * 0.50)
    panel_x0 = W - panel_w
    cream = (252, 246, 230)
    d.rectangle([panel_x0, 0, W, H], fill=cream)
    # Re-overlay grid lines on cream panel only at very faint opacity for cohesion
    panel_only = Image.new("RGB", (panel_w, H), cream)
    panel_only = _grid_overlay(panel_only, cell=58, alpha=10, thick_every=3, thick_alpha=20)
    img.paste(panel_only, (panel_x0, 0))
    d = ImageDraw.Draw(img)

    # 3D book mockup on the left dark side (cropped from cover.png)
    cover_full_path = config.get_cover_png_path(theme)
    if os.path.exists(cover_full_path):
        cv = Image.open(cover_full_path)
        cv_w, cv_h = cv.size
        front_left_frac = 0.54
        front_crop = cv.crop((int(cv_w * front_left_frac), 0, cv_w, cv_h))
        target_h = int(H * 0.82)
        ratio = target_h / front_crop.size[1]
        target_w = int(front_crop.size[0] * ratio)
        front_crop = front_crop.resize((target_w, target_h), Image.Resampling.LANCZOS)
        # Slight tilt for "3D" feel
        front_rot = front_crop.rotate(-6, expand=True, resample=Image.BICUBIC, fillcolor=None)
        cx = (panel_x0 - front_rot.size[0]) // 2 + 20
        cy = (H - front_rot.size[1]) // 2
        # Hard drop shadow
        sh = Image.new("RGBA", (front_rot.size[0] + 40, front_rot.size[1] + 40), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rectangle([20, 28, front_rot.size[0] + 18, front_rot.size[1] + 26], fill=(0, 0, 0, 140))
        img_rgba = img.convert("RGBA")
        img_rgba.alpha_composite(sh, (cx - 8, cy - 12))
        # Soft yellow outer glow
        glow = Image.new("RGBA", (front_rot.size[0] + 60, front_rot.size[1] + 60), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.rectangle([28, 28, front_rot.size[0] + 32, front_rot.size[1] + 32],
                     outline=(*label_yellow, 80), width=8)
        img_rgba.alpha_composite(glow, (cx - 28, cy - 28))
        img = img_rgba.convert("RGB")
        # Paste actual mockup (without alpha to avoid transparent rotation corners)
        if front_rot.mode == "RGBA":
            img.paste(front_rot, (cx, cy), front_rot)
        else:
            img.paste(front_rot, (cx, cy))
        d = ImageDraw.Draw(img)

    # Headline + sub in cream panel
    headline = mod.get("headline", "Extra Large Print Sudoku")
    sub = mod.get("body_text", "")

    pad_x = panel_x0 + 40
    pad_w = W - pad_x - 40

    # Headline — bold dark green (since panel is cream); upper-case for impact
    # Reserve right edge for the verified stamp (top-right ~150px wide)
    headline_pad_w = pad_w - 110  # narrower so first lines clear the stamp
    headline_up = headline.upper()
    hl_font_size = 46
    hl_font = _heavy_font(hl_font_size)
    hl_lines = _wrap_text(headline_up, hl_font, headline_pad_w, d)
    # Shrink until both line count <=4 AND every line fits within headline_pad_w
    def _max_line_w(lines, font):
        return max((d.textbbox((0, 0), l, font=font)[2] - d.textbbox((0, 0), l, font=font)[0]) for l in lines) if lines else 0
    while (len(hl_lines) > 4 or _max_line_w(hl_lines, hl_font) > headline_pad_w) and hl_font_size > 22:
        hl_font_size -= 2
        hl_font = _heavy_font(hl_font_size)
        hl_lines = _wrap_text(headline_up, hl_font, headline_pad_w, d)
    # Sub in body
    sub_font = _heavy_font(22)
    sub_lines = _wrap_text(sub, sub_font, pad_w, d)

    # Position vertically — leave room for bottom strip
    bottom_strip_h = 56
    avail_h = H - bottom_strip_h - 40
    total_h = sum((d.textbbox((0, 0), l, font=hl_font)[3] - d.textbbox((0, 0), l, font=hl_font)[1]) + 6 for l in hl_lines)
    total_h += 22
    total_h += sum((d.textbbox((0, 0), l, font=sub_font)[3] - d.textbbox((0, 0), l, font=sub_font)[1]) + 4 for l in sub_lines)
    cur_y = max(20, (avail_h - total_h) // 2)

    text_color = bg  # dark forest green on cream
    for line in hl_lines:
        bb = d.textbbox((0, 0), line, font=hl_font)
        d.text((pad_x - bb[0], cur_y - bb[1]), line, font=hl_font, fill=text_color)
        cur_y += (bb[3] - bb[1]) + 6
    cur_y += 16
    sub_color = (60, 60, 60)
    for line in sub_lines:
        bb = d.textbbox((0, 0), line, font=sub_font)
        d.text((pad_x - bb[0], cur_y - bb[1]), line, font=sub_font, fill=sub_color)
        cur_y += (bb[3] - bb[1]) + 4

    # Bottom strip — red ribbon spanning full width with key claims
    strip_h = bottom_strip_h
    d.rectangle([0, H - strip_h, W, H], fill=accent)
    strip_text = "BRAND NEW 2026 EDITION  •  EASY ON EYES  •  PREMIUM EDITION"
    sf = _heavy_font(22)
    sbb = d.textbbox((0, 0), strip_text, font=sf)
    while (sbb[2] - sbb[0]) > W - 60 and sf.size > 14:
        sf = _heavy_font(sf.size - 2)
        sbb = d.textbbox((0, 0), strip_text, font=sf)
    d.text((W // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0],
            H - strip_h // 2 - (sbb[3] - sbb[1]) // 2 - sbb[1]),
           strip_text, font=sf, fill=accent_ink)

    # Verified-by-hand stamp top-right
    img = _draw_verified_stamp(img, cx=W - 105, cy=85, radius=70, rotation=10,
                                ring_color=label_yellow, fill_color=accent, text_color=(255, 255, 255))

    # Top accent ribbon — yellow→gold gradient (simulated as solid yellow band 8px tall)
    d2 = ImageDraw.Draw(img)
    d2.rectangle([0, 0, W, 8], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_2_difficulty_cards(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 970x600 — 3 colored difficulty cards (Easy green / Medium gold / Hard red)
    with mini sample grids + count badge + footer caption."""
    W, H = 970, 600
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    label_yellow = _hex_to_rgb(scheme["label_color"])

    img = Image.new("RGB", (W, H), bg)
    img = _grid_overlay(img, cell=50, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    # Headline
    headline = (mod.get("headline", "From Easy to Hard — Find Your Level")).upper()
    sub = mod.get("body_text", "Train your brain across all 3 difficulty levels")

    hf = _heavy_font(40)
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 22:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 25 - hbb[1]),
           headline, font=hf, fill=label_yellow)

    # Sub
    sf = _heavy_font(20)
    sbb = d.textbbox((0, 0), sub, font=sf)
    while (sbb[2] - sbb[0]) > W - 80 and sf.size > 14:
        sf = _heavy_font(sf.size - 1)
        sbb = d.textbbox((0, 0), sub, font=sf)
    d.text((W // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0], 78 - sbb[1]),
           sub, font=sf, fill=(255, 255, 255))

    # Difficulty distribution from plan
    dist = plan.get("difficulty_distribution", {}) or {}
    n_easy = dist.get("easy", 35)
    n_med = dist.get("medium", 40)
    n_hard = dist.get("hard", 25)

    # Sample puzzles (one per difficulty)
    puzzles_path = Path(config.get_book_dir(theme)) / "sudoku_puzzles.json"
    samples = _pick_sample_puzzles(puzzles_path, ["easy", "medium", "hard"])
    sample_map = {diff: clues for diff, clues in samples}

    # Card layout
    card_w = 280
    card_h = 400
    gap = 22
    total_w = card_w * 3 + gap * 2
    start_x = (W - total_w) // 2
    card_y = 130

    cards = [
        {"color": (46, 139, 87), "ink": (255, 255, 255), "label": "EASY",
         "count": f"{n_easy} PUZZLES", "footer": "START HERE",
         "clues": sample_map.get("easy")},
        {"color": (245, 200, 66), "ink": (40, 40, 40), "label": "MEDIUM",
         "count": f"{n_med} PUZZLES", "footer": "CHALLENGE YOURSELF",
         "clues": sample_map.get("medium")},
        {"color": (200, 32, 46), "ink": (255, 255, 255), "label": "HARD",
         "count": f"{n_hard} PUZZLES", "footer": "BECOME A PRO",
         "clues": sample_map.get("hard")},
    ]
    for i, c in enumerate(cards):
        x = start_x + i * (card_w + gap)
        _draw_difficulty_card(img, x, card_y, card_w, card_h,
                               card_color=c["color"], ink_color=c["ink"],
                               level_label=c["label"], count_text=c["count"],
                               footer_text=c["footer"], clues=c["clues"], shadow=True)

    # Top accent ribbon
    ImageDraw.Draw(img).rectangle([0, 0, W, 6], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_2_highlights(theme: str, plan: dict, mod: dict, out_dir: Path) -> None:
    """Four 970x600 highlight panels — one per benefit. Saves as separate files."""
    W, H = 970, 600
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    accent_ink = _hex_to_rgb(scheme["puzzle_pill_ink"])
    title_color = _hex_to_rgb(scheme["title_color"])

    # Default 4 highlights — pull from mod or use sensible defaults
    highlights = mod.get("highlights") or mod.get("panels")
    if not highlights:
        # Derive from headline + body fallback
        if scheme_name == "green":  # book #8
            highlights = [
                {"title": "30-Point Numerals", "body": "Giant digits readable without a magnifier."},
                {"title": "One Puzzle / Page", "body": "Generous margins, plenty of writing room."},
                {"title": "100 Verified Puzzles", "body": "Every grid has exactly one solution."},
                {"title": "Solutions Included", "body": "Full answer key at the back."},
            ]
        else:  # book #9
            highlights = [
                {"title": "Builds Logic", "body": "Number-sense and pattern reasoning."},
                {"title": "Screen-Free", "body": "Calm focus — no apps, no distractions."},
                {"title": "Confidence Ladder", "body": "Easy first, then harder. Kids finish."},
                {"title": "Sticker Rewards", "body": "Celebrate progress between sections."},
            ]

    out_dir.mkdir(parents=True, exist_ok=True)
    for i, hl in enumerate(highlights[:4], start=1):
        img = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(img)
        _draw_digit_watermark(d, 0, 0, W, H, _hex_to_rgb(scheme["watermark"]), seed=hash((theme, i)) & 0xFFFF, density=20)

        # Big number badge top
        badge_d = 130
        cx, cy = W // 2, 130
        d.ellipse([cx - badge_d // 2, cy - badge_d // 2, cx + badge_d // 2, cy + badge_d // 2], fill=accent)
        nf = _heavy_font(64)
        nt = str(i)
        nbb = d.textbbox((0, 0), nt, font=nf)
        d.text((cx - (nbb[2] - nbb[0]) // 2 - nbb[0], cy - (nbb[3] - nbb[1]) // 2 - nbb[1]),
               nt, font=nf, fill=accent_ink)

        # Title
        tf = _heavy_font(48)
        title_text = hl["title"].upper()
        tbb = d.textbbox((0, 0), title_text, font=tf)
        # Auto-shrink
        while (tbb[2] - tbb[0]) > W - 80 and tf.size > 24:
            tf = _heavy_font(tf.size - 4)
            tbb = d.textbbox((0, 0), title_text, font=tf)
        d.text((W // 2 - (tbb[2] - tbb[0]) // 2 - tbb[0], 280 - tbb[1]),
               title_text, font=tf, fill=title_color)

        # Body wrapped
        body = hl.get("body", "")
        bf = _heavy_font(24)
        body_lines = _wrap_text(body, bf, W - 100, d)
        cur_y = 380
        for line in body_lines:
            bb = d.textbbox((0, 0), line, font=bf)
            d.text((W // 2 - (bb[2] - bb[0]) // 2 - bb[0], cur_y - bb[1]),
                   line, font=bf, fill=title_color)
            cur_y += (bb[3] - bb[1]) + 8

        path = out_dir / f"module_2_highlight_{i}.png"
        img.save(path, "PNG", dpi=(300, 300))
        print(f"  ✓ {path.name} ({W}x{H})")


def render_module_4_inside(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 970x600 — interior page mockup (left 65%) + checkmark feature list (right 35%)."""
    W, H = 970, 600
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    title_color = _hex_to_rgb(scheme["title_color"])  # white
    label_yellow = _hex_to_rgb(scheme["label_color"])

    img = Image.new("RGB", (W, H), bg)
    img = _grid_overlay(img, cell=50, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    # Headline (yellow)
    hf = _heavy_font(36)
    headline = (mod.get("headline", "Designed for Comfort")).upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 18:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 28 - hbb[1]),
           headline, font=hf, fill=label_yellow)

    # Sub (white)
    sub = "Actual page layout — every puzzle gets a full page"
    sf = _heavy_font(18)
    sbb = d.textbbox((0, 0), sub, font=sf)
    d.text((W // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0], 78 - sbb[1]),
           sub, font=sf, fill=title_color)

    # ---- Left 65% — interior page mockup (single big page card) ----
    puzzles_path = Path(config.get_book_dir(theme)) / "sudoku_puzzles.json"
    samples = _pick_sample_puzzles(puzzles_path, ["easy", "medium"])
    left_w = int(W * 0.62)
    canvas_rgba = img.convert("RGBA")

    if samples:
        # Two pages overlapping at small angle
        page_w = 220
        page_h = 350
        center_x = left_w // 2
        center_y = H // 2 + 40
        positions = [
            {"angle": -6, "x_off": -85, "y_off": 10, "header_prefix": "PAGE  12", "diff": samples[0][0], "clues": samples[0][1]},
            {"angle": 5,  "x_off": 85,  "y_off": -10, "header_prefix": "PAGE  68", "diff": samples[1][0] if len(samples) > 1 else "medium",
             "clues": samples[1][1] if len(samples) > 1 else samples[0][1]},
        ]
        for pos in positions:
            card_img = Image.new("RGBA", (page_w + 40, page_h + 40), (0, 0, 0, 0))
            _draw_sudoku_card(
                card_img, 20, 20, page_w, page_h, pos["clues"], pos["diff"],
                bg_color=accent, title_color=(255, 255, 255), pad=10, shadow=True,
                header_prefix=pos["header_prefix"],
            )
            if pos["angle"] != 0:
                card_img = card_img.rotate(-pos["angle"], expand=True, resample=Image.BICUBIC)
            cx = center_x - card_img.size[0] // 2 + pos["x_off"]
            cy = center_y - card_img.size[1] // 2 + pos["y_off"]
            canvas_rgba.alpha_composite(card_img, (cx, cy))

    img = canvas_rgba.convert("RGB")
    d = ImageDraw.Draw(img)

    # ---- Right 35% — yellow checkmark feature list ----
    list_x = left_w + 30
    list_w = W - list_x - 25
    list_y = 140
    items = mod.get("features") or (
        ["30-Point Numerals", "1 Puzzle Per Page", "Generous Margins", "Solutions in Back", "Hand-Verified"]
        if scheme_name == "green"
        else ["9x9 Full-Page Grid", "Ocean Animal + Fun Fact", "Generous Writing Space", "Solutions in Back", "Strategy Guide Inside"]
    )
    item_h = 62
    for i, t in enumerate(items):
        y = list_y + i * item_h
        # Yellow circle with white check
        circle_d = 38
        cx_c = list_x + circle_d // 2 + 4
        cy_c = y + circle_d // 2 + 4
        d.ellipse([list_x + 4, y + 4, list_x + 4 + circle_d, y + 4 + circle_d],
                  fill=label_yellow)
        _icon_check(d, cx_c, cy_c, circle_d - 12, (255, 255, 255))
        # Label text
        tf = _heavy_font(20)
        tbb = d.textbbox((0, 0), t, font=tf)
        while (tbb[2] - tbb[0]) > list_w - 60 and tf.size > 13:
            tf = _heavy_font(tf.size - 1)
            tbb = d.textbbox((0, 0), t, font=tf)
        d.text((list_x + circle_d + 18 - tbb[0],
                cy_c - (tbb[3] - tbb[1]) // 2 - tbb[1]),
               t, font=tf, fill=(255, 255, 255))

    # Top accent ribbon
    ImageDraw.Draw(img).rectangle([0, 0, W, 6], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_5_size_compare(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 970x300 — small '5' (cream cell) vs huge '5' (dark cell) with magnifier + arrow."""
    W, H = 970, 300
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    label_yellow = _hex_to_rgb(scheme["label_color"])
    title_color = _hex_to_rgb(scheme["title_color"])

    img = Image.new("RGB", (W, H), bg)
    img = _grid_overlay(img, cell=46, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    hf = _heavy_font(30)
    headline = mod.get("headline", "14-Point vs 30-Point — The Visible Difference").upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 16:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 22 - hbb[1]),
           headline, font=hf, fill=label_yellow)

    cell_y = 80
    cell_h = 165
    cell_w = 230
    s_text = "5"

    # Left cell — small numeral on cream
    left_x = 90
    d.rectangle([left_x, cell_y, left_x + cell_w, cell_y + cell_h],
                fill=(252, 246, 230), outline=(40, 40, 40), width=3)
    sf = _heavy_font(60)
    sbb = d.textbbox((0, 0), s_text, font=sf)
    d.text((left_x + cell_w // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0],
            cell_y + cell_h // 2 - (sbb[3] - sbb[1]) // 2 - sbb[1]),
           s_text, font=sf, fill=(40, 40, 40))
    lf = _heavy_font(16)
    lt = "STANDARD 14-PT"
    lbb = d.textbbox((0, 0), lt, font=lf)
    d.text((left_x + cell_w // 2 - (lbb[2] - lbb[0]) // 2 - lbb[0],
            cell_y + cell_h + 8 - lbb[1]),
           lt, font=lf, fill=title_color)

    # Right cell — huge numeral on dark, yellow border
    right_x = W - 90 - cell_w
    d.rectangle([right_x, cell_y, right_x + cell_w, cell_y + cell_h],
                fill=(20, 60, 40), outline=label_yellow, width=4)
    bf_30 = _heavy_font(170)
    bbb = d.textbbox((0, 0), s_text, font=bf_30)
    d.text((right_x + cell_w // 2 - (bbb[2] - bbb[0]) // 2 - bbb[0],
            cell_y + cell_h // 2 - (bbb[3] - bbb[1]) // 2 - bbb[1]),
           s_text, font=bf_30, fill=(255, 255, 255))
    lt2 = "OUR 30-PT — 2x LARGER"
    lbb2 = d.textbbox((0, 0), lt2, font=lf)
    d.text((right_x + cell_w // 2 - (lbb2[2] - lbb2[0]) // 2 - lbb2[0],
            cell_y + cell_h + 8 - lbb2[1]),
           lt2, font=lf, fill=label_yellow)

    # Magnifier icon between cells (yellow circle + handle on red rect arrow)
    mid_x = (left_x + cell_w + right_x) // 2
    mag_y = cell_y + cell_h // 2
    mag_r = 28
    d.ellipse([mid_x - mag_r, mag_y - mag_r, mid_x + mag_r, mag_y + mag_r],
              outline=label_yellow, width=5, fill=(20, 60, 40))
    # Plus inside magnifier
    d.line([(mid_x - 10, mag_y), (mid_x + 10, mag_y)], fill=label_yellow, width=4)
    d.line([(mid_x, mag_y - 10), (mid_x, mag_y + 10)], fill=label_yellow, width=4)
    # Handle
    d.line([(mid_x + mag_r - 4, mag_y + mag_r - 4),
            (mid_x + mag_r + 14, mag_y + mag_r + 14)],
           fill=label_yellow, width=6)
    # Curved arrow from magnifier to right cell (small arc segment)
    d.line([(mid_x + mag_r + 16, mag_y + mag_r + 8), (right_x - 12, mag_y + 30)],
           fill=accent, width=4)

    # Top accent ribbon
    d.rectangle([0, 0, W, 5], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_6_verified(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 970x300 — Why Hand-Verified Matters: bad case (multiple solutions) vs good case (1 solution)."""
    W, H = 970, 300
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])  # red
    label_yellow = _hex_to_rgb(scheme["label_color"])
    title_color = _hex_to_rgb(scheme["title_color"])
    green_good = (46, 139, 87)

    img = Image.new("RGB", (W, H), bg)
    img = _grid_overlay(img, cell=46, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    # Headline
    hf = _heavy_font(30)
    headline = (mod.get("headline", "Why Hand-Verified Matters")).upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 16:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 22 - hbb[1]),
           headline, font=hf, fill=label_yellow)

    # Two cells side-by-side (BAD vs GOOD)
    cell_y = 78
    cell_h = 175
    cell_w = 290

    # Mini grid renderer — local helper for tiny grids inside cells
    def _mini_grid(cx_g, cy_g, size, clues=None, overlay_color=None,
                    show_check=False, all_filled=False):
        """Render a small sudoku grid centered at (cx_g, cy_g) with optional overlays."""
        cell = size / 9
        x0 = cx_g - size // 2
        y0 = cy_g - size // 2
        # White card behind
        d.rectangle([x0 - 3, y0 - 3, x0 + size + 3, y0 + size + 3], fill=(255, 255, 255))
        # Lines
        for i in range(10):
            lw = 2 if i % 3 == 0 else 1
            d.line([(x0, y0 + round(i * cell)), (x0 + size, y0 + round(i * cell))], fill=(20, 20, 20), width=lw)
            d.line([(x0 + round(i * cell), y0), (x0 + round(i * cell), y0 + size)], fill=(20, 20, 20), width=lw)
        # Clues / fill
        nf = _heavy_font(max(6, int(cell * 0.55)))
        if all_filled:
            # Pseudo-fill — write small numerals for 81 cells deterministically
            seq = [
                [5,3,4,6,7,8,9,1,2],
                [6,7,2,1,9,5,3,4,8],
                [1,9,8,3,4,2,5,6,7],
                [8,5,9,7,6,1,4,2,3],
                [4,2,6,8,5,3,7,9,1],
                [7,1,3,9,2,4,8,5,6],
                [9,6,1,5,3,7,2,8,4],
                [2,8,7,4,1,9,6,3,5],
                [3,4,5,2,8,6,1,7,9],
            ]
            for r in range(9):
                for c in range(9):
                    n = seq[r][c]
                    cxn = x0 + round(c * cell + cell / 2)
                    cyn = y0 + round(r * cell + cell / 2)
                    nbb = d.textbbox((0, 0), str(n), font=nf)
                    d.text((cxn - (nbb[2] - nbb[0]) // 2 - nbb[0],
                            cyn - (nbb[3] - nbb[1]) // 2 - nbb[1]),
                           str(n), fill=(40, 40, 40), font=nf)
        elif clues:
            for r in range(9):
                for c in range(9):
                    n = clues[r][c]
                    if not n:
                        continue
                    cxn = x0 + round(c * cell + cell / 2)
                    cyn = y0 + round(r * cell + cell / 2)
                    nbb = d.textbbox((0, 0), str(n), font=nf)
                    d.text((cxn - (nbb[2] - nbb[0]) // 2 - nbb[0],
                            cyn - (nbb[3] - nbb[1]) // 2 - nbb[1]),
                           str(n), fill=(40, 40, 40), font=nf)
        # Overlay diagonal lines (red — multiple solutions)
        if overlay_color:
            for i in range(3):
                offset = i * 18 - 18
                d.line([(x0 + 4, y0 + 4 + offset),
                        (x0 + size - 4, y0 + size - 4 + offset)],
                       fill=overlay_color, width=3)
        # Big check mark across the grid
        if show_check:
            check_size = size // 2
            cxn = cx_g
            cyn = cy_g + 4
            w_chk = 8
            d.line([(cxn - check_size // 2, cyn),
                    (cxn - 4, cyn + check_size // 2)],
                   fill=green_good, width=w_chk)
            d.line([(cxn - 4, cyn + check_size // 2),
                    (cxn + check_size // 2, cyn - check_size // 4)],
                   fill=green_good, width=w_chk)

    # Sample puzzle
    puzzles_path = Path(config.get_book_dir(theme)) / "sudoku_puzzles.json"
    sample_pair = _pick_sample_puzzles(puzzles_path, ["medium"])
    sample_clues = sample_pair[0][1] if sample_pair else None

    # Left cell — BAD (cream bg, red overlay)
    left_x = 50
    d.rectangle([left_x, cell_y, left_x + cell_w, cell_y + cell_h],
                fill=(252, 246, 230), outline=(40, 40, 40), width=3)
    grid_sz = cell_h - 50
    _mini_grid(left_x + 60, cell_y + cell_h // 2 - 10, grid_sz,
               clues=sample_clues, overlay_color=accent)
    # Speech bubble
    bub_x = left_x + cell_w - 110
    bub_y = cell_y + 14
    d.rectangle([bub_x, bub_y, bub_x + 100, bub_y + 70], fill=(255, 255, 255), outline=accent, width=2)
    bf = _heavy_font(11)
    for i, line in enumerate(["Solution 1", "Solution 2", "Solution 3..."]):
        bbb = d.textbbox((0, 0), line, font=bf)
        d.text((bub_x + 50 - (bbb[2] - bbb[0]) // 2 - bbb[0], bub_y + 10 + i * 18 - bbb[1]),
               line, font=bf, fill=accent)
    # Bad label below cell
    lf = _heavy_font(13)
    lt = "ALGORITHM-ONLY: MULTIPLE SOLUTIONS"
    lbb = d.textbbox((0, 0), lt, font=lf)
    while (lbb[2] - lbb[0]) > cell_w - 10 and lf.size > 9:
        lf = _heavy_font(lf.size - 1)
        lbb = d.textbbox((0, 0), lt, font=lf)
    d.text((left_x + cell_w // 2 - (lbb[2] - lbb[0]) // 2 - lbb[0],
            cell_y + cell_h + 6 - lbb[1]),
           lt, font=lf, fill=accent)

    # Right cell — GOOD (white bg, green check, yellow stamp corner)
    right_x = W - 50 - cell_w
    d.rectangle([right_x, cell_y, right_x + cell_w, cell_y + cell_h],
                fill=(255, 255, 255), outline=green_good, width=3)
    _mini_grid(right_x + cell_w // 2, cell_y + cell_h // 2 - 8, grid_sz,
               all_filled=True, show_check=True)
    # Yellow VERIFIED stamp top-right of cell
    stamp_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    img = _draw_verified_stamp(img, cx=right_x + cell_w - 32, cy=cell_y + 32,
                                radius=30, rotation=8,
                                ring_color=label_yellow,
                                fill_color=accent,
                                text_color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    # Good label below cell
    lt2 = "OUR BOOK: ONE UNIQUE SOLUTION"
    lf2 = _heavy_font(13)
    lbb2 = d.textbbox((0, 0), lt2, font=lf2)
    while (lbb2[2] - lbb2[0]) > cell_w - 10 and lf2.size > 9:
        lf2 = _heavy_font(lf2.size - 1)
        lbb2 = d.textbbox((0, 0), lt2, font=lf2)
    d.text((right_x + cell_w // 2 - (lbb2[2] - lbb2[0]) // 2 - lbb2[0],
            cell_y + cell_h + 6 - lbb2[1]),
           lt2, font=lf2, fill=green_good)

    # Center arrow (red→green)
    arrow_y = cell_y + cell_h // 2
    arrow_x1 = left_x + cell_w + 8
    arrow_x2 = right_x - 8
    # Gradient simulated as 3 segments
    seg_w = (arrow_x2 - arrow_x1) // 3
    for i, color in enumerate([accent, label_yellow, green_good]):
        d.line([(arrow_x1 + i * seg_w, arrow_y),
                (arrow_x1 + (i + 1) * seg_w, arrow_y)],
               fill=color, width=6)
    # Arrowhead green
    d.polygon([(arrow_x2, arrow_y),
               (arrow_x2 - 14, arrow_y - 10),
               (arrow_x2 - 14, arrow_y + 10)],
              fill=green_good)

    # Top accent ribbon
    ImageDraw.Draw(img).rectangle([0, 0, W, 5], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_7_three_col_benefits(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """v2 970x400 — 3 columns: Cognitive Boost / Easy on Eyes / Perfect Gift."""
    W, H = 970, 400
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    label_yellow = _hex_to_rgb(scheme["label_color"])
    title_color = _hex_to_rgb(scheme["title_color"])

    img = Image.new("RGB", (W, H), bg)
    img = _grid_overlay(img, cell=46, alpha=18, thick_every=3, thick_alpha=42)
    d = ImageDraw.Draw(img)

    # Headline
    hf = _heavy_font(34)
    headline = (mod.get("headline", "Built for the Reader — Not the Pageant")).upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 18:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 28 - hbb[1]),
           headline, font=hf, fill=label_yellow)

    cols = mod.get("columns") or [
        {"icon": "brain", "heading": "COGNITIVE BOOST",
         "body": "Daily logic training builds memory and focus. Backed by research on adult brain plasticity."},
        {"icon": "eye", "heading": "EASY ON EYES",
         "body": "True 30-point numerals — bigger than any other large-print sudoku on Amazon."},
        {"icon": "gift", "heading": "PERFECT GIFT",
         "body": "Mother's Day, birthdays, holidays, get-well boxes. Pair with a soft-grip pencil."},
    ]
    col_w = (W - 80) // 3
    col_y = 100

    for i, c in enumerate(cols):
        cx_col = 40 + i * col_w + col_w // 2
        # Yellow circle icon background
        circle_d = 92
        d.ellipse([cx_col - circle_d // 2, col_y, cx_col + circle_d // 2, col_y + circle_d],
                  fill=label_yellow)
        renderer = ICON_RENDERERS.get(c["icon"])
        if renderer:
            renderer(d, cx_col, col_y + circle_d // 2, int(circle_d * 0.55), (255, 255, 255))

        # Heading
        hcf = _heavy_font(22)
        hcbb = d.textbbox((0, 0), c["heading"], font=hcf)
        while (hcbb[2] - hcbb[0]) > col_w - 20 and hcf.size > 14:
            hcf = _heavy_font(hcf.size - 1)
            hcbb = d.textbbox((0, 0), c["heading"], font=hcf)
        d.text((cx_col - (hcbb[2] - hcbb[0]) // 2 - hcbb[0],
                col_y + circle_d + 18 - hcbb[1]),
               c["heading"], font=hcf, fill=label_yellow)

        # Body — wrap
        bf = _heavy_font(15)
        body_lines = _wrap_text(c["body"], bf, col_w - 30, d)
        cur_y = col_y + circle_d + 60
        for line in body_lines[:5]:
            bbb = d.textbbox((0, 0), line, font=bf)
            d.text((cx_col - (bbb[2] - bbb[0]) // 2 - bbb[0],
                    cur_y - bbb[1]),
                   line, font=bf, fill=title_color)
            cur_y += (bbb[3] - bbb[1]) + 4

    # Top accent ribbon
    ImageDraw.Draw(img).rectangle([0, 0, W, 5], fill=label_yellow)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_5_ladder(theme: str, plan: dict, mod: dict, out_path: Path) -> None:
    """970x300 — confidence-first difficulty ladder (book #9)."""
    W, H = 970, 300
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    accent_ink = _hex_to_rgb(scheme["puzzle_pill_ink"])
    title_color = _hex_to_rgb(scheme["title_color"])

    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    hf = _heavy_font(30)
    headline = mod.get("headline", "Confidence-First Difficulty Ladder").upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 16:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 25 - hbb[1]),
           headline, font=hf, fill=title_color)

    # 3 stair steps: EASY 70 → MEDIUM 50 → SOLVER ✓
    diff_dist = plan.get("difficulty_distribution", {}) or {}
    hard_count = diff_dist.get("hard")
    if hard_count:
        steps = [
            {"label": "EASY",   "count": diff_dist.get("easy", 50),   "h": 110},
            {"label": "MEDIUM", "count": diff_dist.get("medium", 60), "h": 150},
            {"label": "HARD",   "count": hard_count,                   "h": 190},
        ]
    else:
        steps = [
            {"label": "EASY",   "count": diff_dist.get("easy", 70),   "h": 110},
            {"label": "MEDIUM", "count": diff_dist.get("medium", 50), "h": 150},
            {"label": "SOLVER", "count": None,                         "h": 190},
        ]
    step_w = 200
    gap = 30
    total_w = step_w * 3 + gap * 2
    start_x = (W - total_w) // 2
    base_y = H - 25  # bottom of steps

    # Render each step as a stack: rectangle from base_y - height up to base_y
    for i, step in enumerate(steps):
        sx = start_x + i * (step_w + gap)
        sy_top = base_y - step["h"]
        # Step rectangle
        d.rectangle([sx, sy_top, sx + step_w, base_y], fill=accent)

        # Vertical layout INSIDE step: LABEL at top, big NUMBER center, "PUZZLES" small bottom
        # Reserve zones with explicit y coordinates so they never overlap
        label_y_center = sy_top + 22       # LABEL band
        number_y_center = sy_top + 60      # big number band
        puzzles_y_center = sy_top + 100    # "PUZZLES" small band

        # LABEL (top)
        lf = _heavy_font(24)
        lt = step["label"]
        lbb = d.textbbox((0, 0), lt, font=lf)
        d.text((sx + step_w // 2 - (lbb[2] - lbb[0]) // 2 - lbb[0],
                label_y_center - (lbb[3] - lbb[1]) // 2 - lbb[1]),
               lt, font=lf, fill=accent_ink)

        if step["count"] is not None:
            # Big number
            cf = _heavy_font(40)
            ct = str(step["count"])
            cbb = d.textbbox((0, 0), ct, font=cf)
            d.text((sx + step_w // 2 - (cbb[2] - cbb[0]) // 2 - cbb[0],
                    number_y_center - (cbb[3] - cbb[1]) // 2 - cbb[1]),
                   ct, font=cf, fill=accent_ink)
            # PUZZLES sublabel
            sf2 = _heavy_font(14)
            st = "PUZZLES"
            sbb = d.textbbox((0, 0), st, font=sf2)
            d.text((sx + step_w // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0],
                    puzzles_y_center - (sbb[3] - sbb[1]) // 2 - sbb[1]),
                   st, font=sf2, fill=accent_ink)
        else:
            # SOLVER step — just a checkmark, no number
            checkmark_size = 50
            cmx = sx + step_w // 2
            cmy = number_y_center + 10
            d.line([(cmx - checkmark_size // 2, cmy),
                    (cmx - 5, cmy + checkmark_size // 2)],
                   fill=accent_ink, width=8)
            d.line([(cmx - 5, cmy + checkmark_size // 2),
                    (cmx + checkmark_size // 2, cmy - checkmark_size // 4)],
                   fill=accent_ink, width=8)

    # Arrows between steps (positioned at base of step, BELOW all text)
    for i in range(2):
        ax1 = start_x + step_w + i * (step_w + gap) + 5
        ax2 = ax1 + gap - 10
        ay = base_y - 25  # near base of shorter step
        d.line([(ax1, ay), (ax2, ay)], fill=accent, width=5)
        d.polygon([(ax2, ay), (ax2 - 10, ay - 8), (ax2 - 10, ay + 8)], fill=accent)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


def render_module_6_scenarios(theme: str, plan: dict, mod: dict, out_path: Path,
                               icons: list[dict]) -> None:
    """970x300 — N icon + label scenarios (gift occasions or use cases)."""
    W, H = 970, 300
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])
    accent = _hex_to_rgb(scheme["puzzle_pill_bg"])
    accent_ink = _hex_to_rgb(scheme["puzzle_pill_ink"])
    title_color = _hex_to_rgb(scheme["title_color"])

    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    hf = _heavy_font(30)
    headline = mod.get("headline", "Perfect For").upper()
    hbb = d.textbbox((0, 0), headline, font=hf)
    while (hbb[2] - hbb[0]) > W - 60 and hf.size > 16:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), headline, font=hf)
    d.text((W // 2 - (hbb[2] - hbb[0]) // 2 - hbb[0], 22 - hbb[1]),
           headline, font=hf, fill=title_color)

    # Icons row
    n = len(icons)
    item_w = (W - 80) // n
    icon_y = 105
    icon_d = 80
    for i, item in enumerate(icons):
        ix = 40 + i * item_w + (item_w - icon_d) // 2
        cx_icon = ix + icon_d // 2
        cy_icon = icon_y + icon_d // 2
        # Circle bg
        d.ellipse([ix, icon_y, ix + icon_d, icon_y + icon_d], fill=accent)
        # Icon shape (programmatic — emoji glyphs render as tofu in Arial Black)
        icon_kind = item.get("icon", "gift")
        renderer = ICON_RENDERERS.get(icon_kind)
        if renderer:
            renderer(d, cx_icon, cy_icon, int(icon_d * 0.55), accent_ink)
        else:
            # Fallback: draw a numbered badge with the index
            f = _heavy_font(int(icon_d * 0.5))
            txt = str(i + 1)
            tbb = d.textbbox((0, 0), txt, font=f)
            d.text((cx_icon - (tbb[2] - tbb[0]) // 2 - tbb[0],
                    cy_icon - (tbb[3] - tbb[1]) // 2 - tbb[1]),
                   txt, font=f, fill=accent_ink)
        # Label below
        lf = _heavy_font(20)
        label = item["label"].upper()
        lbb = d.textbbox((0, 0), label, font=lf)
        # Auto-shrink
        while (lbb[2] - lbb[0]) > item_w - 20 and lf.size > 12:
            lf = _heavy_font(lf.size - 1)
            lbb = d.textbbox((0, 0), label, font=lf)
        d.text((40 + i * item_w + item_w // 2 - (lbb[2] - lbb[0]) // 2 - lbb[0],
                icon_y + icon_d + 18 - lbb[1]),
               label, font=lf, fill=title_color)

        # Sub-text
        st = item.get("sub", "")
        if st:
            sf = _heavy_font(14)
            sbb = d.textbbox((0, 0), st, font=sf)
            while (sbb[2] - sbb[0]) > item_w - 20 and sf.size > 10:
                sf = _heavy_font(sf.size - 1)
                sbb = d.textbbox((0, 0), st, font=sf)
            d.text((40 + i * item_w + item_w // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0],
                    icon_y + icon_d + 50 - sbb[1]),
                   st, font=sf, fill=title_color)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", dpi=(300, 300))
    print(f"  ✓ {out_path.name} ({W}x{H})")


# ──────────────────────────────────────────────────────────
# ==============================================================================
# TEMPLATE SYSTEM v3 — Competitor-pattern modules (2026)
# Self-contained: reads bookinfo.md directly, no DB required.
# Usage:  python scripts/generate_aplus.py --theme <key> --template {1|3|4}
#
# Template 1 — KM1: Gift/Health    (Rody Publishing Top BSR, Dạng 1 Full Ảnh)
# Template 3 — KM3: Volume/Minimal (Nova Publishing 1000+,  Dạng 2 Hybrid)
# Template 4 — KM4: Premium/Pain   (Mind & Logic Books,     Dạng 2 Hybrid)
# ==============================================================================

# ── Canvas size for all new templates ────────────────────────────────────────
APLUS_W, APLUS_H = 970, 600     # Standard Amazon A+ image dimensions
APLUS_DPI = (150, 150)           # Screen-optimised (Amazon recompresses above 72 dpi)

# ── Competitor-derived colour palette ────────────────────────────────────────
SAGE_GREEN   = (232, 245, 233)   # Rody pattern: module 2–4 background
DARK_GREEN   = (27,  67,  50)    # KM1 hero left panel
CREAM        = (255, 253, 231)   # KM1 hero right panel
NAVY         = (26,  35, 126)    # Text on cream / sage
GIFT_RED     = (183, 28,  28)    # KM1 headline, arrowheads
DARK_PREMIUM = (18,  18,  18)    # KM4 dark background
EASY_GREEN   = (46, 125,  50)    # Difficulty card — Easy
MED_YELLOW   = (245, 127, 23)    # Difficulty card — Medium
HARD_RED     = (198, 40,  40)    # Difficulty card — Hard
GOLD         = (245, 200, 66)    # Accent / verified stamp ring


# ── Poppler path detection (Windows) ─────────────────────────────────────────

def _find_poppler() -> str | None:
    """Return Poppler bin directory on Windows, or None on Linux/Mac (auto-found).

    Poppler is required by pdf2image to render PDF pages.  On Windows it must
    be installed manually and its /Library/bin added here or to PATH.
    Download: https://github.com/oschwartz10612/poppler-windows/releases
    """
    import platform
    if platform.system() != "Windows":
        return None  # Linux / Mac: pdf2image finds poppler via PATH
    candidates = [
        r"C:\poppler\Library\bin",
        r"C:\Program Files\poppler\Library\bin",
        r"C:\poppler-24.08.0\Library\bin",
        r"C:\tools\poppler\Library\bin",
        r"C:\ProgramData\chocolatey\lib\poppler\tools\Library\bin",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None  # pdf2image will raise a descriptive error if not found


# ── PDF page extractor ────────────────────────────────────────────────────────

def _extract_pdf_page(pdf_path: Path, page_num: int, dpi: int = 150) -> "Image.Image | None":
    """Extract one page from interior.pdf and return as PIL Image.

    Args:
        pdf_path:  Path to interior.pdf
        page_num:  1-based page number to extract
        dpi:       Render resolution. 150 dpi → ~1240 px tall for 8.5×11,
                   sufficient for 970 px wide A+ canvas after resize.

    Returns:
        PIL Image (RGB) or None when pdf2image / Poppler unavailable.

    Setup (one-time):
        pip install pdf2image
        Windows: download Poppler from the link above and unzip to C:\\poppler\\
    """
    if not _PDF2IMAGE_OK:
        print("  ⚠  pdf2image not installed — falling back to drawn grid")
        print("     Fix: pip install pdf2image  +  install Poppler (see _find_poppler)")
        return None

    poppler_path = _find_poppler()
    kwargs: dict = {"first_page": page_num, "last_page": page_num, "dpi": dpi}
    if poppler_path:
        kwargs["poppler_path"] = poppler_path

    try:
        pages = _pdf2img(str(pdf_path), **kwargs)
        return pages[0] if pages else None
    except Exception as exc:
        print(f"  ⚠  PDF extraction failed (page {page_num}): {exc}")
        return None


# ── Gemini AI scene generator ─────────────────────────────────────────────────

# Model name is read from .env so it can be updated when Gemini 3 releases.
# Current value: gemini-2.0-flash-exp-image-generation
# User target: "Gemini 3 Flash Image" → set GEMINI_IMAGE_MODEL in .env when available.
_GEMINI_IMAGE_MODEL = os.getenv(
    "GEMINI_IMAGE_MODEL",
    "gemini-3.1-flash-image-preview",
)


def _generate_ai_scene(
    prompt: str,
    cover_path: "str | Path | None" = None,
    target_size: tuple[int, int] = (APLUS_W, APLUS_H),
) -> "Image.Image | None":
    """Generate an A+ scene image using the best available AI provider.

    Priority order:
      1. OpenAI gpt-image-2  — latest model, supports cover image as input
      2. Gemini image model  — good quality, text-only prompt
      3. IMAGE_RENDERER      — ai33/bimai/kie, text-only prompt
      4. None                — caller falls back to Pillow

    Args:
        prompt:      Detailed image description.
        cover_path:  Path to cover.png — passed to OpenAI as reference image
                     so the model can accurately render the book cover in the scene.
        target_size: Output dimensions; default 970×600.
    """
    # ── Attempt 1: OpenAI gpt-image-2 (latest: accepts cover image as input) ──
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from openai import OpenAI as _OpenAI
            client = _OpenAI(api_key=openai_key)

            if cover_path and os.path.exists(str(cover_path)):
                # Send cover image + prompt → model composites book into scene
                with open(str(cover_path), "rb") as f:
                    response = client.images.edit(
                        model="gpt-image-2",
                        image=f,
                        prompt=prompt,
                        size="1536x1024",  # closest to 970×600 ratio (3:2)
                    )
            else:
                # Text-only generation
                response = client.images.generate(
                    model="gpt-image-2",
                    prompt=prompt,
                    size="1536x1024",
                )

            # Response is base64-encoded PNG
            img_bytes = base64.b64decode(response.data[0].b64_json)
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            print(f"  → OpenAI gpt-image-2 OK")
            return img.resize(target_size, Image.Resampling.LANCZOS)

        except Exception as exc:
            print(f"  ⚠  OpenAI failed ({type(exc).__name__}: {str(exc)[:80]}) — trying Gemini")

    # ── Attempt 2: Gemini image model ────────────────────────────────────────
    if _GEMINI_OK and os.getenv("GEMINI_API_KEY"):
        try:
            client = _genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
            response = client.models.generate_content(
                model=_GEMINI_IMAGE_MODEL,
                contents=prompt,
                config=_genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )
            for part in response.candidates[0].content.parts:
                if hasattr(part, "inline_data") and part.inline_data is not None:
                    raw = part.inline_data.data
                    if isinstance(raw, str):
                        raw = base64.b64decode(raw)
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                    return img.resize(target_size, Image.Resampling.LANCZOS)
        except Exception as exc:
            print(f"  ⚠  Gemini unavailable — trying IMAGE_RENDERER")

    # ── Attempt 3: existing image_providers (ai33 / bimai / kie / nanopic) ───
    try:
        from image_providers import generate_image as _gen_img
        print(f"  → Calling IMAGE_RENDERER for AI scene…")
        # 3:2 = 1.5:1 is closest to A+ banner ratio 970:600 = 1.617:1
        # and is universally supported across gpt-image-1, gemini, flux, etc.
        img = _gen_img(prompt, aspect_ratio="3:2")
        if img is not None:
            return img.resize(target_size, Image.Resampling.LANCZOS).convert("RGB")
    except Exception as exc:
        print(f"  ⚠  IMAGE_RENDERER also failed: {exc}")

    return None  # caller applies Pillow fallback


# Keep old name as alias for backward compatibility
_generate_gemini_scene = _generate_ai_scene


# ── 3D book tilt via Pillow perspective transform ─────────────────────────────

def _draw_3d_book_tilt(
    cover_path: "str | Path",
    target_h: int = 460,
    tilt_deg: float = 8.0,
    shadow_offset: tuple[int, int] = (18, 22),
    shadow_alpha: int = 160,
) -> "Image.Image":
    """Crop front panel from cover.png and apply perspective warp for '3D' look.

    The transform shifts the top-left corner inward so the top edge is narrower
    than the bottom — simulating a hardcover book standing upright at an angle.
    Adds a blurred drop shadow on a transparent RGBA canvas.

    Args:
        cover_path:    Path to full-wrap cover PNG (front + spine + back).
        target_h:      Desired height of the tilted book in pixels.
        tilt_deg:      Tilt angle. 6–8° = subtle; 12–15° = dramatic.
        shadow_offset: (x, y) pixel offset of the drop shadow.
        shadow_alpha:  Opacity of the drop shadow (0 = none, 255 = solid black).

    Returns:
        RGBA PIL Image with transparent background — paste onto any canvas.
    """
    cover = Image.open(str(cover_path)).convert("RGBA")
    cw, ch = cover.size

    # Crop the front panel (rightmost 46 % of the full-wrap cover)
    front = cover.crop((int(cw * 0.54), 0, cw, ch))

    # Scale to target height while keeping aspect ratio
    fw, fh = front.size
    new_w = int(fw * (target_h / fh))
    front = front.resize((new_w, target_h), Image.Resampling.LANCZOS)

    # Perspective warp: top narrows by `skew` pixels to simulate tilt
    skew = int(target_h * math.tan(math.radians(tilt_deg)))
    W, H = new_w, target_h

    try:
        import numpy as np

        # Map destination corners → source corners for Pillow's PERSPECTIVE mode
        def _perspective_coeffs(src_quad, dst_quad):
            matrix = []
            for (sx, sy), (dx, dy) in zip(src_quad, dst_quad):
                matrix += [
                    [dx, dy, 1, 0, 0, 0, -sx * dx, -sx * dy],
                    [0, 0, 0, dx, dy, 1, -sy * dx, -sy * dy],
                ]
            A = np.array(matrix, dtype=float)
            b = np.array([c for s in src_quad for c in s], dtype=float)
            return tuple(np.linalg.lstsq(A, b, rcond=None)[0])

        # Source = destination rectangle; dest = trapezoid with top shifted inward
        src = [(0, 0), (W, 0), (W, H), (0, H)]
        dst = [(skew, 0), (W, 0), (W, H), (0, H + skew)]
        coeffs = _perspective_coeffs(src, dst)
        tilted = front.transform(
            (W, H + skew), Image.Transform.PERSPECTIVE, coeffs,
            Image.Resampling.BICUBIC,
        )
    except ImportError:
        # numpy unavailable: simple rotation as a coarse fallback
        print("  ⚠  numpy not found — using rotation as 3D fallback")
        tilted = front.rotate(-tilt_deg, expand=True,
                               resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))

    sw, sh = tilted.size
    out_w = sw + shadow_offset[0] + 20
    out_h = sh + shadow_offset[1] + 20
    canvas = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))

    # Layered shadow (3 overlapping rectangles of decreasing alpha = cheap blur)
    for dx, dy, alpha in [(-3, -3, 50), (3, 3, 50), (shadow_offset[0], shadow_offset[1], shadow_alpha)]:
        layer = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rectangle(
            [10 + dx, 10 + dy, 10 + sw + dx, 10 + sh + dy],
            fill=(0, 0, 0, alpha),
        )
        canvas = Image.alpha_composite(canvas, layer)

    # Book on top of shadow
    canvas.alpha_composite(tilted, (10, 10))
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# KM1: Khuôn mẫu 1 — Gift/Health  (Rody Publishing Top BSR pattern)
# 4 modules, Dạng 1 Full Ảnh: all text burned into image, Amazon fields empty.
# ══════════════════════════════════════════════════════════════════════════════

def render_km1_radial_benefits(theme: str, plan: dict, out_path: Path) -> None:
    """KM1 Module 2: Open-book center + 4-arrow radial diagram + health benefits.

    Extracts a real puzzle page via pdf2image for the book spread.
    Falls back to a drawn sudoku grid if pdf2image is unavailable.
    Arrow + icon + benefit text at each corner — Rody Publishing pattern.
    """
    W, H = APLUS_W, APLUS_H

    # ── Background: sage green with subtle checker overlay ────────────────────
    img = Image.new("RGB", (W, H), SAGE_GREEN)
    d = ImageDraw.Draw(img)
    cell = 30
    dim = tuple(max(0, c - 20) for c in SAGE_GREEN)  # slightly darker checker
    for x in range(0, W, cell * 2):
        for y in range(0, H, cell * 2):
            d.rectangle([x, y, x + cell, y + cell], fill=dim)
            d.rectangle([x + cell, y + cell, x + cell * 2, y + cell * 2], fill=dim)

    # ── CENTER: open book spread ──────────────────────────────────────────────
    bk_w, bk_h = int(W * 0.40), int(H * 0.65)
    bk_x, bk_y = (W - bk_w) // 2, (H - bk_h) // 2 + 10

    interior_pdf = Path(config.get_book_dir(theme)) / "interior.pdf"
    real_page = (
        _extract_pdf_page(interior_pdf, 5)
        if interior_pdf.exists() else None
    )

    # Book drop shadow
    d.rectangle([bk_x - 6, bk_y - 4, bk_x + bk_w + 6, bk_y + bk_h + 8],
                 fill=tuple(max(0, c - 30) for c in SAGE_GREEN))
    # White page background
    d.rectangle([bk_x, bk_y, bk_x + bk_w, bk_y + bk_h], fill=(255, 255, 255))

    half = bk_w // 2 - 3
    if real_page:
        # Paste the same page mirrored on both sides to simulate open spread
        pg = real_page.resize((half, bk_h), Image.Resampling.LANCZOS).convert("RGB")
        img.paste(pg, (bk_x + 2, bk_y + 2))
        img.paste(pg, (bk_x + half + 5, bk_y + 2))
    else:
        # Drawn sudoku grid as fallback
        cs = bk_h // 9
        for i in range(10):
            lw = 2 if i % 3 == 0 else 1
            col = (60, 60, 60) if i % 3 == 0 else (150, 150, 150)
            y_ln = bk_y + i * cs
            d.line([(bk_x + 4,        y_ln), (bk_x + half - 2,        y_ln)], fill=col, width=lw)
            d.line([(bk_x + half + 5, y_ln), (bk_x + bk_w - 2,        y_ln)], fill=col, width=lw)
        for i in range(10):
            lw = 2 if i % 3 == 0 else 1
            col = (60, 60, 60) if i % 3 == 0 else (150, 150, 150)
            x_l = bk_x + 4 + i * (half // 9)
            x_r = bk_x + half + 5 + i * (half // 9)
            d.line([(x_l, bk_y), (x_l, bk_y + bk_h)], fill=col, width=lw)
            d.line([(x_r, bk_y), (x_r, bk_y + bk_h)], fill=col, width=lw)

    d = ImageDraw.Draw(img)  # refresh after any paste
    # Spine line
    d.rectangle([bk_x + half, bk_y, bk_x + half + 4, bk_y + bk_h], fill=(200, 200, 200))

    # Large-print badge below book
    if plan.get("font_size_pt"):
        badge = f"{plan['font_size_pt']}-PT LARGE PRINT"
        bf = _heavy_font(18)
        bbb = d.textbbox((0, 0), badge, font=bf)
        bw2 = bbb[2] - bbb[0] + 22
        bh2 = bbb[3] - bbb[1] + 8
        badge_x = (W - bw2) // 2
        badge_y = bk_y + bk_h + 10
        d.rectangle([badge_x, badge_y, badge_x + bw2, badge_y + bh2], fill=GIFT_RED)
        d.text((badge_x + 11 - bbb[0], badge_y + 4 - bbb[1]),
                badge, fill=(255, 255, 255), font=bf)

    # ── 4 corners: icon + 2-line benefit text ────────────────────────────────
    corners = [
        ("brain",  "STRENGTHEN LOGIC",  "AND CONCENTRATION"),   # top-left
        ("eye",    "STIMULATE",          "MENTAL AGILITY"),      # top-right
        ("flower", "REDUCE STRESS",      "AND PROMOTE CALM"),    # bottom-left
        ("heart",  "KEEP YOUR MIND",     "SHARP AT ANY AGE"),    # bottom-right
    ]
    anchor_fracs = [(0.12, 0.20), (0.88, 0.20), (0.12, 0.80), (0.88, 0.80)]
    book_cx = W // 2
    book_cy = bk_y + bk_h // 2

    for (icon_name, line1, line2), (fx, fy) in zip(corners, anchor_fracs):
        cx, cy = int(W * fx), int(H * fy)

        # Arrow from book edge toward corner (2-segment via midpoint)
        mid_x = (book_cx + cx) // 2
        mid_y = (book_cy + cy) // 2
        d.line([(book_cx, book_cy), (mid_x, mid_y), (cx, cy)],
                fill=GIFT_RED, width=3)
        # Arrowhead triangle
        angle = math.atan2(cy - mid_y, cx - mid_x)
        L, spread = 12, 0.45
        pts = [
            (cx, cy),
            (int(cx - L * math.cos(angle - spread)), int(cy - L * math.sin(angle - spread))),
            (int(cx - L * math.cos(angle + spread)), int(cy - L * math.sin(angle + spread))),
        ]
        d.polygon(pts, fill=GIFT_RED)

        # Icon inside navy circle above text
        ir = 26
        icon_cy = cy - 32
        d.ellipse([cx - ir, icon_cy - ir, cx + ir, icon_cy + ir], fill=NAVY)
        renderer = ICON_RENDERERS.get(icon_name)
        if renderer:
            renderer(d, cx, icon_cy, 30, (255, 255, 255))

        # Two-line benefit text centred under icon
        tf = _heavy_font(17)
        for j, txt in enumerate([line1, line2]):
            tb = d.textbbox((0, 0), txt, font=tf)
            tw = tb[2] - tb[0]
            d.text((cx - tw // 2 - tb[0], cy + 4 + j * 20 - tb[1]),
                    txt, fill=NAVY, font=tf)

    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km1_radial_benefits]")


def render_km1_gift_cta(theme: str, plan: dict, out_path: Path) -> None:
    """KM1 Module 4: Gift CTA — 'THE IDEAL GIFT' text + gift box scene.

    Tries Gemini AI for the gift-box-with-book scene (right side).
    Falls back to a Pillow-drawn gift box when Gemini is unavailable.
    The occasion list on the left is always rendered in Pillow.
    """
    W, H = APLUS_W, APLUS_H
    audience = (plan.get("audience") or "").lower()

    # ── Attempt AI scene for right half ──────────────────────────────────────
    cover_path_for_ai = config.get_cover_png_path(theme)
    ai_prompt = (
        f"Product photography: the sudoku puzzle book shown in the reference image "
        "placed next to a large red gift box with a shiny gold ribbon bow. "
        "The box is slightly open, book visible inside. "
        "Background: warm cream (#FFF8E1). Soft light from upper-left. "
        "Minimalist, festive, clean. No text added. "
        "Subject positioned on the RIGHT half; LEFT half mostly empty cream. "
        "970 × 600 px landscape."
    )
    scene = _generate_ai_scene(ai_prompt, cover_path=cover_path_for_ai, target_size=(W, H))

    if scene:
        img = scene.copy()
    else:
        # Pillow fallback: sage green + drawn gift box
        img = Image.new("RGB", (W, H), SAGE_GREEN)
        d_t = ImageDraw.Draw(img)
        bx, by = int(W * 0.57), int(H * 0.20)
        bw2, bh2 = 240, 270
        body_top = by + 55
        # Box body
        d_t.rectangle([bx, body_top, bx + bw2, by + bh2], fill=(183, 28, 28))
        # Vertical ribbon
        rw = 22
        mid = bx + bw2 // 2
        d_t.rectangle([mid - rw // 2, body_top, mid + rw // 2, by + bh2], fill=(255, 215, 0))
        # Horizontal ribbon
        d_t.rectangle([bx, body_top + bh2 // 3 - rw // 2,
                         bx + bw2, body_top + bh2 // 3 + rw // 2], fill=(255, 215, 0))
        # Bow loops
        br = 34
        d_t.ellipse([mid - br - rw // 2, by - br, mid - rw // 2, by + br], fill=(150, 0, 0))
        d_t.ellipse([mid + rw // 2, by - br, mid + br + rw // 2, by + br], fill=(150, 0, 0))
        # Bow knot centre
        d_t.ellipse([mid - 10, by - 10, mid + 10, by + 10], fill=(255, 215, 0))
        # Book cover sticking out of box
        cover_path = config.get_cover_png_path(theme)
        if os.path.exists(cover_path):
            cv = Image.open(cover_path).convert("RGB")
            cw_i, ch_i = cv.size
            front = cv.crop((int(cw_i * 0.54), 0, cw_i, ch_i))
            fh2 = int(bh2 * 0.70)
            fw2 = int(front.size[0] * fh2 / front.size[1])
            front = front.resize((fw2, fh2), Image.Resampling.LANCZOS)
            img.paste(front, (bx + (bw2 - fw2) // 2, body_top + 5))

    # ── Semi-transparent white overlay on left half for text legibility ───────
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle([0, 0, int(W * 0.52), H], fill=(255, 255, 255, 175))
    base = img.convert("RGBA")
    base.alpha_composite(overlay)
    img = base.convert("RGB")
    d = ImageDraw.Draw(img)

    # ── Left text: "THE IDEAL GIFT:" heading ─────────────────────────────────
    pad = 38
    heading = "THE IDEAL GIFT:"
    hf = _heavy_font(50)
    hbb = d.textbbox((0, 0), heading, font=hf)
    while (hbb[2] - hbb[0]) > int(W * 0.46) and hf.size > 26:
        hf = _heavy_font(hf.size - 2)
        hbb = d.textbbox((0, 0), heading, font=hf)
    d.text((pad - hbb[0], 55 - hbb[1]), heading, fill=GIFT_RED, font=hf)

    # ── Occasion list ─────────────────────────────────────────────────────────
    if "kid" in audience or "child" in audience:
        occasions = [
            "BACK TO SCHOOL",
            "BIRTHDAYS",
            "HOLIDAY STOCKING STUFFER",
            "ROAD TRIPS & RAINY DAYS",
        ]
    else:
        occasions = [
            "RETIREMENT",
            "BIRTHDAYS & ANNIVERSARIES",
            "MOTHER'S & FATHER'S DAY",
            "TRAVEL & LEISURE",
            "RECOVERY & WELLNESS",
        ]

    of = _heavy_font(30)
    y_occ = 130
    max_w = int(W * 0.46)
    for occ in occasions:
        tmp_f = of
        obb = d.textbbox((0, 0), occ, font=tmp_f)
        while (obb[2] - obb[0]) > max_w and tmp_f.size > 16:
            tmp_f = _heavy_font(tmp_f.size - 2)
            obb = d.textbbox((0, 0), occ, font=tmp_f)
        d.text((pad - obb[0], y_occ - obb[1]), occ, fill=NAVY, font=tmp_f)
        y_occ += (obb[3] - obb[1]) + 14

    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km1_gift_cta]")


# ══════════════════════════════════════════════════════════════════════════════
# KM3: Khuôn mẫu 3 — Minimalist Volume  (Nova Publishing 1000+ pattern)
# 3 modules, Dạng 2 Hybrid: clean images + text goes into Amazon text fields.
# ══════════════════════════════════════════════════════════════════════════════

def render_km3_hero_minimalist(theme: str, _plan: dict, out_path: Path) -> None:
    """KM3 Module 1: Pure white studio shot — book floating, no text in image.

    Text (headline + body) goes into Amazon Headline/Body fields (Dạng 2).
    Tries Gemini AI for studio-quality render. Falls back to Pillow white bg.
    """
    W, H = APLUS_W, APLUS_H
    cover_path_for_ai = config.get_cover_png_path(theme)
    ai_prompt = (
        "Minimalist product photography on a pure white background (#FFFFFF). "
        "The sudoku puzzle book shown in the reference image standing upright, "
        "positioned slightly left of centre. "
        "Slight 3-D perspective tilt (5 degrees), sharp drop shadow on the right. "
        "Clean overhead studio lighting. Book cover clearly readable. "
        "No other objects, no text, no humans. 970 × 600 px landscape."
    )
    scene = _generate_ai_scene(ai_prompt, cover_path=cover_path_for_ai, target_size=(W, H))

    if scene:
        img = scene
    else:
        # Pillow fallback: white canvas + tilted cover
        img = Image.new("RGB", (W, H), (255, 255, 255))
        cover_path = config.get_cover_png_path(theme)
        if os.path.exists(cover_path):
            book = _draw_3d_book_tilt(cover_path, target_h=460, tilt_deg=5)
            bx = (W - book.width) // 2 - 60
            by = (H - book.height) // 2
            if book.mode == "RGBA":
                img_rgba = img.convert("RGBA")
                img_rgba.alpha_composite(book, (bx, by))
                img = img_rgba.convert("RGB")
            else:
                img.paste(book, (bx, by))

    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km3_hero_minimalist]")


def render_km3_look_inside_real(theme: str, plan: dict, out_path: Path) -> None:
    """KM3 Module 2: Real interior pages as open-book spread on coloured bg.

    Extracts two actual puzzle pages (easy + medium) from interior.pdf.
    Falls back to a drawn placeholder if pdf2image is unavailable.
    """
    W, H = APLUS_W, APLUS_H
    diff = plan.get("difficulty_distribution", {})

    # Choose background colour from book's colour scheme
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    bg = _hex_to_rgb(scheme["bg"])

    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    interior_pdf = Path(config.get_book_dir(theme)) / "interior.pdf"
    audience = (plan.get("audience") or "").lower()
    puzzle_start = 7 if ("kid" in audience or "child" in audience) else 5
    easy_count = int(diff.get("easy", diff.get("warm_up", 10)))

    # Extract one easy and one medium puzzle page
    page_left  = _extract_pdf_page(interior_pdf, puzzle_start)              if interior_pdf.exists() else None
    page_right = _extract_pdf_page(interior_pdf, puzzle_start + easy_count) if interior_pdf.exists() else None

    spread_w = int(W * 0.70)
    spread_h = int(H * 0.80)
    spread_x = (W - spread_w) // 2
    spread_y = (H - spread_h) // 2 + 8
    half_w   = spread_w // 2 - 3

    # Book shadow + white pages
    shadow_col = tuple(max(0, c - 35) for c in bg)
    d.rectangle([spread_x - 8, spread_y - 4,
                  spread_x + spread_w + 8, spread_y + spread_h + 10], fill=shadow_col)
    d.rectangle([spread_x, spread_y, spread_x + spread_w, spread_y + spread_h],
                 fill=(255, 255, 255))

    for page_img, x_off in [(page_left, spread_x + 2), (page_right, spread_x + half_w + 6)]:
        if page_img:
            pg = page_img.resize((half_w, spread_h - 4), Image.Resampling.LANCZOS).convert("RGB")
            img.paste(pg, (x_off, spread_y + 2))
        else:
            d.rectangle([x_off, spread_y + 2, x_off + half_w, spread_y + spread_h - 2],
                         fill=(235, 235, 235))

    d = ImageDraw.Draw(img)
    # Spine shadow
    d.rectangle([spread_x + half_w, spread_y,
                  spread_x + half_w + 5, spread_y + spread_h], fill=(190, 190, 190))

    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km3_look_inside_real]")


# ══════════════════════════════════════════════════════════════════════════════
# KM4: Khuôn mẫu 4 — Premium Quality / Pain-point  (Mind & Logic Books pattern)
# 5 modules, Dạng 2 Hybrid.
# Modules 2–5 reuse existing render_module_* functions (difficulty cards,
# layout, benefits 3-col, infographic) — only Module 1 is new.
# ══════════════════════════════════════════════════════════════════════════════

def render_km4_dark_premium_hero(theme: str, plan: dict, out_path: Path) -> None:
    """KM4 Module 1: Dark premium hero — dark bg + tilted book + verified stamp.

    Tries Gemini AI for a dark gradient background, then composites the book
    and text in Pillow so typography is always sharp and on-brand.
    """
    W, H = APLUS_W, APLUS_H

    # ── Background: Gemini dark scene or Pillow fallback ─────────────────────
    ai_prompt = (
        "Dark premium studio background. "
        "Solid very dark charcoal (#1A1A1A) with a subtle radial vignette "
        "(centre slightly lighter at #252525, edges near black). "
        "No objects, no text, no patterns. Just a clean dark gradient. "
        "970 × 600 px landscape."
    )
    bg_scene = _generate_gemini_scene(ai_prompt, (W, H))
    img = bg_scene if bg_scene else Image.new("RGB", (W, H), DARK_PREMIUM)

    # ── Tilted book on left ───────────────────────────────────────────────────
    cover_path = config.get_cover_png_path(theme)
    if os.path.exists(cover_path):
        book = _draw_3d_book_tilt(cover_path, target_h=500, tilt_deg=6, shadow_alpha=200)
        bx = int(W * 0.04)
        by = max(0, (H - book.height) // 2)
        img_rgba = img.convert("RGBA")
        if book.mode == "RGBA":
            img_rgba.alpha_composite(book, (bx, by))
        else:
            img_rgba.paste(book, (bx, by))
        img = img_rgba.convert("RGB")

    d = ImageDraw.Draw(img)

    # ── Right-side text (white on dark) ──────────────────────────────────────
    tx = int(W * 0.52)
    tw = W - tx - 36
    year = plan.get("front_year_text", "2026")

    # Main headline
    headline = f"The Ultimate Sudoku Challenge — {year} Edition"
    hf = _heavy_font(34)
    hl = _wrap_text(headline, hf, tw, d)
    while len(hl) > 3 and hf.size > 18:
        hf = _heavy_font(hf.size - 2)
        hl = _wrap_text(headline, hf, tw, d)

    cy = 52
    for line in hl:
        bb = d.textbbox((0, 0), line, font=hf)
        d.text((tx - bb[0], cy - bb[1]), line, fill=(255, 255, 255), font=hf)
        cy += (bb[3] - bb[1]) + 6

    # Supporting claims
    puzzle_count = plan.get("puzzle_count", "")
    claims = []
    if puzzle_count:
        claims.append(f"• {puzzle_count} Carefully Curated Puzzles")
    claims += ["• Verified by Hand — No Errors, No Duplicates",
               "• Brand New Format  •  Premium Edition"]

    sf = _heavy_font(22)
    cy += 16
    for claim in claims:
        cb = d.textbbox((0, 0), claim, font=sf)
        d.text((tx - cb[0], cy - cb[1]), claim, fill=(190, 190, 190), font=sf)
        cy += (cb[3] - cb[1]) + 9

    # ── Gold bottom strip ─────────────────────────────────────────────────────
    d.rectangle([0, H - 42, W, H], fill=GOLD)
    strip = "BRAND NEW FORMAT  •  VERIFIED BY HAND  •  PREMIUM EDITION"
    stf = _heavy_font(18)
    sbb = d.textbbox((0, 0), strip, font=stf)
    while (sbb[2] - sbb[0]) > W - 60 and stf.size > 12:
        stf = _heavy_font(stf.size - 2)
        sbb = d.textbbox((0, 0), strip, font=stf)
    d.text(
        (W // 2 - (sbb[2] - sbb[0]) // 2 - sbb[0],
         H - 21 - (sbb[3] - sbb[1]) // 2 - sbb[1]),
        strip, fill=DARK_PREMIUM, font=stf,
    )

    # ── Verified-by-Hand stamp (top-right corner) ─────────────────────────────
    scheme_name = (plan.get("front_color_scheme") or "green").lower()
    scheme = SUDOKU_FRONT_COLOR_SCHEMES.get(scheme_name, SUDOKU_FRONT_COLOR_SCHEMES["green"])
    accent_col = _hex_to_rgb(scheme["puzzle_pill_bg"])
    img = _draw_verified_stamp(img, cx=W - 78, cy=68, radius=58, rotation=12,
                                ring_color=GOLD, fill_color=accent_col,
                                text_color=(255, 255, 255))

    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km4_dark_premium_hero]")


# ══════════════════════════════════════════════════════════════════════════════
# KM2: Khuôn mẫu 2 — Kids Animal Sudoku  (jungle/safari theme)
# 4 modules, Dạng 1 Full Ảnh. Based on JSON spec analysis + page inspection.
#
# Confirmed page numbers for sudoku_kids_animals_6_8:
#   p8  = Animal Quiz! (hidden clue)
#   p9  = First warmup 6×6 puzzle with animal
#   p51 = First 9×9 easy puzzle with Giraffe fun fact
#   p50 = Quiz Answers  ← NEVER use (reveals answers)
# ══════════════════════════════════════════════════════════════════════════════

JUNGLE_PALE_GREEN = (220, 242, 220)
JUNGLE_DARK_GREEN = (22,  80,  22)
JUNGLE_ORANGE     = (210,  90,  20)
JUNGLE_YELLOW     = (255, 220,  30)

_KM2_QUIZ_PAGE  = 8    # Animal Quiz! — Module 3
_KM2_6X6_PAGE   = 9    # First warmup puzzle — Module 2 left
_KM2_9X9_PAGE   = 51   # Puzzle #041 Giraffe fun fact — Module 2 right


def _km2_get_theme_cfg(plan: dict) -> dict:
    """Return per-theme config dict used by all 4 KM2 render functions.

    Detects theme from front_color_scheme or theme_key.
    Currently supports: jungle/animals (default) and ocean (blue).
    """
    color_scheme = plan.get("front_color_scheme", "green")
    theme_key    = plan.get("theme_key", "")
    puzzle_count = plan.get("puzzle_count") or None
    diff         = plan.get("difficulty_distribution", {})
    imprint      = plan.get("author") or plan.get("imprint") or "ZenMind Press"

    if color_scheme == "blue" or "ocean" in theme_key:
        total = puzzle_count or (sum(diff.values()) if diff else 150)
        return {
            # Colors
            "BG":        (210, 235, 248),   # pale ocean blue
            "DARK":      (10,  45, 110),    # deep navy
            "ACCENT":    (27, 152, 224),    # bright teal
            "HIGHLIGHT": (255, 230,  60),   # sunny yellow
            # Pages
            "PAGE_FRONT": 8,   # Easy #001 CORAL REEF Clownfish
            "PAGE_BACK":  57,  # Medium #097 OPEN OCEAN Manta Ray
            "PAGE_QUIZ":  113, # Amazing Ocean Facts bonus page
            # Hero module
            "PUZZLE_TYPE":   "OCEAN ANIMAL",
            "PUZZLE_COUNT":  total,
            "AGE_RANGE":     "AGES 8–12",
            "SUB":           "Explore the deep and master each level!",
            "BADGES":        ["3 LEVELS", f"{total}\nPUZZLES", "OCEAN\nFUN FACTS", "SOLUTIONS\nINCLUDED"],
            # Features module
            "FEATURES_HEADLINE": ["FUN PUZZLES WITH", "OCEAN FACTS!"],
            "FEATURES_SUB":      ["Discover deep-sea secrets while", "sharpening your logic skills!"],
            "BULLETS": [
                f"{total} challenging 9x9 puzzles",
                "3 zones: Coral Reef, Open Ocean, Deep Sea",
                "Easy to Medium to Hard progression",
                "Ocean creature fun facts on every page",
                "Amazing Ocean Facts bonus section",
                "Screen-free brain-boosting fun",
            ],
            "FOOTER": "MORE OCEAN ADVENTURES COMING SOON!",
            # Quiz/curiosity module
            "QUIZ_HEADLINE": ["DISCOVER", "OCEAN SECRETS!"],
            "STEPS": [
                ((27, 152, 224),   "1", "SOLVE THE PUZZLE"),
                ((10,  45, 110),   "2", "READ THE FUN FACT"),
                ((0, 160, 140),    "3", "LEARN & WONDER"),
                ((10,  45, 110),   "4", "BECOME AN OCEAN EXPERT!"),
            ],
            "STEP_NOTE": ["Amazing ocean facts wait", "on every puzzle page!"],
            # Gift module
            "GIFT_HEADLINE": ["THE PERFECT GIFT", "FOR OCEAN EXPLORERS!"],
            "GIFT_SUB":      f"A thoughtful activity book for curious kids ages 8–12.",
            "GIFT_CTA":      "DIVE INTO MORE ADVENTURES!",
            "OCCASIONS": ["Birthdays & Holidays", "Back-to-School", "Screen-Free Fun",
                           "Classroom Rewards", "More Ocean Books Coming Soon!"],
            "GIFT_FOOTER":   f"Watch for more ocean adventures from {imprint}.",
            # AI prompts
            # Full-composition prompt — AI renders the COMPLETE module (book + text + badges)
            # render_km2_hero will use this and skip Pillow overlay when AI succeeds
            "AI_GENERATES_TEXT": True,
            "AI_HERO_PROMPT": (
                "Design a professional Amazon A+ product image banner. Landscape 970x600 px.\n\n"
                "LAYOUT — two distinct halves:\n"
                "LEFT HALF (0-48% width): The kids sudoku book shown in 3D perspective tilt (leaning ~10 degrees right). "
                "Rich underwater scene behind/around the book: colorful coral reef, tropical fish (clownfish, shark, "
                "octopus, sea turtle), bubbles floating up. Vibrant deep-blue and teal ocean colors. "
                "The book cover must be clearly readable — do not obscure it.\n\n"
                "RIGHT HALF (52-100% width): Clean solid pale ocean-blue background (#D2EBF8). "
                "NO fish, NO coral here — just the background color and these EXACT text/graphic elements "
                "rendered sharply and legibly:\n\n"
                "1. MAIN HEADLINE — two lines, very large bold white text (~68px), "
                "modern rounded sans-serif, subtle dark-navy (#0A2D6E) drop shadow:\n"
                "   Line 1: '150 FUN OCEAN ANIMAL'\n"
                "   Line 2: 'SUDOKU PUZZLES'\n"
                "   (top of right half, left-aligned with ~20px left margin inside right half)\n\n"
                "2. TEAL BADGE — bright teal rounded rectangle (#1B98E0), "
                "white bold text 'FOR AGES 8-12', ~28px, 12px padding. "
                "Placed 12px below headline.\n\n"
                "3. SUBHEADLINE — dark navy (#0A2D6E) text ~20px: "
                "'Explore the deep and master each level!' "
                "Placed 10px below age badge.\n\n"
                "4. FOUR CIRCULAR ICON BADGES — 2x2 grid, each circle ~70px diameter, "
                "dark navy (#0A2D6E) fill, white bold text inside (~13px):\n"
                "   Row 1: '3 LEVELS'  |  '150 PUZZLES'\n"
                "   Row 2: 'OCEAN FUN FACTS'  |  'SOLUTIONS INCLUDED'\n"
                "   Grid placed 15px below subheadline.\n\n"
                "STYLE: Professional clean Amazon bestseller product banner. "
                "High contrast. All text crisp and readable. Child-friendly modern design. "
                "No extra decorations outside the described elements."
            ),
            "AI_GIFT_GENERATES_TEXT": True,
            "AI_GIFT_PROMPT": (
                "Design a professional Amazon A+ product image banner. Landscape 970x600 px.\n\n"
                "LAYOUT:\n"
                "LEFT HALF (0-48% width): Clean solid pale ocean-blue background (#D2EBF8). "
                "Contains these EXACT text elements rendered sharply:\n\n"
                "1. MAIN HEADLINE — two lines, large bold white text (~52px), "
                "modern rounded sans-serif, dark-navy shadow:\n"
                "   Line 1: 'THE PERFECT GIFT'\n"
                "   Line 2: 'FOR OCEAN EXPLORERS!'\n\n"
                "2. SUBTEXT — dark navy (#0A2D6E) ~18px below headline:\n"
                "   'A thoughtful activity book for curious kids ages 8-12.'\n\n"
                "3. BULLETED LIST — dark navy text ~16px, each item with a small teal circle bullet:\n"
                "   - Birthdays & Holidays\n"
                "   - Back-to-School\n"
                "   - Screen-Free Fun\n"
                "   - Classroom Rewards\n"
                "   - More Ocean Books Coming Soon!\n\n"
                "RIGHT HALF (52-100% width): Colorful ocean-themed wrapped gift box "
                "with bright blue and teal ribbon bow, starfish, shells, coral, and tropical fish "
                "decorating around it. Festive, joyful, child-friendly style. "
                "Pale blue ocean background with subtle wave pattern.\n\n"
                "STYLE: Professional clean Amazon product banner. High contrast. "
                "Text crisp and readable. No extra elements outside described layout."
            ),
        }

    # ── Default: jungle / animals theme ──────────────────────────────────────
    total = puzzle_count or (sum(diff.values()) if diff else 115)
    return {
        "BG":        JUNGLE_PALE_GREEN,
        "DARK":      JUNGLE_DARK_GREEN,
        "ACCENT":    JUNGLE_ORANGE,
        "HIGHLIGHT": JUNGLE_YELLOW,
        "PAGE_FRONT": _KM2_6X6_PAGE,
        "PAGE_BACK":  _KM2_9X9_PAGE,
        "PAGE_QUIZ":  _KM2_QUIZ_PAGE,
        "PUZZLE_TYPE":   "ANIMAL",
        "PUZZLE_COUNT":  total,
        "AGE_RANGE":     "AGES 6–8",
        "SUB":           "Build logic, focus & brain power!",
        "BADGES":        ["3 LEVELS", "6×6 & 9×9\nGRIDS", "ANIMAL\nFUN FACTS", "SOLUTIONS\nINCLUDED"],
        "FEATURES_HEADLINE": ["FUN PAGES WITH", "ANIMAL FACTS!"],
        "FEATURES_SUB":      ["Learn amazing animal facts while", "building logic and focus!"],
        "BULLETS": [
            f"{total} fun puzzles",
            "6×6 and 9×9 Sudoku grids",
            "3 levels: Warm-Up, Easy & Medium",
            "Animal fun facts on every page",
            "Hidden clue activity inside",
            "Screen-free brain-boosting fun",
        ],
        "FOOTER": "MORE ANIMAL ADVENTURES COMING SOON!",
        "QUIZ_HEADLINE": ["FOLLOW THE", "HIDDEN CLUES!"],
        "STEPS": [
            (JUNGLE_ORANGE,       "1", "READ THE CLUE"),
            ((46, 125, 50),       "2", "GUESS THE ANIMAL"),
            ((245, 127, 23),      "3", "KEEP SOLVING"),
            (JUNGLE_DARK_GREEN,   "4", "DISCOVER THE SURPRISE!"),
        ],
        "STEP_NOTE": ["A special reward is waiting", "later in the book!"],
        "GIFT_HEADLINE": ["KEEP THE", "ADVENTURE GOING!"],
        "GIFT_SUB":      f"A thoughtful activity book for curious kids ages 6–8.",
        "GIFT_CTA":      "KEEP THE ADVENTURE GOING!",
        "OCCASIONS": ["Birthdays & Holidays", "Home Learning", "Classroom Rewards",
                       "Screen-Free Fun", "More Animal Books Coming Soon!"],
        "GIFT_FOOTER":   f"Watch for more animal adventures from {imprint}.",
        "AI_HERO_PROMPT": (
            "Amazon A+ product banner for a kids jungle animal sudoku puzzle book. "
            "LEFT HALF (0-50% width): the book shown in 3D perspective tilt on a pale green jungle background "
            "with tropical leaves and animals around it. Sharp, high-quality product photo style. "
            "RIGHT HALF (50-100% width): completely plain pale green (#DCF2DC) solid background — NO objects, "
            "NO animals, NO leaves, nothing — just flat solid color for text overlay. "
            "Horizontal landscape format 970x600. No text in image."
        ),
        "AI_GIFT_PROMPT": (
            "Amazon A+ product banner for a kids jungle animal sudoku book. "
            "RIGHT HALF (50-100% width): colorful jungle-themed wrapped gift box with green and yellow ribbon bow, "
            "tropical leaf decorations, festive and child-friendly, on pale green jungle background. "
            "LEFT HALF (0-50% width): completely plain pale green (#DCF2DC) solid background — NO objects — "
            "just flat solid color for text overlay. "
            "Horizontal landscape 970x600. No text in image."
        ),
    }


def _draw_km2_bg(W: int, H: int, bg_color: tuple) -> "Image.Image":
    """Solid color background with subtle dot texture."""
    img = Image.new("RGB", (W, H), bg_color)
    d = ImageDraw.Draw(img)
    dot = tuple(max(0, c - 18) for c in bg_color)
    for x in range(0, W, 38):
        for y in range(0, H, 38):
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=dot)
    return img


def _draw_km2_border(img: "Image.Image", color: tuple, bw: int = 14) -> "Image.Image":
    """Draw solid-color border around the full canvas."""
    d = ImageDraw.Draw(img)
    W, H = img.size
    for rect in [[0, 0, W, bw], [0, H - bw, W, H],
                  [0, 0, bw, H], [W - bw, 0, W, H]]:
        d.rectangle(rect, fill=color)
    return img


def _draw_jungle_bg(W: int, H: int) -> "Image.Image":
    """Pale green background with subtle dot texture — jungle atmosphere."""
    return _draw_km2_bg(W, H, JUNGLE_PALE_GREEN)


def _draw_jungle_border(img: "Image.Image", bw: int = 14) -> "Image.Image":
    """Draw dark green border around the full canvas."""
    return _draw_km2_border(img, JUNGLE_DARK_GREEN, bw)


def render_km2_hero(theme: str, plan: dict, out_path: Path) -> None:
    """KM2 Module 1: Hero — 3D book left + headline + 4 icon badges right. Theme-aware.

    When cfg['AI_GENERATES_TEXT'] is True the AI prompt describes the COMPLETE
    module (book + text + badges) so no Pillow overlay is needed.
    Falls back to Pillow overlay if AI call fails.
    """
    W, H = APLUS_W, APLUS_H
    cfg = _km2_get_theme_cfg(plan)
    ai_full = cfg.get("AI_GENERATES_TEXT", False)

    cover_path_for_ai = config.get_cover_png_path(theme)
    ai_img = _generate_ai_scene(cfg["AI_HERO_PROMPT"], cover_path=cover_path_for_ai, target_size=(W, H))

    # ── If AI generated the COMPLETE image (text baked in) — save and return ──
    if ai_img and ai_full:
        ai_img.save(out_path, "PNG", dpi=APLUS_DPI)
        print(f"  ✓ {out_path.name}  ({W}x{H})  [km2_hero — full AI]")
        return

    # ── Otherwise: AI background + Pillow text overlay ──────────────────────
    if ai_img:
        img = ai_img.copy()
        # Semi-transparent overlay on right text area
        tx_ov = int(W * 0.50)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        r, g, b = cfg["BG"]
        od.rectangle([tx_ov, 0, W, H], fill=(r, g, b, 160))
        base = img.convert("RGBA")
        base.alpha_composite(ov)
        img = base.convert("RGB")
    else:
        img = _draw_km2_bg(W, H, cfg["BG"])
        cover_p = config.get_cover_png_path(theme)
        if os.path.exists(cover_p):
            book = _draw_3d_book_tilt(cover_p, target_h=480, tilt_deg=7)
            bx = int(W * 0.03)
            by = max(0, (H - book.height) // 2)
            img_rgba = img.convert("RGBA")
            if book.mode == "RGBA":
                img_rgba.alpha_composite(book, (bx, by))
            else:
                img_rgba.paste(book, (bx, by))
            img = img_rgba.convert("RGB")

    d = ImageDraw.Draw(img)
    tx = int(W * 0.52)
    puzzle_count = cfg["PUZZLE_COUNT"]

    # Headline — white with dark shadow
    hf = _heavy_font(46)
    headline_lines = [f"{puzzle_count} FUN {cfg['PUZZLE_TYPE']}", "SUDOKU PUZZLES"]
    for line in headline_lines:
        lb = d.textbbox((0, 0), line, font=hf)
        while (lb[2] - lb[0]) > W - tx - 30 and hf.size > 26:
            hf = _heavy_font(hf.size - 2)
            lb = d.textbbox((0, 0), line, font=hf)
    cy = 38
    for line in headline_lines:
        lb = d.textbbox((0, 0), line, font=hf)
        for dx, dy in [(-2, 2), (2, 2), (0, 3)]:
            d.text((tx + dx - lb[0], cy + dy - lb[1]), line, fill=cfg["DARK"], font=hf)
        d.text((tx - lb[0], cy - lb[1]), line, fill=(255, 255, 255), font=hf)
        cy += (lb[3] - lb[1]) + 4

    # Accent ribbon badge
    cy += 10
    ribbon = f"FOR {cfg['AGE_RANGE']}"
    rf = _heavy_font(26)
    rbb = d.textbbox((0, 0), ribbon, font=rf)
    rw = rbb[2] - rbb[0] + 28
    rh = rbb[3] - rbb[1] + 12
    d.rectangle([tx - 4, cy, tx + rw, cy + rh], fill=cfg["ACCENT"])
    d.text((tx + 10 - rbb[0], cy + 6 - rbb[1]), ribbon, fill=(255, 255, 255), font=rf)
    cy += rh + 10

    # Subheadline
    sf = _heavy_font(22)
    sb = d.textbbox((0, 0), cfg["SUB"], font=sf)
    d.text((tx - sb[0], cy - sb[1]), cfg["SUB"], fill=cfg["DARK"], font=sf)
    cy += (sb[3] - sb[1]) + 18

    # 4 icon badges (2×2 grid)
    br = 38
    bf = _heavy_font(13)
    for i, badge in enumerate(cfg["BADGES"]):
        cx2 = tx + (i % 2) * (br * 2 + 22) + br
        cy2 = cy + (i // 2) * (br * 2 + 10) + br
        d.ellipse([cx2 - br, cy2 - br, cx2 + br, cy2 + br], fill=cfg["DARK"])
        lines = badge.split("\n")
        total_h = sum(
            (d.textbbox((0, 0), ln, font=bf)[3] - d.textbbox((0, 0), ln, font=bf)[1]) + 2
            for ln in lines
        ) - 2
        sy = cy2 - total_h // 2
        for bl in lines:
            bb = d.textbbox((0, 0), bl, font=bf)
            bw = bb[2] - bb[0]
            d.text((cx2 - bw // 2 - bb[0], sy - bb[1]), bl, fill=(255, 255, 255), font=bf)
            sy += (bb[3] - bb[1]) + 2

    img = _draw_km2_border(img, cfg["DARK"])
    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km2_hero]")


def render_km2_inside_features(theme: str, plan: dict, out_path: Path) -> None:
    """KM2 Module 2: Real interior puzzle pages left + feature list right. Theme-aware.

    NO 3D book cover — NO red circles — NO red arrows (per JSON spec).
    """
    W, H = APLUS_W, APLUS_H
    cfg = _km2_get_theme_cfg(plan)
    interior_pdf = Path(config.get_book_dir(theme)) / "interior.pdf"
    fill_color = tuple(max(0, c + 10) for c in cfg["BG"])  # slightly lighter than bg
    img = _draw_km2_bg(W, H, cfg["BG"])

    # LEFT (53%): 2 puzzle pages stacked with slight tilt
    left_bound = int(W * 0.52)
    ph = int(H * 0.74)

    for pg_num, tilt, x_off, y_off, scale in [
        (cfg["PAGE_BACK"],  5,  20, 30, 0.82),   # back page (smaller, tilted)
        (cfg["PAGE_FRONT"], -4, 10,  0, 1.00),   # front page (full size)
    ]:
        pg = _extract_pdf_page(interior_pdf, pg_num, dpi=120) if interior_pdf.exists() else None
        if pg:
            h2 = int(ph * scale)
            w2 = int(h2 * pg.size[0] / pg.size[1])
            if w2 > left_bound - 30:
                w2 = left_bound - 30
                h2 = int(w2 * pg.size[1] / pg.size[0])
            resized = pg.resize((w2, h2), Image.Resampling.LANCZOS).convert("RGB")
            rotated = resized.rotate(tilt, expand=True, resample=Image.BICUBIC,
                                      fillcolor=fill_color)
            brd_color = tuple(max(0, c - 30) for c in cfg["BG"])
            brd = Image.new("RGB", (rotated.width + 6, rotated.height + 6), brd_color)
            brd.paste(rotated, (3, 3))
            px = int(W * 0.02) + x_off
            py = max(0, (H - brd.height) // 2 + y_off)
            img.paste(brd, (px, py))

    d = ImageDraw.Draw(img)

    # RIGHT (47%): Headline panel + subheadline + 6 bullets + footer
    tx = int(W * 0.54)
    pad_r = 18   # right padding inside text area
    max_w = W - tx - pad_r

    # ── Headline on dark background panel ────────────────────────────────────
    hf = _heavy_font(40)
    # Auto-shrink if too wide
    for line in cfg["FEATURES_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        while (lb[2] - lb[0]) > max_w and hf.size > 24:
            hf = _heavy_font(hf.size - 2)
            lb = d.textbbox((0, 0), line, font=hf)

    # Measure total headline block height
    line_heights = []
    for line in cfg["FEATURES_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        line_heights.append(lb[3] - lb[1])
    block_h = sum(line_heights) + (len(line_heights) - 1) * 4 + 16
    panel_y0 = 14
    panel_y1 = panel_y0 + block_h
    d.rectangle([tx - 6, panel_y0, W - 6, panel_y1], fill=cfg["DARK"])

    cy = panel_y0 + 8
    for line in cfg["FEATURES_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        d.text((tx + 4 - lb[0], cy - lb[1]), line, fill=(255, 255, 255), font=hf)
        cy += (lb[3] - lb[1]) + 4
    cy = panel_y1 + 10

    sf = _heavy_font(16)
    for line in cfg["FEATURES_SUB"]:
        lb = d.textbbox((0, 0), line, font=sf)
        d.text((tx - lb[0], cy - lb[1]), line, fill=cfg["DARK"], font=sf)
        cy += (lb[3] - lb[1]) + 2
    cy += 10

    # 6 bullet points
    bf = _heavy_font(16)
    br = 8
    for feat in cfg["BULLETS"]:
        d.ellipse([tx, cy + 3, tx + br * 2, cy + 3 + br * 2], fill=cfg["ACCENT"])
        bb = d.textbbox((0, 0), feat, font=bf)
        d.text((tx + br * 2 + 7 - bb[0], cy - bb[1]), feat, fill=cfg["DARK"], font=bf)
        cy += (bb[3] - bb[1]) + 6

    # Footer banner
    footer = cfg["FOOTER"]
    ff = _heavy_font(15)
    fbb = d.textbbox((0, 0), footer, font=ff)
    fw = fbb[2] - fbb[0] + 18
    fy = H - 42
    d.rectangle([tx - 4, fy, tx + fw, fy + 28], fill=cfg["DARK"])
    d.text((tx + 5 - fbb[0], fy + 5 - fbb[1]), footer, fill=cfg["HIGHLIGHT"], font=ff)

    img = _draw_km2_border(img, cfg["DARK"])
    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km2_inside_features]")


def render_km2_hidden_clue(theme: str, plan: dict, out_path: Path) -> None:
    """KM2 Module 3: Quiz/curiosity page left + 4-step flow right. Theme-aware.

    Animals: shows Animal Quiz page. Ocean: shows Amazing Ocean Facts page.
    NEVER reveals answer pages.
    """
    W, H = APLUS_W, APLUS_H
    cfg = _km2_get_theme_cfg(plan)
    interior_pdf = Path(config.get_book_dir(theme)) / "interior.pdf"
    img = _draw_km2_bg(W, H, cfg["BG"])

    # LEFT (50%): quiz/curiosity page from interior PDF
    quiz_pg = _extract_pdf_page(interior_pdf, cfg["PAGE_QUIZ"], dpi=120) if interior_pdf.exists() else None
    left_w = int(W * 0.48)
    shadow_color = tuple(max(0, c - 50) for c in cfg["BG"])
    if quiz_pg:
        ph = int(H * 0.82)
        pw = int(ph * quiz_pg.size[0] / quiz_pg.size[1])
        if pw > left_w - 20:
            pw = left_w - 20
            ph = int(pw * quiz_pg.size[1] / quiz_pg.size[0])
        qr = quiz_pg.resize((pw, ph), Image.Resampling.LANCZOS).convert("RGB")
        shadow = Image.new("RGB", (pw + 10, ph + 10), shadow_color)
        shadow.paste(qr, (5, 5))
        img.paste(shadow, (int(W * 0.02), max(0, (H - ph - 10) // 2)))
    else:
        d2 = ImageDraw.Draw(img)
        d2.rectangle([16, 36, left_w - 4, H - 36], fill=(255, 255, 255),
                      outline=shadow_color, width=3)
        d2.text((40, 190), "Quiz / Facts\nPage", fill=shadow_color, font=_heavy_font(22))

    d = ImageDraw.Draw(img)
    tx = int(W * 0.52)
    max_w = W - tx - 18

    # ── Headline on dark background panel ────────────────────────────────────
    hf = _heavy_font(40)
    for line in cfg["QUIZ_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        while (lb[2] - lb[0]) > max_w and hf.size > 24:
            hf = _heavy_font(hf.size - 2)
            lb = d.textbbox((0, 0), line, font=hf)

    line_heights = [(d.textbbox((0, 0), ln, font=hf)[3] - d.textbbox((0, 0), ln, font=hf)[1]) for ln in cfg["QUIZ_HEADLINE"]]
    block_h = sum(line_heights) + (len(line_heights) - 1) * 4 + 16
    panel_y0 = 14
    panel_y1 = panel_y0 + block_h
    d.rectangle([tx - 6, panel_y0, W - 6, panel_y1], fill=cfg["DARK"])

    cy = panel_y0 + 8
    for line in cfg["QUIZ_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        d.text((tx + 4 - lb[0], cy - lb[1]), line, fill=(255, 255, 255), font=hf)
        cy += (lb[3] - lb[1]) + 4
    cy = panel_y1 + 18

    # 4 numbered steps
    nf = _heavy_font(22)
    sf = _heavy_font(18)
    sr = 20
    for step_color, num, text in cfg["STEPS"]:
        d.ellipse([tx, cy, tx + sr * 2, cy + sr * 2], fill=step_color)
        nb = d.textbbox((0, 0), num, font=nf)
        d.text((tx + sr - (nb[2] - nb[0]) // 2 - nb[0],
                cy + sr - (nb[3] - nb[1]) // 2 - nb[1]),
                num, fill=(255, 255, 255), font=nf)
        tb = d.textbbox((0, 0), text, font=sf)
        d.text((tx + sr * 2 + 10 - tb[0], cy + 4 - tb[1]),
                text, fill=cfg["DARK"], font=sf)
        cy += sr * 2 + 14

    cy += 8
    for line in cfg["STEP_NOTE"]:
        lb = d.textbbox((0, 0), line, font=_heavy_font(16))
        d.text((tx - lb[0], cy - lb[1]), line, fill=cfg["ACCENT"], font=_heavy_font(16))
        cy += (lb[3] - lb[1]) + 4

    img = _draw_km2_border(img, cfg["DARK"])
    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km2_hidden_clue]")


def render_km2_gift_series(theme: str, plan: dict, out_path: Path) -> None:
    """KM2 Module 4: Gift CTA + series preview. Theme-aware.

    When cfg['AI_GIFT_GENERATES_TEXT'] is True the AI prompt describes the COMPLETE
    module so no Pillow overlay is needed.
    """
    W, H = APLUS_W, APLUS_H
    cfg = _km2_get_theme_cfg(plan)
    ai_full = cfg.get("AI_GIFT_GENERATES_TEXT", False)
    cover_path_for_ai = config.get_cover_png_path(theme)

    scene = _generate_ai_scene(cfg["AI_GIFT_PROMPT"], cover_path=cover_path_for_ai, target_size=(W, H))

    # When AI generated the full image (text baked in), save and return
    if scene and ai_full:
        scene.save(out_path, "PNG", dpi=APLUS_DPI)
        print(f"  ✓ {out_path.name}  ({W}x{H})  [km2_gift — full AI]")
        return

    if scene:
        img = scene.copy()
    else:
        img = _draw_km2_bg(W, H, cfg["BG"])
        cover_p = config.get_cover_png_path(theme)
        if os.path.exists(cover_p):
            book = _draw_3d_book_tilt(cover_p, target_h=340, tilt_deg=5)
            bx = int(W * 0.55)
            by = max(0, (H - book.height) // 2)
            img_rgba = img.convert("RGBA")
            if book.mode == "RGBA":
                img_rgba.alpha_composite(book, (bx, by))
            img = img_rgba.convert("RGB")

    # Semi-transparent overlay on left for text legibility
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle([0, 0, int(W * 0.52), H], fill=(255, 255, 255, 170))
    base = img.convert("RGBA")
    base.alpha_composite(ov)
    img = base.convert("RGB")
    d = ImageDraw.Draw(img)

    pad, cy = 30, 32
    hf = _heavy_font(42)
    for line in cfg["GIFT_HEADLINE"]:
        lb = d.textbbox((0, 0), line, font=hf)
        while (lb[2] - lb[0]) > int(W * 0.48) and hf.size > 22:
            hf = _heavy_font(hf.size - 2)
            lb = d.textbbox((0, 0), line, font=hf)
        for dx, dy in [(-1, 1), (1, 1)]:
            d.text((pad + dx - lb[0], cy + dy - lb[1]), line, fill=cfg["DARK"], font=hf)
        d.text((pad - lb[0], cy - lb[1]), line, fill=(255, 255, 255), font=hf)
        cy += (lb[3] - lb[1]) + 4

    cy += 8
    sf = _heavy_font(17)
    for line in cfg["GIFT_SUB"].split("\n"):
        lb = d.textbbox((0, 0), line, font=sf)
        d.text((pad - lb[0], cy - lb[1]), line, fill=cfg["DARK"], font=sf)
        cy += (lb[3] - lb[1]) + 4
    cy += 10

    br = 7
    of2 = _heavy_font(17)
    for occ in cfg["OCCASIONS"]:
        clr = cfg["ACCENT"] if "Coming" in occ or "More" in occ else cfg["DARK"]
        d.ellipse([pad, cy + 4, pad + br * 2, cy + 4 + br * 2], fill=clr)
        ob = d.textbbox((0, 0), occ, font=of2)
        while (ob[2] - ob[0]) > int(W * 0.44) and of2.size > 12:
            of2 = _heavy_font(of2.size - 2)
            ob = d.textbbox((0, 0), occ, font=of2)
        d.text((pad + br * 2 + 7 - ob[0], cy - ob[1]), occ, fill=clr, font=of2)
        cy += (ob[3] - ob[1]) + 7

    fb = d.textbbox((0, 0), cfg["GIFT_FOOTER"], font=_heavy_font(13))
    d.text((pad - fb[0], H - 26 - fb[1]), cfg["GIFT_FOOTER"],
            fill=cfg["DARK"], font=_heavy_font(13))

    img = _draw_km2_border(img, cfg["DARK"])
    img.save(out_path, "PNG", dpi=APLUS_DPI)
    print(f"  ✓ {out_path.name}  ({W}×{H})  [km2_gift_series]")


# ══════════════════════════════════════════════════════════════════════════════
# Template dispatcher — render_by_template()
# ══════════════════════════════════════════════════════════════════════════════

def render_by_template(theme: str, template: int) -> None:
    """Render all A+ modules for the given template number.

    Does NOT require the database / listings table.
    Reads bookinfo.md directly via config.load_bookinfo().

    Args:
        theme:    theme_key (folder name under output/)
        template: 1 = KM1 Gift/Health (4 modules, Dạng 1 Full Ảnh)
                  3 = KM3 Minimalist Volume (3 modules, Dạng 2 Hybrid)
                  4 = KM4 Premium Quality (5 modules, Dạng 2 Hybrid)

    Output files: output/{theme}/aplus/km{N}_module_*.png
    """
    print(f"\n{'=' * 60}")
    print(f"  A+ Template {template} → {theme}")
    print(f"{'=' * 60}")

    plan = config.load_bookinfo(theme)
    if plan is None:
        raise SystemExit(f"✗  Missing bookinfo.md for theme '{theme}'")

    out_dir = Path(config.get_book_dir(theme)) / "aplus"
    out_dir.mkdir(parents=True, exist_ok=True)

    diff  = plan.get("difficulty_distribution", {})
    p_cnt = plan.get("puzzle_count", "")

    # ── Shared module-spec dicts used by existing render_module_* functions ───
    # These functions expect a dict with 'headline', 'body_text', 'module_id'.
    m1_spec = {
        "module_id": 1,
        "module_type": "HEADER_IMAGE_TEXT",
        "headline": plan.get("title", "Sudoku Puzzle Book"),
        "body_text": (
            f"{p_cnt} Puzzles  ·  "
            + "  ·  ".join(f"{v} {k.title()}" for k, v in diff.items() if v)
            + "  ·  Solutions Included"
        ),
    }
    m2_spec = {
        "module_id": 2,
        "module_type": "IMAGE_TEXT_OVERLAY",
        "headline": "FROM EASY TO HARD — FIND YOUR LEVEL",
        "body_text": "Train your brain across all difficulty levels",
    }
    m4_spec = {
        "module_id": 4,
        "headline": "DESIGNED FOR COMFORT AND FOCUS",
        "body_text": (
            f"Actual page layout — {plan.get('page_size', '8.5x11')} inches"
        ),
    }
    m7_spec = {
        "module_id": 7,
        "module_type": "THREE_IMAGES_TEXT",
        "headline": "BUILT FOR THE READER — NOT THE PAGEANT",
        "body_text": "",
    }
    m6_verified_spec = {
        "module_id": 6,
        "headline": "Why Manual Check Matters",
        "body_text": "Every puzzle has exactly one unique solution.",
    }

    if template == 2:
        # ── KM2: Kids Animal Sudoku — jungle theme (4 modules) ───────────────
        print("  Rendering KM2: Kids Animal Sudoku (4 modules, Dạng 1 Full Ảnh)")
        render_km2_hero(theme, plan,
                         out_dir / "km2_module1_hero.png")
        render_km2_inside_features(theme, plan,
                                    out_dir / "km2_module2_features.png")
        render_km2_hidden_clue(theme, plan,
                                out_dir / "km2_module3_quiz.png")
        render_km2_gift_series(theme, plan,
                                out_dir / "km2_module4_gift.png")

    elif template == 1:
        # ── KM1: Gift/Health (4 modules) ────────────────────────────────────
        # Module 1 — Hero banner (reuses existing v2 function)
        render_module_1_header(theme, plan, m1_spec,
                                out_dir / "km1_module1_hero.png")
        # Module 2 — Radial benefits (new)
        render_km1_radial_benefits(theme, plan,
                                    out_dir / "km1_module2_radial.png")
        # Module 3 — Feature checklist (reuses existing inside module)
        render_module_4_inside(theme, plan, m4_spec,
                                out_dir / "km1_module3_checklist.png")
        # Module 4 — Gift CTA (new: Gemini + Pillow)
        render_km1_gift_cta(theme, plan,
                             out_dir / "km1_module4_gift.png")

    elif template == 3:
        # ── KM3: Minimalist Volume (3 modules) ──────────────────────────────
        # Module 1 — Minimalist white hero (new: Gemini + Pillow)
        render_km3_hero_minimalist(theme, plan,
                                    out_dir / "km3_module1_hero.png")
        # Module 2 — Real PDF look-inside (new: pdf2image + Pillow)
        render_km3_look_inside_real(theme, plan,
                                     out_dir / "km3_module2_look_inside.png")
        # Module 3 — Feature checklist (reuses existing inside module)
        render_module_4_inside(theme, plan, m4_spec,
                                out_dir / "km3_module3_features.png")

    elif template == 4:
        # ── KM4: Premium Quality / Pain-point (5 modules) ───────────────────
        # Module 1 — Dark premium hero (new: Gemini + Pillow)
        render_km4_dark_premium_hero(theme, plan,
                                      out_dir / "km4_module1_dark_hero.png")
        # Module 2 — Difficulty cards (reuses existing: 3 coloured cards + grids)
        render_module_2_difficulty_cards(theme, plan, m2_spec,
                                          out_dir / "km4_module2_difficulty.png")
        # Module 3 — Layout showcase (reuses existing inside module)
        render_module_4_inside(theme, plan, m4_spec,
                                out_dir / "km4_module3_layout.png")
        # Module 4 — 3-col benefits: Cognitive / Verified / Gift (reuses existing)
        render_module_7_three_col_benefits(theme, plan, m7_spec,
                                            out_dir / "km4_module4_benefits.png")
        # Module 5 — Why Manual Check Matters infographic (reuses existing)
        render_module_6_verified(theme, plan, m6_verified_spec,
                                  out_dir / "km4_module5_infographic.png")

    else:
        print(f"  ✗  Unknown template {template}. Valid values: 1, 3, 4")
        return

    files = sorted(out_dir.glob("km*.png"))
    print(f"\n✅  Done — {len(files)} PNG(s) in: {out_dir}")
    for f in files:
        size_kb = f.stat().st_size // 1024
        print(f"     {f.name}  ({size_kb} KB)")
    print("\nNext step: open each PNG, compare with competitor reference,")
    print("then upload to Amazon KDP → A+ Content Manager.")


# Main entry — orchestrate per book
# ──────────────────────────────────────────────────────────

def render_aplus_assets(theme: str) -> None:
    print(f"\n=== A+ rendering: {theme} ===")
    plan = config.load_bookinfo(theme)
    if plan is None:
        raise SystemExit(f"Missing bookinfo.md for theme '{theme}'")

    book_id = _get_book_id_from_theme(theme)
    modules = _get_listing_aplus(book_id)
    if not modules:
        raise SystemExit(f"listings.a_plus_modules is empty for book_id={book_id}")

    out_dir = Path(config.get_book_dir(theme)) / "aplus"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Detect schema version: v2 has IMAGE_TEXT_OVERLAY at module_id 2
    # (FROM EASY TO HARD difficulty cards). v1 has FOUR_IMAGE_HIGHLIGHT at id 2.
    m2_raw = _get_module(modules, 2)
    is_v2 = m2_raw is not None and m2_raw.get("module_type") == "IMAGE_TEXT_OVERLAY" \
            and "level" in (m2_raw.get("headline", "").lower() + m2_raw.get("body_text", "").lower())

    # Module 1 — Header
    m1 = _get_module(modules, 1) or _get_module_by_type(modules, "HEADER_IMAGE_TEXT")
    if m1:
        render_module_1_header(theme, plan, m1, out_dir / "module_1_header.png")

    # Module 2 — Difficulty cards (v2) OR 4 highlights (v1 fallback)
    if m2_raw:
        if is_v2:
            render_module_2_difficulty_cards(theme, plan, m2_raw, out_dir / "module_2_difficulty.png")
        else:
            render_module_2_highlights(theme, plan, m2_raw, out_dir)

    # Module 4 — Inside
    m4 = _get_module(modules, 4)
    if m4:
        render_module_4_inside(theme, plan, m4, out_dir / "module_4_inside.png")

    # Module 5 — Size comparison (v1 + v2 same)
    m5 = _get_module(modules, 5)
    if m5:
        scheme_name = (plan.get("front_color_scheme") or "green").lower()
        if scheme_name == "green":
            render_module_5_size_compare(theme, plan, m5, out_dir / "module_5_size_compare.png")
        else:
            render_module_5_ladder(theme, plan, m5, out_dir / "module_5_ladder.png")

    # Module 6 — v2: Why Hand-Verified (green scheme); v1: gift scenarios
    m6 = _get_module(modules, 6)
    if m6:
        scheme_name = (plan.get("front_color_scheme") or "green").lower()
        m6_type = (m6.get("module_type") or "")
        m6_headline = (m6.get("headline") or "").lower()
        if is_v2 and ("verif" in m6_headline or "hand" in m6_headline):
            render_module_6_verified(theme, plan, m6, out_dir / "module_6_verified.png")
        elif scheme_name == "green":
            icons = [
                {"icon": "gift",     "label": "MOM/DAD",    "sub": "Mother's & Father's Day"},
                {"icon": "calendar", "label": "HOLIDAYS",   "sub": "Christmas & birthdays"},
                {"icon": "heart",    "label": "GET WELL",   "sub": "Recovery & care packages"},
                {"icon": "flower",   "label": "RETIREMENT", "sub": "A daily ritual"},
            ]
            render_module_6_scenarios(theme, plan, m6, out_dir / "module_6_gift.png", icons)
        else:
            icons = [
                {"icon": "umbrella", "label": "RAINY DAYS",  "sub": "Indoor focus"},
                {"icon": "book",     "label": "HOMESCHOOL",  "sub": "STEM-aligned"},
                {"icon": "plane",    "label": "ROAD TRIPS",  "sub": "Plane & car"},
            ]
            render_module_6_scenarios(theme, plan, m6, out_dir / "module_6_use_cases.png", icons)

    # Module 7 — v2 only: 3-col benefits (Cognitive / Eyes / Gift)
    m7 = _get_module(modules, 7)
    if m7 and (m7.get("module_type") in ("THREE_IMAGES_TEXT", "STANDARD_THREE_IMAGES_TEXT")
               or "built for the reader" in (m7.get("headline") or "").lower()):
        render_module_7_three_col_benefits(theme, plan, m7, out_dir / "module_7_benefits.png")

    print(f"=== Done: {out_dir} ===")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--theme", help="theme_key (folder under output/)")
    parser.add_argument("--all-sudoku", action="store_true",
                        help="Render for all books with book_type=sudoku in DB")
    parser.add_argument(
        "--template", type=int, choices=[1, 2, 3, 4], default=None,
        help=(
            "Use competitor-pattern template instead of DB module config:\n"
            "  1 = KM1 Gift/Health     (Rody Publishing, Dang 1 Full Anh, 4 modules)\n"
            "  3 = KM3 Minimalist Vol  (Nova Publishing, Dang 2 Hybrid,   3 modules)\n"
            "  4 = KM4 Premium Quality (Mind & Logic,    Dang 2 Hybrid,   5 modules)\n"
            "Requires --theme. Does not need the database."
        ),
    )
    args = parser.parse_args()

    # ── New: template mode (no DB required) ──────────────────────────────────
    if args.template is not None:
        if not args.theme:
            parser.error("--template requires --theme <theme_key>")
        render_by_template(args.theme, args.template)
        return

    if args.all_sudoku:
        out = subprocess.run(
            [sys.executable, str(HERE / "db.py"), "books", "list"],
            capture_output=True, text=True, check=True,
        )
        rows = json.loads(out.stdout)
        for r in rows:
            tk = r.get("theme_key")
            if not tk:
                continue
            try:
                p = config.load_bookinfo(tk)
            except Exception:
                continue
            if p is None:
                continue
            if p.get("book_type") == "sudoku":
                try:
                    render_aplus_assets(tk)
                except Exception as e:
                    print(f"  ERROR rendering {tk}: {e}")
    elif args.theme:
        render_aplus_assets(args.theme)
    else:
        parser.error("Specify --theme <theme_key> or --all-sudoku")


if __name__ == "__main__":
    main()
