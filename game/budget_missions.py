"""Budget Engine missions (SPEC 14.7.3 and 14.8), pure functions.

Each level has targets that exactly one combination of the allowed choices meets
(tests/test_budget.py enumerates them all, which proves each mission achievable,
and shows that the cheapest starting choice does not pass):
    Engineer: at least 45 kN, at most 5,100 US$ of fuel per hour, build cost at most 9.5.
    Pilot (smaller choice sets): at least 44 kN, build cost at most 9.0.
    Explorer, Pick Your Parts (three blade choices): at least 40 kN, at most 9 coins.
The engine runs at full throttle, sea-level static, at the design air flow.
"""

from dataclasses import dataclass

from game.missions import steady_point
from realworld import budget

FULL_THROTTLE = 100  # %


@dataclass(frozen=True)
class Targets:
    """A level's goals: least thrust [kN], most fuel cost [US$/h] (None: no limit), budget [cost units]."""

    thrust: float
    fuel_cost: object
    budget_limit: float
    allowed: object  # {category: (keys,)} or None for every choice


TARGETS = {
    "engineer": Targets(thrust=45.0, fuel_cost=5100.0, budget_limit=9.5, allowed=None),
    "pilot": Targets(thrust=44.0, fuel_cost=None, budget_limit=9.0, allowed=budget.PILOT_CHOICES),
    "explorer": Targets(thrust=40.0, fuel_cost=None, budget_limit=9.0, allowed=budget.EXPLORER_CHOICES),
}


@dataclass(frozen=True)
class Outcome:
    """An engine built from a set of choices: thrust [kN], TSFC [g/(kN s)], fuel cost [US$/h], cost, T4, limit [K]."""

    choices: tuple
    thrust: float
    tsfc: float
    fuel_cost: float
    cost: float
    T4: float
    limit: float
    r_p: float
    result: object


def evaluate(base, choices, price):
    """Build the engine for a set of choices and run the cycle at full throttle."""
    design = budget.design_for(base, choices)
    result = steady_point(design, FULL_THROTTLE)
    return Outcome(choices=tuple(sorted(choices.items())), thrust=result.performance.thrust / 1000.0,
                   tsfc=result.performance.tsfc_g_per_kN_s,
                   fuel_cost=budget.hourly_fuel_cost(result.m_dot_f, price), cost=budget.build_cost(choices),
                   T4=design.T4, limit=design.T_blade_limit, r_p=design.r_p, result=result)


def check(targets, outcome):
    """Return (passed, {"thrust": met, "fuel_cost": met, "budget": met})."""
    met = {
        "thrust": outcome.thrust >= targets.thrust,
        "fuel_cost": targets.fuel_cost is None or outcome.fuel_cost <= targets.fuel_cost,
        "budget": outcome.cost <= targets.budget_limit,
    }
    return all(met.values()), met


def start_choices(level):
    """The cheapest allowed choice in each category (where each mission starts)."""
    allowed = TARGETS[level].allowed or {name: tuple(item.key for item in items)
                                         for name, items in budget.CATEGORIES.items()}
    return {name: min(keys, key=lambda key, name=name: budget.option(name, key).cost) for name, keys in allowed.items()}


def solutions(level, base, price):
    """Every allowed set of choices that passes a level's mission (for the proofs)."""
    targets = TARGETS[level]
    return [choices for choices in budget.all_choices(targets.allowed)
            if check(targets, evaluate(base, choices, price))[0]]
