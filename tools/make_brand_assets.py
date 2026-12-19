"""Build the K.B. Aerospace brand files from the original logo (SPEC 18.2).

Run offline from the repo root, only when the original logo changes:

    python tools/make_brand_assets.py

The original, assets/brand/kb_logo.png, is only read. The logo has two inks on white, and
neither holds any blue, so the blue channel gives each pixel's ink coverage directly and the
green channel tells cardinal from gold. Files written to ui/frontend/brand/ (served to the
page and to the browser component):

    logo_light.png  the original pixels on a transparent background, for light surfaces
    logo_dark.png   the same shapes for dark surfaces: near-white lettering, cardinal KB with a
                    near-white outline, gold contrail, jet and rules
    logo_small.png  logo_dark.png at 480 px, for phones and the splash
    mark_dark.png   the KB mark alone (KB, contrail and jet) for dark surfaces
    mark_tail.png   the KB mark in near-white and gold, for the aircraft's fin
    favicon.png     the KB mark on a charcoal tile
    mark.svg        the KB mark traced to vector outlines, for the top bar

The traced outlines follow the half-coverage line between pixels, simplified to a third of a
pixel. `--compare FOLDER` saves the tracing beside the original for a check by eye.
"""

import argparse
from pathlib import Path

import contourpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "assets" / "brand" / "kb_logo.png"
TARGET = REPO / "ui" / "frontend" / "brand"
CARDINAL, GOLD, LIGHT, TILE = (153, 0, 0), (255, 204, 0), (245, 243, 239), (20, 20, 22)
CARDINAL_ON_DARK = (168, 8, 8)  # the KB letters on dark surfaces, a touch lighter; the outline carries the contrast
PAPER = 254.0  # blue value of the logo's white
INK_BLUE = 4.0  # blue value of both inks
GOLD_GREEN = 95.0  # an ink with more green than this is gold
NOISE = 0.06  # coverage closer than this to 0 or 1 is compression noise
MARK_BOTTOM = 860  # px, the KB mark ends above this row and the lettering starts below it
TOLERANCE = 0.33  # px, how far a simplified outline may lie from the traced one
MIN_AREA = 30.0  # px^2, smaller outlines are noise
OUTLINE = 9  # px, width of the light outline around the cardinal letters on dark
SMALL = 480  # px
ICON = 256  # px


def coverage(image):
    """Return (cardinal, gold): each ink's coverage per pixel, 0 to 1."""
    pixels = np.asarray(image.convert("RGB"), dtype=float)
    ink = np.clip((PAPER - pixels[:, :, 2]) / (PAPER - INK_BLUE), 0.0, 1.0)
    ink = np.clip((ink - NOISE) / (1.0 - 2.0 * NOISE), 0.0, 1.0)
    green = (pixels[:, :, 1] - (1.0 - ink) * PAPER) / np.maximum(ink, 1e-6)  # the ink's own green
    strong = Image.fromarray(np.where((ink > 0.6) & (green > GOLD_GREEN), 255, 0).astype("uint8"))
    near_gold = np.asarray(strong.filter(ImageFilter.MaxFilter(5))) > 0  # an edge pixel takes the ink beside it
    return np.where(near_gold, 0.0, ink), np.where(near_gold, ink, 0.0)


def paint(layers):
    """Stack (coverage, color) layers, first one lowest, into an RGBA image."""
    height, width = layers[0][0].shape
    color, alpha = np.zeros((height, width, 3)), np.zeros((height, width))
    for cover, ink in layers:
        total = cover + alpha * (1.0 - cover)
        share = np.divide(cover, total, out=np.zeros_like(cover), where=total > 0)[:, :, None]
        color = np.array(ink, dtype=float) * share + color * (1.0 - share)
        alpha = total
    return Image.fromarray(np.dstack([color, alpha * 255.0]).round().astype("uint8"), "RGBA")


def grow(cover, width):
    """Return the coverage widened by width/2 pixels on every side (an outline's outer edge)."""
    image = Image.fromarray((cover * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(width / 2.0))
    return np.clip(np.asarray(image, dtype=float) / 255.0 * 6.0 - 0.6, 0.0, 1.0)


def simplify(points, tolerance):
    """Douglas-Peucker: drop points closer than tolerance to the line through their neighbors."""
    keep = np.zeros(len(points), dtype=bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        if last - first < 2:
            continue
        start, along = points[first], points[last] - points[first]
        offset = points[first + 1:last] - start
        length = np.hypot(*along)
        away = np.abs(along[0] * offset[:, 1] - along[1] * offset[:, 0]) / length if length > 1e-9 else np.hypot(*offset.T)
        worst = int(np.argmax(away))
        if away[worst] > tolerance:
            middle = first + 1 + worst
            keep[middle] = True
            stack += [(first, middle), (middle, last)]
    return points[keep]


def trace(cover):
    """Return the closed outlines of a coverage map as lists of (x, y), holes included."""
    outlines = []
    for line in contourpy.contour_generator(z=np.pad(cover, 1)).lines(0.5):
        line = line - 0.5  # the padding moved the pixel centers by one; they sit at half pixels
        area = 0.5 * abs(np.sum(line[:-1, 0] * line[1:, 1] - line[1:, 0] * line[:-1, 1]))
        if area >= MIN_AREA:
            half = len(line) // 2  # a closed outline starts where it ends, so it is simplified in two halves
            outlines.append(np.vstack([simplify(line[:half + 1], TOLERANCE), simplify(line[half:], TOLERANCE)[1:-1]]))
    return outlines


def svg_path(outlines):
    """Return the outlines as one SVG path (fill-rule evenodd)."""
    return "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in outline) + "Z" for outline in outlines)


def hexed(color):
    """Return "#rrggbb"."""
    return "#" + "".join(f"{channel:02x}" for channel in color)


def mark_svg(cardinal, gold, box, letters=CARDINAL_ON_DARK, outline=LIGHT):
    """Return the KB mark as an SVG document cropped to box (left, top, right, bottom)."""
    left, top, right, bottom = box
    edge = f' stroke="{hexed(outline)}" stroke-width="{OUTLINE}" paint-order="stroke" stroke-linejoin="round"' if outline else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left} {top} {right - left} {bottom - top}" role="img">'
            f'<title>K.B. Aerospace</title><path fill-rule="evenodd" fill="{hexed(letters)}"{edge} d="{svg_path(trace(cardinal))}"/>'
            f'<path fill-rule="evenodd" fill="{hexed(GOLD)}" d="{svg_path(trace(gold))}"/></svg>\n')


def bounds(cover, pad):
    """Return (left, top, right, bottom) around a coverage map, padded."""
    rows, columns = np.where(cover.max(axis=1) > 0.5)[0], np.where(cover.max(axis=0) > 0.5)[0]
    height, width = cover.shape
    return (max(int(columns[0]) - pad, 0), max(int(rows[0]) - pad, 0),
            min(int(columns[-1]) + pad + 1, width), min(int(rows[-1]) + pad + 1, height))


def draw_traced(outlines, size, scale):
    """Fill the outlines into a coverage map, drawn `scale` times larger and reduced (for the comparison)."""
    total = np.zeros((size[1], size[0]))
    for outline in outlines:
        image = Image.new("L", (size[0] * scale, size[1] * scale))
        ImageDraw.Draw(image).polygon([(x * scale, y * scale) for x, y in outline], fill=255)
        layer = np.asarray(image.resize(size, Image.Resampling.BOX), dtype=float) / 255.0
        total = total + layer - 2.0 * total * layer  # even-odd
    return total


def main():
    """Write every brand file; with --compare, also the tracing beside the original."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compare", metavar="FOLDER", help="also save traced.png and difference.png here")
    folder = parser.parse_args().compare
    original = Image.open(SOURCE)
    cardinal, gold = coverage(original)
    TARGET.mkdir(parents=True, exist_ok=True)
    rows = np.arange(cardinal.shape[0])[:, None]
    letters, words = np.where(rows < MARK_BOTTOM, cardinal, 0.0), np.where(rows >= MARK_BOTTOM, cardinal, 0.0)
    mark_gold = np.where(rows < MARK_BOTTOM, gold, 0.0)
    full = bounds(np.maximum(cardinal, gold), 14)
    mark = bounds(np.maximum(letters, mark_gold), 14)

    paint([(cardinal, CARDINAL), (gold, (254, 193, 5))]).crop(full).save(TARGET / "logo_light.png", optimize=True)
    ring = grow(letters, OUTLINE) * (1.0 - mark_gold)
    dark = [(ring, LIGHT), (letters, CARDINAL_ON_DARK), (words, LIGHT), (gold, GOLD)]
    logo = paint(dark).crop(full)
    logo.save(TARGET / "logo_dark.png", optimize=True)
    logo.resize((SMALL, round(SMALL * logo.height / logo.width)), Image.Resampling.LANCZOS).save(
        TARGET / "logo_small.png", optimize=True)
    badge = paint([(ring, LIGHT), (letters, CARDINAL_ON_DARK), (mark_gold, GOLD)]).crop(mark)
    badge.save(TARGET / "mark_dark.png", optimize=True)
    paint([(letters, LIGHT), (mark_gold, GOLD)]).crop(mark).save(TARGET / "mark_tail.png", optimize=True)

    icon = Image.new("RGBA", (ICON, ICON))
    ImageDraw.Draw(icon).rounded_rectangle((0, 0, ICON - 1, ICON - 1), radius=44, fill=TILE)
    small = badge.resize((ICON - 24, round((ICON - 24) * badge.height / badge.width)), Image.Resampling.LANCZOS)
    icon.alpha_composite(small, (12, (ICON - small.height) // 2))
    icon.save(TARGET / "favicon.png", optimize=True)
    (TARGET / "mark.svg").write_text(mark_svg(letters, mark_gold, mark), encoding="ascii")

    if folder:
        out = Path(folder)
        out.mkdir(parents=True, exist_ok=True)
        drawn = [draw_traced(trace(cover), original.size, 4) for cover in (cardinal, gold)]
        picture = Image.new("RGBA", original.size, (254, 254, 254, 255))
        picture.alpha_composite(paint([(drawn[0], CARDINAL), (drawn[1], (254, 193, 5))]))
        picture.convert("RGB").save(out / "traced.png")
        worst = np.maximum(np.abs(drawn[0] - cardinal), np.abs(drawn[1] - gold))
        Image.fromarray((worst * 255).astype("uint8")).save(out / "difference.png")
        print(f"traced: {np.mean(worst > 0.35):.5%} of pixels differ by more than 0.35; largest {worst.max():.2f}")


if __name__ == "__main__":
    main()
