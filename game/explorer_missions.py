"""Follow the Air and First Flight, Explorer missions (SPEC 15.5). Pure functions.

Follow the Air: tap the parts in the order the air travels through them; each right
tap shows what that part does to the air, from run_cycle's stations.

First Flight: push the power lever until the engine's thrust passes the "needed to
take off" line of the simple aircraft model (realworld/models.py). Only the steady
point after the spool-up counts, as in every mission. Stars, never a harsh failure:
any take-off earns at least one star, and just enough push (less fuel) earns three.
"""

from dataclasses import dataclass

from game.missions import steady_point
from realworld import models

AIR_ORDER = ("inlet", "compressor", "combustor", "turbine", "nozzle")
NOT_ON_THE_AIR_PATH = ("shaft", "fuel_line")
FLIGHT_START_THROTTLE = 0  # %, First Flight starts at idle
JUST_ENOUGH = 1.15  # -, thrust within 15 % above the line earns three stars
ENOUGH = 1.30  # -, within 30 % earns two
N_PER_KN = 1000.0


# --- Follow the Air ------------------------------------------------------------------------------------


def follow_tap(done, part):
    """Check one tap.

    Inputs:
        done: the parts already tapped in the right order.
        part: the part tapped.
    Output:
        (right, done): right when `part` is the next part of the air's path; done gains it.
    """
    done = tuple(done)
    if len(done) < len(AIR_ORDER) and part == AIR_ORDER[len(done)]:
        return True, done + (part,)
    return False, done


def follow_finished(done):
    """Return True once every part of the air's path has been tapped in order."""
    return tuple(done) == AIR_ORDER


def follow_stars(wrong_taps):
    """Stars for Follow the Air: three with no wrong taps, two with up to two, else one."""
    return 3 if wrong_taps == 0 else 2 if wrong_taps <= 2 else 1


def air_step(result, part):
    """Return what a part does to the air: T and P before and after it [K, kPa], from a CycleResult."""
    before = {"inlet": "0", "compressor": "2", "combustor": "3", "turbine": "4", "nozzle": "5"}[part]
    after = {"inlet": "2", "compressor": "3", "combustor": "4", "turbine": "5", "nozzle": "6"}[part]
    a, b = result.stations[before], result.stations[after]
    return {"T_in": a.T, "T_out": b.T, "P_in": a.P, "P_out": b.P, "V_out": b.V}


# --- First Flight ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FlightResult:
    """A First Flight attempt: thrust and the take-off line [kN], whether it took off, and the stars."""

    thrust: float
    required: float
    took_off: bool
    stars: int


def flight_check(design, throttle, mass=models.ILLUSTRATIVE_JET_MASS):
    """Score the steady point at a throttle setting against the simple take-off model.

    Inputs:
        design: EngineInputs the Explorer level runs.
        throttle: power lever [%].
        mass: aircraft mass [kg] (the illustrative small jet).
    Output:
        FlightResult (stars 0 when it does not take off yet).
    """
    thrust = steady_point(design, throttle).performance.thrust / N_PER_KN
    required = models.takeoff_thrust_required(mass) / N_PER_KN
    took_off = thrust >= required
    if not took_off:
        stars = 0
    else:
        margin = thrust / required
        stars = 3 if margin < JUST_ENOUGH else 2 if margin < ENOUGH else 1
    return FlightResult(thrust, required, took_off, stars)


def least_takeoff_throttle(design, mass=models.ILLUSTRATIVE_JET_MASS):
    """Return the smallest whole-percent throttle that takes off, or None (the mission is achievable if not None)."""
    for throttle in range(0, 101):
        if flight_check(design, throttle, mass).took_off:
            return throttle
    return None
