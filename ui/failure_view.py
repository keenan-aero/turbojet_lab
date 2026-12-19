"""Failure Modes page and the blade-life meter (SPEC 14.7.4).

The page explains each failure mode at the level's depth (content/<level>/failures.md),
with numbers from the model at the Free Play operating point and from the sourced
creep rule (realworld/blade_life.py). Failures the model can show link to the
Failure Simulator or the Combustor Lab; the others say plainly that they are
explained only.
"""

import html

import streamlit as st

from game import failures
from game.missions import steady_point
from realworld import blade_life
from thermo.constants import T_BLADE_CAUTION_MARGIN
from ui import content, layout, theme, units

MODES = {
    "explorer": ("overtemperature", "flameout", "fuel_starvation", "bird_strike"),
    "pilot": ("overtemperature", "flameout", "stall", "fuel_starvation", "bird_strike", "bearings", "icing"),
    "engineer": ("overtemperature", "flameout", "stall", "fuel_starvation", "bird_strike", "bearings", "icing"),
}
SIMULATED = frozenset({"overtemperature", "flameout", "fuel_starvation", "bird_strike"})
LAB_MODES = frozenset({"flameout"})
SIMULATOR_PAGE = "ui/pages/failure_simulator.py"
PART_PAGE = "ui/pages/part.py"
METER_HEIGHT = 18  # px
PERCENT = 100.0


def blade_zone(T4, T_limit):
    """Return "red" above the blade limit, "caution" within 50 K of it, else "ok" (SPEC 7 limits)."""
    if T4 > T_limit:
        return "red"
    if T4 >= T_limit - T_BLADE_CAUTION_MARGIN:
        return "caution"
    return "ok"


def rate_text(rate):
    """Life-use rate as words: "1.0x", "0.031x", "1024x", "less than 1/1000 of"."""
    if rate < 1e-3:
        return "less than 1/1000 of"
    return f"{rate:.2g} times"


def render_blade_meter(result, level):
    """Draw the blade temperature and creep-life meter for one operating point (all levels)."""
    words = content.sections("failures", level)
    limit = result.inputs.T_blade_limit
    T4 = result.stations["4"].T
    zone = blade_zone(T4, limit)
    color = {"ok": theme.STATUS_GOOD, "caution": theme.STATUS_WARNING, "red": theme.STATUS_CRITICAL}[zone]
    share = min(T4 / limit, 1.0)
    rate = blade_life.life_rate(T4, limit)
    if level == "engineer":
        text = (f"T4 = {T4:.0f} K, blade limit {limit:.0f} K: creep life used at {rate_text(rate)} the rate at the "
                f"limit")
    elif level == "pilot":
        text = (f"Turbine inlet {units.celsius(T4):,.0f} \u00b0C, limit {units.celsius(limit):,.0f}"
                f" \u00b0C: blade life used at {rate_text(rate)} the rate at the limit")
    else:
        text = f"{units.celsius(T4):,.0f} \u00b0C"
    st.markdown(
        f'<div style="font-weight:600;margin:4px 0 2px">{html.escape(words["blade_meter.title"])}: {html.escape(text)}</div>'
        f'<div role="meter" aria-valuemin="0" aria-valuemax="{limit:.0f}" aria-valuenow="{T4:.0f}" '
        f'aria-label="{html.escape(words["blade_meter.title"])}" style="height:{METER_HEIGHT}px;border-radius:9px;'
        f'background:{theme.GRID};overflow:hidden"><div style="width:{PERCENT * share:.1f}%;height:100%;'
        f'background:{color}"></div></div>',
        unsafe_allow_html=True,
    )
    st.caption(content.fill(words["blade_meter.caption"], {"halving": f"{blade_life.HALVING:g}"}))
    return zone


def page_values(design, throttle):
    """Numbers quoted on the page: the Free Play point and the bird-strike example at full throttle."""
    result = steady_point(design, throttle)
    healthy = steady_point(design, failures.FULL_THROTTLE)
    damaged = steady_point(failures.faulty_design("bird_strike", design), failures.FULL_THROTTLE)
    T4 = result.stations["4"].T
    return {
        "T4": f"{T4:.0f}", "limit": f"{design.T_blade_limit:.0f}",
        "rate": rate_text(blade_life.life_rate(T4, design.T_blade_limit)).replace(" times", ""),
        "eta_c": f"{design.eta_c:.2f}", "eta_c_hit": f"{failures.BIRD_STRIKE_ETA_C:.2f}",
        "F_before": f"{healthy.performance.thrust / 1000:.1f}", "F_after": f"{damaged.performance.thrust / 1000:.1f}",
        "halving": f"{blade_life.HALVING:g}",
    }


def render(level, design, throttle):
    """Draw the Failure Modes page at a level's depth."""
    words = content.sections("failures", level)
    values = page_values(design, throttle)
    st.title(words["title"])
    st.markdown(content.render(words["intro"], level, values), unsafe_allow_html=True)
    cards = layout.grid("failures", wide=True)
    for mode in MODES[level]:
        with cards, layout.panel(f"failure_{mode}"):
            st.subheader(words[f"mode.{mode}.title"])
            if level == "explorer":
                st.markdown(content.render(words[f"mode.{mode}.text"], level, values), unsafe_allow_html=True)
            else:
                for part in ("what", "causes", "signature", "prevention", "app"):
                    st.markdown(f"**{words[part]}.** " + content.render(words[f"mode.{mode}.{part}"], level, values),
                                unsafe_allow_html=True)
            links = theme.button_row(f"fail_links_{mode}")
            with links:
                if mode in SIMULATED and level != "explorer":
                    st.page_link(SIMULATOR_PAGE, label=words["simulator"], icon=":material/science:")
                if mode in LAB_MODES and level == "engineer":
                    st.page_link(PART_PAGE, label=words["lab"], icon=":material/local_fire_department:")
