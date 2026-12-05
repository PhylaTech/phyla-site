#!/usr/bin/env python3
"""Build the link-preview (Open Graph / Twitter) card images in assets/social/.

One 1200x630 PNG per page, each made from what that page actually shows, so a shared link
gives a reason to click:

  home      the business card back: the reversed logo on peat, "MLOps for Biotech"
  services  the six practices drawn as a stack, from infrastructure up to dashboards
  work      the open-source projects, each with its own icon from the Open source page
  impact    the citation map (every citing institution, lines back to Madison) and the
            live figures, read from data/impact-data.json
  about     the five people on the About page, portraits from the page itself
  brand     a usable brand sheet: the logo, the app icon, the palette with hex values, the type

Logos come from the brand kit (assets/brand/*.svg, text already outlined) and icons from
assets/, rendered with cairosvg. Type is IBM Plex Sans from the same pinned google/fonts file
as the brand kit. The map uses the same Natural Earth land outline as the Impact page.
Everything is drawn at 2x and scaled down. Run with `pixi run social-cards`; the daily impact
refresh reruns it so the Impact card's figures stay current.
"""

import io
import json
import math
import re
import sys
import urllib.request
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "social"
CACHE = ROOT / "build"
FONT_URL = (
    "https://raw.githubusercontent.com/google/fonts/0b58fb370093f9a9f4ff785d94405710b79de67c/"
    "ofl/ibmplexsans/IBMPlexSans%5Bwdth,wght%5D.ttf"
)
LAND_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/land-110m.json"

W, H = 1200, 630
S = 2  # supersampling factor

# Palette roles (styles.css)
C = dict(
    paper="#ffffff", paper_pale="#f8f9f4", paper_mid="#f1f3eb", paper_deep="#d3dbbd",
    ink="#2a2420", ink_soft="#5c544c", peat="#3d3129",
    olive="#5e6b43", olive_deep="#4a5535", olive_light="#6f7d4f",
    lichen="#9aa679", lichen_light="#b5bf9a",
    mineral="#3e5a6c", mineral_light="#8fb0c4",
)
# CSS custom properties used by inline SVG we lift from the pages (cairosvg can't resolve var()).
CSS_VARS = {
    "--paper": C["paper"], "--paper-pale": C["paper_pale"], "--paper-mid": C["paper_mid"],
    "--paper-deep": C["paper_deep"], "--ink": C["ink"], "--ink-soft": C["ink_soft"],
    "--ink-hairline": "rgba(92,84,76,0.18)", "--ink-hairline-strong": "rgba(92,84,76,0.32)",
    "--peat": C["peat"], "--olive": C["olive"], "--olive-deep": C["olive_deep"],
    "--olive-light": C["olive_light"], "--lichen": C["lichen"], "--lichen-light": C["lichen_light"],
    "--mineral": C["mineral"],
}


# ---------------------------------------------------------------- helpers

def cached(name, url):
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url) as r:
            path.write_bytes(r.read())
    return path


_fonts = {}


def font(size, weight=400):
    key = (size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(str(cached("fonts/IBMPlexSans-VF.ttf", FONT_URL)), round(size * S))
        f.set_variation_by_axes([weight, 100])  # axis order in this file: wght, wdth
        _fonts[key] = f
    return _fonts[key]


def rgba(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (round(a * 255),)


def svg_image(svg, width):
    """Render SVG text or a file to an RGBA image `width` card px wide (at 2x)."""
    text = svg.read_text() if isinstance(svg, Path) else svg
    text = re.sub(r"var\((--[a-z-]+)\)", lambda m: CSS_VARS.get(m.group(1), C["ink"]), text)
    png = cairosvg.svg2png(bytestring=text.encode(), output_width=round(width * S))
    return Image.open(io.BytesIO(png)).convert("RGBA")


class Card:
    """A 1200x630 card drawn at 2x. Geometry is given in card px."""

    def __init__(self, ground):
        self.img = Image.new("RGBA", (W * S, H * S), rgba(ground))
        self.d = ImageDraw.Draw(self.img)

    def rect(self, box, fill, radius=0, outline=None):
        b = tuple(v * S for v in box)
        if radius:
            self.d.rounded_rectangle(b, radius * S, fill=fill, outline=outline, width=S)
        else:
            self.d.rectangle(b, fill=fill, outline=outline, width=S)

    def text(self, xy, s, size, weight=400, fill=None, anchor="ls", tracking=None):
        """Draw text; display sizes get the system's -0.02em tracking by default."""
        f = font(size, weight)
        if tracking is None:
            tracking = -0.02 * size if size >= 36 else 0
        x, y = xy[0] * S, xy[1] * S
        fill = fill or C["ink"]
        if not tracking:
            self.d.text((x, y), s, font=f, fill=fill, anchor=anchor)
            return
        total = sum(self.d.textlength(ch, font=f) for ch in s) + tracking * S * (len(s) - 1)
        x -= {"l": 0, "m": total / 2, "r": total}[anchor[0]]
        for ch in s:
            self.d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
            x += self.d.textlength(ch, font=f) + tracking * S

    def width(self, s, size, weight=400):
        return self.d.textlength(s, font=font(size, weight)) / S

    def wrap(self, s, size, weight, max_w):
        lines, cur = [], ""
        for w in s.split():
            trial = f"{cur} {w}".strip()
            if self.width(trial, size, weight) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        return lines + ([cur] if cur else [])

    def paste(self, im, xy):
        self.img.alpha_composite(im, (round(xy[0] * S), round(xy[1] * S)))
        self.d = ImageDraw.Draw(self.img)

    def overlay(self):
        """A transparent layer for marks drawn with opacity; composite with merge()."""
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        return layer, ImageDraw.Draw(layer)

    def merge(self, layer):
        self.img.alpha_composite(layer)
        self.d = ImageDraw.Draw(self.img)

    def lockup(self, x=64, y=52, width=172):
        """The site's header lockup, small, top left."""
        self.paste(svg_image(ROOT / "assets/brand/phyla-logo.svg", width), (x, y))

    def footer(self, path, x=64):
        self.text((x, H - 50), path, 20, 500, C["mineral"])

    def save(self, path):
        self.img.resize((W, H), Image.LANCZOS).convert("RGB").save(path, optimize=True)


def circle_crop(im, size):
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, 0, (w + side) // 2, side))  # keep the top: faces sit high
    im = im.convert("RGBA").resize((size * S, size * S), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, im.size[0] - 1, im.size[1] - 1), fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    return im


# ---------------------------------------------------------------- home

def card_home():
    """The business card back: reversed logo on peat."""
    c = Card(C["peat"])
    logo = svg_image(ROOT / "assets/brand/phyla-logo-reversed.svg", 720)
    c.paste(logo, ((W - logo.size[0] / S) / 2, (H - logo.size[1] / S) / 2 - 10))
    c.text((80, H - 64), "MLOps for Biotech", 26, 500, C["lichen_light"], tracking=0)
    c.text((W - 80, H - 64), "phylatech.com", 22, 400, C["mineral_light"], anchor="rs", tracking=0)
    c.text((W - 80, 82), "Est. 2026", 20, 400, C["lichen_light"], anchor="rs", tracking=0.6)
    return c


# ---------------------------------------------------------------- services

STACK = [  # top (what people use) to bottom (what it stands on); details from the page
    ("Dashboards & Analytics", "Interactive data apps, publication-quality figures", C["paper_deep"], C["ink"]),
    ("Bespoke Software", "Web applications, internal tools, APIs", C["lichen_light"], C["ink"]),
    ("AI & LLM Integration", "Retrieval, structured extraction, agent workflows", C["lichen"], C["ink"]),
    ("MLOps & Pipelines", "Reproducible training, model registry, CI/CD", C["olive_light"], C["paper"]),
    ("Bio & Cheminformatics", "Metagenomics, molecular properties, sequences", C["olive_deep"], C["paper"]),
    ("Infrastructure & DevOps", "Cloud, containers, observability", C["peat"], C["paper"]),
]


def card_services():
    c = Card(C["paper"])
    c.lockup()
    y = 238
    for line in ("The whole stack,", "from data to", "production."):
        c.text((64, y), line, 52, 700)
        y += 58
    for line in c.wrap("Six practices, one team, scoped to whatever the engagement needs.", 21, 400, 360):
        c.text((64, y + 16), line, 21, 400, C["ink_soft"])
        y += 31
    c.footer("phylatech.com/services")

    x0, x1, top, band, gap = 520, 1136, 58, 80, 6
    for i, (name, detail, fill, ink) in enumerate(STACK):
        y0 = top + i * (band + gap)
        c.rect((x0, y0, x1, y0 + band), fill, radius=4)
        c.text((x0 + 26, y0 + 37), name, 24, 600, ink)
        c.text((x0 + 26, y0 + 63), detail, 17, 400, ink)
    return c


# ---------------------------------------------------------------- open source

GITHUB_MARK = (
    "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04"
    "-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084"
    "-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605"
    "-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005"
    "-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645"
    " 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22"
    " 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"
)

OSS = [  # name, kind, icon, as listed on the Open source page
    ("nf-notion", "Nextflow plugin · Groovy", "github"),
    ("dash-seqviz", "Dash component · Python & JS", "assets/oss-dash-seqviz.svg"),
    ("dash-upset", "Dash component · Python & JS", "assets/oss-dash-upset.svg"),
    ("dash-loading-components", "Dash component · Python & JS", "assets/oss-dash-loading-components.svg"),
    ("mlflow-autogluon", "MLflow integration · Python", "assets/oss-mlflow-autogluon.png"),
    ("Omni-Optimizer in pymoo", "Upstream contribution · Python", "assets/oss-pymoo.png"),
]


def oss_icon(spec, size):
    if spec == "github":
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{GITHUB_MARK}" fill="{C["ink"]}"/></svg>')
        return svg_image(svg, size)
    path = ROOT / spec
    if path.suffix == ".svg":
        return svg_image(path, size)
    return Image.open(path).convert("RGBA").resize((size * S, size * S), Image.LANCZOS)


def card_work():
    c = Card(C["paper"])
    c.lockup()
    c.text((64, 256), "Built in", 58, 700)
    c.text((64, 320), "the open.", 58, 700)
    sub = "Tools we maintain for the scientific Python and ML community, and an algorithm now shipping in pymoo."
    y = 372
    for line in c.wrap(sub, 21, 400, 360):
        c.text((64, y), line, 21, 400, C["ink_soft"])
        y += 31
    c.footer("phylatech.com/work")

    x0, y0, cw, ch, gx, gy = 484, 52, 314, 162, 20, 14
    for i, (name, kind, icon) in enumerate(OSS):
        col, row = i % 2, i // 2
        x, y = x0 + col * (cw + gx), y0 + row * (ch + gy)
        c.rect((x, y, x + cw, y + ch), C["paper_pale"], radius=10, outline=rgba(C["ink_soft"], 0.16))
        ic = oss_icon(icon, 50)
        c.paste(ic, (x + 24, y + 24 + (50 - ic.size[1] / S) / 2))
        size = 22 if c.width(name, 22, 600) <= cw - 48 else 19
        c.text((x + 24, y + 114), name, size, 600)
        c.text((x + 24, y + 140), kind, 15, 400, C["ink_soft"])
    return c


# ---------------------------------------------------------------- impact

def natural_earth(lon, lat):
    """d3.geoNaturalEarth1, unscaled, y up."""
    lam, phi = math.radians(lon), math.radians(lat)
    p2 = phi * phi
    p4 = p2 * p2
    x = lam * (0.8707 - 0.131979 * p2 + p4 * (-0.013791 + p4 * (0.003971 * p2 - 0.001529 * p4)))
    y = phi * (1.007226 + p2 * (0.015085 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4)))
    return x, y


def land_rings():
    """Decode world-atlas land-110m TopoJSON into [(lon/lat points, is_hole)]."""
    topo = json.loads(cached("geo/land-110m.json", LAND_URL).read_text())
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(idx):
        pts = []
        for i in idx:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts

    rings = []
    for geom in topo["objects"]["land"]["geometries"]:
        polys = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]]
        for poly in polys:
            for k, idx in enumerate(poly):
                rings.append((ring(idx), k > 0))
    return rings


def card_impact():
    data = json.loads((ROOT / "data/impact-data.json").read_text())
    s = data["summary"]
    c = Card(C["paper"])

    # Map fitted to the right of the card, Antarctica left off.
    mx0, my0, mx1, my1 = 372, 40, 1196, 600
    corners = [natural_earth(lon, lat) for lon in range(-180, 181, 10) for lat in (-57, 84)]
    xs, ys = zip(*corners)
    k = min((mx1 - mx0) / (max(xs) - min(xs)), (my1 - my0) / (max(ys) - min(ys)))
    cx = (mx0 + mx1) / 2 - k * (max(xs) + min(xs)) / 2
    cy = (my0 + my1) / 2 + k * (max(ys) + min(ys)) / 2

    def P(lon, lat):
        x, y = natural_earth(lon, lat)
        return (cx + k * x) * S, (cy - k * y) * S

    layer, d = c.overlay()  # graticule
    for lon in range(-180, 181, 30):
        d.line([P(lon, lat) for lat in range(-57, 85, 3)], fill=rgba(C["ink_soft"], 0.09), width=S)
    for lat in (-30, 0, 30, 60):
        d.line([P(lon, lat) for lon in range(-180, 181, 5)], fill=rgba(C["ink_soft"], 0.09), width=S)
    c.merge(layer)
    # Land, unwrapped across the antimeridian and drawn at each 360-degree offset, then
    # clipped to the projection's outline (the meridians at -180 and 180).
    land = Image.new("L", c.img.size, 0)
    ld = ImageDraw.Draw(land)
    for pts, hole in land_rings():
        if max(lat for _, lat in pts) < -57:
            continue
        lons, prev = [], None
        for lon, _ in pts:
            if prev is not None:
                lon += 360 * round((prev - lon) / 360)
            lons.append(lon)
            prev = lon
        for shift in (-360, 0, 360):
            if max(lons) + shift < -180 or min(lons) + shift > 180:
                continue
            poly = [P(lon + shift, max(lat, -59)) for lon, (_, lat) in zip(lons, pts)]
            ld.polygon(poly, fill=0 if hole else 255)
    outline = Image.new("L", c.img.size, 0)
    ImageDraw.Draw(outline).polygon(
        [P(-180, lat) for lat in range(-59, 85)] + [P(180, lat) for lat in range(84, -60, -1)], fill=255)
    land = ImageChops.multiply(land, outline)
    edge = land.filter(ImageFilter.FIND_EDGES)
    c.img.paste(Image.new("RGBA", c.img.size, rgba(C["paper_mid"])), (0, 0), land)
    c.img.paste(Image.new("RGBA", c.img.size, rgba(C["ink_soft"])), (0, 0), edge.point(lambda v: min(v, 80)))
    c.d = ImageDraw.Draw(c.img)

    inst = sorted(data["institutions_geo"], key=lambda d: d["citations"])
    top = max(d["citations"] for d in inst)
    hx, hy = P(-89.40123, 43.07305)
    layer, d = c.overlay()
    for i in inst:
        p = P(i["lon"], i["lat"])
        if math.hypot(p[0] - hx, p[1] - hy) > 14 * S:
            d.line([(hx, hy), p], fill=rgba(C["olive"], 0.08), width=S)
    c.merge(layer)
    layer, d = c.overlay()
    for i in inst:
        x, y = P(i["lon"], i["lat"])
        r = (1.7 + 11 * math.sqrt((i["citations"] - 1) / max(top - 1, 1))) * S
        d.ellipse((x - r, y - r, x + r, y + r), fill=rgba(C["olive"], 0.40),
                  outline=rgba(C["olive_deep"], 0.8), width=S)
    c.merge(layer)
    r = 6.5 * S
    c.d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=C["mineral"], outline=C["paper"], width=2 * S)

    # Text column over a soft fade so the map's western edge never runs under the figures.
    fade = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    fd.rectangle((0, 0, 380 * S, H * S), fill=rgba(C["paper"]))
    for j in range(60 * S):
        fd.line((380 * S + j, 0, 380 * S + j, H * S), fill=rgba(C["paper"], 1 - j / (60 * S)))
    c.merge(fade)
    c.lockup()
    c.text((64, 206), "Where our", 46, 700)
    c.text((64, 256), "research travels.", 46, 700)
    figures = [(s["total_citations"], "citations"), (s["countries_reached"], "countries"),
               (s["citing_institutions"], "institutions"), (s["disciplines_impacted"], "disciplines")]
    for n, (value, label) in enumerate(figures):
        x, y = 64 + (n % 2) * 158, 352 + (n // 2) * 98
        c.text((x, y), f"{value:,}", 42, 600, C["olive"])
        c.text((x, y + 28), label, 18, 400, C["ink_soft"])
    c.footer("phylatech.com/impact")
    return c


# ---------------------------------------------------------------- about

PEOPLE = [  # as listed on the About page, with each one's background
    ("Ian Miller", "Biochemistry, drug discovery", "ian.jpg"),
    ("Evan Rees", "Chemistry, bioinformatics", "evan.jpg"),
    ("Erik Miller-Galow", "Mathematics, software", "erik.jpg"),
    ("Craig Wenger", "Mass spectrometry, proteomics", None),
    ("Grant Gordon", "Computer science, biotech", "grant.jpg"),
]


def diatom():
    """Craig's portrait stand-in, lifted from the About page."""
    page = (ROOT / "about.html").read_text()
    svg = re.search(r'<svg class="diatom-avatar".*?</svg>', page, re.S).group(0)
    return svg.replace('<svg class="diatom-avatar"', '<svg xmlns="http://www.w3.org/2000/svg"', 1)


def card_about():
    c = Card(C["paper"])
    c.lockup()
    c.text((64, 200), "We named it for the way we think.", 48, 700)
    c.text((64, 240), "Chemistry, biology, mathematics, and the engineering that connects them.",
           21, 400, C["ink_soft"])
    size = 156
    gap = (W - 128 - 5 * size) / 4
    for n, (name, field, photo) in enumerate(PEOPLE):
        x, y = 64 + n * (size + gap), 290
        if photo:
            c.paste(circle_crop(Image.open(ROOT / photo), size), (x, y))
        else:
            im = svg_image(diatom(), size * 240 / 196)  # its disc is r=98 in a 240 box
            inset = (im.size[0] - size * S) // 2
            disc = im.crop((inset, inset, inset + size * S, inset + size * S))
            c.paste(circle_crop(disc, size), (x, y))
        mid = x + size / 2
        c.text((mid, y + size + 36), name, 20, 600, anchor="ms")
        c.text((mid, y + size + 60), field, 15, 400, C["ink_soft"], anchor="ms")
    c.footer("phylatech.com/about")
    return c


# ---------------------------------------------------------------- brand

SWATCHES = [("Paper", C["paper"]), ("Ink", C["ink"]), ("Peat", C["peat"]), ("Olive", C["olive"]),
            ("Mineral", C["mineral"]), ("Lichen", C["lichen"])]


def card_brand():
    c = Card(C["paper_pale"])
    hair = rgba(C["ink_soft"], 0.28)
    c.text((64, 74), "Brand resources", 20, 600, C["mineral"])
    c.paste(svg_image(ROOT / "assets/brand/phyla-logo.svg", 420), (56, 102))

    # Downloads, right side: what the kit holds and the formats it ships in.
    right = W - 64
    c.text((right, 116), "Logo, mark and app icon", 22, 600, anchor="rs")
    c.text((right, 146), "Light and reversed, with clear-space rules", 17, 400, C["ink_soft"], anchor="rs")
    fx = right
    for fmt in ("PDF", "PNG", "SVG"):
        w = c.width(fmt, 15, 600) + 26
        c.rect((fx - w, 166, fx, 198), C["paper"], radius=6, outline=hair)
        c.text((fx - w / 2, 188), fmt, 15, 600, anchor="ms", tracking=0.4)
        fx -= w + 8

    # Palette with hex values.
    gap = 16
    sw, y0 = (W - 128 - 5 * gap) / 6, 252
    for n, (name, hexv) in enumerate(SWATCHES):
        x = 64 + n * (sw + gap)
        c.rect((x, y0, x + sw, y0 + 128), hexv, radius=8, outline=hair if hexv == C["paper"] else None)
        c.text((x, y0 + 158), name, 18, 600)
        c.text((x, y0 + 182), hexv.upper(), 16, 400, C["ink_soft"], tracking=0.3)

    # Typography.
    c.d.line((64 * S, 482 * S, (W - 64) * S, 482 * S), fill=rgba(C["ink_soft"], 0.22), width=S)
    c.text((64, 572), "Aa", 72, 700)
    c.text((180, 536), "IBM Plex Sans", 24, 600)
    c.text((180, 566), "Regular, Medium, SemiBold and Bold. One family for everything.", 17, 400, C["ink_soft"])
    c.text((W - 64, 566), "phylatech.com/brand", 20, 500, C["mineral"], anchor="rs")
    return c


CARDS = {
    "home": card_home, "services": card_services, "work": card_work,
    "impact": card_impact, "about": card_about, "brand": card_brand,
}


def build(only=()):
    OUT.mkdir(parents=True, exist_ok=True)
    for stem, make in CARDS.items():
        if only and stem not in only:
            continue
        path = OUT / f"{stem}.png"
        make().save(path)
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    build(set(sys.argv[1:]))
