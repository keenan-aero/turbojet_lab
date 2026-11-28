"""Missions (SPEC 8.5): briefings, locked controls, targets, constraints and scoring.

Every mission scores only the steady operating point the engine settles at after
spool-up (computed here directly from the controls), using engineering criteria. The
best achievable result is found with SciPy, so each score says how close the attempt
came to what the engine can actually do. tests/test_missions.py proves that every
mission can be passed and that its starting settings do not already pass it.

Controls a mission does not unlock are re-imposed from its setup before scoring, so
a mission cannot be won with a control it does not allow. Control names match
ui/state.py: EngineInputs fields plus "throttle" [%] and "tau" [s].
"""

import math
from dataclasses import dataclass, fields, replace
from functools import lru_cache

from scipy.optimize import brentq, minimize_scalar

from game.scoring import (
    Criterion,
    Debrief,
    ScoreItem,
    accuracy_points,
    inverse_share_points,
    percent,
    share_points,
    total,
)
from thermo import EngineInputs, run_cycle
from thermo.constants import INPUT_RANGES, T3_LIMIT, T4_IDLE
from thermo.dynamics import commanded_T4, quasi_steady_inputs

INPUT_FIELDS = tuple(field.name for field in fields(EngineInputs))
PERCENT = 100.0  # throttle percent per unit fraction
FULL_THROTTLE = 100  # %
N_PER_KN = 1000.0  # N/kN
R_P_RANGE = INPUT_RANGES["r_p"]  # (2, 40)
T4_MAX_LIMIT = INPUT_RANGES["T4"][1]  # K, highest T4 the controls allow
SOLVER_XATOL = 1e-4  # tolerance of the bounded scalar searches
ROOT_XTOL = 1e-6  # tolerance of the brentq root solves
ALWAYS_UNLOCKED = frozenset({"tau"})  # the spool time constant changes only the animation, never the score
ROUND_OFF = 1e-6  # K, kN or %: a setting exactly on a constraint boundary (as the solvers find) counts as met

# Mission 1: First Light
FIRST_LIGHT_START_R_P = 30.0  # -, too high to run at idle
IDLE_THROTTLE = 0  # %
STABLE_IDLE_NPR = 1.2  # -, nozzle pressure ratio P5/P0 counted as a stable idle
LIT_POINTS = 50.0
IDLE_MARGIN_POINTS = 50.0

# Missions 2 and 4: Takeoff Thrust and Hot Day at Phoenix
TAKEOFF_THRUST = 45.0  # kN
THRUST_TOLERANCE = 0.02  # -, +/- 2 % of the target
ACCURACY_POINTS = 40.0
MARGIN_POINTS = 60.0
HOT_DAY_OFFSET = 30.0  # K
TAKEOFF_R_P_SEARCH = (4.0, 30.0)  # -, bracket of the least-T4 search

# Mission 3: Fuel Miser
MISER_THRUST = 35.0  # kN
MISER_PASS_SCORE = 97.0  # TSFC within about 3 % of the lowest achievable
MISER_R_P_SEARCH_MIN = 4.0

# Mission 5: Cruise at 11 km
CRUISE_ALTITUDE = 11000.0  # m
CRUISE_SPEED = 250.0  # m/s
CRUISE_MIN_THRUST = 4.0  # kN
CRUISE_PASS_SCORE = 97.0  # overall efficiency within 3 % of the best achievable

# Mission 6: Engine Diagnosis (logic in game/diagnosis.py)
DIAGNOSIS_SPEED = 200.0  # m/s, flight speed so that a diffuser fault shows in the stations


def steady_point(design, throttle):
    """Return the steady operating point the engine settles at for a throttle setting.

    Inputs:
        design: EngineInputs at full throttle (design.T4 = maximum T4).
        throttle: throttle setting [%].
    Output:
        CycleResult.
    Equations:
        T4 = T4_idle + throttle*(T4_max - T4_idle); m_dot_a from the spool schedule (SPEC 5).
    """
    T4 = commanded_T4(throttle / PERCENT, design.T4)  # T4_cmd at this throttle
    return run_cycle(quasi_steady_inputs(design, T4))


def thrust_kN(design, throttle):
    """Return the steady net thrust [kN]."""
    return steady_point(design, throttle).performance.thrust / N_PER_KN


def nozzle_pressure_ratio(result):
    """Return P5/P0, the pressure ratio available to the nozzle [-]."""
    return result.stations["5"].P / result.stations["0"].P


@dataclass(frozen=True)
class Mission:
    """One mission.

    Fields:
        id: identifier used in session state.
        number: position in the mission list.
        title: name.
        tagline: one-line goal for the mission-select screen.
        briefing: what to do and why (Markdown).
        hint: the physics that points the way (Markdown).
        objectives: target and constraint lines.
        pass_rule: what completes the mission.
        setup: control name -> value at the start (all others at their defaults).
        unlocked: control names the player may change.
        kind: "operate" (score the steady point) or "diagnose" (name the faulty part).
        show_advanced: False hides the Advanced controls (Engine Diagnosis).
        evaluator: function(design, throttle) -> Debrief for "operate" missions.
    """

    id: str
    number: int
    title: str
    tagline: str
    briefing: str
    hint: str
    objectives: tuple
    pass_rule: str
    setup: dict
    unlocked: frozenset
    kind: str = "operate"
    show_advanced: bool = True
    evaluator: object = None

    @property
    def allowed(self):
        """Return every control the player may change (the unlocked ones plus tau)."""
        return self.unlocked | ALWAYS_UNLOCKED

    def start_controls(self):
        """Return the mission's starting control values that differ from the defaults."""
        return dict(self.setup)

    def enforce(self, design, throttle):
        """Re-impose every locked control from the mission setup.

        Inputs:
            design: EngineInputs read from the controls.
            throttle: throttle setting [%] read from the controls.
        Output:
            (EngineInputs, throttle [%]) with locked values taken from the setup (or the
            SPEC 4.2 defaults) and unlocked values kept from the controls.
        """
        base = replace(EngineInputs(), **{name: value for name, value in self.setup.items() if name in INPUT_FIELDS})
        kept = {name: getattr(design, name) for name in INPUT_FIELDS if name in self.unlocked}
        locked_throttle = self.setup.get("throttle", FULL_THROTTLE)
        return replace(base, **kept), (throttle if "throttle" in self.unlocked else locked_throttle)

    def start_point(self):
        """Return (EngineInputs, throttle [%]) at the mission's starting settings."""
        start = replace(EngineInputs(), **{name: value for name, value in self.setup.items() if name in INPUT_FIELDS})
        return self.enforce(start, self.setup.get("throttle", FULL_THROTTLE))

    def evaluate(self, design, throttle):
        """Score the steady operating point of an attempt.

        Inputs:
            design: EngineInputs read from the controls.
            throttle: throttle setting [%].
        Output:
            Debrief.
        """
        enforced, enforced_throttle = self.enforce(design, throttle)
        return self.evaluator(enforced, enforced_throttle)


# --- Mission 1: First Light ------------------------------------------------------------------------


def _idle_npr(r_p):
    """Return P5/P0 at idle for a pressure ratio, with everything else at its default."""
    return nozzle_pressure_ratio(steady_point(EngineInputs(r_p=r_p), IDLE_THROTTLE))


@lru_cache(maxsize=None)
def first_light_optimum():
    """Return the most robust idle: (r_p [-], P5/P0 [-]) maximizing the nozzle pressure ratio at idle."""
    solution = minimize_scalar(lambda r_p: -_idle_npr(r_p), bounds=R_P_RANGE, method="bounded",
                               options={"xatol": SOLVER_XATOL})
    return float(solution.x), -float(solution.fun)


@lru_cache(maxsize=None)
def first_light_highest_r_p():
    """Return the highest r_p at which the engine still makes thrust at idle (P5 = P0)."""
    best_r_p, _ = first_light_optimum()
    return brentq(lambda r_p: _idle_npr(r_p) - 1.0, best_r_p, R_P_RANGE[1], xtol=ROOT_XTOL)


def _evaluate_first_light(design, throttle):
    """Score First Light: positive idle thrust with a stable nozzle pressure ratio."""
    result = steady_point(design, throttle)
    performance = result.performance
    thrust = performance.thrust / N_PER_KN
    npr = nozzle_pressure_ratio(result)
    best_r_p, best_npr = first_light_optimum()
    lit = bool(result.valid and thrust > 0.0)
    criteria = (
        Criterion("Positive thrust at idle", f"{thrust:.2f} kN", "> 0 kN", lit),
        Criterion("Stable idle margin", f"P5/P0 = {npr:.3f}", f">= {STABLE_IDLE_NPR:.2f}", npr >= STABLE_IDLE_NPR),
    )
    margin_points = share_points(npr - 1.0, best_npr - 1.0, IDLE_MARGIN_POINTS) if lit else 0.0
    breakdown = (
        ScoreItem("Engine lit", LIT_POINTS if lit else 0.0, LIT_POINTS,
                  "positive thrust at idle" if lit else "no thrust: the turbine exit pressure is at or below ambient"),
        ScoreItem("Idle margin", margin_points, IDLE_MARGIN_POINTS,
                  f"P5/P0 - 1 = {npr - 1:.3f} of the best possible {best_npr - 1:.3f} (at r_p = {best_r_p:.1f})"),
    )
    s0, s5 = result.stations["0"], result.stations["5"]
    opening = (
        f"At idle T4 is only {result.stations['4'].T:.0f} K. With r_p = {design.r_p:.1f} the compressor needs "
        f"w_c = {result.w_c:.0f} kJ/kg, and the turbine must extract exactly that from the hot gas, which leaves it "
        f"at T5 = {s5.T:.0f} K and P5 = {s5.P:.1f} kPa against an ambient {s0.P:.1f} kPa (P5/P0 = {npr:.3f}). "
    )
    if lit:
        middle = (
            f"That pressure ratio is what the nozzle turns into a {result.stations['6'].V:.0f} m/s jet: "
            f"{thrust:.2f} kN of idle thrust. "
        )
    else:
        middle = (
            "The turbine has already expanded the gas below ambient pressure, so nothing is left to accelerate "
            "the jet and the engine makes no thrust. "
        )
    closing = (
        f"A lower pressure ratio needs less compressor work, so the turbine stops expanding at a higher pressure. "
        f"Above r_p = {first_light_highest_r_p():.1f} this engine cannot run at a 900 K idle; the most robust idle "
        f"is near r_p = {best_r_p:.1f} (P5/P0 = {best_npr:.2f})."
    )
    return _debrief("first_light", criteria, breakdown,
                    f"Idle thrust {thrust:.2f} kN with P5/P0 = {npr:.3f} at r_p = {design.r_p:.1f}.",
                    opening + middle + closing)


# --- Missions 2 and 4: Takeoff Thrust and Hot Day at Phoenix -------------------------------------------


def required_T4(base, r_p, target):
    """Return the T4 [K] that gives a target thrust at full throttle, or inf if above the allowed maximum.

    Inputs:
        base: EngineInputs (all but r_p and T4).
        r_p: compressor pressure ratio [-].
        target: thrust [kN].
    Output:
        T4 [K].
    """
    design = replace(base, r_p=r_p)

    def shortfall(T4):
        return thrust_kN(replace(design, T4=T4), FULL_THROTTLE) - target

    low, high = T4_IDLE + 1.0, T4_MAX_LIMIT
    if shortfall(high) < 0.0:
        return math.inf
    if shortfall(low) > 0.0:
        return low
    return brentq(shortfall, low, high, xtol=ROOT_XTOL)


@lru_cache(maxsize=None)
def least_T4_for_thrust(target, delta_T_amb):
    """Return (r_p [-], T4 [K]): the pressure ratio needing the least T4 for a thrust, at full throttle.

    Inputs:
        target: thrust [kN].
        delta_T_amb: hot/cold-day offset [K].
    Output:
        (r_p, T4).
    """
    base = EngineInputs(delta_T_amb=delta_T_amb)
    solution = minimize_scalar(lambda r_p: required_T4(base, r_p, target), bounds=TAKEOFF_R_P_SEARCH,
                               method="bounded", options={"xatol": SOLVER_XATOL})
    return float(solution.x), float(solution.fun)


def _evaluate_thrust_target(mission_id, design, throttle):
    """Score a thrust-target mission: thrust accuracy plus turbine temperature margin."""
    result = steady_point(design, throttle)
    thrust = result.performance.thrust / N_PER_KN
    T4 = result.stations["4"].T
    limit = design.T_blade_limit
    margin = limit - T4
    best_r_p, best_T4 = least_T4_for_thrust(TAKEOFF_THRUST, design.delta_T_amb)
    best_margin = limit - best_T4
    error = percent(thrust, TAKEOFF_THRUST)
    on_target = abs(error) <= 100.0 * THRUST_TOLERANCE + ROUND_OFF
    cool = T4 <= limit + ROUND_OFF
    criteria = (
        Criterion("Thrust on target", f"{thrust:.2f} kN ({error:+.1f} %)", f"{TAKEOFF_THRUST:.2f} kN +/- 2 %", on_target),
        Criterion("No turbine overtemperature", f"T4 = {T4:.0f} K", f"<= {limit:.0f} K", cool),
        Criterion("Physically valid operating point", "yes" if result.valid else "no", "yes", bool(result.valid)),
    )
    margin_points = share_points(margin, best_margin, MARGIN_POINTS) if on_target and cool else 0.0
    breakdown = (
        ScoreItem("Thrust accuracy", accuracy_points(thrust, TAKEOFF_THRUST, THRUST_TOLERANCE, ACCURACY_POINTS),
                  ACCURACY_POINTS, f"{abs(error):.2f} % from the target (0 points at 2 %)"),
        ScoreItem("Temperature margin", margin_points, MARGIN_POINTS,
                  f"{margin:.0f} K below the blade limit, of the best possible {best_margin:.0f} K"
                  + ("" if on_target and cool else " (counts only on target and below the limit)")),
    )
    used = (
        f"Thrust was {thrust:.2f} kN ({error:+.1f} % from {TAKEOFF_THRUST:.0f} kN). T4 was {T4:.0f} K, "
        + (f"{margin:.0f} K below" if cool else f"{-margin:.0f} K above")
        + f" the {limit:.0f} K blade limit. "
    )
    best = (
        f"The least T4 that makes {TAKEOFF_THRUST:.0f} kN is {best_T4:.0f} K, at r_p = {best_r_p:.1f} and full "
        f"throttle ({best_margin:.0f} K margin). "
    )
    reasons = []
    at_your_r_p = required_T4(replace(design, T4=T4_MAX_LIMIT), design.r_p, TAKEOFF_THRUST)
    if math.isfinite(at_your_r_p) and at_your_r_p - best_T4 > 2.0:
        reasons.append(
            f"At your r_p = {design.r_p:.1f} the engine needs {at_your_r_p:.0f} K for the same thrust, "
            f"{at_your_r_p - best_T4:.0f} K more: specific thrust peaks at an intermediate pressure ratio, so that is "
            "where each kilogram of air needs the least heating."
        )
    if throttle < FULL_THROTTLE:
        reasons.append(
            f"At {throttle} % throttle only {result.m_dot_a:.1f} kg/s of air flows (50 kg/s at full throttle), so each "
            "kilogram must be heated more to make the same thrust."
        )
    if not reasons:
        reasons.append(
            "Thrust per kilogram of air peaks at an intermediate pressure ratio, so choosing that ratio and full "
            "throttle buys the thrust with the least turbine temperature."
        )
    if design.delta_T_amb > 0.0:
        _, standard_T4 = least_T4_for_thrust(TAKEOFF_THRUST, 0.0)
        reasons.append(
            f"On this +{design.delta_T_amb:.0f} K day (T0 = {result.stations['0'].T:.0f} K) the same thrust needs "
            f"{best_T4 - standard_T4:.0f} K more T4 at best than on a standard day ({best_T4:.0f} vs "
            f"{standard_T4:.0f} K): the compressor work grows with the inlet temperature (w_c = {result.w_c:.0f} kJ/kg "
            "here), so less of the heat added is left for the jet."
        )
    return _debrief(mission_id, criteria, breakdown,
                    f"{thrust:.2f} kN at T4 = {T4:.0f} K (r_p {design.r_p:.1f}, throttle {throttle} %).",
                    used + best + " ".join(reasons))


def _evaluate_takeoff(design, throttle):
    """Score Takeoff Thrust."""
    return _evaluate_thrust_target("takeoff", design, throttle)


def _evaluate_hot_day(design, throttle):
    """Score Hot Day at Phoenix."""
    return _evaluate_thrust_target("hot_day", design, throttle)


# --- Mission 3: Fuel Miser --------------------------------------------------------------------------


@lru_cache(maxsize=None)
def r_p_at_compressor_limit():
    """Return the r_p at which the compressor discharge reaches its 900 K limit (default inputs)."""
    def excess(r_p):
        return steady_point(EngineInputs(r_p=r_p), FULL_THROTTLE).stations["3"].T - T3_LIMIT

    if excess(R_P_RANGE[1]) <= 0.0:
        return R_P_RANGE[1]
    return brentq(excess, R_P_RANGE[0], R_P_RANGE[1], xtol=ROOT_XTOL)


def tsfc_at_thrust(r_p, target):
    """Return the TSFC [g/(kN*s)] at full throttle when T4 is set for a thrust [kN] at this r_p."""
    T4 = required_T4(EngineInputs(), r_p, target)
    if not math.isfinite(T4):
        return math.inf
    tsfc = steady_point(EngineInputs(r_p=r_p, T4=T4), FULL_THROTTLE).performance.tsfc_g_per_kN_s
    return tsfc if tsfc is not None else math.inf


@lru_cache(maxsize=None)
def fuel_miser_optimum():
    """Return the lowest-TSFC setting allowed: (r_p [-], T4 [K], TSFC [g/(kN*s)]).

    The search covers the whole +/- 2 % thrust band and the constraints T3 <= 900 K and
    T4 <= the blade limit. TSFC falls with thrust here, so the optimum sits on the
    band's lower edge.
    """
    low_thrust = MISER_THRUST * (1.0 - THRUST_TOLERANCE)
    r_p_max = r_p_at_compressor_limit()
    solution = minimize_scalar(lambda r_p: tsfc_at_thrust(r_p, low_thrust), bounds=(MISER_R_P_SEARCH_MIN, r_p_max),
                               method="bounded", options={"xatol": SOLVER_XATOL})
    candidates = [(float(solution.x), float(solution.fun)), (r_p_max, tsfc_at_thrust(r_p_max, low_thrust))]
    r_p, tsfc = min(candidates, key=lambda candidate: candidate[1])
    return r_p, required_T4(EngineInputs(), r_p, low_thrust), tsfc


def _evaluate_fuel_miser(design, throttle):
    """Score Fuel Miser: TSFC relative to the lowest achievable, within the constraints."""
    result = steady_point(design, throttle)
    performance = result.performance
    thrust = performance.thrust / N_PER_KN
    T3, T4 = result.stations["3"].T, result.stations["4"].T
    limit = design.T_blade_limit
    tsfc = performance.tsfc_g_per_kN_s
    best_r_p, best_T4, best_tsfc = fuel_miser_optimum()
    error = percent(thrust, MISER_THRUST)
    criteria = (
        Criterion("Thrust on target", f"{thrust:.2f} kN ({error:+.1f} %)", f"{MISER_THRUST:.2f} kN +/- 2 %",
                  abs(error) <= 100.0 * THRUST_TOLERANCE + ROUND_OFF),
        Criterion("Compressor discharge limit", f"T3 = {T3:.0f} K", f"<= {T3_LIMIT:.0f} K", T3 <= T3_LIMIT + ROUND_OFF),
        Criterion("No turbine overtemperature", f"T4 = {T4:.0f} K", f"<= {limit:.0f} K", T4 <= limit + ROUND_OFF),
        Criterion("Physically valid operating point", "yes" if result.valid else "no", "yes", bool(result.valid)),
    )
    constraints_met = all(criterion.met for criterion in criteria)
    points = inverse_share_points(tsfc, best_tsfc, 100.0) if constraints_met else 0.0
    tsfc_text = f"{tsfc:.3f}" if tsfc else "n/a"
    breakdown = (
        ScoreItem("Fuel economy", points, 100.0,
                  f"lowest possible TSFC {best_tsfc:.3f} / your {tsfc_text} g/(kN s)"
                  + ("" if constraints_met else " (counts only when every constraint is met)")),
    )
    passed_score = total(breakdown) >= MISER_PASS_SCORE
    criteria += (Criterion("Fuel economy", f"{total(breakdown):.1f} / 100", f">= {MISER_PASS_SCORE:.0f}", passed_score),)
    eta_th = performance.eta_th or 0.0
    explanation = (
        f"TSFC was {tsfc_text} g/(kN s)"
        + (f", {percent(tsfc, best_tsfc):.1f} % above" if tsfc else ", compared with")
        + f" the lowest achievable {best_tsfc:.3f} (r_p = {best_r_p:.1f}, T4 = {best_T4:.0f} K, thrust at the band's "
        f"lower edge). With the air flow fixed at 50 kg/s, a fixed thrust fixes the jet speed (V6 = "
        f"{result.stations['6'].V:.0f} m/s here), so by the static identity TSFC = V6/(2*eta_th*LHV) the only way to "
        f"burn less fuel is a higher thermal efficiency (eta_th = {eta_th:.3f} here). Thermal efficiency rises with "
        f"pressure ratio, until the compressor discharge reaches its {T3_LIMIT:.0f} K limit near r_p = "
        f"{r_p_at_compressor_limit():.1f}; your T3 was {T3:.0f} K at r_p = {design.r_p:.1f}."
    )
    return _debrief("fuel_miser", criteria, breakdown,
                    f"TSFC {tsfc_text} g/(kN s) at {thrust:.2f} kN (r_p {design.r_p:.1f}, T4 {T4:.0f} K).", explanation)


# --- Mission 5: Cruise at 11 km ----------------------------------------------------------------------


def cruise_design(r_p):
    """Return the cruise engine: 11 km, 250 m/s, air flow following ambient density."""
    return EngineInputs(altitude=CRUISE_ALTITUDE, V0=CRUISE_SPEED, scale_mass_flow_with_density=True, r_p=r_p)


def _cruise_eta_o(r_p, throttle):
    """Return (overall efficiency [-], thrust [kN]) at cruise."""
    result = steady_point(cruise_design(r_p), throttle)
    return (result.performance.eta_o or 0.0), result.performance.thrust / N_PER_KN


def cruise_best_throttle(r_p):
    """Return (throttle [%], eta_o [-]) maximizing overall efficiency at a pressure ratio, with thrust >= 4 kN.

    Output:
        (None, -inf) if even full throttle cannot make the minimum thrust.
    """
    if _cruise_eta_o(r_p, FULL_THROTTLE)[1] < CRUISE_MIN_THRUST:
        return None, -math.inf
    peak = minimize_scalar(lambda throttle: -_cruise_eta_o(r_p, throttle)[0], bounds=(0.0, float(FULL_THROTTLE)),
                           method="bounded", options={"xatol": SOLVER_XATOL})
    eta, thrust = _cruise_eta_o(r_p, peak.x)
    if thrust >= CRUISE_MIN_THRUST:
        return float(peak.x), eta
    # The efficiency peak makes too little thrust: the best is where thrust just meets the minimum.
    throttle = brentq(lambda value: _cruise_eta_o(r_p, value)[1] - CRUISE_MIN_THRUST, peak.x, FULL_THROTTLE,
                      xtol=ROOT_XTOL)
    return float(throttle), _cruise_eta_o(r_p, throttle)[0]


@lru_cache(maxsize=None)
def cruise_optimum():
    """Return the best cruise setting: (r_p [-], throttle [%], eta_o [-])."""
    solution = minimize_scalar(lambda r_p: -cruise_best_throttle(r_p)[1], bounds=R_P_RANGE, method="bounded",
                               options={"xatol": SOLVER_XATOL})
    candidates = [float(solution.x), R_P_RANGE[1]]
    best = max(((r_p,) + cruise_best_throttle(r_p) for r_p in candidates), key=lambda row: row[2])
    return best


def _evaluate_cruise(design, throttle):
    """Score Cruise at 11 km: overall efficiency relative to the best achievable, with thrust >= 4 kN."""
    result = steady_point(design, throttle)
    performance = result.performance
    thrust = performance.thrust / N_PER_KN
    eta_o = performance.eta_o or 0.0
    eta_th = performance.eta_th or 0.0
    eta_p = performance.eta_p or 0.0
    best_r_p, best_throttle, best_eta = cruise_optimum()
    best_T4 = commanded_T4(best_throttle / PERCENT, design.T4)
    enough = thrust >= CRUISE_MIN_THRUST - ROUND_OFF
    criteria = (
        Criterion("Minimum cruise thrust", f"{thrust:.2f} kN", f">= {CRUISE_MIN_THRUST:.1f} kN", enough),
        Criterion("Physically valid operating point", "yes" if result.valid else "no", "yes", bool(result.valid)),
    )
    points = share_points(eta_o, best_eta, 100.0) if enough and result.valid else 0.0
    breakdown = (
        ScoreItem("Overall efficiency", points, 100.0,
                  f"your eta_o {eta_o:.4f} / best possible {best_eta:.4f}"
                  + ("" if enough else " (counts only with enough thrust)")),
    )
    criteria += (Criterion("Overall efficiency", f"{total(breakdown):.1f} / 100", f">= {CRUISE_PASS_SCORE:.0f}",
                           total(breakdown) >= CRUISE_PASS_SCORE),)
    V6 = result.stations["6"].V
    explanation = (
        f"Overall efficiency eta_o = eta_th * eta_p = {eta_th:.3f} * {eta_p:.3f} = {eta_o:.4f}; the best achievable is "
        f"{best_eta:.4f} at r_p = {best_r_p:.1f} and {best_throttle:.0f} % throttle (T4 = {best_T4:.0f} K). A hotter "
        f"cycle (higher T4, here {result.stations['4'].T:.0f} K) raises the thermal efficiency but speeds up the jet "
        f"(V6 = {V6:.0f} m/s against V0 = {CRUISE_SPEED:.0f} m/s), and the faster the jet the more kinetic energy it "
        "carries away unused, so the propulsive efficiency falls. A higher pressure ratio raises the thermal "
        "efficiency at any T4. The best cruise uses a high pressure ratio and a moderate T4 where the two effects "
        f"balance; the {CRUISE_MIN_THRUST:.0f} kN minimum only matters if you throttle back too far."
    )
    return _debrief("cruise", criteria, breakdown,
                    f"eta_o = {eta_o:.4f} with {thrust:.2f} kN (r_p {design.r_p:.1f}, throttle {throttle} %).",
                    explanation)


def _debrief(mission_id, criteria, breakdown, summary, explanation):
    """Assemble a Debrief; the mission passes when every criterion is met."""
    return Debrief(
        mission_id=mission_id,
        passed=all(criterion.met for criterion in criteria),
        score=total(breakdown),
        summary=summary,
        criteria=tuple(criteria),
        breakdown=tuple(breakdown),
        explanation=explanation,
    )


# --- Mission definitions ----------------------------------------------------------------------------

FIRST_LIGHT = Mission(
    id="first_light",
    number=1,
    title="First Light",
    tagline="Get the engine running at idle with positive thrust.",
    briefing=(
        "The engine on the stand was built with a compressor pressure ratio of 30. Start it and hold it at idle "
        "(throttle 0 %, T4 = 900 K). At this pressure ratio the turbine cannot drive the compressor and still leave "
        "pressure for the nozzle, so there is no thrust. Choose a pressure ratio that lets the engine idle with a "
        "healthy nozzle pressure ratio."
    ),
    hint=(
        "The turbine must return all the compressor work. At a fixed T4, a higher pressure ratio needs more "
        "compressor work, so the turbine expands the gas further, and at idle it can expand it below ambient pressure "
        "(P5 < P0). Watch P5 in the station table."
    ),
    objectives=(
        "Positive thrust at idle (throttle fixed at 0 %).",
        f"Stable idle: nozzle pressure ratio P5/P0 of at least {STABLE_IDLE_NPR:.1f}.",
        "Score: 50 for lighting + up to 50 for the idle margin, relative to the most robust pressure ratio.",
    ),
    pass_rule="Positive idle thrust with P5/P0 >= 1.2.",
    setup={"r_p": FIRST_LIGHT_START_R_P, "throttle": IDLE_THROTTLE},
    unlocked=frozenset({"r_p"}),
    evaluator=_evaluate_first_light,
)

TAKEOFF = Mission(
    id="takeoff",
    number=2,
    title="Takeoff Thrust",
    tagline=f"Make {TAKEOFF_THRUST:.0f} kN static thrust with the most turbine temperature margin.",
    briefing=(
        f"Sea level, standard day, static. The engine swallows 50 kg/s at full throttle. Reach {TAKEOFF_THRUST:.0f} kN "
        "of takeoff thrust (within 2 %) without exceeding the 1650 K turbine blade limit. The more margin you keep "
        "below the limit, the longer the blades last: the score rewards it."
    ),
    hint=(
        "More T4 means more thrust, but each kelvin costs blade life. Thrust per kilogram of air peaks at an "
        "intermediate pressure ratio (the analytical optimum moves with T4), so choose r_p to get the thrust with "
        "the least T4, and use full throttle so that all 50 kg/s flows."
    ),
    objectives=(
        f"Thrust {TAKEOFF_THRUST:.0f} kN +/- 2 % (static, sea level).",
        "T4 at or below the 1650 K blade limit.",
        "Score: up to 40 for thrust accuracy + up to 60 for temperature margin, relative to the best possible margin.",
    ),
    pass_rule=f"Thrust within 2 % of {TAKEOFF_THRUST:.0f} kN with no overtemperature.",
    setup={},
    unlocked=frozenset({"throttle", "T4", "r_p"}),
    evaluator=_evaluate_takeoff,
)

FUEL_MISER = Mission(
    id="fuel_miser",
    number=3,
    title="Fuel Miser",
    tagline=f"Make {MISER_THRUST:.0f} kN on the least fuel per newton.",
    briefing=(
        f"Sea level, static, full throttle (50 kg/s). Deliver {MISER_THRUST:.0f} kN (within 2 %) with the lowest "
        "thrust-specific fuel consumption you can find, by choosing the pressure ratio and T4. The compressor "
        f"discharge must stay at or below {T3_LIMIT:.0f} K and T4 below the blade limit."
    ),
    hint=(
        "With the air flow and thrust fixed, the jet speed is (almost) fixed, and in a static test "
        "TSFC = V6/(2*eta_th*LHV). So the job is to maximize thermal efficiency. Which design parameter raises it, "
        "and which limit stops you?"
    ),
    objectives=(
        f"Thrust {MISER_THRUST:.0f} kN +/- 2 % (throttle fixed at 100 %).",
        f"Compressor discharge T3 <= {T3_LIMIT:.0f} K; T4 <= 1650 K.",
        f"Score: 100 x (lowest achievable TSFC / your TSFC); pass at {MISER_PASS_SCORE:.0f} or more.",
    ),
    pass_rule=f"Every constraint met and TSFC within about 3 % of the lowest achievable (score >= {MISER_PASS_SCORE:.0f}).",
    setup={},
    unlocked=frozenset({"T4", "r_p"}),
    evaluator=_evaluate_fuel_miser,
)

HOT_DAY = Mission(
    id="hot_day",
    number=4,
    title="Hot Day at Phoenix",
    tagline=f"{TAKEOFF_THRUST:.0f} kN again, on a +{HOT_DAY_OFFSET:.0f} K day, without overtemperature.",
    briefing=(
        f"Same engine and stand as Takeoff Thrust, but it is {HOT_DAY_OFFSET:.0f} K hotter than a standard day "
        f"(T0 = {288.15 + HOT_DAY_OFFSET:.0f} K). Make the same {TAKEOFF_THRUST:.0f} kN (within 2 %) without exceeding "
        "the 1650 K blade limit, keeping as much margin as you can."
    ),
    hint=(
        "Hot inlet air makes the compressor work harder (w_c grows with T2), so less of the heat added is left for "
        "the jet, and the same thrust needs a hotter turbine. You will have much less margin than in Takeoff Thrust; "
        "the best pressure ratio shifts too."
    ),
    objectives=(
        f"Thrust {TAKEOFF_THRUST:.0f} kN +/- 2 % at sea level, +{HOT_DAY_OFFSET:.0f} K day (fixed).",
        "T4 at or below the 1650 K blade limit.",
        "Score: up to 40 for thrust accuracy + up to 60 for temperature margin, relative to the best possible on this "
        "day.",
    ),
    pass_rule=f"Thrust within 2 % of {TAKEOFF_THRUST:.0f} kN with no overtemperature.",
    setup={"delta_T_amb": HOT_DAY_OFFSET},
    unlocked=frozenset({"throttle", "T4", "r_p"}),
    evaluator=_evaluate_hot_day,
)

CRUISE = Mission(
    id="cruise",
    number=5,
    title="Cruise at 11 km",
    tagline="Fly at 11 km and 250 m/s with the best overall efficiency.",
    briefing=(
        f"Cruise at {CRUISE_ALTITUDE / 1000:.0f} km and {CRUISE_SPEED:.0f} m/s. The air there is thin: the engine that "
        "swallows 50 kg/s at sea level takes in only about 15 kg/s (air flow follows ambient density). Keep at least "
        f"{CRUISE_MIN_THRUST:.0f} kN of thrust and get the highest overall efficiency eta_o = F*V0/(m_dot_f*LHV) by "
        "choosing the pressure ratio and the throttle (T4,max stays at 1400 K)."
    ),
    hint=(
        "eta_o = eta_th * eta_p. A hotter cycle raises eta_th, but a faster jet lowers eta_p: the jet leaves with "
        "kinetic energy that does no useful work. A higher pressure ratio raises eta_th at any T4. Look for the "
        "throttle where eta_o peaks, not the most thrust."
    ),
    objectives=(
        f"Thrust >= {CRUISE_MIN_THRUST:.0f} kN at {CRUISE_ALTITUDE:.0f} m, {CRUISE_SPEED:.0f} m/s (fixed).",
        f"Score: 100 x (your eta_o / best achievable eta_o); pass at {CRUISE_PASS_SCORE:.0f} or more.",
    ),
    pass_rule=f"Enough thrust and eta_o within about 3 % of the best achievable (score >= {CRUISE_PASS_SCORE:.0f}).",
    setup={"altitude": CRUISE_ALTITUDE, "V0": CRUISE_SPEED, "scale_mass_flow_with_density": True},
    unlocked=frozenset({"r_p", "throttle"}),
    evaluator=_evaluate_cruise,
)

DIAGNOSIS = Mission(
    id="diagnosis",
    number=6,
    title="Engine Diagnosis",
    tagline="One component is degraded. Find it from the station data.",
    briefing=(
        f"A test engine flying at {DIAGNOSIS_SPEED:.0f} m/s has one degraded component: the diffuser, compressor, "
        "combustor, turbine or nozzle, picked at random for each new engine. Start it, let it settle, and inspect the "
        "station table and the T-s diagram. Then name the faulty component. Healthy values: diffuser 0.95, "
        "compressor 0.85, turbine 0.88 and nozzle 0.95 isentropic efficiency, and no combustor pressure loss."
    ),
    hint=(
        "Each device's efficiency can be read from its stations. Compressor: (T3s - T2)/(T3 - T2). "
        "Turbine: (T4 - T5)/(T4 - T5s). Nozzle: (T5 - T6)/(T5 - T6s). Diffuser: (T2s - T0)/(T2 - T0) with "
        "T2s = T0*(P2/P0)^((k-1)/k). Combustor: pressure loss 1 - P4/P3. On the T-s diagram a degraded device shows "
        "a large horizontal gap between its exit station and its ideal point."
    ),
    objectives=(
        "Identify the degraded component from the station data.",
        "Score: 100 on the first guess, then 70, 45, 25 and 10.",
    ),
    pass_rule="Correct identification.",
    setup={"V0": DIAGNOSIS_SPEED},
    unlocked=frozenset(),
    kind="diagnose",
    show_advanced=False,
)

MISSIONS = (FIRST_LIGHT, TAKEOFF, FUEL_MISER, HOT_DAY, CRUISE, DIAGNOSIS)
MISSIONS_BY_ID = {mission.id: mission for mission in MISSIONS}
