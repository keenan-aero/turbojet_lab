"""The flight equations of Test Flight: the Python reference (SPEC 17.5). Pure functions.

EMPIRICAL MODEL, kept apart from the validated cycle: a point-mass aircraft with a
linear lift curve, a drag polar and arcade handling on top of the real engine
(analysis/flight_table.py). ui/frontend/flight_physics.js is the same model in
JavaScript, step for step; tests/test_browser_flight.py compares the two. Every aircraft
number is in realworld/aircraft.py with its source.

Equations (wind axes, flat Earth, no wind):
    L = q*S*C_L, D = q*S*C_D, q = rho*V^2/2
    C_L = a*(alpha - alpha_0) up to the stall angle; past it lift falls (stalled_lift)
    C_D = C_D0 + k*C_L^2 + C_Dwave, k = 1/(pi*e*AR)
    m*dV/dt = T*cos(alpha) - D - W*sin(gamma)
    m*V*dgamma/dt = (L + T*sin(alpha))*cos(phi) - W*cos(gamma)
    m*V*cos(gamma)*dchi/dt = (L + T*sin(alpha))*sin(phi)
    dm/dt = -(fuel flow of all engines)
On the ground the wheels carry N = W - L - T*sin(alpha) and drag with mu*N.

Handling (arcade, not a model of any aircraft's controls): the stick asks for a load
factor, so pulling tightens the climb; with the stick centered the aircraft holds its
flight path and bank. With auto-leveling it returns gently to level flight.
The atmosphere is thermo/atmosphere.py.
"""

import math
from dataclasses import asdict, dataclass, field, replace

from realworld import data
from thermo.atmosphere import ambient_conditions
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
    J_PER_KJ,
    K_AIR,
    R_AIR,
)

DT = 1.0 / 60.0  # s, fixed physics step (the browser uses the same)
G = data.value("standard_gravity")  # m/s^2


@dataclass(frozen=True)
class Handling:
    """Arcade handling constants: chosen for feel, not physics (SPEC 17.5)."""

    roll_rate: float = math.radians(60.0)  # rad/s at full stick
    bank_max: float = math.radians(75.0)  # rad
    climb_max: float = math.radians(60.0)  # rad, steepest flight path
    pull_up: float = 1.5  # g above the hold value at full aft stick
    push_down: float = 1.0  # g below it at full forward stick
    load_min: float = -1.0  # g
    load_max: float = 4.0  # g
    alpha_lag: float = 0.25  # s, time to take up a new angle of attack
    hold_time: float = 0.8  # s, time to return to the held flight path
    level_time: float = 2.5  # s, auto-leveling time constant
    alpha_ground: float = math.radians(1.0)  # rad, attitude on three wheels
    alpha_rotate: float = math.radians(11.0)  # rad added by full aft stick on the runway
    rotate_speed: float = 45.0  # m/s, the tail has full authority above this speed
    steer_rate: float = math.radians(12.0)  # rad/s, nose-wheel steering
    stick_dead: float = 0.02  # -, a smaller deflection counts as centered
    limiter_band: float = 0.03  # Mach below the limit over which power is taken off
    overspeed_drag: float = 1.0  # C_D per Mach above the limit: stops a dive from leaving the model


HANDLING = Handling()


@dataclass
class Controls:
    """What the pilot asks for: throttle 0-1, pitch and roll -1 to 1, brakes, auto-leveling."""

    throttle: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    brake: bool = False
    level: bool = False


@dataclass
class State:
    """The aircraft's state.

    Fields:
        t [s]; x north, y east, h above sea level [m]; V [m/s]; gamma climb angle, chi heading,
        bank, alpha, hold (the flight path kept with the stick centered) [rad]; power [-];
        fuel [kg]; on_ground, lit (engine burning), crashed.
        stalled, limited (the Mach limiter is cutting power), overrun (rolling off the runway).
        touchdown: {"sink", "V", "x", "y", "bank", "hard"} of the latest landing, or None.
        thrust, drag, lift [N], fuel_flow [kg/s], mach, load [g]: values of the last step, for display.
    """

    t: float = 0.0
    x: float = 0.0
    y: float = 0.0
    h: float = 0.0
    V: float = 0.0
    gamma: float = 0.0
    chi: float = 0.0
    bank: float = 0.0
    alpha: float = 0.0
    hold: float = 0.0
    power: float = 0.0
    fuel: float = 0.0
    on_ground: bool = True
    lit: bool = True
    crashed: bool = False
    stalled: bool = False
    limited: bool = False
    overrun: bool = False
    touchdown: dict | None = None
    thrust: float = 0.0
    drag: float = 0.0
    lift: float = 0.0
    fuel_flow: float = 0.0
    mach: float = 0.0
    load: float = 1.0


@dataclass(frozen=True)
class Flight:
    """What flies: the aircraft, the engine table, the number of engines and the handling."""

    aircraft: object
    table: object
    engines: int = 1
    handling: Handling = field(default_factory=Handling)


# --- Aerodynamics ----------------------------------------------------------------------------------


def air(h):
    """Return (density [kg/m^3], speed of sound [m/s]) on a standard day."""
    T, P = ambient_conditions(h)
    return P / (R_AIR * T), math.sqrt(K_AIR * R_AIR * J_PER_KJ * T)  # rho = P/(R*T); a = sqrt(k*R*T)


def lift_coefficient(aircraft, alpha):
    """Return C_L: linear up to +-C_L,max, then falling towards stalled_lift*C_L,max."""
    linear = aircraft.lift_slope * (alpha - aircraft.alpha_zero)
    top = aircraft.CL_max
    if abs(linear) <= top:
        return linear
    past = (abs(linear) - top) / aircraft.lift_slope  # rad beyond the stall angle
    share = max(1.0 - (1.0 - aircraft.stalled_lift) * past / aircraft.stall_span, aircraft.stalled_lift)
    return math.copysign(top * share, linear)


def wave_drag(aircraft, CL, mach):
    """Return the transonic drag rise C_Dwave (Korn equation with Lock's fourth-power law)."""
    cos_sweep = math.cos(aircraft.sweep)
    M_dd = (aircraft.korn / cos_sweep - aircraft.thickness / cos_sweep**2
            - abs(CL) / (10.0 * cos_sweep**3))  # M_dd = kappa/cos - (t/c)/cos^2 - C_L/(10*cos^3)
    M_crit = M_dd - (0.1 / 80.0) ** (1.0 / 3.0)  # where dC_D/dM = 0.1 on C_D = 20*(M - M_crit)^4
    return 20.0 * (mach - M_crit) ** 4 if mach > M_crit else 0.0


def drag_coefficient(aircraft, CL, mach=0.0):
    """Return C_D = C_D0 + k*C_L^2 + C_Dwave."""
    return aircraft.CD0 + aircraft.k * CL * CL + wave_drag(aircraft, CL, mach)


def stall_angle(aircraft):
    """Return the angle of attack where the linear lift curve reaches C_L,max [rad]."""
    return aircraft.alpha_zero + aircraft.CL_max / aircraft.lift_slope


# --- One step ----------------------------------------------------------------------------------------


def clamp(value, low, high):
    """Limit a value to [low, high]."""
    return min(max(value, low), high)


def approach(value, target, dt, time):
    """Move towards a target with a first-order lag (exact for a constant target)."""
    return target + (value - target) * math.exp(-dt / time)


def start_on_runway(fuel):
    """Return the state at the start of the runway: at rest, engine idling."""
    return State(fuel=fuel, alpha=HANDLING.alpha_ground)


def step(flight, state, controls, dt=DT, ground=lambda x, y: 0.0):
    """Advance the flight by one fixed step (changes and returns `state`).

    Inputs:
        flight: Flight. state: State. controls: Controls. dt: step [s].
        ground: function(x, y) giving the terrain height [m].
    """
    if state.crashed:
        return state
    craft, feel = flight.aircraft, flight.handling
    rho, sound = air(state.h)
    V = state.V
    state.mach = mach = V / sound

    # Engine: Mach limiter, spool lag, thrust and fuel
    allowed = clamp((craft.mach_max - mach) / feel.limiter_band, 0.0, 1.0)
    state.limited = controls.throttle > allowed
    state.lit = state.lit and state.fuel > 0.0  # an empty tank is a flameout
    target = min(controls.throttle, allowed) if state.lit else 0.0
    state.power = approach(state.power, target, dt, flight.table.tau)  # the SPEC 5 lag, in power
    thrust = fuel_flow = 0.0
    if state.lit:
        point = flight.table.at(state.power, state.h, V)
        thrust, fuel_flow = flight.engines * point.thrust, flight.engines * point.m_dot_f
    mass = craft.empty_mass + state.fuel
    state.fuel = max(state.fuel - fuel_flow * dt, 0.0)
    weight = mass * G
    force = 0.5 * rho * V * V * craft.wing_area  # q*S
    stick = controls.pitch if abs(controls.pitch) > feel.stick_dead else 0.0

    # Attitude: what angle of attack the pilot is asking for
    top_alpha = stall_angle(craft) + craft.stall_span
    if state.on_ground:
        state.bank = 0.0
        authority = clamp(V / feel.rotate_speed, 0.0, 1.0)
        wanted = feel.alpha_ground + max(stick, 0.0) * authority * feel.alpha_rotate
    else:
        if abs(controls.roll) > feel.stick_dead:
            state.bank = clamp(state.bank + controls.roll * feel.roll_rate * dt, -feel.bank_max, feel.bank_max)
        elif controls.level:
            state.bank = approach(state.bank, 0.0, dt, feel.level_time)
        steady = math.cos(state.gamma) / math.cos(state.bank)  # load factor that keeps the path and the turn
        if stick:
            state.hold = state.gamma
            load = steady + stick * (feel.pull_up if stick > 0.0 else feel.push_down)
        else:
            if controls.level:
                state.hold = approach(state.hold, 0.0, dt, feel.level_time)
            load = steady + V / G * (state.hold - state.gamma) / feel.hold_time / math.cos(state.bank)
        load = clamp(load, feel.load_min, feel.load_max)
        CL_wanted = (load * weight - thrust * math.sin(state.alpha)) / max(force, 1.0)
        wanted = clamp(craft.alpha_zero + CL_wanted / craft.lift_slope,
                       2.0 * craft.alpha_zero - top_alpha, top_alpha)
    state.alpha = approach(state.alpha, wanted, dt, feel.alpha_lag)

    # Forces
    CL = lift_coefficient(craft, state.alpha)
    CD = drag_coefficient(craft, CL, mach) + feel.overspeed_drag * max(mach - craft.mach_max, 0.0)
    lift, drag = force * CL, force * CD
    up = lift + thrust * math.sin(state.alpha)  # force across the path
    along = thrust * math.cos(state.alpha) - drag  # force along the path, without weight
    state.stalled = not state.on_ground and state.alpha > stall_angle(craft)

    if state.on_ground:
        wheels = max(weight - up, 0.0)  # N = W - L - T*sin(alpha)
        on_runway = 0.0 <= state.x <= craft.runway_length and abs(state.y) <= craft.runway_width / 2.0
        state.overrun = not on_runway
        friction = (craft.mu_brake if controls.brake else craft.mu_roll) if on_runway else craft.mu_grass
        resist = friction * wheels
        state.V = max(V + (along - resist) / mass * dt, 0.0) if V > 0.0 or along > resist else 0.0
        state.chi += controls.roll * feel.steer_rate * clamp(V / 10.0, 0.0, 1.0) * dt
        state.gamma = state.hold = 0.0
        state.h = ground(state.x, state.y)
        if up > weight:
            state.on_ground = state.overrun = False
    else:
        safe = max(V, 1.0)
        state.V = max(V + (along / mass - G * math.sin(state.gamma)) * dt, 1.0)
        state.gamma += (up * math.cos(state.bank) - weight * math.cos(state.gamma)) / (mass * safe) * dt
        state.gamma = clamp(state.gamma, -feel.climb_max, feel.climb_max)
        state.chi += up * math.sin(state.bank) / (mass * safe * math.cos(state.gamma)) * dt
        state.h += state.V * math.sin(state.gamma) * dt
    distance = state.V * math.cos(state.gamma) * dt
    state.x += distance * math.cos(state.chi)
    state.y += distance * math.sin(state.chi)
    state.t += dt
    if not state.on_ground:
        _touch(craft, state, ground(state.x, state.y))
    state.thrust, state.drag, state.lift, state.fuel_flow = thrust, drag, lift, fuel_flow
    state.load = up / weight
    return state


def _touch(craft, state, height):
    """Detect contact with the ground: a landing, a hard landing or a crash."""
    if state.h > height or (state.h == height and state.gamma >= 0.0):  # the second case is the lift-off step
        return
    sink = -state.V * math.sin(state.gamma)
    state.h = height
    landable = abs(height) < 0.5  # only the flat airfield (height 0) can be landed on
    state.touchdown = {"sink": sink, "V": state.V, "x": state.x, "y": state.y, "bank": state.bank,
                       "hard": sink > craft.sink_limit}
    if sink > craft.sink_crash or abs(state.bank) > craft.bank_crash or not landable:
        state.crashed = True
        state.V = 0.0
        return
    state.on_ground = True
    state.V *= math.cos(state.gamma)
    state.gamma = state.hold = state.bank = 0.0
    state.stalled = False


def fly(flight, state, pilot, seconds, dt=DT, until=None):
    """Fly for a time with pilot(state) -> Controls; stop early when until(state) is true."""
    for _ in range(round(seconds / dt)):
        step(flight, state, pilot(state), dt)
        if state.crashed or (until and until(state)):
            break
    return state


# --- Can it take off? ----------------------------------------------------------------------------------

ROTATE_SHARE = 0.97  # -, the stick comes back at this share of the lift-off speed, as alpha takes time to build
ROLL_TIME_MAX = 240.0  # s, a takeoff roll that takes longer than this is hopeless
STUCK_GAIN = 0.1  # m/s gained in STUCK_TIME: slower than this, the speed has settled
STUCK_TIME = 5.0  # s
CLEAR_HEIGHT = 15.0  # m, height that must be reached after lift-off
TIGHT_SHARE = 0.85  # -, a roll longer than this share of the runway leaves little room for error


@dataclass(frozen=True)
class Takeoff:
    """What a full-throttle takeoff would look like (takeoff_check).

    Fields:
        verdict: "ok", "tight" (uses most of the runway), "long" (lifts off beyond its end),
            "stuck" (never reaches lift-off speed), "no_climb" (lifts off but cannot climb)
            or "no_thrust".
        distance: ground roll on an endless runway [m], or None if it never lifts off.
        speed: lift-off speed, or the speed it needs if it never gets there [m/s].
        top_speed: highest speed reached on the ground [m/s].
        thrust: static thrust of all engines [N]; weight [N].
    """

    verdict: str
    distance: float | None
    speed: float
    top_speed: float
    thrust: float
    weight: float

    @property
    def possible(self):
        """Return True when the aircraft gets airborne on its runway."""
        return self.verdict in ("ok", "tight")


def unstick_speed(aircraft, handling, mass, thrust):
    """Return the speed where the rotated wing carries the weight [m/s]: L + T*sin(alpha) = W."""
    alpha = handling.alpha_ground + handling.alpha_rotate
    CL = lift_coefficient(aircraft, alpha)
    rho, _ = air(0.0)
    return math.sqrt(2.0 * max(mass * G - thrust * math.sin(alpha), 0.0) / (rho * aircraft.wing_area * CL))


def takeoff_check(flight, fuel):
    """Fly a full-throttle takeoff with the same equations as the game and judge it.

    Inputs:
        flight: Flight. fuel: fuel on board [kg].
    Output:
        Takeoff.
    """
    craft = flight.aircraft
    weight = (craft.empty_mass + fuel) * G
    thrust = flight.engines * flight.table.static_thrust
    need = unstick_speed(craft, flight.handling, craft.empty_mass + fuel, thrust)
    if thrust <= 0.0:
        return Takeoff("no_thrust", None, need, 0.0, 0.0, weight)
    endless = replace(flight, aircraft=replace(craft, runway_length=math.inf))
    state, controls = start_on_runway(fuel), Controls(throttle=1.0)
    mark, top = 0.0, 0.0
    for count in range(round(ROLL_TIME_MAX / DT)):
        controls.pitch = 1.0 if state.V >= ROTATE_SHARE * need else 0.0
        step(endless, state, controls)
        top = max(top, state.V)
        if not state.on_ground:
            break
        if count % round(STUCK_TIME / DT) == 0 and count * DT > 4.0 * flight.table.tau:
            if state.V - mark < STUCK_GAIN:
                break
            mark = state.V
    if state.on_ground:
        return Takeoff("stuck", None, need, top, thrust, weight)
    distance, speed = state.x, state.V
    controls.pitch = 0.2
    fly(endless, state, lambda now: controls, 30.0, until=lambda now: now.h >= CLEAR_HEIGHT or now.on_ground)
    if distance > craft.runway_length:
        verdict = "long"
    elif state.h < CLEAR_HEIGHT:
        verdict = "no_climb"
    else:
        verdict = "tight" if distance > TIGHT_SHARE * craft.runway_length else "ok"
    return Takeoff(verdict, distance, speed, top, thrust, weight)


# --- Closed forms the simulation is checked against ---------------------------------------------------


def stall_speed(aircraft, mass, h=0.0):
    """Return the level stall speed V_s = sqrt(2*W/(rho*S*C_L,max)) [m/s]."""
    rho, _ = air(h)
    return math.sqrt(2.0 * mass * G / (rho * aircraft.wing_area * aircraft.CL_max))


def level_drag(aircraft, mass, h, V):
    """Return the drag in level flight with lift = weight [N]."""
    rho, sound = air(h)
    force = 0.5 * rho * V * V * aircraft.wing_area
    return force * drag_coefficient(aircraft, mass * G / force, V / sound)


def best_glide_speed(aircraft, mass, h):
    """Return the speed of least drag, where C_D0 = k*C_L^2 [m/s]."""
    rho, _ = air(h)
    return math.sqrt(2.0 * mass * G / (rho * aircraft.wing_area) * math.sqrt(aircraft.k / aircraft.CD0))


def climb_rate(flight, mass, h, V, power=1.0):
    """Return the steady climb rate = excess power/weight = (T - D)*V/W [m/s] (small climb angles)."""
    thrust = flight.engines * flight.table.at(power, h, V).thrust
    return (thrust - level_drag(flight.aircraft, mass, h, V)) * V / (mass * G)


def trim_power(flight, mass, h, V):
    """Return the power at which thrust = drag in level flight, or None if full power is not enough."""
    need = level_drag(flight.aircraft, mass, h, V)
    low, high = 0.0, 1.0

    def excess(power):
        return flight.engines * flight.table.at(power, h, V).thrust - need

    if excess(high) < 0.0:
        return None
    if excess(low) > 0.0:
        return 0.0
    for _ in range(50):  # bisection; thrust rises with power
        middle = 0.5 * (low + high)
        low, high = (middle, high) if excess(middle) < 0.0 else (low, middle)
    return 0.5 * (low + high)


def level_state(flight, fuel, h, V, power):
    """Return a State in level flight at trimmed angle of attack."""
    craft = flight.aircraft
    weight = (craft.empty_mass + fuel) * G
    rho, _ = air(h)
    force = 0.5 * rho * V * V * craft.wing_area
    thrust = flight.engines * flight.table.at(power, h, V).thrust
    alpha = 0.0
    for _ in range(20):
        alpha = craft.alpha_zero + (weight - thrust * math.sin(alpha)) / force / craft.lift_slope
    return State(h=h, V=V, alpha=alpha, power=power, fuel=fuel, on_ground=False)


def atmosphere_payload():
    """Return the standard atmosphere's constants for the browser twin (the values of thermo/constants.py)."""
    return {"T_sl": ISA_T_SEA_LEVEL, "P_sl": ISA_P_SEA_LEVEL, "lapse": ISA_LAPSE_RATE, "exponent": ISA_PRESSURE_EXPONENT,
            "h_tropopause": ISA_TROPOPAUSE_ALTITUDE, "T_strat": ISA_T_STRATOSPHERE, "P_trop": ISA_P_TROPOPAUSE,
            "scale_height": ISA_SCALE_HEIGHT, "rho_sl": ISA_RHO_SEA_LEVEL, "R": R_AIR, "k": K_AIR, "g": G}


def payload(flight, engine):
    """Return what the browser twin needs: the aircraft, the handling, the atmosphere and the engine table.

    Inputs:
        flight: Flight. engine: the table as a dict (analysis.flight_table.payload(flight.table)).
    """
    return {"aircraft": asdict(flight.aircraft), "handling": asdict(flight.handling), "engines": flight.engines,
            "engine": engine, "atmosphere": atmosphere_payload(), "dt": DT}


def with_handling(flight, **changes):
    """Return the flight with some handling constants changed."""
    return replace(flight, handling=replace(flight.handling, **changes))
