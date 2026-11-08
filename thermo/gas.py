"""Ideal-gas relations, isentropic relations, entropy and process paths (SPEC 4.7).

Entropy note (approved clarification of SPEC 4.7): the spec's rounded property
values do not satisfy cp = k*R/(k-1) exactly (air: 1.005 vs 1.0045). Entropy
therefore uses R_s = cp*(k-1)/k in its pressure term, so the isentropic relations
give exactly ds = 0. The spec value R = 0.287 is still used for v = R*T/P.
"""

import math
from dataclasses import dataclass

import numpy as np

from thermo.constants import (
    CP_AIR,
    CP_HOT,
    GAS_MODEL_COLD_AIR,
    GAS_MODEL_TWO_GAS,
    K_AIR,
    K_HOT,
    PATH_DEGENERATE_LOG_TOL,
    R_AIR,
    R_HOT,
)


@dataclass(frozen=True)
class GasProperties:
    """Constant properties of an ideal gas.

    Fields:
        cp: specific heat at constant pressure [kJ/(kg*K)].
        k: specific heat ratio [-].
        R: gas constant used in v = R*T/P [kJ/(kg*K)].
    """

    cp: float
    k: float
    R: float

    @property
    def R_s(self):
        """Return the entropy gas constant R_s = cp*(k-1)/k [kJ/(kg*K)]."""
        return self.cp * (self.k - 1.0) / self.k  # R_s = cp*(k-1)/k


@dataclass(frozen=True)
class Station:
    """Thermodynamic state at one engine station.

    Fields:
        T: temperature [K].
        P: pressure [kPa].
        s: entropy relative to ambient [kJ/(kg*K)].
        v: specific volume [m^3/kg].
        V: flow velocity [m/s], zero where kinetic energy is neglected.
        m_dot: mass flow [kg/s].
    """

    T: float
    P: float
    s: float
    v: float
    V: float
    m_dot: float


@dataclass(frozen=True, eq=False)
class ProcessPath:
    """Sampled curve of one process for T-s and P-v diagrams.

    Fields (equal-length arrays, empty when the process cannot occur):
        T [K], P [kPa], s [kJ/(kg*K)], v [m^3/kg].
    """

    T: np.ndarray
    P: np.ndarray
    s: np.ndarray
    v: np.ndarray


COLD_AIR = GasProperties(cp=CP_AIR, k=K_AIR, R=R_AIR)
HOT_GAS = GasProperties(cp=CP_HOT, k=K_HOT, R=R_HOT)


def gas_properties(gas_model):
    """Return the gas properties for the cold and hot engine sections.

    Inputs:
        gas_model: "cold_air" or "two_gas".
    Outputs:
        (cold-section GasProperties, hot-section GasProperties).
    Equations:
        None; selects the property set from assumptions 3 and 4.
    """
    if gas_model == GAS_MODEL_COLD_AIR:
        return COLD_AIR, COLD_AIR
    if gas_model == GAS_MODEL_TWO_GAS:
        return COLD_AIR, HOT_GAS
    raise ValueError(f"Unknown gas model: {gas_model!r}")


def isentropic_temperature_ratio(pressure_ratio, gas):
    """Return the temperature ratio of an isentropic process.

    Inputs:
        pressure_ratio: P2/P1 [-], positive.
        gas: GasProperties.
    Output:
        T2/T1 [-].
    Equation:
        T2/T1 = (P2/P1)^((k-1)/k).
    """
    return pressure_ratio ** ((gas.k - 1.0) / gas.k)  # T2/T1 = (P2/P1)^((k-1)/k)


def isentropic_pressure_ratio(temperature_ratio, gas):
    """Return the pressure ratio of an isentropic process.

    Inputs:
        temperature_ratio: T2/T1 [-], positive.
        gas: GasProperties.
    Output:
        P2/P1 [-].
    Equation:
        P2/P1 = (T2/T1)^(k/(k-1)).
    """
    return temperature_ratio ** (gas.k / (gas.k - 1.0))  # P2/P1 = (T2/T1)^(k/(k-1))


def specific_volume(T, P, R):
    """Return the ideal-gas specific volume, or NaN for a non-physical state.

    Inputs:
        T: temperature [K].
        P: pressure [kPa].
        R: gas constant [kJ/(kg*K)].
    Output:
        Specific volume [m^3/kg].
    Equation:
        v = R*T/P.
    """
    if T > 0.0 and P > 0.0:
        return R * T / P  # v = R*T/P, [kJ/(kg*K)]*[K]/[kPa] = [m^3/kg]
    return math.nan


def entropy_change(T1, P1, T2, P2, gas):
    """Return the entropy change between two states, or NaN if either is non-physical.

    Inputs:
        T1, T2: temperatures [K].
        P1, P2: pressures [kPa].
        gas: GasProperties.
    Output:
        s2 - s1 [kJ/(kg*K)].
    Equation:
        s2 - s1 = cp*ln(T2/T1) - R_s*ln(P2/P1), with R_s = cp*(k-1)/k.
    """
    if all(value > 0.0 for value in (T1, P1, T2, P2)):
        return gas.cp * math.log(T2 / T1) - gas.R_s * math.log(P2 / P1)  # ds = cp*ln(T2/T1) - R_s*ln(P2/P1)
    return math.nan


def empty_path():
    """Return a ProcessPath with no points, for a process that cannot occur.

    Inputs: none.
    Output: ProcessPath of empty arrays.
    Equation: none.
    """
    empty = np.array([], dtype=float)
    return ProcessPath(T=empty, P=empty, s=empty, v=empty)


def _sampled_path(T, P, T_start, P_start, s_start, gas):
    """Attach entropy and specific volume to sampled temperatures and pressures.

    Inputs:
        T [K] and P [kPa]: arrays of states along the process.
        T_start [K], P_start [kPa], s_start [kJ/(kg*K)]: state at the process inlet.
        gas: GasProperties of the process.
    Output:
        ProcessPath.
    Equations:
        s = s_start + cp*ln(T/T_start) - R_s*ln(P/P_start); v = R*T/P.
    """
    s = s_start + gas.cp * np.log(T / T_start) - gas.R_s * np.log(P / P_start)  # s = s_start + ds
    v = gas.R * T / P  # v = R*T/P
    return ProcessPath(T=T, P=P, s=s, v=v)


def polytropic_path(T1, P1, T2, P2, s1, gas, n_points):
    """Return a polytropic curve joining two states of an adiabatic device.

    Inputs:
        T1, T2: endpoint temperatures [K].
        P1, P2: endpoint pressures [kPa].
        s1: inlet entropy [kJ/(kg*K)].
        gas: GasProperties.
        n_points: number of samples [-].
    Output:
        ProcessPath, empty if an endpoint is non-physical.
    Equations:
        P is geometrically spaced from P1 to P2.
        T = T1*(P/P1)^n, with n = ln(T2/T1)/ln(P2/P1).
    """
    if not all(value > 0.0 for value in (T1, P1, T2, P2)):
        return empty_path()
    pressure_log_ratio = math.log(P2 / P1)  # ln(P2/P1)
    P = np.geomspace(P1, P2, n_points)  # geometric pressure spacing
    if abs(pressure_log_ratio) < PATH_DEGENERATE_LOG_TOL:
        T = np.linspace(T1, T2, n_points)  # no pressure change, e.g. a diffuser at V0 = 0
    else:
        exponent = math.log(T2 / T1) / pressure_log_ratio  # n = ln(T2/T1)/ln(P2/P1)
        T = T1 * (P / P1) ** exponent  # T = T1*(P/P1)^n
    return _sampled_path(T, P, T1, P1, s1, gas)


def heating_path(T1, P1, T2, P2, s1, gas, n_points):
    """Return the combustor heating curve with a linear pressure drop.

    Inputs:
        T1, T2: endpoint temperatures [K].
        P1, P2: endpoint pressures [kPa].
        s1: inlet entropy [kJ/(kg*K)].
        gas: GasProperties of the heated gas.
        n_points: number of samples [-].
    Output:
        ProcessPath, empty if an endpoint is non-physical.
    Equations:
        T and P vary linearly from inlet to outlet (constant P when P2 = P1).
    """
    if not all(value > 0.0 for value in (T1, P1, T2, P2)):
        return empty_path()
    T = np.linspace(T1, T2, n_points)  # linear temperature rise along the combustor
    P = np.linspace(P1, P2, n_points)  # constant or linearly falling pressure
    return _sampled_path(T, P, T1, P1, s1, gas)
