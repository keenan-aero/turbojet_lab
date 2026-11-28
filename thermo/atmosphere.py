"""International Standard Atmosphere used for ambient conditions (SPEC 4.3).

Assumption 12: ambient conditions come from the ISA. A hot/cold-day offset is
applied to temperature only; pressure always follows the standard profile.
"""

import math

from thermo.constants import (
    ISA_LAPSE_RATE,
    ISA_P_SEA_LEVEL,
    ISA_P_TROPOPAUSE,
    ISA_PRESSURE_EXPONENT,
    ISA_RHO_SEA_LEVEL,
    ISA_SCALE_HEIGHT,
    ISA_T_SEA_LEVEL,
    ISA_T_STRATOSPHERE,
    ISA_TROPOPAUSE_ALTITUDE,
    R_AIR,
)


def isa_temperature(altitude):
    """Return the standard-day ambient temperature.

    Inputs:
        altitude: geometric altitude [m].
    Output:
        Temperature [K].
    Equations:
        Troposphere: T = 288.15 - 0.0065*h.
        Lower stratosphere: T = 216.65.
    """
    if altitude <= ISA_TROPOPAUSE_ALTITUDE:
        return ISA_T_SEA_LEVEL - ISA_LAPSE_RATE * altitude  # T = 288.15 - 0.0065*h
    return ISA_T_STRATOSPHERE  # T = 216.65 K


def isa_pressure(altitude):
    """Return the standard ambient pressure.

    Inputs:
        altitude: geometric altitude [m].
    Output:
        Pressure [kPa].
    Equations:
        Troposphere: P = 101.325*(T/288.15)^5.2559.
        Lower stratosphere: P = 22.632*exp(-(h - 11000)/6341.6).
    """
    if altitude <= ISA_TROPOPAUSE_ALTITUDE:
        temperature_ratio = isa_temperature(altitude) / ISA_T_SEA_LEVEL  # T/288.15
        return ISA_P_SEA_LEVEL * temperature_ratio**ISA_PRESSURE_EXPONENT  # P = 101.325*(T/288.15)^5.2559
    return ISA_P_TROPOPAUSE * math.exp(
        -(altitude - ISA_TROPOPAUSE_ALTITUDE) / ISA_SCALE_HEIGHT
    )  # P = 22.632*exp(-(h - 11000)/6341.6)


def altitude_for_pressure(P0):
    """Return the ISA altitude at which the standard pressure equals P0 (inverse of isa_pressure).

    Used to set up cases specified by ambient pressure, such as textbook examples.
    Pressures above sea level give negative altitudes from the troposphere formula.

    Inputs:
        P0: ambient pressure [kPa].
    Output:
        Geometric altitude [m], or NaN if P0 <= 0.
    Equations:
        Troposphere (P0 >= P(11 km)): T = 288.15*(P0/101.325)^(1/5.2559); h = (288.15 - T)/0.0065.
        Lower stratosphere: h = 11000 - 6341.6*ln(P0/22.632).
    """
    if P0 <= 0.0:
        return math.nan
    if P0 >= isa_pressure(ISA_TROPOPAUSE_ALTITUDE):
        T = ISA_T_SEA_LEVEL * (P0 / ISA_P_SEA_LEVEL) ** (1.0 / ISA_PRESSURE_EXPONENT)  # T = T_SL*(P/P_SL)^(1/n)
        return (ISA_T_SEA_LEVEL - T) / ISA_LAPSE_RATE  # h = (T_SL - T)/L
    return ISA_TROPOPAUSE_ALTITUDE - ISA_SCALE_HEIGHT * math.log(P0 / ISA_P_TROPOPAUSE)  # h = 11000 - H*ln(P/P_11)


def ambient_conditions(altitude, delta_T_amb=0.0):
    """Return freestream static temperature and pressure (station 0).

    Inputs:
        altitude: geometric altitude [m].
        delta_T_amb: hot/cold-day temperature offset [K].
    Outputs:
        (T0 [K], P0 [kPa]).
    Equations:
        T0 = T_ISA(h) + dT_amb; P0 = P_ISA(h), unaffected by the offset.
    """
    T0 = isa_temperature(altitude) + delta_T_amb  # T0 = T_ISA + dT_amb
    P0 = isa_pressure(altitude)  # P0 = P_ISA; the offset applies to temperature only
    return T0, P0


def density_scaled_mass_flow(m_dot_sea_level, T0, P0):
    """Scale a sea-level air mass flow by the local ambient density.

    Optional model extension (approved addition to SPEC 6.8). With a fixed mass
    flow input the cycle depends on pressure only through ratios, so thrust does
    not fall with altitude. Scaling by density represents an engine that ingests
    a fixed volume flow.

    Inputs:
        m_dot_sea_level: air mass flow at standard sea-level density [kg/s].
        T0: ambient temperature [K].
        P0: ambient pressure [kPa].
    Output:
        Actual air mass flow [kg/s].
    Equations:
        rho0 = P0/(R*T0); m_dot = m_dot_SL*(rho0/rho_SL).
    """
    rho0 = P0 / (R_AIR * T0)  # rho0 = P0/(R*T0), [kPa]/([kJ/(kg*K)]*[K]) = [kg/m^3]
    return m_dot_sea_level * rho0 / ISA_RHO_SEA_LEVEL  # m_dot = m_dot_SL*(rho0/rho_SL)
