"""Small original pictures of the engine parts and the silly pieces (SPEC 15.4, levels 2 and 3).

Inline SVG on a 44 x 32 grid, drawn here so the pieces need no image files. The
parts echo the cutaway: a funnel-shaped intake, stacked compressor blades, a flame,
a pinwheel, a narrowing nozzle, a rod and a fuel pipe with a drop.
"""

STROKE = "#c3c2b7"
BLUE = "#7fb2e5"
ORANGE = "#f08a3e"
HOT = "#fab219"


def _svg(body, label):
    return (f'<svg viewBox="0 0 44 32" role="img" aria-label="{label}" xmlns="http://www.w3.org/2000/svg">'
            f'{body}</svg>')


PICTURES = {
    "inlet": _svg(f'<path d="M4 4 L26 10 L26 22 L4 28 Z" fill="none" stroke="{BLUE}" stroke-width="2.5"/>'
                  f'<path d="M30 12 H40 M30 16 H42 M30 20 H40" stroke="{STROKE}" stroke-width="2"/>', "intake"),
    "compressor": _svg("".join(f'<rect x="{6 + 7 * k}" y="{4 + k}" width="4" height="{24 - 2 * k}" rx="1" '
                               f'fill="{BLUE}"/>' for k in range(5)), "compressor"),
    "combustor": _svg(f'<rect x="3" y="7" width="38" height="18" rx="9" fill="none" stroke="{STROKE}" stroke-width="2"/>'
                      f'<path d="M22 9 C30 15 28 22 22 23 C16 22 14 15 22 9 Z" fill="{ORANGE}"/>'
                      f'<path d="M22 14 C25 17 24 21 22 21 C20 21 19 17 22 14 Z" fill="{HOT}"/>', "combustor"),
    "turbine": _svg("".join(f'<path d="M22 16 L{22 + 13 * dx} {16 + 13 * dy} L{22 + 13 * ex} {16 + 13 * ey} Z" '
                            f'fill="{ORANGE if k % 2 else HOT}"/>'
                            for k, (dx, dy, ex, ey) in enumerate(((0, -1, 0.8, -0.6), (1, 0, 0.6, 0.8),
                                                                  (0, 1, -0.8, 0.6), (-1, 0, -0.6, -0.8))))
                    + f'<circle cx="22" cy="16" r="2.5" fill="{STROKE}"/>', "turbine"),
    "nozzle": _svg(f'<path d="M4 5 L28 11 L40 9 L40 23 L28 21 L4 27 Z" fill="none" stroke="{ORANGE}" stroke-width="2.5"/>'
                   f'<path d="M30 16 H43" stroke="{HOT}" stroke-width="2"/>', "nozzle"),
    "shaft": _svg(f'<rect x="2" y="13" width="40" height="6" rx="3" fill="{STROKE}"/>'
                  f'<path d="M10 13 L14 19 M20 13 L24 19 M30 13 L34 19" stroke="#55544f" stroke-width="1.5"/>', "shaft"),
    "fuel_line": _svg(f'<path d="M4 8 H28 V24" fill="none" stroke="{STROKE}" stroke-width="4" stroke-linejoin="round"/>'
                      f'<path d="M36 12 C40 18 40 22 36 24 C32 22 32 18 36 12 Z" fill="{HOT}"/>', "fuel line"),
    "rubber_duck": _svg('<ellipse cx="22" cy="21" rx="14" ry="8" fill="#ffd23f"/><circle cx="28" cy="11" r="6" '
                        'fill="#ffd23f"/><path d="M33 11 L40 12 L33 14 Z" fill="#f08a3e"/><circle cx="29" cy="10" '
                        'r="1.2" fill="#1d2433"/>', "rubber duck"),
    "umbrella": _svg('<path d="M4 16 C6 4 38 4 40 16 Z" fill="#d95926"/><path d="M22 16 V27 C22 30 17 30 17 27" '
                     f'fill="none" stroke="{STROKE}" stroke-width="2"/>', "umbrella"),
    "pizza": _svg('<path d="M6 6 L38 6 L22 30 Z" fill="#ffd23f" stroke="#d9a441" stroke-width="2"/>'
                  '<circle cx="16" cy="12" r="2.5" fill="#d03b3b"/><circle cx="27" cy="11" r="2.5" fill="#d03b3b"/>'
                  '<circle cx="22" cy="19" r="2.5" fill="#d03b3b"/>', "pizza slice"),
}
