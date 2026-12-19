"""Test Flight in the app (SPEC 17): what Python sends to the 3D flight in the browser.

The engine is tabulated once from run_cycle (analysis/flight_table.py) and cached; the
aircraft and the flight equations' constants come from realworld/. The browser then flies
without asking Python for anything (ui/frontend/flight.js), so the page stays smooth on
Streamlit Community Cloud. A payload with the same id continues the flight in progress.
"""

import hashlib
import json
from functools import lru_cache

from analysis import flight_table
from realworld import aircraft, data, flight_model
from thermo.constants import T4_IDLE
from ui import content, engine_diagram, levels, tc_component, theme, units

TABLE_CACHE = 32  # engines kept in memory, shared by all sessions
KM_PER_H = 3.6  # km/h per m/s
PERCENT = 100.0
KN = 1e-3  # kN per N
LOW_FUEL_TIME = 300.0  # s, the low-fuel warning comes on with less than this left at the present fuel flow
HEAT_STEP = 5.0  # K, resolution of the Explorer's "as hot as" phrases
DIAGRAM_RANGE = (250.0, 2000.0)  # K, colors sent for the T-s diagram
DIAGRAM_COLORS = 24
T4_BAR = 1.08  # -, the T4 bar ends this far above the higher of the engine's maximum and its blade limit


@lru_cache(maxsize=TABLE_CACHE)
def engine_table(design, tau):
    """Return an engine's FlightTable (about a second to build the first time)."""
    return flight_table.build_table(design, tau)


@lru_cache(maxsize=8 * TABLE_CACHE)
def takeoff(design, tau, engines, fuel):
    """Return the Takeoff check of an engine on the Test Flight aircraft."""
    return flight_model.takeoff_check(flight_model.Flight(aircraft.JET, engine_table(design, tau), engines), fuel)


def words(level):
    """Return the level's Test Flight words (content/<level>/test_flight.md)."""
    return content.sections("test_flight", level)


def key_rows(text):
    """Split the "keys" section into [key, meaning] rows ("Up arrow | climb" per line)."""
    return [[cell.strip() for cell in line.split("|", 1)] for line in text.splitlines() if "|" in line]


def hud_cells(level, flight):
    """Return the HUD's instruments, in order.

    Each is {"key", "label", "unit", "scale", "offset", "digits", "bar", "sub"}: the shown number is
    value*scale + offset; "bar" is the value at a full bar (None: no bar); "sub" is a smaller
    reading of the same shape below it, or None.
    """
    explorer, engineer = level == levels.EXPLORER, level == levels.ENGINEER
    w = words(level)
    full = max(flight.engines * flight.table.static_thrust, 1.0)
    design = flight.table.design

    def cell(key, scale=1.0, digits=0, offset=0.0, bar=None, sub=None):
        label, unit = key_rows(w[f"read.{key}"])[0]
        return {"key": key, "label": label, "unit": unit, "scale": scale, "offset": offset, "digits": digits,
                "bar": bar, "sub": sub}

    to_celsius = 0.0 if engineer else -units.KELVIN_OFFSET
    push = 1.0 / units.weight_N("car_mass") if explorer else KN
    burn = cell("fuel_flow", units.fuel_buckets_per_minute(1.0), 1) if explorer else cell("fuel_flow", digits=2)
    return [
        cell("V", 1.0 if engineer else KM_PER_H, sub=cell("mach", digits=2) if engineer else None),
        cell("h", sub=cell("climb", digits=0 if explorer else 1)),
        cell("heading"),
        cell("throttle", PERCENT, bar=1.0),
        cell("thrust", push, 1, bar=full, sub=cell("tsfc", digits=1) if engineer else None),
        cell("T4", offset=to_celsius, bar=max(design.T4, design.T_blade_limit) * T4_BAR,
             sub=cell("T3") if engineer else None),
        cell("fuel", PERCENT / aircraft.JET.fuel_max if explorer else 1.0, bar=aircraft.JET.fuel_max, sub=burn),
    ]


def heat_phrases(T_max):
    """Return [[from T4 [K], phrase], ...]: the Explorer's everyday comparison for the fire's heat."""
    rows, T = [], T4_IDLE
    while T <= T_max + HEAT_STEP:
        phrase = units.temperature_phrase(T)
        if not rows or rows[-1][1] != phrase:
            rows.append([T, phrase])
        T += HEAT_STEP
    return rows


def diagram_colors():
    """Return [[T [K], color], ...] on the app's fixed temperature scale, for the live T-s diagram."""
    low, high = DIAGRAM_RANGE
    nodes = [low + (high - low) * n / (DIAGRAM_COLORS - 1) for n in range(DIAGRAM_COLORS)]
    return [[T, theme.temperature_color(T)] for T in nodes]


def flight_payload(design, tau, engines, fuel, level, notice="", mission=None):
    """Return the payload of the "flight" component.

    Inputs:
        design: EngineInputs of the engine to fly; tau: its spool time constant [s].
        engines: 1 or 2. fuel: fuel on board at the start [kg]. level: level key.
        notice: the takeoff check's finding when the aircraft cannot take off, else "".
        mission: None, or the mission's JSON-ready dict (ui/flight_missions.py).
    Output:
        JSON-ready dict. Its "id" changes exactly when the flight must start again.
    """
    table = engine_table(design, tau)
    flight = flight_model.Flight(aircraft.JET, table, engines)
    w = words(level)
    signature = json.dumps([repr(design), tau, engines, round(fuel, 3), level, mission])
    colors = engine_diagram.theme_colors()
    return {
        "id": hashlib.sha1(signature.encode("utf-8")).hexdigest()[:12], "level": level,
        "flight": flight_model.payload(flight, flight_table.payload(table)), "fuel": fuel,
        "auto_level": level == levels.EXPLORER, "hud": hud_cells(level, flight), "low_fuel_time": LOW_FUEL_TIME,
        "heat": heat_phrases(design.T4) if level == levels.EXPLORER else [],
        "diagram": diagram_colors() if level == levels.ENGINEER else None, "notice": notice, "mission": mission,
        "keys": key_rows(w["keys"]), "touch": key_rows(w["touch"]), "colors": colors, "font": colors["font"], "ink": colors["ink_primary"],
        "words": {key[len("ui."):]: content.plain(text) for key, text in w.items() if key.startswith("ui.")},
    }


def show(payload, key="test_flight", on_event=None):
    """Draw the 3D flight; on_event(event) receives a mission's flight log."""
    tc_component.show("flight", payload, key, on_event)


def citations():
    """Return the sources of the aircraft's numbers as a Markdown list."""
    return "\n".join(f"- {data.citation(key)}" for key in aircraft.SOURCES)
