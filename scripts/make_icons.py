"""Build the Papyrus site icons from the wordmark's own lettering.

The mark is the wordmark's "P": Archivo at weight 820, width 125% (the
.wordmark rule in web/app/globals.css), outlined so it needs no font,
set in ink on a raised-board plate with an ink cut edge, cut square.

Run with a Python that has fontTools + brotli (to read the woff2) and
Pillow; rsvg-convert renders the SVG.

    python3 scripts/make_icons.py . --height 18 --top 6 --dx -0.03

(the settings the shipped icons were made with), then copy icon.svg,
favicon.ico and apple-icon.png into web/app/ and docs-site/app/.
These are dev-only tools, not project dependencies.

Writes icon.svg, favicon.ico (16+32), apple-icon.png (180) into DIR
(default: DIR = ./out), plus previews.
"""

import argparse
import io
import subprocess
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

INK = "#1b1c1e"
BOARD_RAISED = "#fbfaf7"

ap = argparse.ArgumentParser()
ap.add_argument("repo")
ap.add_argument("--height", type=float, default=18.0, help="cap height in 32-unit grid")
ap.add_argument("--top", type=float, default=None)
ap.add_argument("--dx", type=float, default=0.0, help="optical x nudge")
ap.add_argument("--out", default="out")
args = ap.parse_args()

repo = Path(args.repo)
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)

font = TTFont(repo / "web/app/fonts/archivo-latin-wdth-normal.woff2")
inst = instantiateVariableFont(font, {"wght": 820, "wdth": 125})
glyphs = inst.getGlyphSet()
name = inst.getBestCmap()[ord("P")]

# Glyph bounds in font units (y up): x 82.4..844.2, y 0..687.6.
X0, X1, Y1 = 82.400390625, 844.216796875, 687.634765625


def glyph_path(grid: float, height: float, top: float | None, dx: float) -> str:
    """The P's outline in a grid x grid box, cap height `height`, centred."""
    s = height / Y1
    width = (X1 - X0) * s
    left = (grid - width) / 2 + dx
    if top is None:
        top = (grid - height) / 2
    bottom = top + height
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    glyphs[name].draw(TransformPen(pen, (s, 0, 0, -s, left - X0 * s, bottom)))
    return pen.getCommands()


def svg(grid: int, path: str, plate: bool) -> str:
    edge = ""
    if plate:
        # A 2-unit edge drawn inside the 32 grid: exactly 1px at 16px, 2px at 32px.
        side = grid - 2
        stroke = f'fill="none" stroke="{INK}" stroke-width="2"'
        edge = f'<rect x="1" y="1" width="{side}" height="{side}" {stroke}/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {grid} {grid}">'
        f'<rect width="{grid}" height="{grid}" fill="{BOARD_RAISED}"/>'
        f"{edge}"
        f'<path fill="{INK}" d="{path}"/>'
        "</svg>"
    )


HEADER = (
    "<!-- Papyrus mark: the wordmark's P (Archivo 820, wdth 125, outlined) in ink on a\n"
    "     raised-board plate with an ink cut edge. Canonical copy: web/app/icon.svg;\n"
    "     docs-site/app/icon.svg is an identical copy. Keep the two in step. -->\n"
)

icon_svg = HEADER + svg(32, glyph_path(32, args.height, args.top, args.dx), plate=True) + "\n"
(out / "icon.svg").write_text(icon_svg)

# Apple's icon is masked to a rounded square by iOS, which would cut an edge
# drawn at the border, so it is the same P full-bleed on board, no edge.
apple_svg = svg(180, glyph_path(180, 180 * 0.5, None, args.dx * 180 / 32), plate=False)
(out / "apple-icon.svg").write_text(apple_svg)


def render(svg_path: Path, px: int) -> Image.Image:
    png = subprocess.run(
        ["rsvg-convert", "-w", str(px), "-h", str(px), str(svg_path)],
        check=True,
        capture_output=True,
    ).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


i16 = render(out / "icon.svg", 16)
i32 = render(out / "icon.svg", 32)
i180 = render(out / "apple-icon.svg", 180)
i16.save(out / "preview-16.png")
i32.save(out / "preview-32.png")
i180.convert("RGB").save(out / "apple-icon.png", optimize=True)
i180.save(out / "preview-180.png")

# favicon.ico with both 16 and 32 bitmaps, each rendered at its own size.
i32.save(out / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32)], append_images=[i16])

# Tab-bar previews: the icon at true size on light and dark tab colours,
# then blown up 8x nearest-neighbour so each pixel is visible.
TABS = {"light": (222, 225, 230), "white": (255, 255, 255), "dark": (32, 33, 36), "dark2": (53, 54, 58)}
for px, im in ((16, i16), (32, i32)):
    strip = Image.new("RGB", ((px + 8) * len(TABS), px + 8))
    for n, colour in enumerate(TABS.values()):
        cell = Image.new("RGB", (px + 8, px + 8), colour)
        cell.paste(im, (4, 4), im)
        strip.paste(cell, (n * (px + 8), 0))
    strip.resize((strip.width * 8, strip.height * 8), Image.NEAREST).save(out / f"tabs-{px}.png")

print(icon_svg)
