"""Budget Engine page and missions (SPEC 14.7.3 and 14.8).

The page lets an Engineer or Pilot choose technology levels and shows what the cycle
does with them (game/budget_missions.py, realworld/budget.py). The Engineer mission is
card 9 on the Missions page; the Pilot mission sits with the Pilot missions. Costs
are an illustrative index and every such number is labeled.
"""

import plotly.graph_objects as go
import streamlit as st

from game import budget_missions
from realworld import budget
from thermo import EngineInputs
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import content, current_engine, failure_view, layout, shell, theme, units
from ui.state import INPUT_DEFAULTS

MISSION_ID = "budget"
STATE = "tc_budget_mission"  # Engineer: {"best", "passed", "attempts", "outcome", "met"}
CARD_NUMBER = 9
LAST = "tc_budget_last_"  # + level: the design last set, for Test Flight
PAGE_START = {"blades": "single_crystal", "quality": "standard", "stages": "8"}
CHART_HEIGHT = 420  # px


def words(level):
    """Return the Budget Engine words for a level (content/<level>/budget.md)."""
    return content.sections("budget", level)


def _allowed(level):
    return budget_missions.TARGETS[level].allowed or {name: tuple(item.key for item in items)
                                                      for name, items in budget.CATEGORIES.items()}


def base_design():
    """The engine the Budget Engine builds on: the SPEC 4.2 defaults (50 kg/s, sea level, static)."""
    return EngineInputs(**INPUT_DEFAULTS)


def render_choices(level, prefix, start=None):
    """Draw one radio row per category; return the chosen {category: key} (also kept as last_choices)."""
    w = words(level)
    choices = {}
    for category, keys in _allowed(level).items():
        key = f"{prefix}_{category}"
        if key not in st.session_state:
            st.session_state[key] = (start or budget_missions.start_choices(level))[category]
        choices[category] = st.radio(w[f"category.{category}"], keys, key=key, horizontal=True,
                                     format_func=lambda option_key: w[f"option.{option_key}"])
    st.session_state[LAST + level] = choices
    return choices


def last_choices(level):
    """Return the design last set anywhere at a level ({category: key}), or the standard one."""
    return st.session_state.get(LAST + level, PAGE_START)


def render_outcome(level, outcome):
    """The engine's numbers for a set of choices."""
    columns = st.columns(4)
    columns[0].metric("Thrust", f"{outcome.thrust:.1f} kN")
    columns[1].metric("Fuel cost", f"US$ {outcome.fuel_cost:,.0f}/h")
    columns[2].metric("Build cost", f"{outcome.cost:.1f} units", help=words(level)["label"])
    if level == "engineer":
        columns[3].metric("TSFC", f"{outcome.tsfc:.2f} g/(kN s)", help=f"r_p = {outcome.r_p:.2f}, T4 = {outcome.T4:.0f} K")
    else:
        columns[3].metric("Turbine inlet", f"{units.celsius(outcome.T4):,.0f} \u00b0C")
    failure_view.render_blade_meter(outcome.result, level)


def tradeoff_figure(level, current, price):
    """Every combination: build cost against fuel cost per hour, colored by thrust (Engineer)."""
    base = base_design()
    points = [budget_missions.evaluate(base, choices, price) for choices in budget.all_choices()]
    figure = go.Figure(go.Scatter(
        x=[p.cost for p in points], y=[p.fuel_cost for p in points], mode="markers",
        marker={"size": 11, "color": [p.thrust for p in points], "colorscale": "Viridis", "showscale": True,
                "colorbar": {"title": {"text": "Thrust [kN]"}}},
        text=[", ".join(f"{k}: {v}" for k, v in p.choices) + f"<br>{p.thrust:.1f} kN" for p in points],
        hovertemplate="%{text}<br>build cost %{x:.1f}<br>US$ %{y:,.0f}/h<extra></extra>", name="combinations"))
    figure.add_trace(go.Scatter(x=[current.cost], y=[current.fuel_cost], mode="markers", name="your design",
                                marker={"size": 20, "color": "rgba(0,0,0,0)", "line": {"width": 3, "color": theme.INK_PRIMARY}},
                                hoverinfo="skip"))
    figure.update_layout(theme.plotly_layout(height=CHART_HEIGHT, showlegend=False))
    figure.update_xaxes(title_text="Build cost index [cost units] (illustrative)")
    figure.update_yaxes(title_text="Fuel cost at full throttle [US$/h]")
    return figure


def render_page(level):
    """The Budget Engine page (Engineer: full; Pilot: simplified)."""
    w = words(level)
    st.title(w["title"])
    st.markdown(content.render(w["intro"], level), unsafe_allow_html=True)
    price = units.default_fuel_price()
    main, side = shell.workspace(first=True)
    with side:
        choices = render_choices(level, f"budget_{level}", start=PAGE_START)
        design = budget.design_for(base_design(), choices)
        installed = current_engine.holds(design, SPOOL_TAU_DEFAULT)
        st.button(w["installed" if installed else "install"], key="budget_install", type="primary", disabled=installed,
                  on_click=current_engine.install, args=(design, SPOOL_TAU_DEFAULT, "budget", w["install.name"]),
                  help=w["install.help"], **theme.button_icon(":material/build:"))
    with main:
        outcome = budget_missions.evaluate(base_design(), choices, price)
        render_outcome(level, outcome)
        if level == "engineer":
            st.subheader(w["chart_title"])
            theme.show_plotly(tradeoff_figure(level, outcome, price), key="budget_tradeoff")
            st.caption(w["chart_caption"])
        st.caption(w["label"])


# --- Missions -----------------------------------------------------------------------------------------


def mission_values(level, outcome=None):
    """Placeholder values for a level's mission text: its targets and, if given, an outcome's numbers."""
    targets = budget_missions.TARGETS[level]
    values = {"thrust": f"{targets.thrust:.0f}", "budget": f"{targets.budget_limit:g}",
              "fuel_cost": f"{targets.fuel_cost:,.0f}" if targets.fuel_cost else ""}
    if outcome is not None:
        values.update({"F": f"{outcome.thrust:.1f}", "cost_h": f"{outcome.fuel_cost:,.0f}", "build": f"{outcome.cost:g}"})
    return values


def check_design(level, choices):
    """Return (passed, message) for a design against the level's mission."""
    w = words(level)
    outcome = budget_missions.evaluate(base_design(), choices, units.default_fuel_price())
    passed, met = budget_missions.check(budget_missions.TARGETS[level], outcome)
    values = mission_values(level, outcome)
    if passed:
        return True, content.fill(w["mission.passed"], values), outcome
    missing = "; ".join(content.fill(w[f"miss.{name}"], values) for name, ok in met.items() if not ok)
    return False, content.fill(w["mission.failed"], {"missing": missing}), outcome


def _check(level, on_result):
    choices = {category: st.session_state[f"mission_budget_{level}_{category}"] for category in _allowed(level)}
    passed, message, outcome = check_design(level, choices)
    on_result(passed, message, outcome)


def render_mission(level, on_result, last=None):
    """The mission: briefing, choices, numbers and the check (Pilot and Engineer)."""
    w = words(level)
    main, side = shell.workspace("budget", first=True)
    with side:
        st.markdown(content.fill(w["mission.briefing"], mission_values(level)))
        st.button(w["mission.check"], key=f"budget_check_{level}", type="primary", on_click=_check, args=(level, on_result),
                  **theme.button_icon(":material/fact_check:"))
        if last is not None:
            passed, message = last
            (st.success if passed else st.warning)(message, icon=":material/task_alt:" if passed else ":material/info:")
    with main:
        numbers = st.container()
        choices = render_choices(level, f"mission_budget_{level}")
        with numbers:
            render_outcome(level, budget_missions.evaluate(base_design(), choices, units.default_fuel_price()))
        st.caption(w["label"])


# --- The Engineer mission card --------------------------------------------------------------------------


def _engineer_state():
    return st.session_state.setdefault(STATE, {"best": None, "passed": False, "attempts": 0, "last": None})


def _engineer_result(passed, message, outcome):
    state = _engineer_state()
    state["attempts"] += 1
    state["last"] = (passed, message)
    if passed:
        state.update(best=100.0, passed=True)


def start():
    """Select-screen callback: open the Engineer Budget Engine mission."""
    from ui import mission_state

    st.session_state[mission_state.ACTIVE_KEY] = MISSION_ID
    _engineer_state()["last"] = None


def leave():
    """Back to the Engineer mission-select screen."""
    from ui import mission_state

    st.session_state[mission_state.ACTIVE_KEY] = None


def progress():
    """Return (checks made, passed) for the Engineer mission."""
    state = st.session_state.get(STATE, {})
    return state.get("attempts", 0), state.get("passed", False)


def render_card():
    """Draw this mission's card (number 9) on the Engineer mission-select screen."""
    w = words("engineer")
    attempts, passed = progress()
    if passed:
        status, kind = "Completed", layout.DONE
    elif attempts:
        status, kind = f"Not passed yet after {attempts} check(s)", layout.TRIED
    else:
        status, kind = "Not attempted", layout.NEW
    layout.mission_card("budget", f"{CARD_NUMBER}. {w['mission.title']}", w["mission.tagline"], status, kind,
                        "Play again" if attempts else "Start mission", "start_budget", start, icon=":material/savings:")


def render_engineer_mission():
    """Draw the Engineer Budget Engine mission page."""
    st.button("\u2190 All missions", key="budget_back", on_click=leave)
    w = words("engineer")
    st.title(w["mission.title"])
    render_mission("engineer", _engineer_result, _engineer_state()["last"])
