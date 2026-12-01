"""Every governing equation, the modeling assumptions and the clarifications (SPEC 8.7).

Shared by the Theory & Assumptions page (ui/pages/theory.py) and the Engineer part
pages (SPEC 15.3), which show the equations of one component. The equations are
written to match the code exactly; each group names the file and function that
implement them.
"""

from thermo.constants import (
    CP_AIR,
    CP_HOT,
    K_AIR,
    K_HOT,
    R_AIR,
    SPOOL_TAU_DEFAULT,
    T4_IDLE,
)

ASSUMPTIONS = (
    "Steady-state, steady-flow operation of every component (SSSF).",
    "Air and combustion products are ideal gases.",
    f"Default cold-air standard: constant specific heats, cp = {CP_AIR} kJ/(kg K), k = {K_AIR}, R = {R_AIR} kJ/(kg K).",
    f"Optional two-gas model: the hot section (combustor exit through nozzle) uses cp = {CP_HOT} kJ/(kg K), "
    f"k = {K_HOT}.",
    "Kinetic energy is negligible except at the engine inlet (flight speed) and the nozzle exit.",
    "Potential energy changes are negligible.",
    "Every component except the combustor is adiabatic; combustion is heat addition from fuel with lower heating "
    "value LHV and combustion efficiency eta_b.",
    "The combustor has an optional fractional total-pressure loss (default 0).",
    "The turbine exactly drives the compressor, with mechanical efficiency eta_m (default 1).",
    "The nozzle expands the flow fully to ambient pressure (no pressure thrust).",
    "Fuel mass is added to the hot section by default; it is left out to reproduce textbook ideal cycles.",
    "Ambient conditions come from the International Standard Atmosphere.",
)

CLARIFICATIONS = (
    "Entropy uses R_s = cp(k - 1)/k in its pressure term, because the rounded cp, k and R are not exactly consistent; "
    "this makes an isentropic process give exactly zero entropy change. R = 0.287 kJ/(kg K) is used in v = RT/P.",
    "The whole-engine energy balance includes the shaft loss m_dot_a*w_c*(1/eta_m - 1) on the outflow side; at "
    "eta_m = 1 it is the balance exactly as specified.",
    "Optionally the air flow follows ambient density (a sea-level value scaled by rho0/rho_SL), for an engine that "
    "swallows a fixed volume of air.",
)

# (heading, code location, [(LaTeX, meaning), ...])
SECTIONS = (
    (
        "Ambient conditions (station 0)",
        "thermo/atmosphere.py: isa_temperature(), isa_pressure(), ambient_conditions(), density_scaled_mass_flow()",
        [
            (r"T = 288.15 - 0.0065\,h, \qquad P = 101.325\left(\frac{T}{288.15}\right)^{5.2559} \qquad (h \le 11\,000\ \mathrm{m})",
             "Troposphere: temperature falls linearly with altitude h [m]; P in kPa."),
            (r"T = 216.65\ \mathrm{K}, \qquad P = 22.632\,\exp\!\left(-\frac{h - 11\,000}{6341.6}\right) \qquad (11\,000 < h \le 20\,000\ \mathrm{m})",
             "Lower stratosphere: isothermal, pressure decays exponentially."),
            (r"T_0 = T_{ISA}(h) + \Delta T_{amb}, \qquad P_0 = P_{ISA}(h)",
             "A hot or cold day shifts the temperature only."),
            (r"\dot m_a = \dot m_{a,SL}\,\frac{\rho_0}{\rho_{SL}}, \qquad \rho_0 = \frac{P_0}{R\,T_0}",
             "Optional: air flow that follows ambient density."),
        ],
    ),
    (
        "Diffuser (stations 0 -> 2)",
        "thermo/components.py: diffuser()",
        [
            (r"T_2 = T_0 + \frac{V_0^2}{2\,c_{p,c}\cdot 1000}",
             "The ram rise: the flow is brought to rest, so its kinetic energy becomes enthalpy (V^2/2 in J/kg divided by 1000 for kJ/kg)."),
            (r"T_{2s} = T_0 + \eta_d\,(T_2 - T_0), \qquad P_2 = P_0\left(\frac{T_{2s}}{T_0}\right)^{k/(k-1)}",
             "Diffuser losses reduce the ram pressure recovery. At V0 = 0, T2 = T0 and P2 = P0."),
        ],
    ),
    (
        "Compressor (stations 2 -> 3)",
        "thermo/components.py: compressor()",
        [
            (r"P_3 = r_p\,P_2, \qquad T_{3s} = T_2\,r_p^{(k-1)/k}",
             "Isentropic compression to the set pressure ratio."),
            (r"T_3 = T_2 + \frac{T_{3s} - T_2}{\eta_c}, \qquad w_c = c_{p,c}\,(T_3 - T_2)",
             "The real compressor needs more work than the ideal one and delivers hotter air [kJ per kg of air]."),
        ],
    ),
    (
        "Combustor (stations 3 -> 4)",
        "thermo/components.py: combustor()",
        [
            (r"P_4 = P_3\left(1 - \frac{\Delta P_b}{P_3}\right)",
             "Optional fractional pressure loss."),
            (r"\dot m_a c_{p,c} T_3 + \dot m_f\,\eta_b\,LHV = (\dot m_a + \dot m_f)\,c_{p,h} T_4 \;\Rightarrow\; f = \frac{c_{p,h}T_4 - c_{p,c}T_3}{\eta_b\,LHV - c_{p,h}T_4}",
             "Energy balance with the fuel's mass included; f = m_dot_f/m_dot_a."),
            (r"f = \frac{c_{p,h}T_4 - c_{p,c}T_3}{\eta_b\,LHV}",
             "Without fuel mass (textbook ideal cycles): the hot-section flow is m_dot_a."),
            (r"q_{in} = (1+f)\,c_{p,h}T_4 - c_{p,c}T_3 = f\,\eta_b\,LHV",
             "Heat added per kg of air; (1 + f) becomes 1 without fuel mass."),
        ],
    ),
    (
        "Turbine (stations 4 -> 5)",
        "thermo/components.py: turbine()",
        [
            (r"(1+f)\,c_{p,h}\,(T_4 - T_5)\,\eta_m = w_c \;\Rightarrow\; T_5 = T_4 - \frac{w_c}{(1+f)\,c_{p,h}\,\eta_m}",
             "The turbine supplies exactly the compressor work, plus the shaft loss."),
            (r"T_{5s} = T_4 - \frac{T_4 - T_5}{\eta_t}, \qquad P_5 = P_4\left(\frac{T_{5s}}{T_4}\right)^{k_h/(k_h-1)}",
             "A less efficient turbine needs a bigger pressure drop for the same work."),
            (r"w_t = (1+f)\,c_{p,h}\,(T_4 - T_5)",
             "Turbine work per kg of air."),
        ],
    ),
    (
        "Nozzle (stations 5 -> 6)",
        "thermo/components.py: nozzle()",
        [
            (r"T_{6s} = T_5\left(\frac{P_0}{P_5}\right)^{(k_h-1)/k_h}, \qquad T_6 = T_5 - \eta_n\,(T_5 - T_{6s}), \qquad P_6 = P_0",
             "Full expansion to ambient pressure (no pressure thrust)."),
            (r"V_6 = \sqrt{2\,c_{p,h}\cdot 1000\,(T_5 - T_6)}",
             "The enthalpy drop becomes jet kinetic energy (kJ/kg times 1000 for J/kg)."),
            (r"P_5 \le P_0 \;\Rightarrow\; V_6 = 0",
             "No nozzle pressure ratio means no jet: flagged as a physically invalid operating point."),
        ],
    ),
    (
        "Engine performance",
        "thermo/performance.py: compute_performance()",
        [
            (r"F = \dot m_a\left[(1+f)\,V_6 - V_0\right], \qquad \dot m_f = f\,\dot m_a, \qquad TSFC = \frac{\dot m_f}{F}",
             "Net thrust [N], fuel flow [kg/s] and thrust-specific fuel consumption."),
            (r"\dot Q_{in} = \dot m_f\,\eta_b\,LHV, \qquad \Delta\dot{KE} = \tfrac{1}{2}\left[(\dot m_a + \dot m_f)\,V_6^2 - \dot m_a V_0^2\right]",
             "Heat input rate and the gain in kinetic-energy flow [kW]."),
            (r"\eta_{th} = \frac{\Delta\dot{KE}}{\dot m_f\,LHV}, \qquad \eta_p = \frac{F\,V_0}{\Delta\dot{KE}}, \qquad \eta_o = \frac{F\,V_0}{\dot m_f\,LHV} = \eta_{th}\,\eta_p",
             "Thermal, propulsive and overall efficiency. eta_p is undefined at V0 = 0 (static test), where eta_o = 0."),
        ],
    ),
    (
        "Static-test TSFC identity",
        "tests/test_analytical.py: test_static_tsfc_identity(); used in results/investigations_summary.md",
        [
            (r"V_0 = 0:\quad F = \dot m_e V_6, \qquad \eta_{th}\,\dot m_f\,LHV = \tfrac{1}{2}\,\dot m_e V_6^2 \;\Rightarrow\; TSFC = \frac{\dot m_f}{F} = \frac{V_6}{2\,\eta_{th}\,LHV}",
             "Exact for a static test (m_dot_e is the exit mass flow, LHV in J/kg). TSFC rises whenever the jet speeds up "
             "faster than the thermal efficiency improves. That explains why static TSFC has a minimum in T4 and then "
             "rises, why it rises with altitude at a fixed T4 (colder air, faster jet), and why it falls slightly on a "
             "hot day (the jet slows more than eta_th drops)."),
        ],
    ),
    (
        "Entropy and the second law",
        "thermo/gas.py: entropy_change(), specific_volume(); thermo/engine.py: run_cycle()",
        [
            (r"s_2 - s_1 = c_p \ln\frac{T_2}{T_1} - R_s \ln\frac{P_2}{P_1}, \qquad R_s = c_p\,\frac{k-1}{k}",
             "Ideal-gas entropy change, measured from the ambient state (s0 = 0)."),
            (r"s_{gen} = s_{out} - s_{in} \ge 0 \quad \text{(adiabatic devices)}, \qquad s_{gen} = 0 \iff \eta = 1",
             "Each adiabatic device generates entropy unless it is ideal; the combustor adds heat, so it is excluded."),
            (r"v = \frac{R\,T}{P}",
             "Specific volume [m^3/kg] for the P-v diagram."),
        ],
    ),
    (
        "Conservation of mass and energy",
        "thermo/performance.py: compute_balances(); analysis/validation.py",
        [
            (r"\dot m_{out} = \dot m_a + \dot m_f",
             "Mass: the fuel joins the air in the combustor (m_dot_out = m_dot_a without fuel mass)."),
            (r"\dot m_a\left(c_{p,c}T_0 + \frac{V_0^2}{2000}\right) + \dot m_f\,\eta_b\,LHV = \dot m_{out}\left(c_{p,h}T_6 + \frac{V_6^2}{2000}\right) + \dot m_a\,w_c\left(\frac{1}{\eta_m} - 1\right)",
             "Whole-engine energy balance [kW]; it closes to about 1e-16 relative in every random test."),
        ],
    ),
    (
        "Closed-form checks (ideal cycle: every efficiency 1, V0 = 0, cold air, no fuel mass)",
        "analysis/validation.py: check_brayton_efficiency(), check_optimal_pressure_ratio()",
        [
            (r"\eta_{th} = 1 - \frac{1}{r_p^{(k-1)/k}}",
             "Ideal Brayton efficiency; the model matches it to 1e-15."),
            (r"r_{p,opt} = \left(\frac{T_4}{T_2}\right)^{k/(2(k-1))}",
             "The pressure ratio of maximum specific thrust; the numerical optimum matches it to 1e-7."),
        ],
    ),
    (
        "Spool-up (quasi-steady)",
        "thermo/dynamics.py: commanded_T4(), spool_fraction(), dT4_dt(), step_T4(), simulate_rk45(); ui/spool.py",
        [
            (r"T_{4,cmd} = T_{4,idle} + \text{throttle}\,\left(T_{4,max} - T_{4,idle}\right)",
             f"The throttle (0 to 1) commands T4 between idle ({T4_IDLE:.0f} K) and the maximum T4."),
            (r"\frac{dT_4}{dt} = \frac{T_{4,cmd} - T_4}{\tau} \;\Rightarrow\; T_4(t+\Delta t) = T_{4,cmd} + \left(T_4(t) - T_{4,cmd}\right)e^{-\Delta t/\tau}",
             f"First-order lag with time constant tau (default {SPOOL_TAU_DEFAULT:g} s); integrated with solve_ivp (RK45)."),
            (r"\dot m_a = \dot m_{a,design}\left[0.4 + 0.6\,\frac{T_4 - T_{4,idle}}{T_{4,max} - T_{4,idle}}\right], \quad \text{clipped to } [0.4,\,1]\,\dot m_{a,design}",
             "The air flow follows the spool level."),
        ],
    ),
)

# The equation group of each component (SECTIONS heading), for the Engineer part pages.
COMPONENT_SECTIONS = {
    "diffuser": "Diffuser (stations 0 -> 2)",
    "compressor": "Compressor (stations 2 -> 3)",
    "combustor": "Combustor (stations 3 -> 4)",
    "turbine": "Turbine (stations 4 -> 5)",
    "nozzle": "Nozzle (stations 5 -> 6)",
}


# The two parts that are not a station-to-station device (SPEC 15.3): the shaft and the
# fuel line. Same notation as SECTIONS, and the same relations the code uses.
SIDE_SECTIONS = {
    "shaft": (
        "Shaft (turbine -> compressor)",
        "thermo/components.py: turbine(); thermo/performance.py: compute_performance(), compute_balances()",
        [
            (r"w_t\,\eta_m = w_c, \qquad w_t = (1+f)\,c_{p,h}\,(T_4 - T_5)",
             "The shaft carries the turbine work to the compressor; eta_m is its mechanical efficiency."),
            (r"\dot W_t = \dot m_a\,w_t, \qquad \dot W_c = \dot m_a\,w_c",
             "Turbine and compressor power [kW]."),
            (r"\dot W_{loss} = \dot m_a\,w_c\left(\frac{1}{\eta_m} - 1\right)",
             "Shaft loss, counted on the outflow side of the engine energy balance."),
        ],
    ),
    "fuel_line": (
        "Fuel line (fuel flow into the combustor)",
        "thermo/components.py: combustor(); thermo/performance.py: compute_performance()",
        [
            (r"\dot m_f = f\,\dot m_a",
             "Fuel flow from the fuel-air ratio, which the combustor energy balance sets."),
            (r"\dot Q_{in} = \dot m_f\,\eta_b\,LHV",
             "Heat release rate [kW]."),
            (r"TSFC = \frac{\dot m_f}{F}",
             "Fuel burned per unit thrust."),
        ],
    ),
}


def section(heading):
    """Return (heading, location, equations) of one SECTIONS group."""
    return next(group for group in SECTIONS if group[0] == heading)


def part_section(part_key, component):
    """Return the equation group of a part: its component's group, or its SIDE_SECTIONS group."""
    if part_key in SIDE_SECTIONS:
        return SIDE_SECTIONS[part_key]
    return section(COMPONENT_SECTIONS[component])
