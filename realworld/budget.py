"""The Budget Engine (SPEC 14.7.3): technology choices, their cost and their effect on the model.

ILLUSTRATIVE. Real engine and part costs are not public, so cost here is a relative
"build cost index" (cost units), not money, and the temperature and efficiency that
each technology buys are illustrative steps anchored to this app's own defaults (a
1650 K blade limit, eta_c = 0.85, eta_t = 0.88). The ordering is real: hotter-running
blade technology, better aerodynamics and more compressor stages each cost more. The
engine's performance and fuel cost come from the validated cycle (run_cycle) and the
sourced fuel price (realworld/data.py).

    Blade technology sets the blade limit; the engine runs 50 K below it (out of the
        SPEC 7 caution band) at full throttle.
    Compressor and turbine quality set eta_c and eta_t.
    Compressor stages set the pressure ratio: r_p = 1.3^stages, with 1.3 an
        illustrative typical pressure ratio per axial stage.
"""

import itertools
from dataclasses import dataclass, replace

from realworld import data
from thermo.constants import T_BLADE_CAUTION_MARGIN

LABEL = "illustrative: real engine costs are not public, so cost is a relative index"
STAGE_PRESSURE_RATIO = 1.3  # -, illustrative per-stage pressure ratio of an axial compressor


@dataclass(frozen=True)
class Option:
    """One technology choice: its name, cost [cost units] and the inputs it sets."""

    key: str
    cost: float
    settings: tuple  # ((EngineInputs field, value), ...)


BLADES = (
    Option("cast_uncooled", 1.0, (("T_blade_limit", 1300.0),)),
    Option("superalloy_cooled", 2.5, (("T_blade_limit", 1500.0),)),
    Option("single_crystal", 4.5, (("T_blade_limit", 1650.0),)),
    Option("single_crystal_tbc", 7.0, (("T_blade_limit", 1750.0),)),
)
QUALITY = (
    Option("basic", 1.0, (("eta_c", 0.80), ("eta_t", 0.84))),
    Option("standard", 2.0, (("eta_c", 0.85), ("eta_t", 0.88))),
    Option("advanced", 4.0, (("eta_c", 0.90), ("eta_t", 0.92))),
)
STAGES = (
    Option("4", 1.0, (("r_p", STAGE_PRESSURE_RATIO ** 4),)),
    Option("6", 1.5, (("r_p", STAGE_PRESSURE_RATIO ** 6),)),
    Option("8", 2.0, (("r_p", STAGE_PRESSURE_RATIO ** 8),)),
    Option("10", 2.5, (("r_p", STAGE_PRESSURE_RATIO ** 10),)),
)
CATEGORIES = {"blades": BLADES, "quality": QUALITY, "stages": STAGES}
# The smaller choice sets of the Pilot and Explorer versions (SPEC 14.7.3)
PILOT_CHOICES = {"blades": ("superalloy_cooled", "single_crystal", "single_crystal_tbc"),
                 "quality": ("standard", "advanced"), "stages": ("4", "6", "8")}
EXPLORER_CHOICES = {"blades": ("cast_uncooled", "single_crystal", "single_crystal_tbc"),
                    "quality": ("standard",), "stages": ("6",)}


def option(category, key):
    """Return one Option by category and key."""
    return next(item for item in CATEGORIES[category] if item.key == key)


def design_for(base, choices):
    """EngineInputs with a set of choices applied ({category: key}); T4 = blade limit - 50 K."""
    values = {}
    for category, key in choices.items():
        values.update(dict(option(category, key).settings))
    design = replace(base, **values)
    return replace(design, T4=design.T_blade_limit - T_BLADE_CAUTION_MARGIN)


def build_cost(choices):
    """Return the build cost index of a set of choices [cost units]."""
    return sum(option(category, key).cost for category, key in choices.items())


def all_choices(allowed=None):
    """Every combination of choices (optionally limited per category), as dicts."""
    allowed = allowed or {name: tuple(item.key for item in items) for name, items in CATEGORIES.items()}
    names = list(allowed)
    for keys in itertools.product(*(allowed[name] for name in names)):
        yield dict(zip(names, keys))


def hourly_fuel_cost(m_dot_f, price_per_gallon):
    """Fuel cost [US$/h] of a fuel flow [kg/s] at a price [US$/US gal] (same formula as ui.units).

    Equation: (m_dot_f*3600/rho_JetA*1000 [L/h]) / (L per US gal) * price.
    """
    liters_per_hour = m_dot_f * 3600.0 / data.value("jet_a_density") * 1000.0
    return liters_per_hour / data.value("us_gallon") * price_per_gallon
