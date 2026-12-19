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
from realworld import aircraft, flight_model
from ui import content, engine_diagram, levels, tc_component

TABLE_CACHE = 32  # engines kept in memory, shared by all sessions
KM_PER_H = 3.6  # km/h per m/s
PERCENT = 100.0
KN = 1e-3  # kN per N
READOUTS = {  # what the strip under the view shows: (state value, scale, digits)
    levels.EXPLORER: (("V", KM_PER_H, 0), ("h", 1.0, 0), ("throttle", PERCENT, 0)),
    levels.PILOT: (("V", KM_PER_H, 0), ("h", 1.0, 0), ("climb", 1.0, 1), ("heading", 1.0, 0), ("throttle", PERCENT, 0),
                   ("thrust", KN, 1), ("fuel", 1.0, 0)),
    levels.ENGINEER: (("V", 1.0, 0), ("mach", 1.0, 2), ("h", 1.0, 0), ("climb", 1.0, 1), ("heading", 1.0, 0),
                      ("throttle", PERCENT, 0), ("thrust", KN, 1), ("fuel", 1.0, 0)),
}


@lru_cache(maxsize=TABLE_CACHE)
def engine_table(design, tau):
    """Return an engine's FlightTable (about a second to build the first time)."""
    return flight_table.build_table(design, tau)


def words(level):
    """Return the level's Test Flight words (content/<level>/test_flight.md)."""
    return content.sections("test_flight", level)


def key_rows(text):
    """Split the "keys" section into [key, meaning] rows ("Up arrow | climb" per line)."""
    return [[cell.strip() for cell in line.split("|", 1)] for line in text.splitlines() if "|" in line]


def readout(level):
    """Return the readout strip of a level: key, label, unit, scale and digits of each number."""
    w = words(level)
    rows = []
    for key, scale, digits in READOUTS[level]:
        label, unit = key_rows(w[f"read.{key}"])[0]
        rows.append({"key": key, "label": label, "unit": unit, "scale": scale, "digits": digits})
    return rows


def flight_payload(design, tau, engines, fuel, level):
    """Return the payload of the "flight" component.

    Inputs:
        design: EngineInputs of the engine to fly; tau: its spool time constant [s].
        engines: 1 or 2. fuel: fuel on board at the start [kg]. level: level key.
    Output:
        JSON-ready dict. Its "id" changes exactly when the flight must start again.
    """
    table = engine_table(design, tau)
    flight = flight_model.Flight(aircraft.JET, table, engines)
    data = flight_model.payload(flight, flight_table.payload(table))
    w = words(level)
    signature = json.dumps([repr(design), tau, engines, round(fuel, 3), level])
    colors = engine_diagram.theme_colors()
    return {
        "id": hashlib.sha1(signature.encode("utf-8")).hexdigest()[:12],
        "flight": data, "fuel": fuel, "auto_level": level == levels.EXPLORER, "readout": readout(level),
        "keys": key_rows(w["keys"]), "touch": key_rows(w["touch"]), "font": colors["font"], "ink": colors["ink_primary"],
        "words": {key[len("ui."):]: content.plain(text) for key, text in w.items() if key.startswith("ui.")},
    }


def show(design, tau, engines, fuel, level, key="test_flight"):
    """Draw the 3D flight."""
    tc_component.show("flight", flight_payload(design, tau, engines, fuel, level), key)
