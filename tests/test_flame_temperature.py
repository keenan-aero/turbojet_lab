"""Equilibrium flame temperatures for the Combustor Lab (SPEC 16.2.1 and 16.6).

The solver (tools/flame_equilibrium.py) is checked against published equilibrium
calculations, and the table the app uses (realworld/flame_table.json) against the
solver.
"""

import importlib.util
import random
from pathlib import Path

import pytest

from realworld import data, flame_table
from thermo.constants import F_STOICHIOMETRIC

TOOL = Path(__file__).resolve().parent.parent / "tools" / "flame_equilibrium.py"
spec = importlib.util.spec_from_file_location("flame_equilibrium", TOOL)
fe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fe)

# NASA TP-2359 (Jones, Trout, Wear and McBride, 1984), table I listings: equilibrium
# temperature of Jet A and dry air. (inlet-air temperature K, phi, pressure atm, T K)
TP2359 = [
    (400, 0.30, 1.0, 1167.3), (400, 0.40, 1.0, 1385.7), (400, 0.85, 1.0, 2184.7), (400, 0.95, 1.5, 2300.1),
    (400, 0.95, 20.0, 2352.4), (400, 1.20, 1.0, 2277.4), (600, 0.30, 1.0, 1331.8), (600, 0.80, 1.0, 2228.3),
    (800, 0.80, 1.0, 2331.8), (800, 0.80, 20.0, 2385.7), (1000, 1.00, 1.0, 2540.8), (1000, 1.00, 20.0, 2679.2),
    (1000, 1.80, 10.0, 2205.4), (1150, 1.00, 10.0, 2712.3),
]
# Marzouk (2023), Eng. Technol. Appl. Sci. Res. 13(4), tables III, IV, VII, VIII: NASA CEARUN,
# stoichiometric, reactants at 298.15 K and 1 atm. (fuel, mode, T K)
CEARUN = [("CH4", "equilibrium", 2224.25), ("CH4", "complete", 2326.35),
          ("H2", "equilibrium", 2378.62), ("H2", "complete", 2520.33)]


@pytest.mark.parametrize(("T_air", "phi", "P", "expected"), TP2359)
def test_solver_matches_nasa_tp2359_for_jet_a(T_air, phi, P, expected):
    assert fe.adiabatic_flame_temperature(phi, T_air, P) == pytest.approx(expected, abs=2.0)


@pytest.mark.parametrize(("fuel", "mode", "expected"), CEARUN)
def test_solver_matches_cearun_for_methane_and_hydrogen(fuel, mode, expected):
    assert fe.adiabatic_flame_temperature(1.0, 298.15, 1.0, fuel=fuel, mode=mode) == pytest.approx(expected, abs=3.0)


def test_dissociation_lowers_the_peak_far_below_complete_combustion():
    complete = fe.adiabatic_flame_temperature(1.0, 700.0, 10.0, mode="complete")
    equilibrium = fe.adiabatic_flame_temperature(1.0, 700.0, 10.0)
    assert complete - equilibrium > 100.0


def test_stoichiometric_ratio_matches_nasa_and_the_cycle():
    assert fe.stoichiometric_far() == pytest.approx(data.value("jet_a_stoichiometric_far"), abs=2e-5)
    assert flame_table.F_ST == pytest.approx(fe.stoichiometric_far(), rel=1e-12)
    assert F_STOICHIOMETRIC == pytest.approx(flame_table.F_ST, rel=0.005)


def test_table_axes_match_the_generator():
    assert flame_table.PHI == fe.TABLE_PHI
    assert flame_table.T_AIR == fe.TABLE_T_AIR
    assert flame_table.P_ATM == fe.TABLE_P_ATM
    assert len(flame_table.TABLE) == len(fe.TABLE_PHI)


def test_table_equals_the_solver_at_random_grid_points():
    rng = random.Random(7)
    for _ in range(12):
        i, j, k = (rng.randrange(len(axis)) for axis in (fe.TABLE_PHI, fe.TABLE_T_AIR, fe.TABLE_P_ATM))
        phi, T_air, P = fe.TABLE_PHI[i], fe.TABLE_T_AIR[j], fe.TABLE_P_ATM[k]
        assert flame_table.TABLE[i][j][k] == pytest.approx(fe.adiabatic_flame_temperature(phi, T_air, P), abs=0.06)
        assert flame_table.flame_temperature(phi, T_air, P) == pytest.approx(flame_table.TABLE[i][j][k], abs=1e-9)


def test_interpolation_between_grid_points_is_close_to_the_solver():
    for phi, T_air, P in ((0.47, 639.0, 12.0), (1.03, 712.0, 25.0), (1.37, 639.0, 11.4), (0.27, 420.0, 4.0)):
        assert flame_table.flame_temperature(phi, T_air, P) == pytest.approx(
            fe.adiabatic_flame_temperature(phi, T_air, P), abs=12.0)


@pytest.mark.parametrize(("T_air", "P"), [(400, 1.0), (639, 12.0), (800, 20.0), (1000, 40.0)])
def test_peak_is_slightly_rich_and_falls_on_both_sides(T_air, P):
    phis = [0.90 + 0.01 * n for n in range(31)]
    temperatures = [flame_table.flame_temperature(phi, T_air, P) for phi in phis]
    peak_phi = phis[temperatures.index(max(temperatures))]
    assert 1.0 <= peak_phi <= 1.1
    assert flame_table.flame_temperature(0.5, T_air, P) < max(temperatures)
    assert flame_table.flame_temperature(1.6, T_air, P) < max(temperatures)


def test_peak_stays_within_the_published_realistic_range():
    # The hottest NASA TP-2359 value checked above is 2712 K (1150 K air, 10 atm); the coolest
    # stoichiometric-region value is 2185 K (400 K air, phi 0.85). Every typical combustor
    # inlet (400-1000 K air, 1-40 atm) peaks between them.
    for T_air in (400, 600, 800, 1000):
        for P in (1.0, 10.0, 40.0):
            peak = max(flame_table.flame_temperature(1.0 + 0.01 * n, T_air, P) for n in range(11))
            assert 2185.0 < peak < 2760.0


def test_lookups_outside_the_table_are_clamped_and_reported():
    assert not flame_table.in_range(3.5, 639.0, 12.0)
    assert flame_table.flame_temperature(3.5, 639.0, 12.0) == flame_table.flame_temperature(2.8, 639.0, 12.0)
    assert flame_table.in_range(1.0, 639.0, 12.0)
