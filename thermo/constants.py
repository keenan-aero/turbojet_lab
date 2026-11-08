"""Physical constants, fuel data, operating limits and defaults (SPEC Sections 4, 5, 7).

Every number used by the physics code lives here so that no equation contains a
magic number. Project units: K, kPa, kJ/kg, kJ/(kg*K), m/s, kg/s, N, kW.
"""

# ---------------------------------------------------------------------------
# Unit conversions
# ---------------------------------------------------------------------------
J_PER_KJ = 1000.0  # J/kJ: converts V^2/2 [J/kg] to [kJ/kg]
W_PER_KW = 1000.0  # W/kW: converts F*V [W] to [kW]
SECONDS_PER_HOUR = 3600.0  # s/h: TSFC in kg/(N*h)
G_PER_KG = 1000.0  # g/kg: TSFC in g/(kN*s)
N_PER_KN = 1000.0  # N/kN: TSFC in g/(kN*s)

# ---------------------------------------------------------------------------
# Gas properties (SPEC 4.1, assumptions 3 and 4)
# ---------------------------------------------------------------------------
CP_AIR = 1.005  # kJ/(kg*K), cold-section specific heat at constant pressure
K_AIR = 1.4  # -, cold-section specific heat ratio
R_AIR = 0.287  # kJ/(kg*K), gas constant used in v = R*T/P

CP_HOT = 1.148  # kJ/(kg*K), hot-section specific heat for the two-gas model
K_HOT = 1.333  # -, hot-section specific heat ratio for the two-gas model
R_HOT = 0.287  # kJ/(kg*K), gas constant used in v = R*T/P

GAS_MODEL_COLD_AIR = "cold_air"  # one set of air properties for the whole engine
GAS_MODEL_TWO_GAS = "two_gas"  # hot properties from the combustor exit through the nozzle
GAS_MODELS = (GAS_MODEL_COLD_AIR, GAS_MODEL_TWO_GAS)

# ---------------------------------------------------------------------------
# International Standard Atmosphere (SPEC 4.3)
# ---------------------------------------------------------------------------
ISA_T_SEA_LEVEL = 288.15  # K, sea-level temperature
ISA_P_SEA_LEVEL = 101.325  # kPa, sea-level pressure
ISA_LAPSE_RATE = 0.0065  # K/m, tropospheric temperature lapse rate
ISA_PRESSURE_EXPONENT = 5.2559  # -, exponent in P = P_SL*(T/T_SL)^n
ISA_TROPOPAUSE_ALTITUDE = 11000.0  # m, troposphere/stratosphere boundary
ISA_T_STRATOSPHERE = 216.65  # K, isothermal lower-stratosphere temperature
ISA_P_TROPOPAUSE = 22.632  # kPa, pressure at the tropopause
ISA_SCALE_HEIGHT = 6341.6  # m, isothermal pressure scale height R*T/g
ISA_RHO_SEA_LEVEL = ISA_P_SEA_LEVEL / (R_AIR * ISA_T_SEA_LEVEL)  # kg/m^3, rho = P/(R*T)

# ---------------------------------------------------------------------------
# Default engine inputs (SPEC 4.2)
# ---------------------------------------------------------------------------
DEFAULT_ALTITUDE = 0.0  # m
DEFAULT_DELTA_T_AMB = 0.0  # K
DEFAULT_V0 = 0.0  # m/s
DEFAULT_M_DOT_A = 50.0  # kg/s
DEFAULT_R_P = 12.0  # -
DEFAULT_T4 = 1400.0  # K
DEFAULT_ETA_D = 0.95  # -
DEFAULT_ETA_C = 0.85  # -
DEFAULT_ETA_B = 0.99  # -
DEFAULT_DP_B_FRAC = 0.0  # -, combustor total-pressure loss as a fraction of P3
DEFAULT_ETA_T = 0.88  # -
DEFAULT_ETA_M = 1.0  # -
DEFAULT_ETA_N = 0.95  # -
LHV_JET_A = 43000.0  # kJ/kg, lower heating value of Jet-A

# Allowed input ranges, keyed by EngineInputs field name (SPEC 4.2).
INPUT_RANGES = {
    "altitude": (0.0, 20000.0),  # m
    "delta_T_amb": (-30.0, 30.0),  # K
    "V0": (0.0, 300.0),  # m/s
    "m_dot_a": (5.0, 200.0),  # kg/s
    "r_p": (2.0, 40.0),  # -
    "T4": (800.0, 2000.0),  # K
    "eta_d": (0.7, 1.0),  # -
    "eta_c": (0.6, 1.0),  # -
    "eta_b": (0.8, 1.0),  # -
    "dp_b_frac": (0.0, 0.1),  # -
    "eta_t": (0.6, 1.0),  # -
    "eta_m": (0.9, 1.0),  # -
    "eta_n": (0.7, 1.0),  # -
}

# ---------------------------------------------------------------------------
# Operating limits (SPEC 7)
# ---------------------------------------------------------------------------
T_BLADE_LIMIT_DEFAULT = 1650.0  # K, turbine blade temperature limit
T_BLADE_CAUTION_MARGIN = 50.0  # K, caution band below the blade limit
T3_LIMIT = 900.0  # K, compressor discharge temperature limit
F_STOICHIOMETRIC = 0.068  # -, approximately stoichiometric fuel-air ratio for Jet-A
S_GEN_TOLERANCE = 1e-12  # kJ/(kg*K), round-off allowance on the second-law check

# ---------------------------------------------------------------------------
# Process-path sampling for diagrams (SPEC 4.7)
# ---------------------------------------------------------------------------
PATH_POINTS = 50  # -, points along each process curve
PATH_DEGENERATE_LOG_TOL = 1e-12  # -, |ln(P2/P1)| below this means no pressure change

# ---------------------------------------------------------------------------
# Quasi-steady spool-up (SPEC 5)
# ---------------------------------------------------------------------------
T4_IDLE = 900.0  # K, turbine inlet temperature at idle
SPOOL_TAU_DEFAULT = 2.0  # s, first-order lag time constant
SPOOL_TAU_MIN = 0.5  # s
SPOOL_TAU_MAX = 5.0  # s
SPOOL_MIN_FRACTION = 0.4  # -, air-flow fraction at idle
SPOOL_MAX_FRACTION = 1.0  # -, air-flow fraction at full spool
SPOOL_FRACTION_SPAN = 0.6  # -, air-flow fraction gained from idle to full spool
THROTTLE_MIN = 0.0  # -, throttle fraction at idle
THROTTLE_MAX = 1.0  # -, throttle fraction at maximum

# Scripted idle -> max -> cruise run: (start time [s], throttle fraction [-]).
SCRIPTED_THROTTLE_SCHEDULE = ((0.0, 0.0), (2.0, 1.0), (12.0, 0.7))
SCRIPTED_DURATION = 22.0  # s

FIXED_STEP_DEFAULT = 0.05  # s, real-time UI time step
RK45_RTOL_DEFAULT = 1e-8  # -, relative tolerance for solve_ivp
RK45_ATOL_DEFAULT = 1e-6  # K, absolute tolerance for solve_ivp
HISTORY_OUTPUT_POINTS = 441  # -, output samples for scripted RK45 runs
SCHEDULE_TIME_TOLERANCE = 1e-9  # s, guards throttle-change times against round-off
CONVERGENCE_THRUST_FLOOR = 1.0  # history units, avoids dividing by near-zero values
