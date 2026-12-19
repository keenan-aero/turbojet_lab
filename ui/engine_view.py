"""Shared engine view for Free Play and Missions (SPEC 8.2).

The animated cross-section with its gauges and live charts (ui/engine_diagram.py)
plays the spool-up toward the throttle setting in the browser: T-s and P-v
diagrams, temperature and pressure through the engine, energy split, data recorder
and performance maps all follow the playback (SPEC 14.6). Everything below the
component (warnings, performance, zoomable diagrams, energy-flow Sankey, and the
station, component and conservation tables) shows the steady operating point at
the current throttle, which is where the playback ends.

The parts of the engine are interactive (SPEC 15.2): hover for readings, click to
focus, and "Explore" opens the part's page. render_part_picker() draws the same
parts as ordinary buttons beside the drawing, so the keyboard and screen readers
reach them too.
"""

import time
from dataclasses import asdict

import streamlit as st

from thermo import EngineInputs, run_cycle
from thermo.checks import SEVERITY_CAUTION, SEVERITY_CRITICAL
from thermo.constants import SCRIPTED_DURATION, SCRIPTED_THROTTLE_SCHEDULE
from thermo.dynamics import simulate_rk45
from ui import content, engine_diagram, failure_view, live_data, parts, plots, recorder, spool, theme
from ui.operating import operating_inputs

SEVERITY_ORDER = {SEVERITY_CRITICAL: 0, SEVERITY_CAUTION: 1}
MACHINE_PRECISION = 1e-12  # -, relative residual counted as exact conservation
METRICS_PER_ROW = 4
PLAYBACK_CACHE_ENTRIES = 32
MAP_CACHE_ENTRIES = 16
CYCLE_PANELS = {"ts", "pv", "along", "energy", "part"}


def _design_values(design):
    """Return EngineInputs as a hashable, sorted tuple of (field, value) pairs (a cache key)."""
    return tuple(sorted(asdict(design).items()))


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _playback(design_values, schedule, T4_initial, T4_max, tau):
    """Compute (once per command change) the samples and chart data the browser plays back.

    Inputs:
        design_values: tuple of EngineInputs (field, value) pairs.
        schedule, T4_initial, T4_max, tau: the transient's command (see ui.spool.Transient).
    Output:
        engine_diagram.live_samples() (samples, cycle).
    """
    design = EngineInputs(**dict(design_values))
    transient = spool.new_transient(schedule, T4_initial, T4_max, tau, now=0.0)
    return engine_diagram.live_playback(design, transient)


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _steady(design_values, throttle_fraction):
    """Return the single steady sample (and its chart data) shown once a spool-up has settled."""
    return engine_diagram.live_steady(EngineInputs(**dict(design_values)), throttle_fraction)


@st.cache_data(max_entries=MAP_CACHE_ENTRIES, show_spinner=False)
def _maps(design_values):
    """Return the performance map and the operating line for a design (run_cycle sweeps, cached)."""
    design = EngineInputs(**dict(design_values))
    return {"map": live_data.performance_map(design), "line": live_data.operating_line(design)}


@st.cache_data(max_entries=MAP_CACHE_ENTRIES, show_spinner=False)
def _ranges(design_values):
    """Return the fixed chart axes for a design (idle to full throttle, cached)."""
    return live_data.chart_ranges(EngineInputs(**dict(design_values)))


def _clean_columns(columns):
    """Return a dict of number lists with NaN and infinities replaced by None (JSON-safe)."""
    return {name: [engine_diagram._clean(value) for value in values] for name, values in columns.items()}


def part_values(design):
    """Return the numbers the part summaries quote ({r_p})."""
    return {"r_p": f"{design.r_p:g}"}


def _render_engine_component(bench, design, throttle, running, now, level="engineer", panels=None, tau=None,
                             fuel_price=None, key="engine", interactive=None, gauges=True,
                             on_event=parts.handle_engine_event):
    """Draw the animated engine, gauges and live charts, starting a new spool-up if the command changed."""
    tau = bench.spool_tau() if tau is None else tau
    if interactive is None:
        interactive = engine_diagram.interaction(level, focus=parts.focused(), values=part_values(design),
                                                 exploded=st.session_state.get(EXPLODED_KEY, False))
    options = {"interactive": interactive, "gauges": gauges}
    transient = bench.current_transient(design, throttle, tau, now)
    design_values = _design_values(design)
    log, change = recorder.update(bench.recorder_log(), design_values, transient, now)
    bench.set_recorder_log(log)
    panels = engine_diagram.panel_list(level) if panels is None else panels
    ids = {panel["id"] for panel in panels}
    maps = _maps(design_values) if ids & set(engine_diagram.MAP_PANELS) else None
    ranges = _ranges(design_values) if ids & CYCLE_PANELS else None
    if transient is None:
        payload = engine_diagram.build_payload(design, False, now=now, level=level, panels=panels, maps=maps,
                                               ranges=ranges, fuel_price=fuel_price, **options)
        engine_diagram.render(payload, key, on_event)
        return
    if spool.is_settled(transient, now):
        samples, cycle = _steady(design_values, transient.final_throttle)
        shown = None
    else:
        samples, cycle = _playback(design_values, transient.schedule, transient.T4_initial, transient.T4_max,
                                   transient.tau)
        shown = transient
    history = None
    if "recorder" in ids:
        history = {
            "t_now": recorder.engine_time(log, now),
            "window": recorder.WINDOW,
            "history": _clean_columns(recorder.history(log, now)),
            "lanes": engine_diagram.recorder_lanes(design, level),
        }
    previous = None
    if change is not None:  # a setting changed: animate from the old state at the current playback time
        old_samples, old_cycle = engine_diagram.state_at(EngineInputs(**dict(change.design_values)), change.transient,
                                                         change.t)
        previous = {
            "samples": old_samples,
            "cycle": old_cycle,
            "maps": _maps(change.design_values) if maps else None,
            "ranges": _ranges(change.design_values) if ranges else None,
        }
    payload = engine_diagram.build_payload(
        design, running, samples, shown, now, level=level, panels=panels, cycle=cycle, maps=maps, ranges=ranges,
        recorder=history, previous=previous, fuel_price=fuel_price, **options,
    )
    engine_diagram.render(payload, key, on_event)


def render_warnings(result):
    """Draw the warning panel: one severity-labeled, icon-marked row per warning (SPEC 7).

    Input:
        result: CycleResult.
    """
    render_warning_list(result.warnings)


def render_warning_list(warnings):
    """Draw a list of EngineWarning records, most severe first (also used by the Combustor Lab)."""
    warnings = sorted(warnings, key=lambda warning: SEVERITY_ORDER.get(warning.severity, 2))
    if not warnings:
        st.success("**ALL CLEAR**: every reading is within its operating limits.", icon=":material/check_circle:")
        return
    for warning in warnings:
        where = f" (station {warning.station})" if warning.station else ""
        invalid = " Physically invalid operating point." if warning.physically_invalid else ""
        text = f"{warning.message.rstrip('.')}{where}.{invalid}"
        if warning.severity == SEVERITY_CRITICAL:
            st.error(f"**CRITICAL**: {text}", icon=":material/error:")
        elif warning.severity == SEVERITY_CAUTION:
            st.warning(f"**CAUTION**: {text}", icon=":material/warning:")
        else:
            st.info(f"**INFO**: {text}", icon=":material/info:")


def _render_metrics(result):
    """Draw the headline performance numbers; the first row is the key one."""
    rows = plots.performance_summary(result)
    for start in range(0, len(rows), METRICS_PER_ROW):
        with st.container(key=f"kb_{'key' if start == 0 else 'more'}_performance_{start}"):
            for column, (label, value, help_text) in zip(st.columns(METRICS_PER_ROW), rows[start : start + METRICS_PER_ROW]):
                column.metric(label, value, help=help_text)


def _render_station_tables(result):
    """Draw the station table and the ideal (isentropic) comparison states."""
    theme.show_table(plots.style_temperatures(plots.station_table(result)))
    st.caption("Ideal (isentropic) comparison states, drawn as hollow markers on the diagrams:")
    theme.show_table(plots.style_temperatures(plots.ideal_point_table(result)))


def _render_tables(result, show_components=True):
    """Draw the station, component and conservation tables in tabs."""
    if not show_components:
        _render_station_tables(result)
        return
    stations_tab, components_tab, conservation_tab = st.tabs(
        ["Station properties", "Component performance", "Mass and energy check"]
    )
    with stations_tab:
        _render_station_tables(result)
    with components_tab:
        theme.show_table(plots.style_component_table(plots.component_table(result)))
        st.caption(
            "Work per kg of air. s_gen = s_out - s_in for each adiabatic device; it is zero only when the "
            "device's efficiency is 1. The combustor adds heat, so its entropy rise is not an entropy generation."
        )
    with conservation_tab:
        theme.show_table(plots.style_balance_rows(plots.balance_rows(result)))
        balances = result.balances
        if abs(balances.mass_relative) < MACHINE_PRECISION and abs(balances.energy_relative) < MACHINE_PRECISION:
            st.success(
                "**CONSERVED**: mass and energy balance to machine precision at this operating point.",
                icon=":material/check_circle:",
            )
        else:
            st.error("**NOT CONSERVED**: a balance residual exceeds 1e-12.", icon=":material/error:")
        st.caption(
            "Energy in = m_dot_a*(cp_c*T0 + V0^2/2000) + m_dot_f*eta_b*LHV; energy out = "
            "m_dot_out*(cp_h*T6 + V6^2/2000) + shaft loss m_dot_a*w_c*(1/eta_m - 1)."
        )


def _render_energy_flow(result):
    """Draw the Sankey diagram and its energy-closure line."""
    figure = plots.sankey_diagram(result)
    if figure is None:
        st.info(
            "**NO ENERGY-FLOW DIAGRAM**: a flow is negative at this operating point (for example the jet is slower "
            "than the flight speed, so the engine produces drag).",
            icon=":material/info:",
        )
        return
    theme.show_plotly(figure, key="sankey")
    flows = plots.energy_flows(result)
    st.caption(
        f"Fuel {flows['fuel']:,.0f} kW = jet kinetic energy {flows['jet_kinetic']:,.0f} + exhaust heat "
        f"{flows['exhaust_heat']:,.0f} + combustion loss {flows['combustion_loss']:,.0f} + shaft loss "
        f"{flows['shaft_loss']:,.0f} kW (closure residual {flows['residual']:.1e} kW). The compressor work is "
        "drawn twice: it leaves the turbine and returns to the gas through the compressor."
    )


def render_engine_component(bench, design, throttle, running, level="engineer", panels=None, tau=None,
                            fuel_price=None, key="engine", interactive=None, gauges=True,
                            on_event=parts.handle_engine_event):
    """Draw the animated engine with its gauges and live charts (the playback runs in the browser).

    Inputs:
        bench: ui.state.Bench whose engine this is.
        design: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
        running: whether the engine is started.
        level: "explorer", "pilot" or "engineer" (names, units, gauges and panels).
        panels: chart panels (engine_diagram.panel_list()); default: the level's panels.
        tau: spool time constant [s]; default: the bench's.
        fuel_price: US$/US gal for the Pilot cost gauge.
        key: widget key, one per page (keeps the same frame across reruns).
        interactive: engine_diagram.interaction(); default: full mode with the focused part.
        gauges: False leaves out the gauges (the part page's compact map).
        on_event: function(event) for clicks on the parts (default: ui.parts.handle_engine_event).
    """
    _render_engine_component(bench, design, throttle, running, time.time(), level, panels, tau, fuel_price, key,
                             interactive, gauges, on_event)


EXPLODED_KEY = "tc_exploded"  # the exploded-view toggle, shared by the three engine pages
SUBSYSTEMS = ("bearings", "fuel", "ignition", "starter", "sensors", "fadec")


def render_exploded_toggle(level):
    """Draw the exploded-view toggle (call it before the engine so the drawing follows it)."""
    words = content.sections("part_page", level)
    st.toggle(words["exploded.label"], key=EXPLODED_KEY, help=words["exploded.help"])


def render_subsystems(level):
    """When the engine is exploded: the systems a real engine needs beyond the gas path (SPEC 14.7.2)."""
    if not st.session_state.get(EXPLODED_KEY, False):
        return
    words = content.sections("part_page", level)
    with st.container(border=True):
        st.markdown(f"**{words['subsystems.title']}**")
        st.markdown(words["subsystems.intro"])
        for name in SUBSYSTEMS:
            st.markdown("- " + content.render(words[f"subsystems.{name}"], level), unsafe_allow_html=True)


def render_part_buttons(level, key, selected, on_pick, label):
    """Draw one button per part in a wrapping row (keyboard and screen-reader reachable, SPEC 15.2).

    Inputs:
        level: "explorer", "pilot" or "engineer" (button names).
        key: widget key prefix.
        selected: the part shown as chosen (primary style), or None.
        on_pick: callback(part) when a button is pressed.
        label: caption above the row.
    """
    st.caption(label)
    with theme.button_row(key):
        for part in parts.PART_KEYS:
            st.button(parts.names(part, level)[0], key=f"{key}_part_{part}", on_click=on_pick, args=(part,),
                      type="primary" if part == selected else "secondary")


def _pick_part(part):
    """Part-button callback: focus the part (pressing the focused one again clears the focus)."""
    parts.set_focus(None if parts.focused() == part else part)


def render_part_picker(level, key, design):
    """Draw the part buttons beside the drawing and the focused part's summary (SPEC 15.2).

    The buttons are ordinary Streamlit buttons, so Tab and Enter reach them and screen
    readers read them; pressing one focuses that part on the drawing, exactly like
    clicking it there. The summary card has the "Explore" button that opens the
    part's page.

    Inputs:
        level: "explorer", "pilot" or "engineer".
        key: widget key prefix, one per page.
        design: EngineInputs (for the numbers the summaries quote).
    """
    words = content.sections("part_page", level)
    focus = parts.focused()
    render_part_buttons(level, key, focus, _pick_part, words["parts_label"])
    if focus is None:
        st.caption(words["focus_prompt"])
        return
    name, real = parts.names(focus, level)
    explore_name = engine_diagram.explore_name(focus, level)
    with st.container(border=True):
        st.markdown(f"**{name}**" + (f" ({real})" if real else ""))
        st.markdown(content.render(parts.text(focus, level)["summary"], level, part_values(design)),
                    unsafe_allow_html=True)
        st.button(content.fill(words["engine.explore"], {"name": explore_name}), key=f"{key}_explore",
                  type="primary", on_click=parts.request_page, args=(focus,))
        if focus == "combustor" and "engine.lab" in words:  # the Combustor Lab sits on that page (SPEC 16.2)
            st.button(words["engine.lab"], key=f"{key}_lab", icon=":material/local_fire_department:",
                      on_click=parts.request_page, args=(focus,))


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _scripted_history(design_values, tau):
    """Integrate the scripted idle -> max -> cruise run once per design and tau (RK45)."""
    design = EngineInputs(**dict(design_values))
    return simulate_rk45(design, SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION, tau=tau)


def render_time_history(bench, design):
    """Draw the SPEC 8.4 time history: thrust, T4, fuel flow and air flow against time."""
    tau = bench.spool_tau()
    history = _scripted_history(tuple(sorted(asdict(design).items())), tau)
    st.subheader("Time history: idle, maximum, cruise")
    theme.show_plotly(plots.time_history_figure(history, SCRIPTED_THROTTLE_SCHEDULE), key="time_history")
    schedule = ", ".join(f"{100 * throttle:.0f} % at {start:g} s" for start, throttle in SCRIPTED_THROTTLE_SCHEDULE)
    st.caption(
        f"Scripted throttle: {schedule}; tau = {tau:g} s; integrated with solve_ivp (RK45). Each instant is a "
        "steady cycle at the current T4 and air flow (quasi-steady). The same run plays on the engine above."
    )


def _render_diagrams(result):
    """Draw the zoomable T-s and P-v diagrams of the steady operating point."""
    st.caption(
        "The live T-s and P-v diagrams above follow the spool-up. These are the same diagrams for the steady "
        "operating point, with zoom and hover for every process point."
    )
    ts_column, pv_column = st.columns(2)
    with ts_column:
        theme.show_plotly(plots.ts_diagram(result), key="ts_diagram")
    with pv_column:
        theme.show_plotly(plots.pv_diagram(result), key="pv_diagram")
    st.caption(
        "Points along each process are colored by temperature (blue = cold, orange, white-hot). "
        "Hover for state properties. Dotted lines on the T-s diagram are the isentropes to 3s, 5s and 6s."
    )


def render_operating_point(design, throttle, running, show_components=True, show_energy=True, first=(), last=()):
    """Draw the steady operating point: warnings in view, then performance, diagrams, energy flow and tables in tabs.

    Inputs:
        design: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
        running: whether the engine is started.
        show_components: False hides the component table (its efficiencies and s_gen
            would give away the Engine Diagnosis answer).
        show_energy: False hides the energy-flow Sankey diagram.
        first, last: more tabs before and after, as (label, function(result)) pairs.
    Output:
        CycleResult of the steady operating point, or None when the engine is stopped.
    """
    if not running:
        st.info(
            "**ENGINE STOPPED**: set up the flight conditions and the engine in the side panel, then press START ENGINE.",
            icon=":material/power_settings_new:",
        )
        return None

    result = run_cycle(operating_inputs(design, throttle))
    render_warnings(result)
    tabs = list(first)
    if plots.finite_result(result):
        failure_view.render_blade_meter(result, "engineer")
        tabs += [("Performance", _render_metrics), ("Diagrams", _render_diagrams)]
        if show_energy:
            tabs.append(("Energy flow", _render_energy_flow))
        tabs.append(("Stations and components" if show_components else "Station properties",
                     lambda point: _render_tables(point, show_components)))
    tabs += last
    if not tabs:
        return result
    st.caption(
        "The engine view and gauges play the spool-up in real time (quasi-steady model). Everything below is the "
        "steady operating point at the current throttle, where the spool-up ends."
    )
    for tab, (_, draw) in zip(st.tabs([label for label, _ in tabs]), tabs):
        with tab:
            draw(result)
    return result
