"""Test Flight missions in the app (SPEC 17.8): the choice, the browser's goal, the debrief and the select cards.

The judging is in game/flight_missions.py; the words are in content/<level>/flight_missions.md.
The browser ends a mission flight and sends its 1 Hz log once. The debrief is worked out on
the next run of the page, for the engine that was flown, and drawn below the 3D view.
Progress is kept with the other missions' (ui/level_missions.py).
"""

from dataclasses import asdict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analysis import flight_table
from game import flight_missions as missions
from realworld import aircraft, flight_model
from ui import content, level_missions, levels, theme, units

CHOICE_KEY = "flight_mission"
START_KEY = "tc_flight_start"  # a mission chosen on a Missions page, taken over once
LOG_KEY = "tc_flight_log"  # the browser's latest event, until it is judged
DEBRIEF_KEY = "tc_flight_debrief"  # {"id": payload id, "result": Result, "chart": rows}
PROGRESS = "flight_"  # + mission key, in level_missions.progress
KM_PER_H = 3.6
PERCENT = 100.0
M_PER_KM = 1000.0
CHART_POINTS = 25
CHART_HEIGHT = 340  # px
CARDS_PER_ROW = 3


def words(level):
    """Return the mission words of a level."""
    return content.sections("flight_missions", level)


# --- Before the flight ----------------------------------------------------------------------------------


def render_choice(level):
    """Draw the mission choice and its briefing; return the mission key (missions.FREE for free flight)."""
    w = words(level)
    options = (missions.FREE, *missions.LEVEL_MISSIONS[level])
    chosen = st.session_state.pop(START_KEY, None) or st.session_state.get(CHOICE_KEY)
    st.session_state[CHOICE_KEY] = chosen if chosen in options else missions.FREE
    key = st.radio(w["choice.label"], options, key=CHOICE_KEY, horizontal=True, format_func=lambda name: w[f"{name}.title"])
    st.markdown(content.render(content.fill(w[f"{key}.briefing"], goal_values(level)), level), unsafe_allow_html=True)
    return key


def goal_values(level):
    """Return the numbers the briefings use."""
    speed = missions.CRUISE_SPEED if level == levels.ENGINEER else missions.CRUISE_SPEED * KM_PER_H
    return {"climb": f"{missions.HEIGHTS[missions.CLIMB]:,.0f}", "thin": f"{missions.HEIGHTS[missions.THIN_AIR]:,.0f}",
            "cruise_h": f"{missions.CRUISE_HEIGHT:,.0f}", "cruise_V": f"{speed:.0f}",
            "distance": f"{missions.CRUISE_DISTANCE / M_PER_KM:.0f}", "margin": f"{(missions.FUEL_LIMIT - 1.0) * PERCENT:.0f}",
            "floor": f"{missions.CRUISE_HEIGHT - missions.HEIGHT_MARGIN:,.0f}",
            "sink": f"{aircraft.JET.sink_limit:.0f}", "runway": f"{aircraft.JET.runway_length:,.0f}"}


def payload(mission, fuel):
    """Return the mission's JSON-ready dict for the browser, or None for free flight."""
    if mission == missions.FREE:
        return None
    state, throttle = missions.start(mission, fuel)
    begin = {name: value for name, value in asdict(state).items() if name != "touchdown"}
    return {"key": mission, "goal": missions.goal(mission), "start": begin, "throttle": throttle,
            "fields": list(missions.LOG_FIELDS)}


# --- After the flight -------------------------------------------------------------------------------------


def on_event(event):
    """Component callback: keep a mission's flight log until the page judges it."""
    if event.get("event") == "flight_log":
        st.session_state[LOG_KEY] = event


def judge_pending(level, mission, flight_id, flight):
    """Judge the log that has just arrived, if it belongs to the flight on the page; record the attempt.

    Inputs:
        flight_id: the payload id of the flight shown. flight: the Flight that was flown.
    """
    event = st.session_state.pop(LOG_KEY, None)
    if event is None or mission == missions.FREE or event.get("mission") != mission or event.get("id") != flight_id:
        return
    try:
        result = missions.judge(mission, flight, event.get("log"), simple=level == levels.EXPLORER)
    except ValueError:  # not a log this page can have produced
        return
    st.session_state[DEBRIEF_KEY] = {"id": flight_id, "result": result, "chart": chart_rows(mission, flight, event["log"])}
    level_missions.record(level, PROGRESS + mission, result.passed, result.stars,
                          None if level == levels.EXPLORER else result.score)


def chart_rows(mission, flight, log):
    """Return the debrief chart's points, computed with run_cycle or the flight model.

    Climbs: (height [m], full-throttle thrust [kN]) along the flight. Cruise: (speed [m/s], kg/km) in level flight.
    """
    rows = missions.read_log(log)
    if mission in missions.HEIGHTS:
        stride = max(len(rows) // CHART_POINTS, 1)
        picked = [row for row in rows[::stride] + [rows[-1]] if row["h"] > 0.0 or row is rows[0]]
        return [(row["h"], flight.engines * flight_table.run_at(flight.table.design, 1.0, row["h"], row["V"]).performance.thrust
                 / units.N_PER_KN) for row in picked]
    if mission == missions.CRUISE:
        mass = flight.aircraft.empty_mass + rows[0]["fuel"]
        height = sum(row["h"] for row in rows) / len(rows)
        points = [(V, missions.burn_per_km(flight, mass, height, float(V))) for V in range(120, 252, 4)]
        return [point for point in points if point[1] is not None]
    return []


def text_values(result, level):
    """Return the debrief's numbers as display text in the level's units."""
    v = result.values
    explorer, engineer = level == levels.EXPLORER, level == levels.ENGINEER
    speed = (lambda V: f"{V:.0f}") if engineer else (lambda V: f"{V * KM_PER_H:.0f}")
    push = (lambda F: f"{F / units.weight_N('car_mass'):.1f}") if explorer else (lambda F: f"{F / units.N_PER_KN:.1f}")
    heat = (lambda T: f"{T:,.0f}") if engineer else (lambda T: f"{units.celsius(T):,.0f}")
    shown = {**goal_values(level), "h": f"{v['h']:,.0f}", "minutes": f"{v['time'] / units.SECONDS_PER_MINUTE:.1f}", "burned": f"{v['burned']:,.0f}",
             "F_ground": push(v["F_ground"]), "F_top": push(v["F_top"]), "F_share": f"{v['F_top'] / v['F_ground'] * PERCENT:.0f}" if v["F_ground"] else "0",
             "air_ground": f"{v['air_ground']:.0f}", "air_top": f"{v['air_top']:.0f}", "rho": f"{v['rho_share'] * PERCENT:.0f}",
             "spec_ground": f"{v['specific_ground']:.0f}", "spec_top": f"{v['specific_top']:.0f}", "V": speed(v["V"])}
    for name in ("V_mean", "V_best", "V_touch", "V_stall", "V_end"):
        if name in v:
            shown[name] = speed(v[name])
    for name in ("T4", "limit"):
        if name in v:
            shown[name] = heat(v[name])
    for name in ("goal", "best", "h_mean", "h_best", "x_touch", "roll", "runway", "speedup"):
        if name in v:
            shown[name] = f"{v[name]:,.0f}"
    for name in ("more", "detour", "throttle", "steady"):
        if name in v:
            shown[name] = f"{max(v[name], 0.0) * PERCENT:.0f}"
    if "sink" in v:
        shown.update(sink=f"{v['sink']:.1f}", sink_limit=f"{v['sink_limit']:.1f}", F_idle=push(v["F_idle"]),
                     stall_share=f"{v['V_touch'] / v['V_stall']:.2f}")
    if "left" in v:
        shown["left"] = f"{v['left'] / M_PER_KM:,.0f}"
    return shown


def explanation(result, level):
    """Return the debrief's "why" paragraphs: one per reason that has words at this level."""
    w, values = words(level), text_values(result, level)
    if result.mission in missions.HEIGHTS and result.values["h"] < 300.0:  # no climb to explain
        return [content.fill(w["why.no_climb"], values)]
    return [content.fill(w[f"why.{name}"], values) for name in result.reasons if f"why.{name}" in w]


def _chart(saved, level):
    """Draw the debrief chart: thrust against height, or fuel per kilometer against speed."""
    result, rows, w = saved["result"], saved["chart"], words(level)
    if len(rows) < 2:
        return
    climb = result.mission in missions.HEIGHTS
    scale = 1.0 if climb or level == levels.ENGINEER else KM_PER_H
    figure = go.Figure(go.Scatter(x=[x * scale for x, _ in rows], y=[y for _, y in rows], mode="lines",
                                  line={"color": theme.SERIES[0], "width": 3}, showlegend=False))
    if not climb:
        marks = [("chart.you", result.values["V_mean"], theme.SERIES[1])]
        if "V_best" in result.values:
            marks.append(("chart.best", result.values["V_best"], theme.SERIES[2]))
        for name, V, color in marks:
            x, y = min(rows, key=lambda row: abs(row[0] - V))
            figure.add_trace(go.Scatter(x=[x * scale], y=[y], mode="markers+text", text=[w[name]], textposition="top center",
                                        marker={"size": 12, "color": color}, showlegend=False))
    kind = "climb" if climb else "cruise"
    figure.update_layout(height=CHART_HEIGHT, margin={"l": 10, "r": 10, "t": 30, "b": 10}, paper_bgcolor=theme.SURFACE,
                         plot_bgcolor=theme.SURFACE, font={"color": theme.INK_PRIMARY},
                         xaxis={"title": w[f"chart.{kind}.x"], "gridcolor": theme.GRID, "automargin": True},
                         yaxis={"title": w[f"chart.{kind}.y"], "gridcolor": theme.GRID, "rangemode": "tozero", "automargin": True})
    theme.show_plotly(figure, key="flight_debrief_chart")
    st.caption(content.fill(w[f"chart.{kind}.caption"], goal_values(level)))


def render_debrief(level, flight_id):
    """Draw the latest debrief, if it belongs to the flight on the page."""
    saved = st.session_state.get(DEBRIEF_KEY)
    if not saved or saved["id"] != flight_id:
        return
    result, w = saved["result"], words(level)
    values = text_values(result, level)
    with st.container(border=True):
        st.subheader(w["debrief.title"])
        status = content.fill(w["debrief.passed" if result.passed else "debrief.failed"],
                              {"score": f"{result.score:.0f}", "stars": level_missions.stars_text(result.stars)})
        (st.success if result.passed else st.warning)(status, icon=":material/task_alt:" if result.passed else ":material/info:")
        st.markdown(content.fill(w.get(f"{result.mission}.{result.outcome}", w[f"outcome.{result.outcome}"]), values))
        st.markdown(f"**{w['debrief.why']}**")
        for paragraph in explanation(result, level):
            st.markdown(paragraph)
        if level == levels.EXPLORER:
            return
        _chart(saved, level)
        theme.show_table(pd.DataFrame([
            {w["table.need"]: w[f"need.{item.name}"], w["table.you"]: item.achieved, w["table.limit"]: item.required,
             w["table.met"]: w["table.yes" if item.met else "table.no"]} for item in result.criteria]).set_index(w["table.need"]))
        theme.show_table(pd.DataFrame([
            {w["table.score"]: w[f"score.{item.name}"], w["table.points"]: round(item.points, 1), w["table.of"]: item.max_points,
             w["table.how"]: item.basis} for item in result.breakdown]).set_index(w["table.score"]))
        st.caption(w["debrief.trust"])


# --- The Missions pages ---------------------------------------------------------------------------------------


def render_cards(level):
    """Draw the Test Flight missions on a level's Missions page, with their completion status."""
    w = words(level)
    keys = missions.LEVEL_MISSIONS[level]
    done = level_missions.completed(level, [PROGRESS + key for key in keys])
    st.subheader(w["cards.title"])
    st.caption(content.fill(w["cards.progress"], {"done": done, "total": len(keys)}))
    cards = (missions.FREE, *keys)
    for first in range(0, len(cards), CARDS_PER_ROW):
        for column, key in zip(st.columns(CARDS_PER_ROW), cards[first:first + CARDS_PER_ROW]):
            _card(column, level, key, w)


def _card(column, level, key, w):
    with column.container(border=True):
        st.markdown(f"**{w[f'{key}.title']}**")
        st.markdown(content.fill(w[f"{key}.tagline"], goal_values(level)))
        entry = level_missions.progress(level, PROGRESS + key)
        if key == missions.FREE:
            st.caption(w["status.free"])
        elif entry["passed"]:
            st.success(content.fill(w["status.passed"], {"best": f"{entry['best'] or 0.0:.0f}",
                                                         "stars": level_missions.stars_text(entry["stars"])}),
                       icon=":material/task_alt:")
        elif entry["attempts"]:
            st.warning(w["status.tried"], icon=":material/pending:")
        else:
            st.caption(w["status.new"])
        if st.button(w["button.fly"], key=f"fly_{level}_{key}", **theme.button_icon(":material/flight_takeoff:")):
            st.session_state[START_KEY] = key
            st.switch_page("ui/pages/test_flight.py")


def flown(table, engines):
    """Return the Flight of the Test Flight aircraft with an engine."""
    return flight_model.Flight(aircraft.JET, table, engines)
