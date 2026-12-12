"""Draw the README's buttons in the site's font, Patrick Hand.

GitHub shows an SVG in a README as an image, and an image cannot load a
font: text written in Patrick Hand falls back to the viewer's system font.
So this script writes every word as outlines, taken from the site's own
font file (docs/fonts/patrick-hand.woff2, the 'Hand' of comic.css), and sizes each button to its words.

The sources, with the words as text, are in docs/brand/readme/src; the
README uses the drawn copies in docs/brand/readme. Change a label or a color
in src, then run:

    pip install fonttools brotli
    python scripts/readme_buttons.py
"""

from __future__ import annotations

import re
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "docs" / "fonts" / "patrick-hand.woff2"
# Patrick Hand reads smaller than the sources' sizes, which were set for Poppins.
SIZE = 1.2
BUTTONS = ROOT / "docs" / "brand" / "readme"
SOURCES = BUTTONS / "src"

_font = TTFont(FONT)
_cmap = _font.getBestCmap()
_glyphs = _font.getGlyphSet()
_hmtx = _font["hmtx"]
_upm = _font["head"].unitsPerEm


def _advance(ch: str, size: float, spacing: float) -> float:
    return _hmtx[_cmap[ord(ch)]][0] * size / _upm + spacing


def text_width(text: str, size: float, spacing: float = 0.0) -> float:
    return sum(_advance(c, size, spacing) for c in text) - spacing


def text_path(text: str, x: float, baseline: float, size: float, spacing: float = 0.0) -> str:
    """The words as one SVG path, starting at x on the baseline."""
    scale = size / _upm
    pen = SVGPathPen(_glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for ch in text:
        name = _cmap[ord(ch)]
        _glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        x += _advance(ch, size, spacing)
    return pen.getCommands()


def _attr(tag: str, name: str, default: str | None = None) -> str | None:
    m = re.search(rf'\b{name}="([^"]*)"', tag)
    return m.group(1) if m else default


def redraw(svg: str) -> str:
    texts = re.findall(r"<text\b([^>]*)>([^<]*)</text>", svg)
    if not texts:
        return svg
    height = float(_attr(svg, "height"))
    paths = []
    if _attr(texts[0][0], "text-anchor") == "middle":
        # A pill: the words in the middle, 14 px either side.
        attrs, words = texts[0]
        size = float(_attr(attrs, "font-size")) * SIZE
        width = round(text_width(words, size) + 28)
        paths.append((attrs, text_path(words, 14, float(_attr(attrs, "y")), size)))
    else:
        # A download button: the arrow, then the words from x=50, then 26 px.
        x = 50.0
        for i, (attrs, words) in enumerate(texts):
            size = float(_attr(attrs, "font-size")) * SIZE
            spacing = float(_attr(attrs, "letter-spacing", "0"))
            if i:
                x += 7
            paths.append((attrs, text_path(words, x, float(_attr(attrs, "y")), size, spacing)))
            x += text_width(words, size, spacing)
        width = round(x + 26)

    head = re.sub(
        r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
        f'width="{width}" height="{height:g}" viewBox="0 0 {width} {height:g}"',
        svg,
        count=1,
    )
    head = re.sub(
        r'(<rect x="0.5" y="0.5" )width="[^"]*"',
        rf'\g<1>width="{width - 1}"',
        head,
        count=1,
    )
    body = head[: head.index("<text")]
    for attrs, d in paths:
        opacity = _attr(attrs, "fill-opacity")
        extra = f' fill-opacity="{opacity}"' if opacity else ""
        body += f'<path fill="{_attr(attrs, "fill")}"{extra} d="{d}"/>'
    return body + "</svg>\n"


def main() -> None:
    for source in sorted(SOURCES.glob("*.svg")):
        out = BUTTONS / source.name
        out.write_text(redraw(source.read_text(encoding="utf-8")), encoding="utf-8")
        print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
