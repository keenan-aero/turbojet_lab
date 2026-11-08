"""Shared input generators for the test suite."""

import numpy as np

from thermo import EngineInputs, run_cycle
from thermo.constants import INPUT_RANGES

MODEL_COMBINATIONS = [
    ("cold_air", True),
    ("cold_air", False),
    ("two_gas", True),
    ("two_gas", False),
]

MAX_ATTEMPTS_PER_CASE = 200


def ideal_inputs(**overrides):
    """Return inputs for the ideal textbook cycle: unit efficiencies, static, no fuel mass."""
    values = {
        "V0": 0.0,
        "eta_d": 1.0,
        "eta_c": 1.0,
        "eta_b": 1.0,
        "dp_b_frac": 0.0,
        "eta_t": 1.0,
        "eta_m": 1.0,
        "eta_n": 1.0,
        "gas_model": "cold_air",
        "include_fuel_mass": False,
    }
    values.update(overrides)
    return EngineInputs(**values)


def random_inputs(rng, **overrides):
    """Return inputs drawn uniformly from the SPEC 4.2 ranges, with optional fixed fields."""
    values = {name: float(rng.uniform(low, high)) for name, (low, high) in INPUT_RANGES.items()}
    values.update(overrides)
    return EngineInputs(**values)


def valid_random_cases(count, seed, **overrides):
    """Return (inputs, result) pairs for count physically valid random operating points."""
    rng = np.random.default_rng(seed)
    cases = []
    attempts = 0
    while len(cases) < count:
        attempts += 1
        assert attempts <= MAX_ATTEMPTS_PER_CASE * count, "Could not find enough valid random cases"
        inputs = random_inputs(rng, **overrides)
        result = run_cycle(inputs)
        if result.valid:
            cases.append((inputs, result))
    return cases
