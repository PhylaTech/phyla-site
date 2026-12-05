#!/usr/bin/env python3
"""Build the link-preview (Open Graph / Twitter) card images in assets/social/.

One 1200x630 PNG per page. Each card carries the page's own headline, a line from its lead,
the page's address, and the phylogenetic-network mark with one lineage traced in olive, a
different one on every page, so a run of shared links reads as branches of the same tree.

Colors and the mark geometry mirror styles.css and scripts/build_brand_assets.py. Type is
IBM Plex Sans (the same pinned google/fonts file as the brand kit). Pillow only: the card is
drawn at 2x and scaled down for clean edges. Run with `pixi run social-cards` and commit the
output; the <meta property="og:image"> tags in each page point at these files.
"""

import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "social"
FONT_CACHE = ROOT / "build" / "fonts" / "IBMPlexSans-VF.ttf"
FONT_URL = (
    "https://raw.githubusercontent.com/google/fonts/0b58fb370093f9a9f4ff785d94405710b79de67c/"
    "ofl/ibmplexsans/IBMPlexSans%5Bwdth,wght%5D.ttf"
)

W, H = 1200, 630
S = 2  # supersampling factor

# Palette roles (styles.css)
PAPER = "#ffffff"
PAPER_PALE = "#f8f9f4"
INK = "#2a2420"
INK_SOFT = "#5c544c"
PEAT = "#3d3129"
OLIVE = "#5e6b43"
OLIVE_LIGHT = "#6f7d4f"
MINERAL = "#3e5a6c"
LICHEN_LIGHT = "#b5bf9a"

# Phylogenetic-network mark, in the header's coordinates (scripts/build_brand_assets.py).
INPUTS = [(8, -40), (8, 0), (8, 40)]
HIDDEN = [(64, -55), (64, -18), (64, 18), (64, 55)]
OUTPUTS = [(122, -68), (122, -20), (122, 20), (122, 68)]
# Edge opacity by layer and index, as in the logo (stronger along the diagonal).
IN_HID_OPACITY = [
    [0.67, 0.63, 0.44, 0.25],
    [0.46, 0.66, 0.66, 0.46],
    [0.25, 0.44, 0.63, 0.67],
]
HID_OUT_OPACITY = [
    [0.74, 0.64, 0.46, 0.25],
    [0.58, 0.79, 0.63, 0.42],
    [0.42, 0.63, 0.79, 0.58],
    [0.25, 0.46, 0.64, 0.74],
]

# Per page: file stem, page address shown on the card, headline lines (olive emphasis in
# [brackets]), the sub line, and the lineage (input, hidden, output node index) traced in olive.
CARDS = [
    dict(stem="home", path="phylatech.com",
         headline=["MLOps for", "[biotech.]"],
         sub="Machine learning infrastructure for life-sciences R&D, from data to production.",
         lineage=(1, 1, 1)),
    dict(stem="services", path="phylatech.com/services",
         headline=["The whole stack,", "from data to [production.]"],
         sub="MLOps, bio and cheminformatics, dashboards, bespoke software and the infrastructure underneath.",
         lineage=(0, 0, 1)),
    dict(stem="work", path="phylatech.com/work",
         headline=["Built in the [open.]"],
         sub="Open-source tools we maintain, and fixes we send upstream to the projects our field relies on.",
         lineage=(2, 3, 3)),
    dict(stem="impact", path="phylatech.com/impact",
         headline=["Where our research", "[travels.]"],
         sub="Live citation data from OpenAlex: who reads, cites and builds on the team's published work.",
         lineage=(1, 2, 2)),
    dict(stem="about", path="phylatech.com/about",
         headline=["We named it for", "the way we [think.]"],
         sub="A founder-led team of scientists who build and run ML infrastructure for biotech.",
         lineage=(0, 1, 0)),
    dict(stem="brand", path="phylatech.com/brand",
         headline=["Brand [resources.]"],
         sub="Logo files, color palette and typography, all in one place.",
         lineage=(2, 2, 3)),
]


def font_path():
    if not FONT_CACHE.exists():
        FONT_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(FONT_URL) as r:
            FONT_CACHE.write_bytes(r.read())
    return FONT_CACHE


def font(size, weight, width=100):
    f = ImageFont.truetype(str(font_path()), size * S)
    f.set_variation_by_axes([weight, width])  # axis order in this file: wght, wdth
    return f


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (round(a * 255),)


def bezier(p0, p1, p2, p3, n=48):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def draw_mark(img, ox, oy, scale, lineage=None):
    """Draw the network mark with its origin (middle input node) at (ox, oy), in card px.

    With a lineage, its two edges are drawn in olive and its three nodes ringed; every other
    edge drops back so the traced path reads first.
    """
    k = scale * S

    def P(x, y):
        return (ox * S + x * k, oy * S + y * k)

    edges = []  # (points, opacity, on_lineage)
    for i, (ix, iy) in enumerate(INPUTS):
        for h, (hx, hy) in enumerate(HIDDEN):
            on = lineage is not None and lineage[0] == i and lineage[1] == h
            pts = bezier(P(ix + 4, iy), P(ix + 26, iy), P(hx - 20, hy), P(hx - 6, hy))
            edges.append((pts, IN_HID_OPACITY[i][h], on))
    for h, (hx, hy) in enumerate(HIDDEN):
        for o, (ox_, oy_) in enumerate(OUTPUTS):
            on = lineage is not None and lineage[1] == h and lineage[2] == o
            pts = bezier(P(hx + 6, hy), P(hx + 26, hy), P(ox_ - 20, oy_), P(ox_ - 4, oy_))
            edges.append((pts, HID_OUT_OPACITY[h][o], on))

    for pts, opacity, on in sorted(edges, key=lambda e: e[2]):  # lineage edges on top
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if on:
            d.line(pts, fill=hex_rgba(OLIVE, 1.0), width=max(2, round(3.0 * k)), joint="curve")
        else:
            a = opacity * (0.72 if lineage is not None else 1.0)
            d.line(pts, fill=hex_rgba(OLIVE_LIGHT, a), width=max(1, round(1.9 * k)), joint="curve")
        img.alpha_composite(layer)

    d = ImageDraw.Draw(img)
    on_nodes = set()
    if lineage is not None:
        on_nodes = {("in", lineage[0]), ("hid", lineage[1]), ("out", lineage[2])}

    def node(x, y, r, color, key):
        cx, cy = P(x, y)
        rr = r * k
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=color)
        if key in on_nodes:  # a thin olive ring marks the traced lineage
            ring = rr + 5 * S * scale / 3.2
            d.ellipse((cx - ring, cy - ring, cx + ring, cy + ring), outline=OLIVE, width=round(2 * S))

    for i, (x, y) in enumerate(INPUTS):
        node(x, y, 10, MINERAL, ("in", i))
    for h, (x, y) in enumerate(HIDDEN):
        node(x, y, 8, LICHEN_LIGHT, ("hid", h))
    for o, (x, y) in enumerate(OUTPUTS):
        node(x, y, 11, PEAT, ("out", o))


def text(d, xy, s, f, fill, tracking=0):
    """Draw text at card coordinates with optional letter spacing (card px). Returns x end."""
    x, y = xy[0] * S, xy[1] * S
    if not tracking:
        d.text((x, y), s, font=f, fill=fill, anchor="ls")
        return (x + d.textlength(s, font=f)) / S
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += d.textlength(ch, font=f) + tracking * S
    return (x - tracking * S) / S


def headline_runs(line):
    """Split 'from data to [production.]' into [(text, emphasis)]."""
    runs, buf, emph = [], "", False
    for ch in line:
        if ch in "[]":
            if buf:
                runs.append((buf, emph))
            buf, emph = "", ch == "["
        else:
            buf += ch
    if buf:
        runs.append((buf, emph))
    return runs


def wrap(d, s, f, max_w):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if d.textlength(trial, font=f) / S <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def build_card(card):
    img = Image.new("RGBA", (W * S, H * S), hex_rgba(PAPER))
    d = ImageDraw.Draw(img)

    # Right panel on the paper ladder, holding the mark.
    panel_x = 800
    d.rectangle((panel_x * S, 0, W * S, H * S), fill=PAPER_PALE)
    d.line((panel_x * S, 0, panel_x * S, H * S), fill=hex_rgba(INK_SOFT, 0.18), width=S)
    draw_mark(img, ox=panel_x + 200 - 65.5 * 2.35, oy=H / 2, scale=2.35, lineage=card["lineage"])
    d = ImageDraw.Draw(img)

    left = 72
    content_w = panel_x - left - 64

    # Wordmark, top left: small mark + "phyla" + "TECHNOLOGIES", as in the header lockup.
    draw_mark(img, ox=left + 2, oy=84, scale=0.34)
    d = ImageDraw.Draw(img)
    text(d, (left + 56, 92), "phyla", font(34, 700), INK, tracking=-0.9)
    text(d, (left + 57, 112), "TECHNOLOGIES", font(11, 500), OLIVE_LIGHT, tracking=3.2)

    # Headline: Plex Sans 700, tight, upright; emphasis in olive.
    lines = card["headline"]
    size = 68 if max(len(l) for l in lines) <= 18 else 60
    hf = font(size, 700)
    lh = round(size * 1.08)
    sub_f = font(25, 400)
    sub_lines = wrap(d, card["sub"], sub_f, content_w)
    block_h = lh * len(lines) + 30 + 36 * len(sub_lines)
    y = round(H / 2 - block_h / 2 + size * 0.8) + 8
    for line in lines:
        x = left
        for run, emph in headline_runs(line):
            x = text(d, (x, y), run, hf, OLIVE if emph else INK, tracking=-size * 0.02)
        y += lh
    y += 30 - lh + 36
    for sl in sub_lines:
        text(d, (left, y), sl, sub_f, INK_SOFT)
        y += 36

    # Footer: hairline and the page address.
    d.line((left * S, (H - 92) * S, (panel_x - 64) * S, (H - 92) * S), fill=hex_rgba(INK_SOFT, 0.32), width=S)
    text(d, (left, H - 54), card["path"], font(22, 500), MINERAL)

    return img.resize((W, H), Image.LANCZOS).convert("RGB")


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for card in CARDS:
        path = OUT / f"{card['stem']}.png"
        build_card(card).save(path, optimize=True)
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
