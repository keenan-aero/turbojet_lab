"""Combustor Lab model: a sourced zone model tied exactly to the cycle (SPEC 16.2.1 and 16.7).

Pure functions, no Streamlit. The lab's input is the fuel flow (SPEC 16.7 item 1):
T4 comes from the closed-form inverse of the cycle's combustor energy balance, and
run_cycle is then called with that T4 and the lab's combustion efficiency, so the
cycle computes exactly the lab's fuel-air ratio. A drop in combustion efficiency
therefore lowers T4 and the thrust.

Inside the combustor (labeled approximate in the app):
    - The air is split between the primary zone (swirler and primary holes), the
      intermediate zone (intermediate and wall-cooling holes) and the dilution zone
      (realworld/combustor_zones.py, sourced defaults).
    - The fuel all enters the primary zone, so each zone's equivalence ratio follows
      from the overall fuel-air ratio and the air admitted so far:
      phi_zone = f/(X*f_st), X the share of the air admitted so far.
    - Local gas temperatures are equilibrium flame temperatures of the mixture
      admitted so far (NASA data; they include dissociation). The cycle's constant
      cp makes its own T4 differ from the equilibrium temperature of the fully mixed
      gas by delta = T4 - T_eq (SPEC 16.7 item 3). Downstream of the primary zone the
      temperatures are blended toward T4 in proportion to the air admitted, so the
      gas leaving the dilution zone is exactly the cycle's T4; delta is reported.
    - The whole pressure loss is taken across the liner wall, so the air outside the
      liner is at P3, the gas inside at P4 = P3*(1 - dP/P3), and the difference drives
      the air through the holes at the ideal orifice speed V = sqrt(2*dP/rho3).
    - Primary-zone equivalence ratio below the lean band: efficiency falls (sourced
      end points, illustrative shape); at 0.35 the flame blows out and there is no
      steady operating point, so no cycle numbers are given.
"""

import math
from dataclasses import dataclass, replace

from realworld import combustor_zones as cz
from thermo import run_cycle
from thermo.checks import EngineWarning, SEVERITY_CAUTION, SEVERITY_CRITICAL, SEVERITY_INFO
from thermo.components import combustor
from thermo.constants import F_STOICHIOMETRIC, INPUT_RANGES
from thermo.dynamics import commanded_T4, quasi_steady_inputs
from thermo.gas import gas_properties

PROFILE_POINTS = 61  # points along the combustor for the temperature and pressure profiles
T4_MAX = INPUT_RANGES["T4"][1]  # K, top of the cycle's modeled T4 range (fuel slider limit)
RICH_SWEEP_MARGIN = 150.0  # K above the blade limit where "Go rich" stops (shows the overtemperature)
LEAN_SWEEP_END = 0.30  # primary-zone equivalence ratio where "Go lean" stops (past blowout at 0.35)
TRANSITION_FRAMES = 12  # model keyframes between two settings
SWEEP_FRAMES = 40  # model keyframes in a quick lean or rich sweep
FLAME_LEAN_BASE = 0.55  # ILLUSTRATIVE: a lean flame fills 55 % of the primary zone, growing to 100 % at phi = 1
KPA_TO_PA = 1000.0  # Pa per kPa
FLAMEOUT_EFFICIENCY = 1e-6  # efficiency factor below one part per million counts as a flameout (rounding at 0.35)


@dataclass(frozen=True)
class LabSettings:
    """The lab's controls.

    Fields:
        design: EngineInputs giving the flight condition, r_p, efficiencies, gas model,
            LHV, fuel-mass flag and blade limit (its T4, m_dot_a and dp_b_frac are replaced).
        m_dot_a: air mass flow [kg/s].
        m_dot_f: fuel mass flow [kg/s] (the lab's input).
        primary: share of the air entering the primary zone [-].
        intermediate: share entering through the intermediate and cooling holes [-].
        loss: combustor total-pressure loss dP/P3 [-].
    The dilution share is 1 - primary - intermediate.
    """

    design: object
    m_dot_a: float
    m_dot_f: float
    primary: float = cz.PRIMARY_DEFAULT
    intermediate: float = cz.INTERMEDIATE_DEFAULT
    loss: float = cz.LOSS_DEFAULT

    @property
    def dilution(self):
        """Share of the air entering through the dilution holes [-]."""
        return 1.0 - self.primary - self.intermediate


@dataclass(frozen=True)
class LabState:
    """Everything the lab shows for one setting (temperatures K, pressures kPa, flows kg/s).

    Profiles are tuples over x, the position along the liner (0 = dome, 1 = exit).
    T4 and result are None after a flameout; thrust and tsfc are None after a flameout and
    whenever the cycle has no valid value (for example deep in the lean band).
    """

    settings: LabSettings
    T3: float
    P3: float
    P4: float
    rho3: float  # kg/m^3, air density at the combustor inlet
    f: float  # overall fuel-air ratio
    phi_overall: float
    phi_primary: float
    phi_intermediate: float  # equivalence ratio once the intermediate air is in
    efficiency_factor: float  # combustion efficiency as a fraction of design
    eta_b: float  # combustion efficiency used in the cycle
    flameout: bool
    T4: float
    result: object
    thrust: float  # N
    tsfc: float  # g/(kN s)
    x: tuple
    air_admitted: tuple  # share of the air inside the liner at x
    T_profile: tuple
    T_primary: float  # equilibrium temperature of the primary zone
    T_primary_constant_cp: float  # what the cycle's constant-cp balance would give there
    T_intermediate: float  # temperature once the intermediate air has mixed in
    T_peak: float
    x_peak: float
    T_eq_exit: float  # equilibrium temperature of the fully mixed exit gas
    delta: float  # T4 - T_eq_exit, the cycle's constant-cp offset
    T_exit_energy: float  # exit temperature from the zone-by-zone energy sum (equals T4)
    heat_by_zone: tuple  # kW released in the primary, intermediate and dilution zones
    jet_speed: float  # m/s, ideal speed of the air jets through the liner holes
    flame_end: float  # x where the visible flame ends
    flags: tuple  # EngineWarning records, most severe first
    table_clamped: bool


def _finite(value):
    """Return a number, or None when the cycle has no valid value (NaN or infinity)."""
    return value if value is not None and math.isfinite(value) else None


# --- The energy balance and its inverse -------------------------------------------------------


def t4_from_fuel(f, eta_b, T3, LHV, gas_cold, gas_hot, include_fuel_mass):
    """Return T4 [K] for a fuel-air ratio: the closed-form inverse of the cycle's combustor balance.

    Equations (thermo.components.combustor solved for T4):
        with fuel mass:    T4 = (f*eta_b*LHV + cp_c*T3)/((1 + f)*cp_h)
        without fuel mass: T4 = (f*eta_b*LHV + cp_c*T3)/cp_h
    """
    mass_ratio = 1.0 + f if include_fuel_mass else 1.0
    return (f * eta_b * LHV + gas_cold.cp * T3) / (mass_ratio * gas_hot.cp)  # T4 = (f*eta_b*LHV + cp_c*T3)/((1+f)*cp_h)


def fuel_for_t4(settings, T4, eta_b=None):
    """Return the fuel flow [kg/s] that reaches T4 at the lab's air flow, from thermo.components.combustor."""
    design = settings.design
    cold, hot = gas_properties(design.gas_model)
    T3, P3 = inlet_state(settings)
    eta = design.eta_b if eta_b is None else eta_b
    outlet = combustor(T3, P3, T4, eta, settings.loss, design.LHV, cold, hot, design.include_fuel_mass)
    return outlet.f * settings.m_dot_a


def _cycle_inputs(settings):
    """EngineInputs at the lab's air flow and pressure loss (air flow not scaled with density)."""
    return replace(settings.design, m_dot_a=settings.m_dot_a, dp_b_frac=settings.loss,
                   scale_mass_flow_with_density=False)


def inlet_state(settings):
    """Return the combustor inlet temperature T3 [K] and pressure P3 [kPa] (they do not depend on T4)."""
    stations = run_cycle(_cycle_inputs(settings)).stations
    return stations["3"].T, stations["3"].P


# --- The zone model ---------------------------------------------------------------------------


def air_admitted(x, settings):
    """Return the share of the combustor air inside the liner at position x [-].

    The primary zone is treated as well stirred (its swirler and primary-hole air are
    mixed by the recirculation); the intermediate and dilution air enter linearly over
    their spans of the drawing (realworld/combustor_zones.py, illustrative positions).
    """
    p, i = settings.primary, settings.intermediate
    start, end = cz.INTERMEDIATE_SPAN
    if x <= start:
        return p
    if x <= end:
        return p + i * (x - start) / (end - start)
    start, end = cz.DILUTION_SPAN
    if x <= start:
        return p + i
    if x <= end:
        return p + i + settings.dilution * (x - start) / (end - start)
    return 1.0


def _zone_heat(settings, eta_b):
    """Heat released in the primary, intermediate and dilution zones [kW].

    Each zone burns the fuel its air can take up to stoichiometric (f_st = 0.068, the
    cycle's value); the three add up to m_dot_f*eta_b*LHV for any split.
    """
    m_a, m_f, LHV = settings.m_dot_a, settings.m_dot_f, settings.design.LHV
    shares = (settings.primary, settings.primary + settings.intermediate, 1.0)
    burned_before = 0.0
    heat = []
    for cumulative in shares:
        can_burn = min(m_f, F_STOICHIOMETRIC * cumulative * m_a) if cumulative < 1.0 else m_f
        heat.append((can_burn - burned_before) * eta_b * LHV)  # kW = kg/s * kJ/kg
        burned_before = can_burn
    return tuple(heat)


def _flags(settings, phi_p, phi_i, factor, flameout, result, clamped):
    """The lab's warnings: lean, blowout, rich and smoke, plus the cycle's own (most severe first)."""
    flags = []
    if flameout:
        flags.append(EngineWarning(
            SEVERITY_CRITICAL,
            f"Flameout (lean blowout): the primary-zone equivalence ratio {phi_p:.2f} is at or below the lean "
            f"limit {cz.LEAN_BLOWOUT:.2f}. The flame goes out, no heat is released, and the engine cannot run.",
            "4", "lab_flameout"))
    elif phi_p < cz.LEAN_UNSTABLE:
        flags.append(EngineWarning(
            SEVERITY_CAUTION,
            f"Near lean blowout: the primary-zone equivalence ratio {phi_p:.2f} is inside the lean band "
            f"({cz.LEAN_BLOWOUT:.2f}-{cz.LEAN_UNSTABLE:.2f}). Combustion efficiency is {factor:.0%} of its design "
            "value (illustrative falloff), so T4 and the thrust drop.", "4", "lab_lean"))
    if phi_i >= 1.0:
        flags.append(EngineWarning(
            SEVERITY_CRITICAL,
            f"Smoke: the gas is still rich (equivalence ratio {phi_i:.2f}) after the intermediate air. Fuel cannot "
            "finish burning before the dilution zone, so soot and unburned fuel leave the combustor.",
            "4", "lab_smoke"))
    elif phi_p > 1.0:
        flags.append(EngineWarning(
            SEVERITY_CAUTION,
            f"Rich primary zone (equivalence ratio {phi_p:.2f}): not all the fuel can burn there, so carbon "
            "monoxide and soot form and must burn out in the intermediate zone. Rich-burn combustors do this on "
            "purpose at high power; a richer zone makes more soot.", "4", "lab_rich"))
    if result is not None:
        flags.extend(w for w in result.warnings
                     if not (w.code == "input_out_of_range" and w.message.startswith("eta_b")))
    if clamped:
        flags.append(EngineWarning(
            SEVERITY_INFO, "Part of this mixture lies outside the flame-temperature table; the nearest table "
                           "values are shown.", None, "lab_table_edge"))
    order = {SEVERITY_CRITICAL: 0, SEVERITY_CAUTION: 1, SEVERITY_INFO: 2}
    return tuple(sorted(flags, key=lambda w: order.get(w.severity, 3)))


def evaluate(settings):
    """Return the LabState for one setting of the controls."""
    design = settings.design
    cold, hot = gas_properties(design.gas_model)
    T3, P3 = inlet_state(settings)
    P4 = P3 * (1.0 - settings.loss)  # P4 = P3*(1 - dP/P3)
    rho3 = P3 / (cold.R * T3)  # kg/m^3 = kPa/(kJ/(kg K) * K)
    f = settings.m_dot_f / settings.m_dot_a  # f = m_dot_f/m_dot_a
    phi_o = f / F_STOICHIOMETRIC
    phi_p = phi_o / settings.primary
    phi_i = phi_o / (settings.primary + settings.intermediate)
    factor = cz.efficiency_factor(phi_p) if settings.m_dot_f > 0.0 else 0.0
    flameout = factor < FLAMEOUT_EFFICIENCY
    eta_b = design.eta_b * factor
    jet_speed = math.sqrt(2.0 * (P3 - P4) * KPA_TO_PA / rho3)  # V = sqrt(2*dP/rho)
    x = tuple(i / (PROFILE_POINTS - 1) for i in range(PROFILE_POINTS))
    admitted = tuple(air_admitted(position, settings) for position in x)
    if flameout:
        T_profile = tuple(T3 for _ in x)
        flags = _flags(settings, phi_p, phi_i, factor, True, None, False)
        return LabState(
            settings=settings, T3=T3, P3=P3, P4=P4, rho3=rho3, f=f, phi_overall=phi_o, phi_primary=phi_p,
            phi_intermediate=phi_i, efficiency_factor=0.0, eta_b=0.0, flameout=True, T4=None, result=None,
            thrust=None, tsfc=None, x=x, air_admitted=admitted, T_profile=T_profile, T_primary=T3,
            T_primary_constant_cp=T3, T_intermediate=T3, T_peak=T3, x_peak=0.0, T_eq_exit=T3, delta=0.0,
            T_exit_energy=T3, heat_by_zone=(0.0, 0.0, 0.0), jet_speed=jet_speed, flame_end=0.0, flags=flags,
            table_clamped=False)

    T4 = t4_from_fuel(f, eta_b, T3, design.LHV, cold, hot, design.include_fuel_mass)
    result = run_cycle(replace(_cycle_inputs(settings), T4=T4, eta_b=eta_b))
    burned = eta_b * f  # fuel-air ratio of the fuel that burns
    T_eq_exit = cz.flame_temperature(burned, T3, P4)
    delta = T4 - T_eq_exit
    p = settings.primary
    clamped = not cz.in_table(burned / p, T3, P4) or not cz.in_table(burned, T3, P4)

    def gas_temperature(share):
        """Mixed temperature once a share of the air is inside the liner (blended to T4 at the exit)."""
        blend = (share - p) / (1.0 - p) if share > p else 0.0
        return cz.flame_temperature(burned / share, T3, P4) + delta * blend

    T_primary = gas_temperature(p)
    T_profile = []
    for position, share in zip(x, admitted):
        T = gas_temperature(share)
        if position < cz.FLAME_FRONT:  # the spray evaporates and lights (drawing only)
            T = T3 + (T - T3) * position / cz.FLAME_FRONT
        T_profile.append(T)
    T_profile[-1] = T4  # exactly the cycle's T4 (gas_temperature(1) = T_eq_exit + delta = T4)
    peak = max(range(len(T_profile)), key=T_profile.__getitem__)
    f_p = f / p
    mass_ratio_p = 1.0 + f_p if design.include_fuel_mass else 1.0
    T_primary_cp = (f_p * eta_b * design.LHV + cold.cp * T3) / (mass_ratio_p * hot.cp)  # cycle formula, primary air
    heat = _zone_heat(settings, eta_b)
    mass_ratio = 1.0 + f if design.include_fuel_mass else 1.0
    # Zone-by-zone energy sum with the cycle's properties:
    # sum(share_i*m_a*cp_c*T3) + sum(Q_i) = m_a*mass_ratio*cp_h*T_exit
    air_enthalpy = sum((p, settings.intermediate, settings.dilution)) * settings.m_dot_a * cold.cp * T3
    T_exit_energy = (air_enthalpy + sum(heat)) / (settings.m_dot_a * mass_ratio * hot.cp)
    if phi_p <= 1.0:
        flame_end = cz.PRIMARY_END * (FLAME_LEAN_BASE + (1.0 - FLAME_LEAN_BASE) * phi_p)
    else:  # the flame reaches where enough air has entered to burn all the fuel (cumulative phi = 1)
        flame_end = next((position for position, share in zip(x, admitted) if share >= phi_o), 1.0)
    flags = _flags(settings, phi_p, phi_i, factor, False, result, clamped)
    return LabState(
        settings=settings, T3=T3, P3=P3, P4=P4, rho3=rho3, f=f, phi_overall=phi_o, phi_primary=phi_p,
        phi_intermediate=phi_i, efficiency_factor=factor, eta_b=eta_b, flameout=False, T4=T4, result=result,
        thrust=_finite(result.performance.thrust), tsfc=_finite(result.performance.tsfc_g_per_kN_s), x=x,
        air_admitted=admitted,
        T_profile=tuple(T_profile), T_primary=T_primary, T_primary_constant_cp=T_primary_cp,
        T_intermediate=gas_temperature(p + settings.intermediate), T_peak=T_profile[peak], x_peak=x[peak],
        T_eq_exit=T_eq_exit, delta=delta, T_exit_energy=T_exit_energy, heat_by_zone=heat, jet_speed=jet_speed,
        flame_end=flame_end, flags=flags, table_clamped=clamped)


# --- Settings, transitions and sweeps -------------------------------------------------------------


def from_operating_point(design, throttle_percent, primary=cz.PRIMARY_DEFAULT,
                         intermediate=cz.INTERMEDIATE_DEFAULT, loss=cz.LOSS_DEFAULT):
    """Return LabSettings at a Free Play operating point (same air flow and fuel flow as Free Play).

    Free Play's own combustor pressure loss (default 0) does not change its fuel flow,
    so the lab burns the same fuel; its pressure loss (default 5 %) lowers P4 and thrust.
    """
    T4 = commanded_T4(throttle_percent / 100.0, design.T4)
    inputs = quasi_steady_inputs(design, T4)
    result = run_cycle(inputs)
    return LabSettings(design=design, m_dot_a=inputs.m_dot_a, m_dot_f=result.m_dot_f, primary=primary,
                       intermediate=intermediate, loss=loss)


def fuel_limits(settings):
    """Return (0, the fuel flow that gives the top of the modeled T4 range) [kg/s]."""
    return 0.0, fuel_for_t4(settings, T4_MAX)


def interpolate(a, b, t):
    """Settings a fraction t of the way from a to b (same design; altitude is interpolated too)."""
    def mix(u, v):
        return u + (v - u) * t

    design = replace(b.design, altitude=mix(a.design.altitude, b.design.altitude))
    return LabSettings(design=design, m_dot_a=mix(a.m_dot_a, b.m_dot_a), m_dot_f=mix(a.m_dot_f, b.m_dot_f),
                       primary=mix(a.primary, b.primary), intermediate=mix(a.intermediate, b.intermediate),
                       loss=mix(a.loss, b.loss))


def transition(a, b, frames=TRANSITION_FRAMES):
    """Model states from settings a to settings b (every keyframe is a full evaluate())."""
    if frames < 2:
        return [evaluate(b)]
    return [evaluate(interpolate(a, b, k / (frames - 1))) for k in range(frames)]


def lean_target(settings):
    """Settings with the fuel cut until the primary zone is past blowout (phi_p = 0.30)."""
    fuel = LEAN_SWEEP_END * F_STOICHIOMETRIC * settings.primary * settings.m_dot_a
    return replace(settings, m_dot_f=min(fuel, settings.m_dot_f))


def rich_target(settings):
    """Settings with fuel added until T4 is 150 K above the blade limit (or the top of the T4 range)."""
    T4 = min(T4_MAX, settings.design.T_blade_limit + RICH_SWEEP_MARGIN)
    return replace(settings, m_dot_f=max(fuel_for_t4(settings, T4), settings.m_dot_f))


def sweep(settings, target, frames=SWEEP_FRAMES):
    """Model states for a quick sweep of the fuel flow from settings to target."""
    return transition(settings, target, frames)
