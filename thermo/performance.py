"""Engine performance metrics and conservation residuals (SPEC 4.6 and 6).

Units: forces [N], powers [kW], specific energy [kJ/kg]. Metrics that are undefined
at the given condition (such as propulsive efficiency at V0 = 0) are returned as
None and never computed by dividing by zero.
"""

import math
from dataclasses import dataclass, fields

from thermo.constants import G_PER_KG, J_PER_KJ, N_PER_KN, SECONDS_PER_HOUR, W_PER_KW


@dataclass(frozen=True)
class Performance:
    """Whole-engine performance.

    Fields:
        thrust: net thrust [N].
        specific_thrust: thrust per unit air flow [N*s/kg].
        m_dot_f: fuel flow [kg/s].
        tsfc_kg_per_N_h: thrust-specific fuel consumption [kg/(N*h)], None if undefined.
        tsfc_g_per_kN_s: thrust-specific fuel consumption [g/(kN*s)], None if undefined.
        compressor_power: [kW].
        turbine_power: turbine shaft power [kW].
        heat_input_rate: fuel energy released [kW].
        delta_KE_rate: kinetic-energy power gain of the flow [kW].
        eta_th: thermal efficiency [-], None if undefined.
        eta_p: propulsive efficiency [-], None if undefined (for example V0 = 0).
        eta_o: overall efficiency [-], None if undefined.
    """

    thrust: float
    specific_thrust: float
    m_dot_f: float
    tsfc_kg_per_N_h: float | None
    tsfc_g_per_kN_s: float | None
    compressor_power: float
    turbine_power: float
    heat_input_rate: float
    delta_KE_rate: float
    eta_th: float | None
    eta_p: float | None
    eta_o: float | None

    @classmethod
    def undefined(cls):
        """Return a Performance for inputs that cannot be computed.

        Inputs: none.
        Output: Performance with NaN rates and None efficiencies.
        Equation: none.
        """
        return cls(
            thrust=math.nan,
            specific_thrust=math.nan,
            m_dot_f=math.nan,
            tsfc_kg_per_N_h=None,
            tsfc_g_per_kN_s=None,
            compressor_power=math.nan,
            turbine_power=math.nan,
            heat_input_rate=math.nan,
            delta_KE_rate=math.nan,
            eta_th=None,
            eta_p=None,
            eta_o=None,
        )


@dataclass(frozen=True)
class BalanceResiduals:
    """Mass and energy conservation residuals; zero means perfectly conserved.

    Fields:
        mass: m_dot_out - (m_dot_a + fuel added) [kg/s].
        mass_relative: mass / m_dot_a [-].
        energy_in: inflow of energy [kW].
        energy_out: outflow of energy, including shaft loss [kW].
        shaft_loss: power lost between turbine and compressor [kW].
        energy: energy_in - energy_out [kW].
        energy_relative: energy / energy_in [-].
        diffuser, compressor, combustor, turbine, nozzle: device energy residuals
            [kJ/kg air].
        combustor_heat: q_in - f*eta_b*LHV [kJ/kg air].
        shaft_power: turbine power - compressor power/eta_m [kW].
    """

    mass: float
    mass_relative: float
    energy_in: float
    energy_out: float
    shaft_loss: float
    energy: float
    energy_relative: float
    diffuser: float
    compressor: float
    combustor: float
    combustor_heat: float
    turbine: float
    nozzle: float
    shaft_power: float

    @classmethod
    def undefined(cls):
        """Return residuals for inputs that cannot be computed.

        Inputs: none.
        Output: BalanceResiduals with every field NaN.
        Equation: none.
        """
        return cls(**{field.name: math.nan for field in fields(cls)})


def compute_performance(m_dot_a, mass_ratio, f, V0, V6, eta_b, LHV, w_c, w_t):
    """Compute thrust, fuel consumption, powers and efficiencies.

    Inputs:
        m_dot_a: air mass flow [kg/s].
        mass_ratio: exit mass flow per unit air flow, (1 + f) or 1 [-].
        f: fuel-air ratio [-].
        V0, V6: flight and jet velocities [m/s].
        eta_b: combustion efficiency [-].
        LHV: fuel lower heating value [kJ/kg].
        w_c, w_t: compressor and turbine work [kJ/kg air].
    Output:
        Performance.
    Equations:
        F = m_dot_a*[mass_ratio*V6 - V0]
        m_dot_f = f*m_dot_a; TSFC = m_dot_f/F
        Q_in = m_dot_f*eta_b*LHV
        dKE = 0.5*[m_dot_exit*V6^2 - m_dot_a*V0^2]/1000 (kW)
        eta_th = dKE/(m_dot_f*LHV)
        eta_p = F*V0/dKE
        eta_o = F*V0/(m_dot_f*LHV)
    """
    thrust = m_dot_a * (mass_ratio * V6 - V0)  # F = m_dot_a*[(1 + f)*V6 - V0]
    specific_thrust = thrust / m_dot_a  # F/m_dot_a
    m_dot_f = f * m_dot_a  # m_dot_f = f*m_dot_a
    fuel_power = m_dot_f * LHV  # m_dot_f*LHV [kW]
    propulsive_power = thrust * V0 / W_PER_KW  # F*V0 [W] to [kW]
    delta_KE_rate = (
        0.5 * (m_dot_a * mass_ratio * V6**2 - m_dot_a * V0**2) / W_PER_KW
    )  # dKE = 0.5*[(m_dot_a + m_dot_f)*V6^2 - m_dot_a*V0^2], [W] to [kW]

    tsfc_kg_per_N_h = None
    tsfc_g_per_kN_s = None
    if thrust > 0.0 and m_dot_f > 0.0:
        tsfc_si = m_dot_f / thrust  # TSFC = m_dot_f/F [kg/(N*s)]
        tsfc_kg_per_N_h = tsfc_si * SECONDS_PER_HOUR  # [kg/(N*s)] to [kg/(N*h)]
        tsfc_g_per_kN_s = tsfc_si * G_PER_KG * N_PER_KN  # [kg/(N*s)] to [g/(kN*s)]

    eta_th = delta_KE_rate / fuel_power if fuel_power > 0.0 else None  # eta_th = dKE/(m_dot_f*LHV)
    eta_p = propulsive_power / delta_KE_rate if V0 > 0.0 and delta_KE_rate > 0.0 else None  # eta_p = F*V0/dKE
    eta_o = propulsive_power / fuel_power if fuel_power > 0.0 else None  # eta_o = F*V0/(m_dot_f*LHV)

    return Performance(
        thrust=thrust,
        specific_thrust=specific_thrust,
        m_dot_f=m_dot_f,
        tsfc_kg_per_N_h=tsfc_kg_per_N_h,
        tsfc_g_per_kN_s=tsfc_g_per_kN_s,
        compressor_power=m_dot_a * w_c,  # W_c = m_dot_a*w_c [kW]
        turbine_power=m_dot_a * w_t,  # W_t = m_dot_a*w_t [kW]
        heat_input_rate=m_dot_f * eta_b * LHV,  # Q_in = m_dot_f*eta_b*LHV [kW]
        delta_KE_rate=delta_KE_rate,
        eta_th=eta_th,
        eta_p=eta_p,
        eta_o=eta_o,
    )


def compute_balances(
    stations, m_dot_f, f, w_c, w_t, q_in, eta_b, eta_m, LHV, include_fuel_mass, gas_cold, gas_hot
):
    """Compute mass and energy residuals from the final station states.

    The whole-engine balance adds the shaft loss m_dot_a*w_c*(1/eta_m - 1) to the
    outflow side (approved correction to SPEC 6.2): this energy leaves the control
    volume as bearing friction, so without it the balance closes only at eta_m = 1.

    Inputs:
        stations: dict of Station keyed "0", "2", "3", "4", "5", "6".
        m_dot_f: fuel flow [kg/s].
        f: fuel-air ratio [-].
        w_c, w_t, q_in: compressor work, turbine work, heat added [kJ/kg air].
        eta_b, eta_m: combustion and mechanical efficiencies [-].
        LHV: fuel lower heating value [kJ/kg].
        include_fuel_mass: whether fuel adds to the exit mass flow.
        gas_cold, gas_hot: GasProperties of the two engine sections.
    Output:
        BalanceResiduals.
    Equations:
        Mass: m_dot_out - (m_dot_a + m_dot_f) = 0.
        Energy: m_dot_a*(cp_c*T0 + V0^2/2000) + m_dot_f*eta_b*LHV
                = m_dot_out*(cp_h*T6 + V6^2/2000) + W_loss.
        Devices: inlet enthalpy + work or heat = outlet enthalpy.
        Shaft: W_t = W_c/eta_m.
    """
    s0, s2, s3, s4, s5, s6 = (stations[key] for key in ("0", "2", "3", "4", "5", "6"))
    m_dot_a = s0.m_dot
    mass_ratio = s6.m_dot / m_dot_a  # m_dot_out/m_dot_a
    cp_c = gas_cold.cp
    cp_h = gas_hot.cp
    inlet_kinetic = s0.V**2 / (2.0 * J_PER_KJ)  # V0^2/2000 [kJ/kg]
    exit_kinetic = s6.V**2 / (2.0 * J_PER_KJ)  # V6^2/2000 [kJ/kg]

    fuel_added = m_dot_f if include_fuel_mass else 0.0  # fuel mass entering the flow
    mass = s6.m_dot - (m_dot_a + fuel_added)  # m_dot_out - (m_dot_a + m_dot_f)

    shaft_loss = m_dot_a * w_c * (1.0 / eta_m - 1.0)  # W_loss = m_dot_a*w_c*(1/eta_m - 1)
    energy_in = m_dot_a * (cp_c * s0.T + inlet_kinetic) + m_dot_f * eta_b * LHV  # inflow [kW]
    energy_out = s6.m_dot * (cp_h * s6.T + exit_kinetic) + shaft_loss  # outflow [kW]
    energy = energy_in - energy_out  # whole-engine residual [kW]

    return BalanceResiduals(
        mass=mass,
        mass_relative=mass / m_dot_a,
        energy_in=energy_in,
        energy_out=energy_out,
        shaft_loss=shaft_loss,
        energy=energy,
        energy_relative=energy / energy_in,
        diffuser=cp_c * s0.T + inlet_kinetic - cp_c * s2.T,  # h0 + V0^2/2000 - h2
        compressor=cp_c * s2.T + w_c - cp_c * s3.T,  # h2 + w_c - h3
        combustor=cp_c * s3.T + q_in - mass_ratio * cp_h * s4.T,  # h3 + q_in - (1 + f)*h4
        combustor_heat=q_in - f * eta_b * LHV,  # q_in - f*eta_b*LHV
        turbine=mass_ratio * cp_h * (s4.T - s5.T) - w_t,  # (1 + f)*(h4 - h5) - w_t
        nozzle=cp_h * s5.T - (cp_h * s6.T + exit_kinetic),  # h5 - (h6 + V6^2/2000)
        shaft_power=m_dot_a * (w_t - w_c / eta_m),  # W_t - W_c/eta_m
    )
