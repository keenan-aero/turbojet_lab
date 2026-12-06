"""Equipment controls (SPEC 8.3): engine console, flight conditions, design and advanced settings.

Widget values live in session state on a bench (ui/state.py: Free Play and Missions
each have one), so every change reruns the page and is reflected at once in the
engine view, diagrams and tables. A control named in `locked` is shown but disabled;
Mission mode uses this so a mission cannot be won with a control it does not allow.

The Explorer and Pilot levels (SPEC 14.2) draw smaller control sets on the same
Free Play bench: render_explorer_console() and render_pilot_controls().
"""

import time

import streamlit as st

from thermo.constants import (
    GAS_MODEL_COLD_AIR,
    GAS_MODEL_TWO_GAS,
    INPUT_RANGES,
    SPOOL_TAU_MAX,
    SPOOL_TAU_MIN,
    T4_IDLE,
)
from realworld import data
from ui import content, state, theme, units
from thermo.atmosphere import density_scaled_mass_flow
from ui.operating import ambient_state, operating_inputs, spool_percent

GAS_MODEL_LABELS = {
    GAS_MODEL_COLD_AIR: "Cold-air standard (cp 1.005, k 1.4)",
    GAS_MODEL_TWO_GAS: "Two-gas (hot section cp 1.148, k 1.333)",
}
LHV_RANGE = (30000.0, 50000.0)  # kJ/kg, accepted fuel heating values
BLADE_LIMIT_RANGE = (1200.0, 2100.0)  # K, adjustable turbine blade limit
LOCKED_NOTE = " Locked in this mission."


def _slider(bench, container, name, label, step, number_format, locked, help_text, value_range=None):
    """Draw one float slider bound to a control key.

    Inputs:
        bench: ui.state.Bench that holds the value.
        container: Streamlit container (e.g. st.sidebar).
        name: control name in ui/state.py.
        label: widget label (Markdown, may use LaTeX).
        step: slider step.
        number_format: printf-style display format.
        locked: set of control names to disable.
        help_text: tooltip.
        value_range: (low, high); defaults to the SPEC 4.2 range of the input.
    """
    low, high = value_range or INPUT_RANGES[name]
    container.slider(
        label,
        min_value=float(low),
        max_value=float(high),
        step=float(step),
        format=number_format,
        key=bench.control_key(name),
        disabled=name in locked,
        help=help_text + LOCKED_NOTE if name in locked else help_text,
    )


def render_sidebar_controls(bench, locked=frozenset(), show_advanced=True):
    """Draw the flight, design and advanced controls in the sidebar.

    Inputs:
        bench: ui.state.Bench whose controls these are.
        locked: control names to show disabled.
        show_advanced: False hides the Advanced section (Engine Diagnosis hides the
            component efficiencies, which would give the answer away).
    Output:
        EngineInputs at the design (full-throttle) settings.
    """
    sidebar = st.sidebar
    if locked:
        sidebar.caption("Greyed-out controls are fixed by the mission.")
    sidebar.subheader("Flight conditions")
    _slider(bench, sidebar, "altitude", "Altitude [m]", 100.0, "%.0f", locked, "ISA standard atmosphere (SPEC 4.3).")
    _slider(bench, sidebar, "V0", "Flight speed $V_0$ [m/s]", 5.0, "%.0f", locked, "0 m/s is a static test-stand run.")
    _slider(
        bench, sidebar, "delta_T_amb", "Hot/cold day offset $\\Delta T_{amb}$ [K]", 1.0, "%+.0f", locked,
        "Added to the ISA temperature; pressure is unchanged.",
    )

    sidebar.subheader("Engine design")
    _slider(bench, sidebar, "r_p", "Compressor pressure ratio $r_p$", 0.5, "%.1f", locked, "P3/P2.")
    _slider(
        bench, sidebar, "T4", "Maximum turbine inlet temperature $T_{4,max}$ [K]", 10.0, "%.0f", locked,
        f"T4 at 100 % throttle. Idle is {T4_IDLE:.0f} K.",
    )
    _slider(bench, sidebar, "m_dot_a", "Design air mass flow $\\dot m_a$ [kg/s]", 1.0, "%.0f", locked, "Air flow at 100 % throttle.")

    if not show_advanced:
        sidebar.caption("Advanced settings are hidden in this mission.")
        return bench.design_inputs()
    with sidebar.expander("Advanced", expanded=False):
        _slider(bench, st, "eta_d", "Diffuser efficiency $\\eta_d$", 0.01, "%.2f", locked, "Isentropic efficiency of the inlet.")
        _slider(bench, st, "eta_c", "Compressor efficiency $\\eta_c$", 0.01, "%.2f", locked, "Isentropic efficiency.")
        _slider(bench, st, "eta_b", "Combustion efficiency $\\eta_b$", 0.01, "%.2f", locked, "Fraction of the fuel LHV released.")
        _slider(
            bench, st, "dp_b_frac", "Combustor pressure loss $\\Delta P_b/P_3$", 0.005, "%.3f", locked,
            "Fractional total-pressure loss across the combustor.",
        )
        _slider(bench, st, "eta_t", "Turbine efficiency $\\eta_t$", 0.01, "%.2f", locked, "Isentropic efficiency.")
        _slider(bench, st, "eta_m", "Mechanical efficiency $\\eta_m$", 0.01, "%.2f", locked, "Shaft: W_t*eta_m = W_c.")
        _slider(bench, st, "eta_n", "Nozzle efficiency $\\eta_n$", 0.01, "%.2f", locked, "Isentropic efficiency.")
        st.selectbox(
            "Gas model",
            options=list(GAS_MODEL_LABELS),
            format_func=GAS_MODEL_LABELS.get,
            key=bench.control_key("gas_model"),
            disabled="gas_model" in locked,
            help="SPEC 4.1, assumptions 3 and 4.",
        )
        st.number_input(
            "Fuel lower heating value LHV [kJ/kg]",
            min_value=LHV_RANGE[0],
            max_value=LHV_RANGE[1],
            step=500.0,
            format="%.0f",
            key=bench.control_key("LHV"),
            disabled="LHV" in locked,
            help="Jet-A: 43,000 kJ/kg.",
        )
        _slider(
            bench, st, "T_blade_limit", "Turbine blade limit [K]", 10.0, "%.0f", locked,
            "T4 above this is a critical overtemperature (SPEC 7).", value_range=BLADE_LIMIT_RANGE,
        )
        st.checkbox(
            "Include fuel mass in the hot section",
            key=bench.control_key("include_fuel_mass"),
            disabled="include_fuel_mass" in locked,
            help="Off reproduces textbook ideal cycles (SPEC 4.1, assumption 11).",
        )
        st.checkbox(
            "Scale air flow with ambient density",
            key=bench.control_key("scale_mass_flow_with_density"),
            disabled="scale_mass_flow_with_density" in locked,
            help="Treats the air flow as a sea-level value for an engine that swallows a fixed volume.",
        )
        st.slider(
            "Spool time constant $\\tau$ [s]",
            min_value=SPOOL_TAU_MIN,
            max_value=SPOOL_TAU_MAX,
            step=0.1,
            format="%.1f",
            key=bench.control_key("tau"),
            disabled="tau" in locked,
            help="First-order lag of T4 behind the throttle command, dT4/dt = (T4_cmd - T4)/tau (SPEC 5).",
        )
    return bench.design_inputs()


def render_console(bench, design, locked=frozenset(), on_reset=None, allow_time_history=True, level="engineer",
                   tau=None, density_air_flow=False):
    """Draw the engine console: START / SHUTDOWN / RESET, status light and throttle.

    Inputs:
        bench: ui.state.Bench whose engine this is.
        design: EngineInputs at the design settings.
        locked: control names to show disabled ("throttle" locks the throttle).
        on_reset: RESET callback; default turns the engine off and restores the defaults.
        allow_time_history: show the RUN TIME HISTORY button (Free Play only).
        level: "pilot" shows temperatures in deg C and K; default "engineer" (K).
        tau: spool time constant [s]; default: the bench's.
        density_air_flow: the readout shows the air flow after the ambient-density
            scaling (Fly the Engine, whose air flow follows the density); default off.
    Output:
        Throttle setting [%].
    """
    running = bench.is_running()
    tau = bench.spool_tau() if tau is None else tau
    # Bring the spool-up playback up to date before drawing PAUSE, so it is enabled as
    # soon as a spool-up starts (the throttle's value is already in session state).
    bench.current_transient(design, bench.throttle_percent(), tau, time.time())
    with st.container(border=True):
        start_column, stop_column, reset_column, status_column = st.columns([1.3, 1.1, 1.0, 1.4], vertical_alignment="center")
        start_column.button(
            "START ENGINE", key="btn_start", type="primary", on_click=bench.start_engine, disabled=running,
            **theme.button_icon(":material/play_arrow:"),
        )
        stop_column.button(
            "SHUTDOWN", key="btn_shutdown", on_click=bench.shut_down_engine, disabled=not running,
            **theme.button_icon(":material/stop:"),
        )
        reset_column.button(
            "RESET", key="btn_reset", on_click=on_reset or bench.reset,
            **theme.button_icon(":material/restart_alt:"),
            help="Engine off and every control back to its starting value.",
        )
        status_class, status_text = ("tc-running", "RUNNING") if running else ("tc-stopped", "STOPPED")
        status_column.markdown(
            f'<span class="tc-status {status_class}">ENGINE {status_text}</span>', unsafe_allow_html=True
        )

        st.slider(
            "Throttle [%]",
            min_value=0,
            max_value=100,
            step=1,
            format="%d%%",
            key=bench.control_key("throttle"),
            disabled="throttle" in locked,
            help="Maps linearly to T4 between idle and the maximum T4 (SPEC 5)."
            + (LOCKED_NOTE if "throttle" in locked else ""),
        )
        throttle = bench.throttle_percent()
        commanded = operating_inputs(design, throttle)
        commanded_text = units.format_temperature(commanded.T4, level) if level == "pilot" else f"{commanded.T4:.0f} K"
        air_text = f"air flow {spool_percent(design, throttle):.0f} % of design = {commanded.m_dot_a:.1f} kg/s"
        if density_air_flow and design.scale_mass_flow_with_density:
            density = density_scaled_mass_flow(1.0, *ambient_state(design))  # rho0/rho_SL
            air_text = (f"air flow {spool_percent(design, throttle):.0f} % of design x {density:.2f} air density"
                        f" = {density * commanded.m_dot_a:.1f} kg/s")
        st.markdown(
            f'<span class="tc-readout">Commanded T4 = {commanded_text} &nbsp;|&nbsp; '
            f"{air_text}"
            + ("" if running else " &nbsp;|&nbsp; engine stopped")
            + "</span>",
            unsafe_allow_html=True,
        )

        pause_column, history_column, note_column = st.columns([1.2, 1.6, 3.2], vertical_alignment="center")
        paused = bench.spool_paused()
        pause_column.button(
            "RESUME SPOOL" if paused else "PAUSE SPOOL",
            key="btn_pause",
            on_click=bench.toggle_pause,
            disabled=not (running and bench.spool_in_progress()),
            help="Freeze or continue the spool-up playback (SPEC 8.3).",
            **theme.button_icon(":material/play_circle:" if paused else ":material/pause_circle:"),
        )
        if allow_time_history:
            history_column.button(
                "RUN TIME HISTORY",
                key="btn_time_history",
                on_click=bench.run_time_history,
                disabled="throttle" in locked,
                help="Scripted idle -> max -> cruise throttle run (SPEC 8.4); plays on the engine and plots below.",
                **theme.button_icon(":material/timeline:"),
            )
        where = "set tau under Advanced" if level == "engineer" else "fixed at this level"
        note_column.caption(
            f"Spool-up: T4 follows the throttle with a first-order lag, tau = {tau:g} s (quasi-steady; {where})."
        )
    return throttle


CASE_LABEL_KEY = "case_label"
CASE_SAVED_KEY = "case_saved_label"


def _save_case(automatic_label, design, throttle):
    """Button callback: save the case under the typed name (or the automatic one) and clear the box."""
    label = st.session_state.get(CASE_LABEL_KEY, "").strip() or automatic_label
    state.save_case(label, design, throttle)
    st.session_state[CASE_LABEL_KEY] = ""
    st.session_state[CASE_SAVED_KEY] = label


def render_save_case(design, throttle, result):
    """Draw the "Save as case" button that stores the setup for the Comparison Lab (SPEC 8.4).

    Saved cases are shared by every page (they live in session state, not on a bench).

    Inputs:
        design: EngineInputs at the design settings.
        throttle: throttle setting [%].
        result: CycleResult of the running engine, or None when stopped.
    """
    with st.container(border=True):
        label_column, button_column = st.columns([3, 1], vertical_alignment="bottom")
        number = len(state.saved_cases()) + 1
        automatic_label = (
            f"Case {number}: r_p {design.r_p:g}, T4max {design.T4:.0f} K, {throttle} % throttle, "
            f"{design.altitude:.0f} m, {design.V0:.0f} m/s"
        )
        label_column.text_input("Case name (optional)", key=CASE_LABEL_KEY, placeholder=automatic_label)
        button_column.button(
            "Save as case",
            key="btn_save_case",
            **theme.button_icon(":material/save:"),
            disabled=result is None,
            on_click=_save_case,
            args=(automatic_label, design, throttle),
        )
        saved_label = st.session_state.pop(CASE_SAVED_KEY, None)
        if saved_label:
            st.toast(f"Saved '{saved_label}' for the Comparison Lab.")
        cases = state.saved_cases()
        st.caption(
            f"{len(cases)} case(s) saved this session for the Comparison Lab"
            + (
                ": " + "; ".join(case["label"] for case in cases)
                if cases
                else (". Start the engine to save one." if result is None else ". Press Save as case to store this setup.")
            )
        )


# --- Explorer and Pilot controls (SPEC 14.3 and 14.4) ---------------------------------------------------

FUEL_PRICE_KEY = "fuel_price"  # US$/US gal, shared by the levels that show fuel cost
FUEL_PRICE_RANGE = (0.5, 15.0)  # US$/US gal, accepted prices


def fuel_price():
    """Return the fuel price in session state [US$/US gal] (the sourced default until changed)."""
    return st.session_state.setdefault(FUEL_PRICE_KEY, round(units.default_fuel_price(), 2))


def render_explorer_console(bench, design, tau):
    """Draw the Explorer console: big START and STOP buttons and the power lever.

    Inputs:
        bench: the Free Play bench (shared with the other levels).
        design: EngineInputs the Explorer level runs (ui.levels.level_design).
        tau: spool time constant [s].
    Output:
        Throttle setting [%].
    """
    words = content.sections("engine", "explorer")
    running = bench.is_running()
    bench.current_transient(design, bench.throttle_percent(), tau, time.time())
    with st.container(border=True):
        start_column, stop_column, status_column = st.columns([1.2, 1.2, 2.6], vertical_alignment="center")
        start_column.button(words["start"], key="btn_start", type="primary", on_click=bench.start_engine,
                            disabled=running, **theme.button_icon(":material/play_arrow:"))
        stop_column.button(words["stop"], key="btn_shutdown", on_click=bench.shut_down_engine, disabled=not running,
                           **theme.button_icon(":material/stop:"))
        status_class, status_text = ("tc-running", "RUNNING") if running else ("tc-stopped", "STOPPED")
        status_column.markdown(f'<span class="tc-status {status_class}">ENGINE {status_text}</span>',
                               unsafe_allow_html=True)
        st.slider(words["lever"], min_value=0, max_value=100, step=1, format="%d%%",
                  key=bench.control_key("throttle"), help=words["lever_help"])
    return bench.throttle_percent()


def render_pilot_controls(bench):
    """Draw the Pilot sidebar: flight conditions, pressure ratio and fuel price.

    The sliders are the Free Play bench's own controls, so the values carry over to
    the other levels. Everything else is held at its standard value (ui.levels).

    Input:
        bench: the Free Play bench.
    Output:
        Fuel price [US$/US gal].
    """
    words = content.sections("engine", "pilot")
    sidebar = st.sidebar
    sidebar.subheader(words["sidebar.flight"])
    _slider(bench, sidebar, "altitude", words["altitude.label"], 100.0, "%.0f", frozenset(), words["altitude.help"])
    _slider(bench, sidebar, "V0", words["speed.label"], 5.0, "%.0f", frozenset(), words["speed.help"])
    _slider(bench, sidebar, "delta_T_amb", words["day.label"], 1.0, "%+.0f", frozenset(), words["day.help"])
    sidebar.subheader(words["sidebar.engine"])
    _slider(bench, sidebar, "r_p", words["r_p.label"], 0.5, "%.1f", frozenset(), words["r_p.help"])
    sidebar.subheader(words["sidebar.cost"])
    fuel_price()
    source = data.citation("jet_fuel_price")
    sidebar.number_input(
        words["fuel_price.label"],
        min_value=FUEL_PRICE_RANGE[0],
        max_value=FUEL_PRICE_RANGE[1],
        step=0.05,
        format="%.2f",
        key=FUEL_PRICE_KEY,
        help=content.fill(words["fuel_price.help"], {"source": source}),
    )
    return st.session_state[FUEL_PRICE_KEY]
