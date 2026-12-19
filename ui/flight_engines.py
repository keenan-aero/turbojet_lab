"""Choosing the current engine, and its specs for Test Flight (SPEC 17.3 and 18.4).

Test Flight flies the app's current engine (ui/current_engine.py). The chooser, on the Test
Flight page and in the Engine Lab, installs another one. Explorer: the engine built in Build
the Engine (the standard engine under the child's own achievement) and the Pick Your Parts
engines. Pilot and Engineer: the standard engine or a Budget Engine design. Engineer also:
saved Comparison Lab cases. Nothing changes until "Install this engine" is pressed.

The flight takes an engine's design values and spool time; altitude, speed, hot day, throttle
and the density option come from the flight itself (analysis/flight_table.py).
"""

import math
from dataclasses import dataclass

import streamlit as st

from realworld import aircraft, budget, flight_model
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import budget_view, comparison, content, current_engine, explorer_missions, level_missions, levels, theme, units
from ui.state import saved_cases

PERCENT = 100.0
KM_PER_H = 3.6  # km/h per m/s
FUEL_SHARES = {"light": 0.2, "half": 0.5, "full": 1.0}  # of full tanks
SOURCES = {  # which engines each level may install, in order
    levels.EXPLORER: ("standard", "built", "parts"),
    levels.PILOT: ("standard", "budget"),
    levels.ENGINEER: ("standard", "saved", "budget"),
}
SOURCE_KEY = "flight_source"
CASE_KEY = "flight_case"
PARTS_KEY = "flight_parts"
EFFICIENCIES = ("eta_d", "eta_c", "eta_b", "eta_t", "eta_m", "eta_n")


@dataclass(frozen=True)
class Engine:
    """An engine to install: where it comes from, its design values and its spool time constant [s]."""

    source: str
    design: object
    tau: float


def available(level):
    """Return the engine sources a level can install now (an unbuilt engine or an empty case list is left out)."""
    built = level_missions.progress(levels.EXPLORER, "build_engine")["passed"]
    return [name for name in SOURCES[level]
            if not (name == "built" and not built) and not (name == "saved" and not saved_cases())]


def _parts_choice(words):
    """Explorer: choose the Pick Your Parts blades; starts from the mission's pick."""
    picked = (st.session_state.get(explorer_missions.PICK) or {}).get("choice")
    options = explorer_missions.PICK_OPTIONS
    if PARTS_KEY not in st.session_state:
        st.session_state[PARTS_KEY] = picked or options[1]
    key = st.radio(words["parts.label"], options, key=PARTS_KEY, horizontal=True,
                   format_func=lambda name: content.section("missions", f"pick_parts.option.{name}", levels.EXPLORER))
    return {"blades": key, "quality": "standard", "stages": "6"}


def _install(engine, label):
    """Button callback: make the chosen engine the current one."""
    current_engine.install(engine.design, engine.tau, engine.source, label)


def render_choice(level, words, key="flight"):
    """Draw the chooser: where the engine comes from, its details, and the button that installs it."""
    names = available(level)
    if st.session_state.get(SOURCE_KEY) not in names:
        now = current_engine.record().source
        st.session_state[SOURCE_KEY] = now if now in names else "standard"
    source = st.radio(words["engine.label"], names, key=SOURCE_KEY, horizontal=True,
                      format_func=lambda name: words[f"engine.{name}"])
    for name in SOURCES[level]:
        if name not in names:
            st.caption(words[f"engine.{name}.missing"])
    base, label = budget_view.base_design(), words[f"engine.{source}"]
    if source == "saved":
        cases = saved_cases()
        index = st.selectbox(words["saved.label"], range(len(cases)), key=CASE_KEY,
                             format_func=lambda number: cases[number]["label"])
        base, label = comparison.case_from_saved(cases[index]).inputs, cases[index]["label"]
    elif source == "budget":
        base = budget.design_for(base, budget_view.render_choices(level, "flight_budget", budget_view.last_choices(level)))
    elif source == "parts":
        base = budget.design_for(base, _parts_choice(words))
    if f"engine.{source}.note" in words:
        st.caption(words[f"engine.{source}.note"])
    engine = Engine(source, base, SPOOL_TAU_DEFAULT)
    installed = current_engine.holds(base, engine.tau) and (source == "built") == (current_engine.record().source == "built")
    st.button(words["engine.installed" if installed else "engine.install"], key=f"{key}_install", type="primary",
              disabled=installed, on_click=_install, args=(engine, label), **theme.button_icon(":material/build:"))


def render_current(level, words):
    """Say which engine flies; return it as an Engine."""
    current_engine.render_note(level, "flight")
    st.markdown("**" + content.fill(words["engine.flying"], {"name": current_engine.name()}) + "**")
    if "engine.note" in words:
        st.caption(words["engine.note"])
    return Engine(current_engine.record().source, current_engine.design(level), current_engine.tau())


def render_load(words, one_engine=False):
    """Draw the engine count and the fuel load; return (engines, fuel [kg]). one_engine: the mission allows only one."""
    left, right = st.columns(2)
    engines = left.radio(words["engines.label"], aircraft.ENGINE_CHOICES, horizontal=True, key="flight_engines",
                         format_func=lambda count: words[f"engines.{count}"], help=words["engines.help"], disabled=one_engine)
    load = right.radio(words["fuel.label"], list(FUEL_SHARES), index=1, horizontal=True, key="flight_fuel",
                       format_func=lambda name: content.fill(words[f"fuel.{name}"], {
                           "kg": f"{FUEL_SHARES[name] * aircraft.JET.fuel_max:,.0f}"}),
                       help=words["fuel.help"])
    return 1 if one_engine else engines, FUEL_SHARES[load] * aircraft.JET.fuel_max


def spec_values(design, static_thrust, level):
    """Return the engine's key numbers as display text, by name. static_thrust: [N]."""
    if level == levels.EXPLORER:
        thrust = f"{static_thrust / units.weight_N('car_mass'):.1f}"
    else:
        thrust = f"{static_thrust / units.N_PER_KN:.1f}"

    def heat(T):
        return f"{T if level == levels.ENGINEER else units.celsius(T):,.0f}"

    return {"thrust": thrust, "air": f"{design.m_dot_a:g}", "r_p": f"{design.r_p:.3g}", "T4": heat(design.T4),
            "limit": heat(design.T_blade_limit),
            **{name: f"{getattr(design, name) * PERCENT:.0f}" for name in EFFICIENCIES}}


def render_spec_cells(design, static_thrust, level, words, per_row=4):
    """Draw the engine's four headline specs."""
    values = spec_values(design, static_thrust, level)
    names = ("thrust", "air", "r_p", "T4")
    for start in range(0, len(names), per_row):
        for column, name in zip(st.columns(per_row), names[start:start + per_row]):
            column.metric(words[f"spec.{name}.label"], content.fill(words[f"spec.{name}.value"], values))


def render_specs(design, table, level, words):
    """Draw the chosen engine's specs."""
    values = spec_values(design, table.static_thrust, level)
    render_spec_cells(design, table.static_thrust, level, words)
    st.caption(content.fill(words["spec.more"], values))
    if design.T4 > design.T_blade_limit:
        st.warning(words["spec.hot"], icon=":material/local_fire_department:")


def remedies(table, engines, fuel):
    """Return the simple changes that would get this engine airborne ("both" only if neither alone does)."""
    light = FUEL_SHARES["light"] * aircraft.JET.fuel_max

    def works(count, load):
        return flight_model.takeoff_check(flight_model.Flight(aircraft.JET, table, count), load).possible

    found = []
    if engines < 2 and works(2, fuel):
        found.append("two")
    if fuel > light and works(engines, light):
        found.append("light")
    if not found and engines < 2 and fuel > light and works(2, light):
        found.append("both")
    return found


def takeoff_text(check, table, engines, fuel, words):
    """Return (kind, text): what the takeoff check found, in the level's words. kind: "ok", "tight" or "fails"."""
    values = {"runway": f"{aircraft.JET.runway_length:,.0f}", "share": f"{check.thrust / check.weight * PERCENT:.0f}",
              "thrust": f"{check.thrust / units.N_PER_KN:.1f}", "weight": f"{check.weight / units.N_PER_KN:.0f}",
              "speed": f"{check.speed:.0f}", "speed_kmh": f"{check.speed * KM_PER_H:.0f}",
              "top": f"{check.top_speed:.0f}", "top_kmh": f"{check.top_speed * KM_PER_H:.0f}",
              "distance": "" if check.distance is None else f"{math.ceil(check.distance / 10.0) * 10:,.0f}"}
    text = content.fill(words[f"takeoff.{check.verdict}"], values)
    if check.possible:
        return check.verdict, text
    fixes = remedies(table, engines, fuel) or ["none"]
    return "fails", " ".join([text, *(words[f"remedy.{name}"] for name in fixes)])
