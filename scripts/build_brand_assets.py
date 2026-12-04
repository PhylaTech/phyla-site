#!/usr/bin/env python3
"""Build the downloadable brand kit in assets/brand/ (SVG, PNG, PDF and a zip of all of them).

The logo geometry and colors mirror the inline lockup in every page header (styles.css tokens).
The wordmark is converted to outlines with IBM Plex Sans, so the files render the same everywhere,
with no font installed. Run with `pixi run brand-assets` and commit the output.
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import cairosvg
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "brand"
FONT_CACHE = ROOT / "build" / "fonts" / "IBMPlexSans-VF.ttf"
# Pinned to a google/fonts commit so the outlines never change under us.
FONT_URL = (
    "https://raw.githubusercontent.com/google/fonts/0b58fb370093f9a9f4ff785d94405710b79de67c/"
    "ofl/ibmplexsans/IBMPlexSans%5Bwdth,wght%5D.ttf"
)

# Palette roles (styles.css). "light" sits on paper, "reversed" sits on peat.
COLORS = {
    "light": dict(edge="#6f7d4f", input="#3e5a6c", hidden="#b5bf9a", output="#3d3129",
                  name="#2a2420", descriptor="#6f7d4f"),
    "reversed": dict(edge="#d3dbbd", input="#8fb0c4", hidden="#9aa679", output="#f8f9f4",
                     name="#ffffff", descriptor="#b5bf9a"),
}

# Phylogenetic-network mark, in the header's coordinates (origin at the middle input node row).
EDGES = [  # (path, stroke width, opacity)
    ("M 12,-40 C 34,-40 44,-55 58,-55", 2.2, 0.67), ("M 12,-40 C 34,-40 44,-18 58,-18", 2.2, 0.63),
    ("M 12,-40 C 34,-40 44,18 58,18", 1.8, 0.44), ("M 12,-40 C 34,-40 44,55 58,55", 1.4, 0.25),
    ("M 12,0 C 34,0 44,-55 58,-55", 1.8, 0.46), ("M 12,0 C 34,0 44,-18 58,-18", 2.2, 0.66),
    ("M 12,0 C 34,0 44,18 58,18", 2.2, 0.66), ("M 12,0 C 34,0 44,55 58,55", 1.8, 0.46),
    ("M 12,40 C 34,40 44,-55 58,-55", 1.4, 0.25), ("M 12,40 C 34,40 44,-18 58,-18", 1.8, 0.44),
    ("M 12,40 C 34,40 44,18 58,18", 2.2, 0.63), ("M 12,40 C 34,40 44,55 58,55", 2.2, 0.67),
    ("M 70,-55 C 90,-55 102,-68 118,-68", 2.4, 0.74), ("M 70,-55 C 90,-55 102,-20 118,-20", 2.2, 0.64),
    ("M 70,-55 C 90,-55 102,20 118,20", 1.8, 0.46), ("M 70,-55 C 90,-55 102,68 118,68", 1.4, 0.25),
    ("M 70,-18 C 90,-18 102,-68 118,-68", 2.1, 0.58), ("M 70,-18 C 90,-18 102,-20 118,-20", 2.5, 0.79),
    ("M 70,-18 C 90,-18 102,20 118,20", 2.2, 0.63), ("M 70,-18 C 90,-18 102,68 118,68", 1.7, 0.42),
    ("M 70,18 C 90,18 102,-68 118,-68", 1.7, 0.42), ("M 70,18 C 90,18 102,-20 118,-20", 2.2, 0.63),
    ("M 70,18 C 90,18 102,20 118,20", 2.5, 0.79), ("M 70,18 C 90,18 102,68 118,68", 2.1, 0.58),
    ("M 70,55 C 90,55 102,-68 118,-68", 1.4, 0.25), ("M 70,55 C 90,55 102,-20 118,-20", 1.8, 0.46),
    ("M 70,55 C 90,55 102,20 118,20", 2.2, 0.64), ("M 70,55 C 90,55 102,68 118,68", 2.4, 0.74),
]
NODES = (
    [(8, y, 10, "input") for y in (-40, 0, 40)]
    + [(64, y, 8, "hidden") for y in (-55, -18, 18, 55)]
    + [(122, y, 11, "output") for y in (-68, -20, 20, 68)]
)
MARK_BOX = (-2, -79, 135, 158)  # x, y, w, h of the mark in its own coordinates (node edges)

# Wordmark lines, as in the header: (text, x, baseline, size, weight, letter-spacing, color role)
WORDMARK = [
    ("phyla", 180, 138, 115, 700, -3, "name"),
    ("TECHNOLOGIES", 184, 202, 34, 500, 10.5, "descriptor"),
]
MARK_OFFSET = (20, 130)  # where the header places the mark
PAD = 12  # breathing room baked into each file; the page documents the full clear space


def load_font():
    if not FONT_CACHE.exists():
        FONT_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(FONT_URL) as r:
            FONT_CACHE.write_bytes(r.read())
    return FONT_CACHE.read_bytes()


def outline(vf_bytes, text, x, baseline, size, weight, spacing):
    """Shape `text` with HarfBuzz (kerning included) and return (svg path d, x max)."""
    font = instantiateVariableFont(TTFont(io.BytesIO(vf_bytes)), {"wght": weight, "wdth": 100})
    buf = io.BytesIO()
    font.save(buf)
    hb_font = hb.Font(hb.Face(hb.Blob(buf.getvalue())))
    hb_buf = hb.Buffer()
    hb_buf.add_str(text)
    hb_buf.guess_segment_properties()
    hb.shape(hb_font, hb_buf, {"kern": True, "liga": True})

    scale = size / font["head"].unitsPerEm
    glyph_set, order = font.getGlyphSet(), font.getGlyphOrder()
    pen = SVGPathPen(glyph_set, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    pen_x = x
    for info, pos in zip(hb_buf.glyph_infos, hb_buf.glyph_positions):
        gx = pen_x + pos.x_offset * scale
        gy = baseline - pos.y_offset * scale
        glyph_set[order[info.codepoint]].draw(TransformPen(pen, (scale, 0, 0, -scale, gx, gy)))
        pen_x += pos.x_advance * scale + spacing
    return pen.getCommands(), pen_x - spacing


def mark_svg(c, dx, dy):
    edges = "\n".join(
        f'    <path d="{d}" stroke-width="{w}" opacity="{o}"/>' for d, w, o in EDGES
    )
    nodes = "\n".join(
        f'    <circle cx="{x}" cy="{y}" r="{r}" fill="{c[role]}"/>' for x, y, r, role in NODES
    )
    return (
        f'  <g transform="translate({dx},{dy})" fill="none" stroke="{c["edge"]}" stroke-linecap="round">\n'
        f"{edges}\n  </g>\n"
        f'  <g transform="translate({dx},{dy})">\n{nodes}\n  </g>\n'
    )


def svg_doc(vb, body, label):
    x, y, w, h = (round(v, 2) for v in vb)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{label}">\n{body}</svg>\n'
    )


def build():
    vf = load_font()
    words = [(outline(vf, t, x, b, s, wt, ls), role) for t, x, b, s, wt, ls, role in WORDMARK]
    right = max(x_max for (_, x_max), _ in words)
    mx, my = MARK_OFFSET
    top, bottom = my + MARK_BOX[1], my + MARK_BOX[1] + MARK_BOX[3]
    logo_vb = (mx + MARK_BOX[0] - PAD, top - PAD, right - (mx + MARK_BOX[0]) + 2 * PAD, bottom - top + 2 * PAD)
    mark_vb = (MARK_BOX[0] - PAD, MARK_BOX[1] - PAD, MARK_BOX[2] + 2 * PAD, MARK_BOX[3] + 2 * PAD)

    files = {}
    for variant, c in COLORS.items():
        suffix = "" if variant == "light" else "-reversed"
        text = "".join(f'  <path d="{d}" fill="{c[role]}"/>\n' for (d, _), role in words)
        files[f"phyla-logo{suffix}"] = (svg_doc(logo_vb, mark_svg(c, mx, my) + text, "Phyla Technologies"), 2400)
        files[f"phyla-mark{suffix}"] = (svg_doc(mark_vb, mark_svg(c, 0, 0), "Phyla"), 1024)
    files["phyla-app-icon"] = ((ROOT / "favicon.svg").read_text(), 1024)

    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for name, (svg, png_width) in files.items():
        data = svg.encode()
        for ext, payload in (
            ("svg", data),
            ("png", cairosvg.svg2png(bytestring=data, output_width=png_width)),
            ("pdf", cairosvg.svg2pdf(bytestring=data)),
        ):
            path = OUT / f"{name}.{ext}"
            path.write_bytes(payload)
            written.append(path)

    # Fixed timestamps keep the zip byte-identical across rebuilds.
    with zipfile.ZipFile(OUT / "phyla-brand-kit.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(written):
            info = zipfile.ZipInfo(f"phyla-brand-kit/{path.suffix[1:]}/{path.name}", (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes())
    print(f"wrote {len(written)} files + phyla-brand-kit.zip to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    build()
