"""Colors, the temperature color scale and shared Plotly styling (SPEC 8).

The look is a dark engine-test-cell control room. Colors come from a validated
reference data-viz palette in its dark-mode steps:
 - Neutral ink and surfaces for text, axes and panels.
 - Status colors (good, warning, critical) are reserved for engine state and
   warnings, and always appear with an icon and a text label.
 - Temperature has one semantic heat scale used everywhere a temperature is colored
   (SPEC 8): blue = cold, through orange, to white-hot. Its limits are fixed, so a
   color always means the same temperature on every chart and table.
"""

import inspect
import math

import streamlit as st

# --- Surfaces and ink (dark mode) -------------------------------------------------------
PAGE = "#0d0d0d"
SURFACE = "#1a1a19"
SURFACE_RAISED = "#232321"
INK_PRIMARY = "#f0efec"
INK_SECONDARY = "#c3c2b7"
INK_MUTED = "#898781"
INK_ON_LIGHT = "#0b0b0b"
GRID = "#2c2c2a"
AXIS = "#383835"

# --- Status (never used for data series) ---------------------------------------------------
STATUS_GOOD = "#0ca30c"
STATUS_WARNING = "#fab219"
STATUS_CRITICAL = "#d03b3b"

# --- Data series (categorical, dark steps, fixed order) -----------------------------------------
SERIES = ("#3987e5", "#d95926", "#199e70")

# --- Temperature scale (semantic heat, fixed limits) -----------------------------------------------
TEMPERATURE_STOPS = (  # (temperature [K], color)
    (200.0, "#3987e5"),  # cold: blue
    (900.0, "#eb6834"),  # hot: orange
    (1500.0, "#f7b545"),  # very hot: amber
    (2100.0, "#fff4e0"),  # white-hot
)
TEMPERATURE_MIN = TEMPERATURE_STOPS[0][0]  # K
TEMPERATURE_MAX = TEMPERATURE_STOPS[-1][0]  # K
LIGHT_BACKGROUND_LUMINANCE = 0.45  # -, above this, text on the color switches to dark ink

FONT_FAMILY = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'


def _rgb(color):
    """Return (r, g, b) in 0-255 for a "#rrggbb" color."""
    return tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))


def _hex(rgb):
    """Return "#rrggbb" for an (r, g, b) tuple."""
    return "#" + "".join(f"{round(channel):02x}" for channel in rgb)


def temperature_color(T):
    """Return the color for a temperature on the fixed heat scale.

    Input:
        T: temperature [K]; values outside the scale are clipped, NaN gives muted ink.
    Output:
        "#rrggbb".
    """
    if T is None or math.isnan(T):
        return INK_MUTED
    T = min(max(T, TEMPERATURE_MIN), TEMPERATURE_MAX)
    for (T_low, low), (T_high, high) in zip(TEMPERATURE_STOPS, TEMPERATURE_STOPS[1:]):
        if T <= T_high:
            weight = (T - T_low) / (T_high - T_low)
            return _hex(a + weight * (b - a) for a, b in zip(_rgb(low), _rgb(high)))
    return TEMPERATURE_STOPS[-1][1]


def temperature_colorscale():
    """Return the heat scale as a Plotly colorscale over [TEMPERATURE_MIN, TEMPERATURE_MAX]."""
    span = TEMPERATURE_MAX - TEMPERATURE_MIN
    return [[(T - TEMPERATURE_MIN) / span, color] for T, color in TEMPERATURE_STOPS]


def readable_ink(background):
    """Return dark or light ink, whichever reads on the given background color."""
    red, green, blue = (channel / 255.0 for channel in _rgb(background))
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue  # approximate relative luminance
    return INK_ON_LIGHT if luminance > LIGHT_BACKGROUND_LUMINANCE else INK_PRIMARY


def plotly_layout(**overrides):
    """Return Plotly layout settings for the dark theme.

    Inputs:
        overrides: layout keys to add or replace.
    Output:
        dict for fig.update_layout().
    """
    axis = {
        "gridcolor": GRID,
        "linecolor": AXIS,
        "zeroline": False,
        "tickfont": {"color": INK_SECONDARY},
        "title": {"font": {"color": INK_SECONDARY}},
    }
    layout = {
        "paper_bgcolor": SURFACE,
        "plot_bgcolor": SURFACE,
        "font": {"family": FONT_FAMILY, "color": INK_SECONDARY, "size": 12},
        "margin": {"l": 60, "r": 20, "t": 40, "b": 50},
        "xaxis": dict(axis),
        "yaxis": dict(axis),
        "hoverlabel": {"bgcolor": SURFACE_RAISED, "font": {"color": INK_PRIMARY, "family": FONT_FAMILY}},
        "legend": {"font": {"color": INK_SECONDARY}, "bgcolor": "rgba(0,0,0,0)"},
    }
    layout.update(overrides)
    return layout


def _fill_width(element):
    """Return keyword arguments that make an element fill its container on this Streamlit version.

    Streamlit 1.4x replaced use_container_width with width="stretch" (the new default);
    older versions, back to the 1.44 minimum, need use_container_width=True.
    """
    width = inspect.signature(element).parameters.get("width")
    if width is not None and isinstance(width.default, str):
        return {}
    return {"use_container_width": True}


def stretch_button():
    """Return the st.button arguments that make a button fill its column on this Streamlit version.

    Newer Streamlit sizes buttons with width="stretch" and deprecates
    use_container_width; the 1.44 minimum only has use_container_width.
    """
    return {"width": "stretch"} if "width" in inspect.signature(st.button).parameters else {"use_container_width": True}


def button_row(key):
    """Return a container that lays its buttons out in a wrapping row (SPEC 15.6 tap targets).

    Newer Streamlit has horizontal containers; on the 1.44 minimum the CSS in
    apply_css() turns a container whose key starts with "tcrow_" into a wrapping row.
    """
    key = f"tcrow_{key}"
    if "horizontal" in inspect.signature(st.container).parameters:
        return st.container(key=key, horizontal=True, gap="small")
    return st.container(key=key)


def button_icon(icon):
    """Return the icon argument for st.button if this Streamlit version supports it.

    Older Streamlit versions do not support button icons and show the text label only.
    """
    return {"icon": icon} if "icon" in inspect.signature(st.button).parameters else {}


def show_plotly(figure, key=None):
    """Render a Plotly figure full width with this theme's own colors.

    Inputs:
        figure: plotly Figure.
        key: optional widget key.
    """
    st.plotly_chart(
        figure,
        theme=None,
        key=key,
        config={"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d"]},
        **_fill_width(st.plotly_chart),
    )


def show_table(data, **kwargs):
    """Render a DataFrame or Styler full width.

    Inputs:
        data: DataFrame or pandas Styler.
        kwargs: other st.dataframe arguments.
    """
    st.dataframe(data, **kwargs, **_fill_width(st.dataframe))


def apply_css():
    """Add the small amount of styling Streamlit's theme options do not cover."""
    st.markdown(
        f"""
        <style>
        .tc-status {{ font-weight: 700; letter-spacing: 0.08em; padding: 0.2rem 0.6rem;
                      border-radius: 0.4rem; border: 1px solid {AXIS}; display: inline-block; }}
        .tc-running {{ color: {STATUS_GOOD}; }}
        .tc-stopped {{ color: {INK_MUTED}; }}
        .tc-readout {{ color: {INK_SECONDARY}; font-size: 0.9rem; }}
        .tc-gloss {{ border-bottom: 1px dotted {INK_SECONDARY}; cursor: help; position: relative; outline: none; }}
        .tc-gloss:hover::after, .tc-gloss:focus::after {{
            content: attr(data-tip); position: absolute; left: 0; top: 1.5em; z-index: 1000;
            width: max-content; max-width: min(24rem, 80vw); white-space: normal; text-align: left;
            background: {SURFACE_RAISED}; color: {INK_PRIMARY}; border: 1px solid {AXIS}; border-radius: 6px;
            padding: 0.45rem 0.6rem; font-size: 0.85rem; line-height: 1.35; font-weight: 400;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.5); }}
        .tc-gloss:focus {{ color: {INK_PRIMARY}; }}
        div[class*="st-key-tcrow_"] {{ flex-direction: row !important; flex-wrap: wrap !important; gap: 0.5rem !important; }}
        div[class*="st-key-tcrow_"] > div {{ width: auto !important; flex: 0 0 auto !important; }}
        div[class*="st-key-tcrow_"] button {{ min-height: 44px; }}
        [data-testid="stMainBlockContainer"] button:focus-visible {{ outline: 2px solid {INK_PRIMARY}; outline-offset: 2px; }}
        </style>
        """,
        unsafe_allow_html=True,
    )
