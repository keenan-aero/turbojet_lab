"""The app's one current engine (SPEC 18.4).

Its values are the Free Play bench's engine controls (ui/state.py), so a change in Free Play
changes it at once. This module adds where the engine came from, what it is called and
which level last changed it, and it is what every page asks: the hangar's display stand,
the top bar, the engine pages, the part pages and Test Flight.

An engine is its design values and spool time constant. The flight conditions (altitude,
speed, hot day) and the throttle are not part of it: a level that hides a flight condition
runs it at its standard value.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

import streamlit as st

from thermo import EngineInputs, run_cycle
from ui import content, levels, plots, units
from ui.state import CONTROL_DEFAULTS, FREE_PLAY, INPUT_DEFAULTS

CONDITIONS = ("altitude", "delta_T_amb", "V0")
FIELDS = tuple(name for name in INPUT_DEFAULTS if name not in CONDITIONS) + ("tau",)
STANDARD_VALUES = tuple(CONTROL_DEFAULTS[name] for name in FIELDS)
RECORD = "tc_current_engine"
STANDARD = "standard"
WEAK, STRONG = 0.5, 1.5  # -, static thrust over the standard engine's: outside this an engine is "very different"


@dataclass(frozen=True)
class Record:
    """Where the current engine came from.

    Fields:
        source: "standard", "built", "parts", "budget", "saved" or "free_play".
        name: its name ("" for the standard engine, whose name depends on the level).
        installed: the values it was installed with; seen: the values at the last run.
        level: the level that last changed it.
    """

    source: str = STANDARD
    name: str = ""
    installed: tuple = STANDARD_VALUES
    seen: tuple = STANDARD_VALUES
    level: str | None = None


def words():
    """Return the texts about the current engine (content/levels.md, "engine." sections)."""
    return content.sections("levels")


def values():
    """Return the current engine's values in the order of FIELDS."""
    return tuple(st.session_state[FREE_PLAY.control_key(name)] for name in FIELDS)


def record():
    """Return the current engine's Record."""
    return st.session_state.get(RECORD, Record())


def sync(level):
    """Notice changes since the last run and who made them (called by app.py on every run)."""
    now, old = values(), record()
    if now == old.seen:
        return
    if now == STANDARD_VALUES:
        st.session_state[RECORD] = Record(level=level)
    else:
        st.session_state[RECORD] = replace(old, seen=now, level=level)


def install(design, tau, source, name=""):
    """Make an engine the current one (from a callback, or before the controls are drawn).

    Inputs:
        design: EngineInputs; its flight conditions are ignored.
        tau: spool time constant [s].
        source: see Record. name: what to call it.
    """
    new = {field: getattr(design, field) for field in FIELDS if field != "tau"}
    new["tau"] = tau
    FREE_PLAY.set_controls(new)
    now = tuple(new[field] for field in FIELDS)
    if now == STANDARD_VALUES and source not in ("built",):
        source, name = STANDARD, ""
    st.session_state[RECORD] = Record(source, name, now, now, levels.current())


def use_standard():
    """Button callback: make the standard engine the current one."""
    install(EngineInputs(), CONTROL_DEFAULTS["tau"], STANDARD)


def is_modified():
    """Return True when the controls were changed after the engine was installed."""
    return record().installed != values()


def holds(engine, spool_tau):
    """Return True when the current engine has exactly these values."""
    return values() == tuple(spool_tau if field == "tau" else getattr(engine, field) for field in FIELDS)


def is_standard():
    """Return True when every value is the standard engine's."""
    return values() == STANDARD_VALUES


def name():
    """Return the current engine's display name."""
    w, now = words(), record()
    if is_standard() and now.source != "built":
        return w["engine.standard"]
    base = now.name or w["engine.standard"]
    return content.fill(w["engine.modified"], {"name": base}) if is_modified() else base


def design(level):
    """Return the EngineInputs a level runs: the current engine, with the flight conditions the level hides at their standard values."""
    shown = levels.shown_controls(level)
    hidden = {field: INPUT_DEFAULTS[field] for field in CONDITIONS if field not in shown}
    inputs = FREE_PLAY.design_inputs()
    return replace(inputs, **hidden) if hidden else inputs


def tau():
    """Return the current engine's spool time constant [s]."""
    return FREE_PLAY.spool_tau()


@lru_cache(maxsize=256)
def static_point(engine):
    """Return (static full-throttle thrust at sea level [N], T4 [K]); thrust is None where the cycle makes none."""
    result = run_cycle(replace(engine, altitude=0.0, V0=0.0, delta_T_amb=0.0))
    thrust = result.performance.thrust if plots.finite_result(result) else None
    return (thrust if thrust is not None and thrust > 0.0 else None), engine.T4


def is_unusual():
    """Return True when the engine is very different from the standard one or makes no thrust (SPEC 18.4)."""
    engine = FREE_PLAY.design_inputs()
    thrust, T4 = static_point(engine)
    if thrust is None or T4 > engine.T_blade_limit:
        return True
    return not WEAK <= thrust / static_point(EngineInputs())[0] <= STRONG


def thrust_text(level):
    """Return the engine's static thrust for a level, e.g. "40.8 kN" or "pushes like 2.1 cars"."""
    thrust, _ = static_point(FREE_PLAY.design_inputs())
    w = words()
    if thrust is None:
        return w["engine.no_thrust"]
    if level == levels.EXPLORER:
        return content.fill(w["engine.cars"], {"count": f"{thrust / units.weight_N('car_mass'):.1f}"})
    return f"{thrust / units.N_PER_KN:.1f} kN"


def needs_note(level):
    """Return True when Explorer should be told that another level changed the engine."""
    return level == levels.EXPLORER and not is_standard() and record().level not in (None, levels.EXPLORER) and is_unusual()


def render_note(level, key):
    """Explorer: say that the engine was changed elsewhere and offer the standard one, when 18.4 asks for it."""
    slot = st.container()  # always there, so what follows keeps its place when the note goes
    if not needs_note(level):
        return
    w = words()
    with slot.container(border=True, key=f"kb_note_{key}"):
        st.markdown(f"**{content.fill(w['engine.note'], {'level': w[record().level + '.name']})}** {w['engine.note.more']}")
        st.button(w["engine.use_standard"], key=f"{key}_use_standard", type="primary", on_click=use_standard)
