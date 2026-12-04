#!/usr/bin/env python3
"""Bake the current OpenAlex summary into every page's static citation figures.

The pages fetch data/impact-data.json at runtime, but crawlers, link previews and
visitors without JavaScript only see the numbers written into the HTML. This script
rewrites those numbers from the same JSON so every page agrees:

  * any element carrying data-impact="<summary key>" gets the formatted value
  * "<n> countries" / "<n> disciplines" inside <meta ...> descriptions

Run it after fetch_impact_data.py (the daily workflow does). Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "impact-data.json"

# <tag ... data-impact="key" ...>VALUE</tag>  (VALUE has no markup)
ELEMENT_RE = re.compile(r'(<[^<>]*\bdata-impact="([a-z_]+)"[^<>]*>)([^<]*)(<)')
META_RE = re.compile(r'<meta\b[^>]*>')


def fmt(n: int) -> str:
    return f"{n:,}"


def sync_text(html: str, summary: dict) -> str:
    def element(m: re.Match) -> str:
        key = m.group(2)
        if key not in summary:
            return m.group(0)
        return f"{m.group(1)}{fmt(summary[key])}{m.group(4)}"

    html = ELEMENT_RE.sub(element, html)

    def meta(m: re.Match) -> str:
        tag = m.group(0)
        tag = re.sub(r"\b[\d,]+(?= countries\b)", fmt(summary["countries_reached"]), tag)
        tag = re.sub(r"\b[\d,]+(?= disciplines\b)", fmt(summary["disciplines_impacted"]), tag)
        return tag

    return META_RE.sub(meta, html)


def main() -> int:
    summary = json.loads(DATA.read_text(encoding="utf-8"))["summary"]
    changed = []
    for page in sorted(ROOT.glob("*.html")):
        old = page.read_text(encoding="utf-8")
        new = sync_text(old, summary)
        if new != old:
            page.write_text(new, encoding="utf-8")
            changed.append(page.name)
    print("updated: " + (", ".join(changed) if changed else "nothing (already in sync)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
