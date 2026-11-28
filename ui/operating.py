"""Throttle-to-operating-point logic for the equipment controls (SPEC 5 and 8.3).

Pure functions with no Streamlit imports, so they are easy to test. In Phase 3 the
engine sits at the steady operating point for the current throttle setting. The
first-order spool-up lag of SPEC 5 is animated in Phase 4.
"""

from dataclasses import fields

from thermo import EngineInputs
from thermo.atmosphere import ambient_conditions
from thermo.constants import T4_IDLE
from thermo.dynamics import commanded_T4, quasi_steady_inputs, spool_fraction

PERCENT = 100.0  # throttle percent per unit fraction


def operating_inputs(design, throttle_percent):
    """Return the steady-cycle inputs at a throttle setting.

    Inputs:
        design: EngineInputs at full throttle; design.T4 is the maximum T4 [K] and
            design.m_dot_a the design air flow [kg/s].
        throttle_percent: throttle setting [%], 0 (idle) to 100 (maximum).
    Output:
        EngineInputs at the commanded T4 and the matching air flow.
    Equations:
        T4 = T4_idle + throttle*(T4_max - T4_idle);
        m_dot_a = m_dot_design*(0.4 + 0.6*(T4 - T4_idle)/(T4_max - T4_idle)), clipped.
    """
    T4 = commanded_T4(throttle_percent / PERCENT, design.T4)  # T4 = T4_idle + throttle*(T4_max - T4_idle)
    return quasi_steady_inputs(design, T4)  # m_dot_a = m_dot_design*spool_fraction(T4)


def spool_percent(design, throttle_percent):
    """Return the air flow at a throttle setting as a percentage of the design air flow."""
    T4 = commanded_T4(throttle_percent / PERCENT, design.T4)
    return PERCENT * spool_fraction(T4, design.T4)


def ambient_state(design):
    """Return the ambient (station 0) temperature [K] and pressure [kPa] for the design inputs."""
    return ambient_conditions(design.altitude, design.delta_T_amb)


def inputs_to_dict(inputs):
    """Return EngineInputs as a plain dict, for storing a saved case in session state."""
    return {field.name: getattr(inputs, field.name) for field in fields(inputs)}


def inputs_from_dict(values):
    """Rebuild EngineInputs from inputs_to_dict() output."""
    return EngineInputs(**values)


IDLE_T4 = T4_IDLE  # K, re-exported for display
