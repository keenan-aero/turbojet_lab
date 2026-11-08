"""Steady-flow device models: diffuser, compressor, combustor, turbine, nozzle (SPEC 4.5).

Assumptions: SSSF operation of every device; ideal gases; kinetic energy only at
the engine inlet and nozzle exit; negligible potential energy; every device except
the combustor is adiabatic.

Units: T [K], P [kPa], specific energy [kJ/kg], V [m/s]. V^2/2 is divided by
J_PER_KJ wherever it is added to a specific enthalpy in kJ/kg.
"""

import math
from dataclasses import dataclass

from thermo.constants import J_PER_KJ
from thermo.gas import isentropic_pressure_ratio, isentropic_temperature_ratio


@dataclass(frozen=True)
class DiffuserOutlet:
    """Diffuser exit state: T2 [K], ideal-comparison T2s [K], P2 [kPa]."""

    T2: float
    T2s: float
    P2: float


@dataclass(frozen=True)
class CompressorOutlet:
    """Compressor exit state: T3 [K], T3s [K], P3 [kPa], work w_c [kJ/kg air]."""

    T3: float
    T3s: float
    P3: float
    w_c: float


@dataclass(frozen=True)
class CombustorOutlet:
    """Combustor exit state.

    Fields:
        T4 [K], P4 [kPa].
        f: fuel-air ratio [-].
        mass_ratio: hot-section mass flow per unit air flow [-]. Equals 1 + f with
            fuel mass included and exactly 1 without it.
        q_in: heat added [kJ/kg air].
    """

    T4: float
    P4: float
    f: float
    mass_ratio: float
    q_in: float


@dataclass(frozen=True)
class TurbineOutlet:
    """Turbine exit state: T5 [K], T5s [K], P5 [kPa], shaft work w_t [kJ/kg air]."""

    T5: float
    T5s: float
    P5: float
    w_t: float


@dataclass(frozen=True)
class NozzleOutlet:
    """Nozzle exit state: T6 [K], T6s [K], P6 [kPa], V6 [m/s], expands [bool].

    expands is False when P5 <= P0, in which case there is no expansion and V6 = 0.
    """

    T6: float
    T6s: float
    P6: float
    V6: float
    expands: bool


def diffuser(T0, P0, V0, eta_d, gas):
    """Decelerate the freestream to negligible velocity (station 0 to 2).

    Inputs:
        T0: ambient temperature [K].
        P0: ambient pressure [kPa].
        V0: flight speed [m/s].
        eta_d: diffuser isentropic efficiency [-].
        gas: cold-section GasProperties.
    Output:
        DiffuserOutlet with T2 [K], T2s [K], P2 [kPa].
    Equations:
        T2 = T0 + V0^2/(2*cp*1000)
        T2s = T0 + eta_d*(T2 - T0)
        P2 = P0*(T2s/T0)^(k/(k-1))
    """
    T2 = T0 + V0**2 / (2.0 * gas.cp * J_PER_KJ)  # T2 = T0 + V0^2/(2*cp*1000)
    T2s = T0 + eta_d * (T2 - T0)  # T2s = T0 + eta_d*(T2 - T0)
    P2 = P0 * isentropic_pressure_ratio(T2s / T0, gas)  # P2 = P0*(T2s/T0)^(k/(k-1))
    return DiffuserOutlet(T2=T2, T2s=T2s, P2=P2)


def compressor(T2, P2, r_p, eta_c, gas):
    """Compress the air to the set pressure ratio (station 2 to 3).

    Inputs:
        T2: compressor inlet temperature [K].
        P2: compressor inlet pressure [kPa].
        r_p: compressor pressure ratio [-].
        eta_c: compressor isentropic efficiency [-].
        gas: cold-section GasProperties.
    Output:
        CompressorOutlet with T3 [K], T3s [K], P3 [kPa], w_c [kJ/kg air].
    Equations:
        P3 = r_p*P2
        T3s = T2*r_p^((k-1)/k)
        T3 = T2 + (T3s - T2)/eta_c
        w_c = cp*(T3 - T2)
    """
    P3 = r_p * P2  # P3 = r_p*P2
    T3s = T2 * isentropic_temperature_ratio(r_p, gas)  # T3s = T2*r_p^((k-1)/k)
    T3 = T2 + (T3s - T2) / eta_c  # T3 = T2 + (T3s - T2)/eta_c
    w_c = gas.cp * (T3 - T2)  # w_c = cp_c*(T3 - T2)
    return CompressorOutlet(T3=T3, T3s=T3s, P3=P3, w_c=w_c)


def combustor(T3, P3, T4, eta_b, dp_b_frac, LHV, gas_cold, gas_hot, include_fuel_mass):
    """Add fuel energy to reach the set turbine inlet temperature (station 3 to 4).

    With fuel mass excluded, the two-gas form of f is the one that closes the
    energy balance; for cold air it reduces to the spec's cp*(T4 - T3)/(eta_b*LHV).

    Inputs:
        T3: combustor inlet temperature [K].
        P3: combustor inlet pressure [kPa].
        T4: turbine inlet temperature [K].
        eta_b: combustion efficiency [-].
        dp_b_frac: total-pressure loss as a fraction of P3 [-].
        LHV: fuel lower heating value [kJ/kg].
        gas_cold, gas_hot: GasProperties upstream and downstream of the combustor.
        include_fuel_mass: whether fuel adds to the hot-section mass flow.
    Output:
        CombustorOutlet with T4 [K], P4 [kPa], f [-], mass_ratio [-], q_in [kJ/kg air].
    Equations:
        P4 = P3*(1 - dP_b/P3)
        With fuel mass: f = (cp_h*T4 - cp_c*T3)/(eta_b*LHV - cp_h*T4)
        Without fuel mass: f = (cp_h*T4 - cp_c*T3)/(eta_b*LHV)
        q_in = cp_h*T4*(mass_ratio) - cp_c*T3
    """
    P4 = P3 * (1.0 - dp_b_frac)  # P4 = P3*(1 - dP_b/P3)
    enthalpy_rise = gas_hot.cp * T4 - gas_cold.cp * T3  # cp_h*T4 - cp_c*T3
    if include_fuel_mass:
        f = enthalpy_rise / (eta_b * LHV - gas_hot.cp * T4)  # f = (cp_h*T4 - cp_c*T3)/(eta_b*LHV - cp_h*T4)
        mass_ratio = 1.0 + f  # (m_dot_a + m_dot_f)/m_dot_a = 1 + f
    else:
        f = enthalpy_rise / (eta_b * LHV)  # f = (cp_h*T4 - cp_c*T3)/(eta_b*LHV)
        mass_ratio = 1.0  # turbine and nozzle mass flow equals m_dot_a
    q_in = gas_hot.cp * T4 * mass_ratio - gas_cold.cp * T3  # q_in = cp_h*T4*(1 + f) - cp_c*T3
    return CombustorOutlet(T4=T4, P4=P4, f=f, mass_ratio=mass_ratio, q_in=q_in)


def turbine(T4, P4, w_c, mass_ratio, eta_t, eta_m, gas):
    """Extract exactly the shaft work that drives the compressor (station 4 to 5).

    Inputs:
        T4: turbine inlet temperature [K].
        P4: turbine inlet pressure [kPa].
        w_c: compressor work [kJ/kg air].
        mass_ratio: hot-section mass flow per unit air flow [-].
        eta_t: turbine isentropic efficiency [-].
        eta_m: mechanical efficiency of the shaft [-].
        gas: hot-section GasProperties.
    Output:
        TurbineOutlet with T5 [K], T5s [K], P5 [kPa], w_t [kJ/kg air].
        P5 is 0, the limit of the expansion formula, when T5s <= 0.
    Equations:
        T5 = T4 - w_c/(mass_ratio*cp_h*eta_m)
        T5s = T4 - (T4 - T5)/eta_t
        P5 = P4*(T5s/T4)^(k_h/(k_h - 1))
        w_t = mass_ratio*cp_h*(T4 - T5)
    """
    T5 = T4 - w_c / (mass_ratio * gas.cp * eta_m)  # T5 = T4 - w_c/((1 + f)*cp_h*eta_m)
    T5s = T4 - (T4 - T5) / eta_t  # T5s = T4 - (T4 - T5)/eta_t
    if T5s > 0.0:
        P5 = P4 * isentropic_pressure_ratio(T5s / T4, gas)  # P5 = P4*(T5s/T4)^(k_h/(k_h - 1))
    else:
        P5 = 0.0  # limit of the expansion formula as T5s -> 0; flagged by P5 <= P0
    w_t = mass_ratio * gas.cp * (T4 - T5)  # w_t = (1 + f)*cp_h*(T4 - T5)
    return TurbineOutlet(T5=T5, T5s=T5s, P5=P5, w_t=w_t)


def nozzle(T5, P5, P0, eta_n, gas):
    """Expand the gas fully to ambient pressure (station 5 to 6).

    Assumption 10: the nozzle is ideally expanded, so there is no pressure thrust.

    Inputs:
        T5: nozzle inlet temperature [K].
        P5: nozzle inlet pressure [kPa].
        P0: ambient pressure [kPa].
        eta_n: nozzle efficiency [-].
        gas: hot-section GasProperties.
    Output:
        NozzleOutlet with T6 [K], T6s [K], P6 [kPa], V6 [m/s], expands [bool].
        When P5 <= P0 there is no expansion: T6 = T6s = T5 and V6 = 0.
    Equations:
        T6s = T5*(P0/P5)^((k_h - 1)/k_h)
        T6 = T5 - eta_n*(T5 - T6s)
        V6 = sqrt(2*cp_h*1000*(T5 - T6))
        P6 = P0
    """
    if P5 <= P0 or T5 <= 0.0:
        return NozzleOutlet(T6=T5, T6s=T5, P6=P0, V6=0.0, expands=False)  # no pressure ratio, no jet
    T6s = T5 * isentropic_temperature_ratio(P0 / P5, gas)  # T6s = T5*(P0/P5)^((k_h - 1)/k_h)
    T6 = T5 - eta_n * (T5 - T6s)  # T6 = T5 - eta_n*(T5 - T6s)
    V6 = math.sqrt(2.0 * gas.cp * J_PER_KJ * (T5 - T6))  # V6 = sqrt(2*cp_h*1000*(T5 - T6))
    return NozzleOutlet(T6=T6, T6s=T6s, P6=P0, V6=V6, expands=True)
