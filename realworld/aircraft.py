"""The Test Flight aircraft (SPEC 17.5): one original, ILLUSTRATIVE small jet.

Not a real aircraft. Its takeoff mass is the illustrative jet of the First Flight mission
(realworld/models.py); its shape numbers are typical values from the sources in
realworld/data.py, or illustrative choices named below. The flight equations that use it
are in realworld/flight_model.py.

Left out: flaps and landing gear (one lift curve and one drag polar), wind, ground effect
and the extra mass and drag of a second engine.
"""

import math
from dataclasses import asdict, dataclass

from realworld import data
from realworld.models import ILLUSTRATIVE_JET_MASS

LABEL = "illustrative small jet built from typical textbook values (not a real aircraft)"
MACH_MAX = 0.85  # -, validity limit of the engine table and the drag polar
ENGINE_CHOICES = (1, 2)

# Illustrative choices, without a source
WING_SPAN_EFFICIENCY = 0.9  # -, e_1 in the lift-slope formula (the value Anderson assumes in Example 5.1)
SWEEP = math.radians(25.0)  # rad, wing sweep (only used by the transonic drag rise)
THICKNESS = 0.11  # -, wing thickness ratio (only used by the transonic drag rise)
STALLED_LIFT = 0.7  # -, share of C_L,max left well past the stall
STALL_SPAN = math.radians(6.0)  # rad past the stall angle over which lift falls to that share
RUNWAY_WIDTH = 45.0  # m
CRASH_SINK_FACTOR = 2.0  # -, a touchdown this many times over the sink limit is a crash
CRASH_BANK = math.radians(15.0)  # rad, a wing tip touches


@dataclass(frozen=True)
class Aircraft:
    """The numbers the flight model needs.

    Fields:
        empty_mass: everything but the fuel [kg]; fuel_max: full tanks [kg].
        wing_area [m^2]; aspect_ratio [-]; CD0, k: drag polar [-]; CL_max [-];
        lift_slope [1/rad]; alpha_zero: zero-lift angle [rad];
        stalled_lift [-], stall_span [rad]: the lift past the stall.
        sweep [rad], thickness [-], korn [-]: transonic drag rise. mach_max: validity limit [-].
        mu_roll, mu_brake, mu_grass: friction coefficients [-].
        runway_length, runway_width [m]; sink_limit, sink_crash [m/s]; bank_crash [rad].
    """

    empty_mass: float
    fuel_max: float
    wing_area: float
    aspect_ratio: float
    CD0: float
    k: float
    CL_max: float
    lift_slope: float
    alpha_zero: float
    stalled_lift: float
    stall_span: float
    sweep: float
    thickness: float
    korn: float
    mach_max: float
    mu_roll: float
    mu_brake: float
    mu_grass: float
    runway_length: float
    runway_width: float
    sink_limit: float
    sink_crash: float
    bank_crash: float

    @property
    def oswald(self):
        """Return the Oswald efficiency implied by the polar: e = 1/(pi*k*AR) [-]."""
        return 1.0 / (math.pi * self.k * self.aspect_ratio)


def wing_lift_slope(section_slope, aspect_ratio, span_efficiency=WING_SPAN_EFFICIENCY):
    """Return a finite wing's lift slope [1/rad]: a = a_0/(1 + a_0/(pi*e_1*AR)) (Anderson, Eq. 2.15)."""
    return section_slope / (1.0 + section_slope / (math.pi * span_efficiency * aspect_ratio))


def illustrative_jet():
    """Return the Test Flight aircraft."""
    takeoff_mass = ILLUSTRATIVE_JET_MASS
    fuel = takeoff_mass * data.value("business_jet_fuel_fraction")
    aspect_ratio = data.value("jet_aspect_ratio")
    sink_limit = data.value("landing_sink_limit")
    return Aircraft(
        empty_mass=takeoff_mass - fuel,  # the structure (business_jet_empty_fraction) plus crew and payload
        fuel_max=fuel,
        wing_area=takeoff_mass / data.value("business_jet_wing_loading"),  # S = m/(m/S)
        aspect_ratio=aspect_ratio,
        CD0=data.value("jet_zero_lift_drag"),
        k=data.value("jet_drag_due_to_lift"),
        CL_max=data.value("business_jet_takeoff_CL_max"),
        lift_slope=wing_lift_slope(math.degrees(data.value("airfoil_lift_slope")), aspect_ratio),  # 1/deg to 1/rad
        alpha_zero=math.radians(data.value("airfoil_zero_lift_angle")),
        stalled_lift=STALLED_LIFT, stall_span=STALL_SPAN,
        sweep=SWEEP, thickness=THICKNESS, korn=data.value("korn_technology_factor"), mach_max=MACH_MAX,
        mu_roll=data.value("runway_rolling_friction"), mu_brake=data.value("runway_braking_friction"),
        mu_grass=data.value("grass_rolling_friction"),
        runway_length=data.value("small_jet_runway"), runway_width=RUNWAY_WIDTH,
        sink_limit=sink_limit, sink_crash=CRASH_SINK_FACTOR * sink_limit, bank_crash=CRASH_BANK,
    )


JET = illustrative_jet()
# The values behind the aircraft, for the page's source list
SOURCES = ("jet_zero_lift_drag", "jet_drag_due_to_lift", "jet_aspect_ratio", "airfoil_lift_slope",
           "airfoil_zero_lift_angle", "business_jet_takeoff_CL_max", "business_jet_wing_loading",
           "business_jet_empty_fraction", "business_jet_fuel_fraction", "runway_rolling_friction",
           "runway_braking_friction", "grass_rolling_friction", "landing_sink_limit", "korn_technology_factor",
           "small_jet_runway")


def payload(aircraft=JET):
    """Return the aircraft as the JSON-ready dict the browser twin reads."""
    return asdict(aircraft)
