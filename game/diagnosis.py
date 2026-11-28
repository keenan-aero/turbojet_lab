"""Engine Diagnosis mission (SPEC 8.5, mission 6).

One component of a test engine is degraded: the diffuser, compressor, turbine or
nozzle has a lower isentropic efficiency, or the combustor has a pressure loss. The
component and the size of the fault are drawn at random for each new engine. The
fault can be identified from the station table and the T-s diagram alone, because
each device's efficiency can be worked out from its own inlet, exit and ideal
(isentropic) states:
    diffuser   (T2s - T0)/(T2 - T0), with T2s = T0*(P2/P0)^((k-1)/k)
    compressor (T3s - T2)/(T3 - T2)
    combustor  pressure loss 1 - P4/P3
    turbine    (T4 - T5)/(T4 - T5s)
    nozzle     (T5 - T6)/(T5 - T6s)
Exactly one of these departs from its nominal value. tests/test_missions.py proves
this with SciPy for every fault.
"""

import random
from dataclasses import dataclass, replace

from game.missions import DIAGNOSIS, steady_point
from game.scoring import Criterion, Debrief, ScoreItem, total
from thermo import EngineInputs
from thermo.gas import gas_properties

COMPONENTS = ("diffuser", "compressor", "combustor", "turbine", "nozzle")
FAULT_FIELDS = {"diffuser": "eta_d", "compressor": "eta_c", "combustor": "dp_b_frac", "turbine": "eta_t",
                "nozzle": "eta_n"}
FAULT_RANGES = {  # degraded value drawn uniformly from these ranges
    "diffuser": (0.72, 0.78),
    "compressor": (0.66, 0.72),
    "combustor": (0.07, 0.10),
    "turbine": (0.68, 0.74),
    "nozzle": (0.76, 0.82),
}
QUANTITY_NAMES = {"diffuser": "eta_d", "compressor": "eta_c", "combustor": "pressure loss dP_b/P3",
                  "turbine": "eta_t", "nozzle": "eta_n"}
GUESS_POINTS = (100.0, 70.0, 45.0, 25.0)  # points for a correct guess on attempt 1, 2, 3, 4
LATE_GUESS_POINTS = 10.0  # points for a correct guess on attempt 5
MAX_POINTS = GUESS_POINTS[0]
STATION_POINTERS = {
    "diffuser": "stations 0 and 2: compare P2 with the ideal ram pressure P0*(T2/T0)^(k/(k-1)) for the measured T2",
    "compressor": "stations 2 and 3 and the ideal point 3s: compare the actual temperature rise T3 - T2 with the "
                  "ideal rise T3s - T2",
    "combustor": "stations 3 and 4: compare P4 with P3 (a healthy combustor loses no pressure in this engine)",
    "turbine": "stations 4 and 5 and the ideal point 5s: compare the actual temperature drop T4 - T5 with the ideal "
               "drop T4 - T5s",
    "nozzle": "stations 5 and 6 and the ideal point 6s: compare the actual temperature drop T5 - T6 with the ideal "
              "drop T5 - T6s",
}


@dataclass(frozen=True)
class Fault:
    """A degraded component and its degraded value (efficiency [-] or pressure-loss fraction [-])."""

    component: str
    value: float

    @property
    def field(self):
        """Return the EngineInputs field that carries the fault."""
        return FAULT_FIELDS[self.component]


def nominal_values():
    """Return each component's healthy value: efficiency, or zero pressure loss for the combustor."""
    healthy = EngineInputs()
    return {component: getattr(healthy, field) for component, field in FAULT_FIELDS.items()}


def random_fault(rng=None):
    """Draw a fault: a random component and a random degraded value from its range.

    Input:
        rng: random.Random, or None for a fresh unseeded generator.
    Output:
        Fault.
    """
    rng = rng or random.Random()
    component = rng.choice(COMPONENTS)
    low, high = FAULT_RANGES[component]
    return Fault(component, round(rng.uniform(low, high), 3))


def faulty_engine(fault):
    """Return (EngineInputs, throttle [%]) of the diagnosis engine with the fault applied."""
    design, throttle = DIAGNOSIS.start_point()
    return replace(design, **{fault.field: fault.value}), throttle


def healthy_engine():
    """Return (EngineInputs, throttle [%]) of the diagnosis engine without a fault."""
    return DIAGNOSIS.start_point()


def implied_values(result):
    """Work out each component's efficiency (or the combustor loss) from the station data alone.

    Input:
        result: CycleResult.
    Output:
        dict component -> (value [-], worked formula as text).
    Equations:
        See the module docstring.
    """
    st, ideal = result.stations, result.ideal_points
    cold, _ = gas_properties(result.inputs.gas_model)
    T0, T2 = st["0"].T, st["2"].T
    T2s = T0 * (st["2"].P / st["0"].P) ** ((cold.k - 1.0) / cold.k)  # ideal diffuser exit temperature at P2
    diffuser = (T2s - T0) / (T2 - T0)
    compressor = (ideal["3s"].T - T2) / (st["3"].T - T2)
    combustor = 1.0 - st["4"].P / st["3"].P
    turbine = (st["4"].T - st["5"].T) / (st["4"].T - ideal["5s"].T)
    nozzle = (st["5"].T - st["6"].T) / (st["5"].T - ideal["6s"].T)
    return {
        "diffuser": (diffuser, f"(T2s - T0)/(T2 - T0) = ({T2s:.1f} - {T0:.1f})/({T2:.1f} - {T0:.1f}) = {diffuser:.3f}"),
        "compressor": (compressor, f"(T3s - T2)/(T3 - T2) = ({ideal['3s'].T:.1f} - {T2:.1f})/({st['3'].T:.1f} - "
                                   f"{T2:.1f}) = {compressor:.3f}"),
        "combustor": (combustor, f"1 - P4/P3 = 1 - {st['4'].P:.1f}/{st['3'].P:.1f} = {combustor:.3f}"),
        "turbine": (turbine, f"(T4 - T5)/(T4 - T5s) = ({st['4'].T:.1f} - {st['5'].T:.1f})/({st['4'].T:.1f} - "
                             f"{ideal['5s'].T:.1f}) = {turbine:.3f}"),
        "nozzle": (nozzle, f"(T5 - T6)/(T5 - T6s) = ({st['5'].T:.1f} - {st['6'].T:.1f})/({st['5'].T:.1f} - "
                           f"{ideal['6s'].T:.1f}) = {nozzle:.3f}"),
    }


def guess_points(guess_number):
    """Return the points for a correct identification on the given guess (1 = first)."""
    if guess_number <= len(GUESS_POINTS):
        return GUESS_POINTS[guess_number - 1]
    return LATE_GUESS_POINTS


def hint(fault, result, wrong_guess, wrong_guesses):
    """Explain a wrong guess and point to the station data that reveal the fault.

    Inputs:
        fault: the true Fault.
        result: CycleResult of the test engine.
        wrong_guess: the component just guessed.
        wrong_guesses: number of wrong guesses so far (1 = this is the first).
    Output:
        Text with the attempt's numbers. From the second wrong guess on, it also
        works out the faulty component's value.
    """
    implied = implied_values(result)
    nominal = nominal_values()
    value, formula = implied[wrong_guess]
    healthy = (
        f"Not the {wrong_guess}: {QUANTITY_NAMES[wrong_guess]} = {formula}, which matches its healthy "
        f"{nominal[wrong_guess]:.2f}."
    )
    pointer = f" Look at {STATION_POINTERS[fault.component]}."
    if wrong_guesses >= 2:
        _, fault_formula = implied[fault.component]
        pointer += f" Worked out: {fault_formula} (healthy {nominal[fault.component]:.2f})."
    return healthy + pointer


def _consequence(fault, result, healthy):
    """Describe what the fault did to the engine, with numbers from the attempt and a healthy engine."""
    st, hs = result.stations, healthy.stations
    thrust, healthy_thrust = result.performance.thrust / 1000.0, healthy.performance.thrust / 1000.0
    if fault.component == "diffuser":
        return (f"Poor ram recovery left P2 = {st['2'].P:.1f} kPa instead of {hs['2'].P:.1f} kPa, so every pressure "
                f"downstream was lower and thrust fell from {healthy_thrust:.1f} to {thrust:.1f} kN.")
    if fault.component == "compressor":
        return (f"The compressor needed more work for the same pressure ratio (w_c = {result.w_c:.0f} vs "
                f"{healthy.w_c:.0f} kJ/kg) and delivered hotter air (T3 = {st['3'].T:.0f} vs {hs['3'].T:.0f} K); the "
                f"turbine had to extract more, so P5 fell to {st['5'].P:.0f} kPa (healthy {hs['5'].P:.0f}) and thrust "
                f"from {healthy_thrust:.1f} to {thrust:.1f} kN.")
    if fault.component == "combustor":
        return (f"The combustor lost {100 * (1 - st['4'].P / st['3'].P):.1f} % of its pressure (P4 = {st['4'].P:.0f} "
                f"vs P3 = {st['3'].P:.0f} kPa), so less pressure was left to expand in the turbine and nozzle and "
                f"thrust fell from {healthy_thrust:.1f} to {thrust:.1f} kN.")
    if fault.component == "turbine":
        return (f"A less efficient turbine needs a bigger pressure drop for the same work, so P5 fell to "
                f"{st['5'].P:.0f} kPa (healthy {hs['5'].P:.0f}) while T5 stayed at {st['5'].T:.0f} K, and thrust fell "
                f"from {healthy_thrust:.1f} to {thrust:.1f} kN.")
    return (f"The nozzle turned less of its enthalpy drop into jet speed (V6 = {st['6'].V:.0f} vs {hs['6'].V:.0f} "
            f"m/s, exit T6 = {st['6'].T:.0f} vs {hs['6'].T:.0f} K) while every upstream station was normal, and "
            f"thrust fell from {healthy_thrust:.1f} to {thrust:.1f} kN.")


def debrief(fault, guesses, result):
    """Debrief a solved diagnosis.

    Inputs:
        fault: the true Fault.
        guesses: components guessed, in order; the last one is correct.
        result: CycleResult of the test engine.
    Output:
        Debrief.
    """
    count = len(guesses)
    points = guess_points(count)
    healthy = steady_point(*healthy_engine())
    implied = implied_values(result)
    nominal = nominal_values()
    criteria = (
        Criterion("Faulty component identified", f"{guesses[-1]} (guess {count})", fault.component,
                  guesses[-1] == fault.component),
    )
    breakdown = (
        ScoreItem("Identification", points, MAX_POINTS,
                  f"correct on guess {count}: 100, 70, 45, 25 or 10 points for guesses 1 to 5+"),
    )
    others = "; ".join(
        f"{component} {implied[component][0]:.3f} (healthy {nominal[component]:.2f})"
        for component in COMPONENTS if component != fault.component
    )
    explanation = (
        f"The {fault.component} was degraded: {QUANTITY_NAMES[fault.component]} = {fault.value:.3f} instead of "
        f"{nominal[fault.component]:.2f}. The station data show it: {implied[fault.component][1]}. Every other "
        f"component works out at its healthy value ({others}). {_consequence(fault, result, healthy)}"
    )
    return Debrief(
        mission_id=DIAGNOSIS.id,
        passed=guesses[-1] == fault.component,
        score=total(breakdown),
        summary=f"Identified the degraded {fault.component} on guess {count}.",
        criteria=criteria,
        breakdown=breakdown,
        explanation=explanation,
    )
