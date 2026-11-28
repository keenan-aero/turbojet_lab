"""Jet Engine Test Cell: Streamlit entry point and main menu (SPEC 8.1 and 13).

Start the app from the repo root with:

    streamlit run app.py

Streamlit adds this file's folder (the repo root) to sys.path, so the physics
package thermo/ imports directly, with no path changes. thermo/ never imports the
UI; all other UI code lives in ui/.

Phase status: the control-room interface is built in Phase 3. Until then this page
solves the default operating point, so a deployment can be checked end to end.
"""

import streamlit as st

from thermo import EngineInputs, run_cycle

N_PER_KN = 1000.0  # N/kN, thrust display unit


def main():
    """Draw the title screen and a live check of the physics package.

    Inputs: none (reads no files and writes none).
    Output: none; renders the Streamlit page.
    Equation: none; calls run_cycle() at the default inputs of SPEC 4.2.
    """
    st.set_page_config(page_title="Jet Engine Test Cell", layout="wide")
    st.title("Jet Engine Test Cell")
    st.caption("AME 310 Engineering Thermodynamics virtual laboratory, USC, Fall 2026")
    st.write(
        "A turbojet modeled as a chain of steady-state steady-flow devices: "
        "diffuser, compressor, combustor, turbine and nozzle."
    )

    result = run_cycle(EngineInputs())
    performance = result.performance
    st.subheader("Default operating point (sea level, static, r_p = 12, T4 = 1400 K)")
    thrust_column, fuel_column, tsfc_column, efficiency_column = st.columns(4)
    thrust_column.metric("Thrust", f"{performance.thrust / N_PER_KN:.1f} kN")
    fuel_column.metric("Fuel flow", f"{performance.m_dot_f:.3f} kg/s")
    tsfc_column.metric("TSFC", f"{performance.tsfc_g_per_kN_s:.2f} g/(kN*s)")
    efficiency_column.metric("Thermal efficiency", f"{100.0 * performance.eta_th:.1f} %")

    st.info("The full control-room interface (Free Play, Missions, Comparison Lab) arrives in Phase 3.")


main()
