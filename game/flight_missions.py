"""The Test Flight missions: goals, scoring and the facts behind each debrief (SPEC 17.8). Pure functions.

The browser sends a 1 Hz flight log (game/flight_pilots.LOG_FIELDS). Nothing it claims is
taken on trust: whether the goal was reached is read from the log here, and every engine
number in a debrief is recomputed with run_cycle (analysis/flight_table.run_at).

Scores are engineering quantities measured against the best flight that the scripted
pilots find with the same engine, engine count and fuel load:
    climbs: 60 points for reaching the height, 40 for the fuel used;
    cruise: 100 points for the fuel used (least fuel = 100, 25 % more = the pass mark);
    landing: sink rate 40, touchdown point 30, touchdown speed 30.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

from analysis import flight_table
from game.flight_pilots import LOG_FIELDS, Climber, Cruiser, record
from game.scoring import Criterion, ScoreItem
from realworld import flight_model as fm

FREE = "free"
CLIMB = "climb_3000"
THIN_AIR = "thin_air"
CRUISE = "cruise"
LANDING = "landing"
LEVEL_MISSIONS = {  # SPEC 17.8
    "explorer": (CLIMB, LANDING),
    "pilot": (CLIMB, THIN_AIR, CRUISE, LANDING),
    "engineer": (CLIMB, THIN_AIR, CRUISE, LANDING),
}
HEIGHTS = {CLIMB: 3000.0, THIN_AIR: 11000.0}  # m
CRUISE_HEIGHT = 8000.0  # m, where the cruise mission starts
CRUISE_SPEED = 200.0  # m/s at its start
CRUISE_THROTTLE = 0.6  # -, at its start
CRUISE_DISTANCE = 120000.0  # m to the waypoint
CRUISE_BEARING = math.radians(40.0)  # rad right of the starting heading, so flying on without steering misses it
WAYPOINT = (CRUISE_DISTANCE * math.cos(CRUISE_BEARING), CRUISE_DISTANCE * math.sin(CRUISE_BEARING))
WAYPOINT_RADIUS = 2000.0  # m
HEIGHT_MARGIN = 200.0  # m the cruise may end below its start (a long glide must not count as saved fuel)
FUEL_LIMIT = 1.25  # -, fuel used over the best that still passes the cruise
# Where the landing mission starts [m, m, m/s]. The path is shallow (1.4 degrees) because the aircraft has no flaps or
# airbrakes and an idling engine still pushes with about 5 kN: on a steeper path it would gain speed all the way down.
APPROACH_X, APPROACH_HEIGHT, APPROACH_SPEED = -5000.0, 120.0, 75.0
LANDING_ENGINES = 1  # with two idling engines the thrust exceeds the drag, and the aircraft cannot slow down
APPROACH_THROTTLE = 0.15  # -
TOUCHDOWN_ZONE = 0.5  # -, share of the runway in which the wheels should touch
STOPPED = 0.5  # m/s
TIME_MAX = 5400.0  # s of flight a log may hold
CLIMB_SPEEDS = (90.0, 110.0, 130.0, 150.0, 175.0, 200.0, 225.0)  # m/s tried by the reference climb
CRUISE_SPEEDS = (140.0, 160.0, 180.0, 200.0, 220.0, 240.0)  # m/s tried by the reference cruise
CRUISE_HEIGHTS = (8000.0, 9500.0, 11000.0)  # m
CLOSE = 1.05  # -, fuel within this factor of the best counts as "as good as it gets"


@dataclass(frozen=True)
class Best:
    """The best reference flight: fuel burned [kg], its speed [m/s] and height [m]."""

    fuel: float
    speed: float
    height: float


@dataclass(frozen=True)
class Result:
    """A judged flight.

    Fields:
        mission: mission key. passed. score [0-100]. stars: 0-3 (Explorer).
        criteria: tuple of Criterion. breakdown: tuple of ScoreItem.
        outcome: "reached", "short" (ended before the goal), "crashed" or "flameout".
        reasons: keys of the explanations that apply, most important first.
        values: the numbers the debrief's text uses (SI units).
    """

    mission: str
    passed: bool
    score: float
    stars: int
    criteria: tuple
    breakdown: tuple
    outcome: str
    reasons: tuple
    values: dict


def start(mission, fuel):
    """Return (State, throttle) at the start of a mission."""
    if mission == CRUISE:
        state = fm.State(h=CRUISE_HEIGHT, V=CRUISE_SPEED, power=CRUISE_THROTTLE, fuel=fuel, on_ground=False,
                         alpha=math.radians(2.0))
        return state, CRUISE_THROTTLE
    if mission == LANDING:
        slope = -math.atan2(APPROACH_HEIGHT, -APPROACH_X)
        state = fm.State(x=APPROACH_X, h=APPROACH_HEIGHT, V=APPROACH_SPEED, gamma=slope, hold=slope,
                         power=APPROACH_THROTTLE, fuel=fuel, on_ground=False, alpha=math.radians(5.0))
        return state, APPROACH_THROTTLE
    return fm.start_on_runway(fuel), 0.0


def goal(mission):
    """Return the mission's goal for the browser, which only uses it to guide the player and end the flight."""
    if mission in HEIGHTS:
        return {"type": "height", "height": HEIGHTS[mission]}
    if mission == CRUISE:
        return {"type": "waypoint", "x": WAYPOINT[0], "y": WAYPOINT[1], "radius": WAYPOINT_RADIUS,
                "floor": CRUISE_HEIGHT - HEIGHT_MARGIN}
    return {"type": "land"}


def finished(mission, state):
    """Return True when a State ends the mission."""
    if mission in HEIGHTS:
        return state.h >= HEIGHTS[mission]
    if mission == CRUISE:
        return math.hypot(WAYPOINT[0] - state.x, WAYPOINT[1] - state.y) <= WAYPOINT_RADIUS
    return state.on_ground and (state.V < STOPPED or state.overrun)


# --- The log ---------------------------------------------------------------------------------------------


def read_log(rows):
    """Turn a browser log into a list of dicts by LOG_FIELDS; raise ValueError if it is not one."""
    if not isinstance(rows, list) or not 2 <= len(rows) <= TIME_MAX + 3:
        raise ValueError("not a flight log")
    log = []
    for row in rows:
        if not isinstance(row, list) or len(row) != len(LOG_FIELDS):
            raise ValueError("a log row has the wrong length")
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in row):
            raise ValueError("a log row has a value that is not a number")
        log.append(dict(zip(LOG_FIELDS, row)))
    return log


# --- The best flights ----------------------------------------------------------------------------------------


@lru_cache(maxsize=64)
def best_climb(table, aircraft, engines, fuel, height):
    """Return the Best constant-speed climb to a height, or None if the aircraft cannot get there."""
    flight = fm.Flight(aircraft, table, engines)
    if not fm.takeoff_check(flight, fuel).possible:
        return None
    found = []
    for speed in CLIMB_SPEEDS:
        state = fm.start_on_runway(fuel)
        record(flight, state, Climber(flight, speed), TIME_MAX, lambda now: now.h >= height or not now.lit)
        if state.h >= height:
            found.append(Best(fuel - state.fuel, speed, height))
    return min(found, key=lambda item: item.fuel, default=None)


@lru_cache(maxsize=64)
def best_cruise(table, aircraft, engines, fuel):
    """Return the Best flight to the waypoint over a grid of speeds and heights, or None."""
    flight = fm.Flight(aircraft, table, engines)
    found = []
    for height in CRUISE_HEIGHTS:
        for speed in CRUISE_SPEEDS:
            state, _ = start(CRUISE, fuel)
            mass = aircraft.empty_mass + fuel
            if fm.trim_power(flight, mass, height, speed) is None:
                continue
            record(flight, state, Cruiser(flight, WAYPOINT, height, speed), TIME_MAX,
                   lambda now: finished(CRUISE, now) or not now.lit)
            if finished(CRUISE, state) and state.h >= CRUISE_HEIGHT - HEIGHT_MARGIN:
                found.append(Best(fuel - state.fuel, speed, height))
    return min(found, key=lambda item: item.fuel, default=None)


def burn_per_km(flight, mass, h, V):
    """Return the fuel burned per kilometer in level flight at trim [kg/km], or None if the thrust is not enough."""
    power = fm.trim_power(flight, mass, h, V)
    if power is None:
        return None
    return flight.engines * flight.table.at(power, h, V).m_dot_f / V * 1000.0  # (dm/dt)/V


# --- Judging ---------------------------------------------------------------------------------------------------


def _engine_facts(flight, log):
    """Return run_cycle's numbers at rest on the ground and at the end of the flight."""
    design = flight.table.design
    ground = flight_table.run_at(design, 1.0, 0.0, 0.0)
    last = log[-1]
    top = flight_table.run_at(design, 1.0, last["h"], last["V"])
    rho_ground, _ = fm.air(0.0)
    rho_top, _ = fm.air(last["h"])
    count = flight.engines
    return {"F_ground": count * ground.performance.thrust, "F_top": count * top.performance.thrust,
            "air_ground": count * ground.inputs.m_dot_a, "air_top": count * top.inputs.m_dot_a,
            "rho_share": rho_top / rho_ground, "h": last["h"], "V": last["V"],
            "specific_ground": ground.performance.thrust / ground.inputs.m_dot_a,
            "specific_top": top.performance.thrust / top.inputs.m_dot_a}


def _outcome(log, reached):
    """Return how the flight ended."""
    if reached:
        return "reached"
    if log[-1]["crashed"]:
        return "crashed"
    return "flameout" if not log[-1]["lit"] else "short"


def _average(log, key):
    """Return the time average of a log value (rows are one second apart)."""
    return sum(row[key] for row in log) / len(log)


def _judge_climb(flight, mission, log):
    height = HEIGHTS[mission]
    reached = log[-1]["h"] >= height and not log[-1]["crashed"]
    engine = flight.table.design
    hottest = max(fm_T4(flight, row["power"]) for row in log)
    cool = hottest <= engine.T_blade_limit
    burned = log[0]["fuel"] - log[-1]["fuel"]
    best = best_climb(flight.table, flight.aircraft, flight.engines, log[0]["fuel"], height)
    stalled = any(row["stalled"] for row in log)
    flying = [row for row in log if not row["on_ground"]] or log
    values = {**_engine_facts(flight, log), "goal": height, "burned": burned, "time": log[-1]["t"], "T4": hottest,
              "limit": engine.T_blade_limit, "V_mean": _average(flying, "V"), "throttle": _average(flying, "throttle")}
    fuel_points = 0.0
    reasons = ["thin"]
    if best:
        values.update(best=best.fuel, V_best=best.speed, more=burned / best.fuel - 1.0)
        if reached:
            fuel_points = 40.0 * min(best.fuel / burned, 1.0)
            if burned <= CLOSE * best.fuel:
                reasons.append("climb_good")
            elif values["throttle"] < 0.9:
                reasons.append("climb_throttle")
            elif values["V_mean"] > 1.1 * best.speed:
                reasons.append("climb_fast")
            elif values["V_mean"] < 0.9 * best.speed:
                reasons.append("climb_slow")
            else:
                reasons.append("climb_path")
    if not cool:
        reasons.append("hot")
    criteria = (Criterion("height", f"{log[-1]['h']:,.0f} m", f"{height:,.0f} m", reached),
                Criterion("heat", f"{hottest:,.0f} K", f"at most {engine.T_blade_limit:,.0f} K", cool))
    breakdown = (ScoreItem("height", 60.0 * min(max(log[-1]["h"], 0.0) / height, 1.0) if not log[-1]["crashed"] else 0.0,
                           60.0, f"{log[-1]['h']:,.0f} of {height:,.0f} m"),
                 ScoreItem("fuel", fuel_points, 40.0,
                           f"best {best.fuel:,.0f} kg / yours {burned:,.0f} kg" if best else "no reference: this aircraft cannot climb there"))
    stars = (1 + (not stalled) + bool(best and burned <= 1.25 * best.fuel)) if reached else 0
    return reached and cool, stars, criteria, breakdown, _outcome(log, reached), reasons, values


def fm_T4(flight, power):
    """Return T4 [K] at a power level (the table's own definition)."""
    return flight.table.at(power, 0.0, 0.0).T4


def _judge_cruise(flight, log):
    last, first = log[-1], log[0]
    arrived = math.hypot(WAYPOINT[0] - last["x"], WAYPOINT[1] - last["y"]) <= WAYPOINT_RADIUS * 1.01
    high = last["h"] >= CRUISE_HEIGHT - HEIGHT_MARGIN
    burned = first["fuel"] - last["fuel"]
    best = best_cruise(flight.table, flight.aircraft, flight.engines, first["fuel"])
    travelled = sum(math.hypot(b["x"] - a["x"], b["y"] - a["y"]) for a, b in zip(log, log[1:]))
    V, h = travelled / max(last["t"] - first["t"], 1.0), _average(log, "h")
    values = {**_engine_facts(flight, log), "burned": burned, "time": last["t"], "V_mean": V, "h_mean": h,
              "left": math.hypot(WAYPOINT[0] - last["x"], WAYPOINT[1] - last["y"]), "distance": travelled,
              "detour": travelled / CRUISE_DISTANCE - 1.0}
    reasons, points = [], 0.0
    frugal = bool(best) and burned <= FUEL_LIMIT * best.fuel
    if best:
        values.update(best=best.fuel, V_best=best.speed, h_best=best.height, more=burned / best.fuel - 1.0)
        if arrived and high:
            points = min(100.0 * best.fuel / max(burned, 1e-6), 100.0)
            mass = flight.aircraft.empty_mass + first["fuel"]
            here, there = burn_per_km(flight, mass, h, V), burn_per_km(flight, mass, h, best.speed)
            top = burn_per_km(flight, mass, best.height, best.speed)
            costs = {"detour": values["detour"],
                     "speed": here / there - 1.0 if here and there else 0.0,
                     "height": there / top - 1.0 if there and top else 0.0}
            worst = max(costs, key=costs.get)
            if burned <= CLOSE * best.fuel:
                reasons.append("cruise_good")
            elif costs[worst] < 0.02 and abs(V / best.speed - 1.0) < 0.05:
                reasons.append("cruise_uneven")
            elif worst == "speed" or costs[worst] < 0.02:
                reasons.append("cruise_fast" if V > best.speed else "cruise_slow")
                if V > best.speed and here and there and last["V"] > best.speed + 5.0:  # speed is paid for in fuel too
                    performance = flight_table.run_at(flight.table.design, _average(log, "power"), h, V).performance
                    energy = mass * (last["V"] ** 2 - best.speed ** 2) / 2.0  # J, more than the best flight ends with
                    values.update(steady=here / there - 1.0, V_end=last["V"],
                                  speedup=performance.m_dot_f / performance.thrust * energy / V if performance.thrust > 0.0 else 0.0)
                    reasons.append("cruise_speedup")
            else:
                reasons.append("cruise_" + worst)
    else:
        reasons.append("cruise_weak")
    reasons.append("cruise_rule")
    criteria = (Criterion("arrive", f"{values['left'] / 1000.0:,.1f} km away", f"within {WAYPOINT_RADIUS / 1000.0:g} km", arrived),
                Criterion("floor", f"{last['h']:,.0f} m", f"at least {CRUISE_HEIGHT - HEIGHT_MARGIN:,.0f} m", high),
                Criterion("fuel", f"{burned:,.0f} kg", f"at most {FUEL_LIMIT * best.fuel:,.0f} kg" if best else "-", frugal))
    breakdown = (ScoreItem("fuel", points, 100.0, f"best {best.fuel:,.0f} kg / yours {burned:,.0f} kg" if best else "-"),)
    reached = arrived and high and not last["crashed"]
    return reached and frugal, 0, criteria, breakdown, _outcome(log, reached), reasons, values


def _judge_landing(flight, log, simple):
    """simple (Explorer): a soft touchdown on the runway is enough; stopping on it is not required."""
    craft = flight.aircraft
    last = log[-1]
    touch = next((index for index, row in enumerate(log) if row["touch_V"] > 0.0 or row["crashed"]), None)
    at = log[touch] if touch is not None else last
    if at["touch_V"] > 0.0:  # the physics' own record of the touchdown, not the nearest 1 Hz sample
        at = {**at, "x": at["touch_x"], "y": at["touch_y"]}
        before, sink = {**at, "V": at["touch_V"]}, at["touch_sink"]
    else:
        before = log[max((touch or len(log)) - 1, 0)]
        sink = max(-before["V"] * math.sin(before["gamma"]), 0.0)
    stall = fm.stall_speed(craft, craft.empty_mass + at["fuel"])
    down = touch is not None and not last["crashed"]
    on_runway = down and 0.0 <= at["x"] <= craft.runway_length and abs(at["y"]) <= craft.runway_width / 2.0
    stays = down and 0.0 <= last["x"] <= craft.runway_length and abs(last["y"]) <= craft.runway_width / 2.0
    stopped = down and last["on_ground"] and last["V"] < STOPPED
    soft = down and sink <= craft.sink_limit
    idle = flight_table.run_at(flight.table.design, 0.0, 0.0, before["V"])
    values = {**_engine_facts(flight, log), "sink": sink, "sink_limit": craft.sink_limit, "V_touch": before["V"],
              "V_stall": stall, "x_touch": at["x"], "roll": last["x"] - at["x"], "runway": craft.runway_length,
              "time": last["t"], "burned": log[0]["fuel"] - last["fuel"], "F_idle": flight.engines * max(idle.performance.thrust, 0.0),
              "x_stop": last["x"]}
    ok = on_runway and soft and (simple or (stays and stopped))
    zone = craft.runway_length * TOUCHDOWN_ZONE
    share = fm.clamp(1.0 - max(sink - 1.0, 0.0) / (craft.sink_limit - 1.0), 0.0, 1.0)  # 1 m/s or less: full points
    place = fm.clamp(1.0 - max(at["x"] - zone / 2.0, 0.0) / zone, 0.0, 1.0)
    slow = fm.clamp(1.0 - max(before["V"] / stall - 1.35, 0.0) / 0.35, 0.0, 1.0)  # up to 1.35 stall speeds: full points
    counted = 1.0 if on_runway else 0.0
    breakdown = (ScoreItem("sink", 40.0 * share * counted, 40.0, f"{sink:.1f} m/s"),
                 ScoreItem("place", 30.0 * place * counted, 30.0, f"{at['x']:,.0f} m down the runway"),
                 ScoreItem("speed", 30.0 * slow * counted, 30.0, f"{before['V'] / stall:.2f} times the stall speed"))
    criteria = (Criterion("runway", f"{at['x']:,.0f} m" if touch is not None else "-", f"0 to {craft.runway_length:,.0f} m, on the runway", on_runway),
                Criterion("sink", f"{sink:.1f} m/s", f"at most {craft.sink_limit:.1f} m/s", soft),
                Criterion("stop", f"{last['V']:.0f} m/s", "stopped on the runway", stays and stopped))
    if last["crashed"] or not down:
        reasons = ["land_crash" if last["crashed"] else "land_not_down"]
    else:
        reasons = [] if soft else ["land_hard"]
        reasons += ["land_off"] if not (on_runway and (stays or simple)) else []
        reasons += ["land_fast"] if before["V"] > 1.5 * stall else []
        reasons = reasons or ["land_good"]
    reasons.append("land_energy" if down else "land_idle")
    stars = (1 + (share > 0.5) + (place > 0.5)) if ok else 0
    outcome = "reached" if ok else _outcome(log, False)
    return ok, stars, criteria, breakdown, outcome, reasons, values


def judge(mission, flight, rows, simple=False):
    """Score a flight log.

    Inputs:
        mission: mission key. flight: the Flight that was flown. rows: the browser's log.
        simple: judge by the Explorer version's rules.
    Output:
        Result.
    """
    log = read_log(rows)
    if mission in HEIGHTS:
        judged = _judge_climb(flight, mission, log)
    elif mission == CRUISE:
        judged = _judge_cruise(flight, log)
    else:
        judged = _judge_landing(flight, log, simple)
    passed, stars, criteria, breakdown, outcome, reasons, values = judged
    score = sum(item.points for item in breakdown)
    return Result(mission, passed, score, int(stars), criteria, breakdown, outcome, tuple(reasons), values)
