"""Design tokens of the K.B. Aerospace interface (SPEC 18.2): the one place for its look.

Colors, fonts, spacing, radii and motion live here and nowhere else. They reach
 - the page, as CSS variables (ui/style.py),
 - Python drawing code, through the names in ui/theme.py,
 - the browser components, HUD, charts and 3D scenes, through payload(),
 - Streamlit's own widgets, through .streamlit/config.toml (a test keeps it equal).

Brand colors are for the interface only. Scientific scales (temperature, data series,
status) are in ui/theme.py and never change with the brand. Cardinal is a surface color
with white text on it: on a dark surface it is too dark to read, so highlights, links and
key numbers are gold.
"""

# --- Brand -------------------------------------------------------------------------------
CARDINAL = "#990000"  # buttons, active states, accent surfaces
CARDINAL_BRIGHT = "#b5121b"  # the same, hovered
CARDINAL_DEEP = "#5c0508"  # quiet accent surfaces
GOLD = "#ffcc00"  # highlights, links, key numbers, the contrail
GOLD_SOFT = "#e0b84a"  # thin gold lines
ALERT = "#ff5a4a"  # warnings over the 3D view, bright enough to read on dark

# --- Surfaces, lines and ink --------------------------------------------------------------
PAGE = "#0b0b0d"
SURFACE = "#151518"
SURFACE_RAISED = "#1f1f24"
GRID = "#2a2a30"
AXIS = "#3d3d46"
INK_PRIMARY = "#f5f3ef"
INK_SECONDARY = "#cac7c0"
INK_MUTED = "#9d9a93"
INK_ON_LIGHT = "#0b0b0d"

# --- Type ------------------------------------------------------------------------------------
DISPLAY_NAME, TEXT_NAME = "Russo One", "Barlow"
FONT_DISPLAY = f'"{DISPLAY_NAME}", "Arial Black", sans-serif'
FONT_TEXT = f'"{TEXT_NAME}", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
FONT_FILES = (  # (family, weight, file in ui/frontend/fonts/)
    (DISPLAY_NAME, 400, "russo-one-400.woff2"),
    (TEXT_NAME, 400, "barlow-400.woff2"),
    (TEXT_NAME, 500, "barlow-500.woff2"),
    (TEXT_NAME, 600, "barlow-600.woff2"),
    (TEXT_NAME, 700, "barlow-700.woff2"),
)

# --- Space, shape and motion -------------------------------------------------------------------
SPACE = {"1": "0.25rem", "2": "0.5rem", "3": "0.75rem", "4": "1rem", "5": "1.5rem", "6": "2.25rem"}
RADIUS = "6px"
RADIUS_LARGE = "12px"
BAR_HEIGHT = "60px"  # the top bar
FAST, SLOW = "140ms", "420ms"
EASE = "cubic-bezier(0.2, 0.7, 0.2, 1)"

# The contrail of the logo as a divider: thin, swelling, then thin again (viewBox 0 0 300 12)
CONTRAIL = "M0 10.6C70 10.4 170 7.6 300 0.4C190 10.6 90 12 0 10.6Z"


def variables():
    """Return every token the CSS uses as {"--kb-name": value}."""
    names = {
        "cardinal": CARDINAL, "cardinal-bright": CARDINAL_BRIGHT, "cardinal-deep": CARDINAL_DEEP, "gold": GOLD,
        "gold-soft": GOLD_SOFT, "page": PAGE, "surface": SURFACE, "raised": SURFACE_RAISED, "grid": GRID, "line": AXIS,
        "ink": INK_PRIMARY, "ink-2": INK_SECONDARY, "ink-3": INK_MUTED, "display": FONT_DISPLAY, "text": FONT_TEXT,
        "radius": RADIUS, "radius-l": RADIUS_LARGE, "bar": BAR_HEIGHT, "fast": FAST, "slow": SLOW, "ease": EASE,
    }
    names.update({f"s{name}": value for name, value in SPACE.items()})
    return {f"--kb-{name}": value for name, value in names.items()}


def font_faces(base):
    """Return the @font-face rules, with the font files under `base` (a relative URL)."""
    return "\n".join(
        f'@font-face {{ font-family: "{family}"; font-style: normal; font-weight: {weight}; font-display: swap;'
        f' src: url("{base}fonts/{name}") format("woff2"); }}' for family, weight, name in FONT_FILES)


def payload():
    """Return the tokens a browser component draws with (JSON-ready)."""
    return {
        "cardinal": CARDINAL, "cardinal_bright": CARDINAL_BRIGHT, "cardinal_deep": CARDINAL_DEEP, "gold": GOLD,
        "page": PAGE, "surface": SURFACE, "surface_raised": SURFACE_RAISED, "grid": GRID, "axis": AXIS,
        "ink_primary": INK_PRIMARY, "ink_secondary": INK_SECONDARY, "ink_muted": INK_MUTED, "ink_on_light": INK_ON_LIGHT,
        "font": FONT_TEXT, "display": FONT_DISPLAY, "radius": RADIUS, "radius_large": RADIUS_LARGE,
    }
