"""Scripted pilots for Test Flight (SPEC 17.8). Pure functions on the Python flight model.

They fly the same equations and the same controls as the player (realworld/flight_model.py).
They have two uses: finding the best flight a mission is scored against, and proving in the
tests that every mission can be passed.
"""

import math
from dataclasses import dataclass

from realworld import flight_model as fm

REFERENCE_DT = 0.1  # s, time step of the reference flights: the result differs from 1/60 s by well under 1 %
SETTLE = 1.0  # s, time the scripted pilots take to correct the flight path
SPEED_GAIN = 0.02  # rad of climb angle per m/s of speed error
CLIMB_MAX = math.radians(25.0)  # rad
DIVE_MAX = math.radians(-12.0)  # rad
BANK_MAX = math.radians(30.0)  # rad
FLARE_HEIGHT = 12.0  # m, where the landing pilot starts to raise the nose
FLARE_SINK = 1.2  # m/s, sink rate held through the flare
APPROACH_FACTOR = 1.3  # -, approach speed over stall speed


def follow_path(flight, state, controls, gamma):
    """Set the pitch stick so the climb angle moves to `gamma` in about SETTLE seconds."""
    wanted = state.V / fm.G * (gamma - state.gamma) / SETTLE  # extra load factor [g]
    feel = flight.handling
    controls.pitch = fm.clamp(wanted / (feel.pull_up if wanted > 0.0 else feel.push_down), -1.0, 1.0)


def follow_heading(flight, state, controls, heading):
    """Set the roll stick to turn towards a heading [rad]."""
    error = math.remainder(heading - state.chi, math.tau)
    bank = fm.clamp(1.5 * error, -BANK_MAX, BANK_MAX)
    controls.roll = fm.clamp((bank - state.bank) / flight.handling.roll_rate / 0.3, -1.0, 1.0)


def steady_climb_angle(flight, state, speed):
    """Return the climb angle that holds a speed: excess thrust over weight plus a speed correction [rad]."""
    weight = (flight.aircraft.empty_mass + state.fuel) * fm.G
    angle = (state.thrust - state.drag) / weight + SPEED_GAIN * (state.V - speed)
    return fm.clamp(angle, DIVE_MAX, CLIMB_MAX)


@dataclass
class Climber:
    """Take off at full throttle, then climb at a constant speed [m/s]."""

    flight: object
    speed: float

    def __post_init__(self):
        self.controls = fm.Controls(throttle=1.0)
        self.rotate = None

    def __call__(self, state):
        if self.rotate is None:
            craft = self.flight.aircraft
            mass = craft.empty_mass + state.fuel
            thrust = self.flight.engines * self.flight.table.static_thrust
            self.rotate = fm.ROTATE_SHARE * fm.unstick_speed(craft, self.flight.handling, mass, thrust)
        if state.on_ground:
            self.controls.pitch = 1.0 if state.V >= self.rotate else 0.0
        else:
            angle = steady_climb_angle(self.flight, state, self.speed)
            follow_path(self.flight, state, self.controls, max(angle, math.radians(1.0)) if state.h < 50.0 else angle)
        return self.controls


@dataclass
class Cruiser:
    """Fly to a waypoint at a height [m] and speed [m/s]; climbs there first at full throttle if it is higher."""

    flight: object
    waypoint: tuple
    height: float
    speed: float
    dt: float = REFERENCE_DT

    def __post_init__(self):
        self.controls = fm.Controls()
        self.trim = None

    def __call__(self, state):
        x, y = self.waypoint
        follow_heading(self.flight, state, self.controls, math.atan2(y - state.y, x - state.x))
        if self.height - state.h > 100.0:
            self.controls.throttle = 1.0
            follow_path(self.flight, state, self.controls, steady_climb_angle(self.flight, state, self.speed))
            return self.controls
        if self.trim is None:
            mass = self.flight.aircraft.empty_mass + state.fuel
            power = fm.trim_power(self.flight, mass, self.height, self.speed)
            self.trim = 1.0 if power is None else power
        error = self.speed - state.V
        self.trim = fm.clamp(self.trim + 0.002 * error * self.dt, 0.0, 1.0)
        self.controls.throttle = fm.clamp(self.trim + 0.05 * error, 0.0, 1.0)
        follow_path(self.flight, state, self.controls, fm.clamp((self.height - state.h) / (state.V * 8.0), -0.1, 0.1))
        return self.controls


@dataclass
class Lander:
    """Fly a straight approach to an aim point [m along the runway], flare, touch down and brake."""

    flight: object
    aim: float = 150.0
    level: bool = False

    def __post_init__(self):
        self.controls = fm.Controls(level=self.level)

    def __call__(self, state):
        craft, controls = self.flight.aircraft, self.controls
        if state.on_ground:
            controls.throttle, controls.pitch, controls.roll, controls.brake = 0.0, 0.0, 0.0, True
            return controls
        speed = APPROACH_FACTOR * fm.stall_speed(craft, craft.empty_mass + state.fuel)
        controls.throttle = fm.clamp(0.25 + 0.04 * (speed - state.V), 0.0, 1.0)
        follow_heading(self.flight, state, controls, -0.002 * state.y)
        if state.h > FLARE_HEIGHT:
            angle = -math.atan2(state.h, max(self.aim - state.x, 1.0))
        else:
            controls.throttle = 0.0
            angle = -FLARE_SINK / state.V
        follow_path(self.flight, state, controls, fm.clamp(angle, DIVE_MAX, 0.0))
        return controls


def record(flight, state, pilot, seconds, finished, dt=REFERENCE_DT):
    """Fly and return the 1 Hz log (list of State copies), including the first and the last moment.

    Inputs:
        pilot: pilot(state) -> Controls. finished: finished(state) -> bool, ends the flight.
    """
    log, mark = [snapshot(state, 0.0)], 1.0
    for _ in range(round(seconds / dt)):
        controls = pilot(state)
        fm.step(flight, state, controls, dt)
        done = state.crashed or finished(state)
        if state.t >= mark - 1e-9 or done:
            log.append(snapshot(state, controls.throttle))
            mark += 1.0
        if done:
            break
    return log


LOG_FIELDS = ("t", "x", "y", "h", "V", "gamma", "power", "fuel", "on_ground", "stalled", "crashed", "lit", "throttle",
              "touch_sink", "touch_V", "touch_x", "touch_y")  # the latest touchdown exactly, 0 before one


def snapshot(state, throttle):
    """Return one log row, as the browser sends it: the values of LOG_FIELDS in order."""
    touch = state.touchdown or {}

    def value(name):
        if name.startswith("touch_"):
            return touch.get(name.removeprefix("touch_"), 0.0)
        return throttle if name == "throttle" else getattr(state, name)

    return [value(name) for name in LOG_FIELDS]
