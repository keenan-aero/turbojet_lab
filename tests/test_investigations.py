"""Tests for analysis/investigations.py (SPEC Section 9).

Each investigation's summary paragraph states trends; these tests check every one
of those trends against the data, so the written interpretation cannot drift from
the numbers.
"""

import builtins
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from analysis import investigations as inv
from analysis.validation import optimal_pressure_ratio

SOLVER_NOISE_RELATIVE = 1e-7  # -, allowance for RK45 round-off when checking monotonic histories


@pytest.fixture(scope="module")
def runs():
    return {investigation.number: investigation for investigation in inv.run_all_investigations()}


def valid(frame):
    return frame[frame["valid"]]


# --- Structure ---------------------------------------------------------------------------


def test_seven_investigations_in_spec_order(runs):
    assert sorted(runs) == list(range(1, 8))
    assert len({investigation.key for investigation in runs.values()}) == 7


def test_each_investigation_varies_a_parameter_with_several_curves(runs):
    families = {
        1: ("T4_K", "r_p"),
        2: ("r_p", "T4_K"),
        3: ("component", "efficiency"),
        4: ("V0_m_s", "altitude_m"),
        5: ("r_p", "delta_T_amb_K"),
        6: ("T4_K", "r_p"),
        7: ("tau_s", "t_s"),
    }
    for number, (curves, swept) in families.items():
        frame = next(iter(runs[number].data.values()))
        assert frame[curves].nunique() >= 3, number
        assert frame[swept].nunique() >= 20, number


def test_figures_have_labeled_axes_and_a_legend(runs):
    for investigation in runs.values():
        figure = investigation.figure
        assert figure.legends, investigation.key
        for axis in figure.axes:
            assert axis.get_xlabel() and axis.get_ylabel(), investigation.key
            assert "[" in axis.get_xlabel() and "[" in axis.get_ylabel(), investigation.key  # units


def test_investigations_do_not_write_files(monkeypatch):
    real_open = builtins.open

    def read_only_open(file, mode="r", *args, **kwargs):
        if set(str(mode)) & set("wax+"):
            raise AssertionError(f"attempted to write {file}")
        return real_open(file, mode, *args, **kwargs)

    def refuse(self, *args, **kwargs):
        raise AssertionError(f"attempted to write {self}")

    monkeypatch.setattr(builtins, "open", read_only_open)
    monkeypatch.setattr(io, "open", read_only_open)
    for method in ("write_text", "write_bytes", "mkdir", "touch"):
        monkeypatch.setattr(Path, method, refuse)
    assert inv.spool_up_response().figure is not None


def test_saved_outputs(runs, tmp_path):
    investigation = runs[6]
    paths = inv.save_investigation(investigation, tmp_path / "out")
    png = tmp_path / "out" / "inv6_gas_model.png"
    assert png in paths
    with Image.open(png) as image:
        assert image.info["dpi"] == pytest.approx((inv.FIGURE_DPI, inv.FIGURE_DPI), abs=0.5)
    assert (tmp_path / "out" / "inv6_gas_model.csv").read_text(encoding="utf-8").startswith("T4_K,r_p,valid")


def test_summary_has_a_paragraph_and_figure_per_investigation(runs, tmp_path):
    path = inv.write_summary(list(runs.values()), tmp_path)
    text = path.read_text(encoding="utf-8")
    for investigation in runs.values():
        assert f"## {investigation.number}. {investigation.title}" in text
        assert f"]({investigation.key}.png)" in text
        assert len(investigation.summary) > 300


# --- Static-test TSFC identity, used to explain TSFC trends (SPEC Rev 2) -----------------------


def static_rows(runs):
    """Yield every static (V0 = 0), valid row the summaries explain with the identity."""
    yield valid(runs[2].data[""])
    yield valid(runs[5].data[""])
    altitude = runs[4].data["altitude"]
    yield valid(altitude[altitude["V0_m_s"] == 0.0])


def test_static_investigation_data_satisfy_the_tsfc_identity(runs):
    for frame in static_rows(runs):
        identity = inv.static_tsfc_identity(frame["V6_m_s"], frame["eta_th"])
        assert np.allclose(frame["tsfc_g_per_kN_s"], identity, rtol=1e-12, atol=0.0)


def test_identity_breakdowns_are_consistent_and_match_the_wording(runs):
    breakdowns = {
        "T4 climb": runs[2].facts["tsfc_climb"],
        "altitude": runs[4].facts["static_climb"],
        "hot day": runs[5].facts["hot_day_breakdown"],
    }
    for name, changes in breakdowns.items():
        ratio = (1.0 + changes["V6"] / 100.0) / (1.0 + changes["eta_th"] / 100.0)
        assert 1.0 + changes["tsfc"] / 100.0 == pytest.approx(ratio, rel=1e-12), name
    # Rising T4 and climbing: the jet speeds up faster than eta_th improves, so TSFC rises.
    for name in ("T4 climb", "altitude"):
        assert breakdowns[name]["V6"] > breakdowns[name]["eta_th"] > 0.0, name
        assert breakdowns[name]["tsfc"] > 0.0, name
    hot = breakdowns["hot day"]
    if hot["V6"] < hot["eta_th"]:
        assert "the jet slows down more than the thermal efficiency drops" in runs[5].summary
        assert hot["tsfc"] < 0.0
    for number in (2, 4, 5):
        assert "V6/(2*eta_th*LHV)" in runs[number].summary


# --- 1. Pressure ratio ------------------------------------------------------------------------


def test_ideal_curve_peaks_at_the_analytical_optimum(runs):
    data = runs[1].data[""]
    step = inv.PRESSURE_RATIOS[1] - inv.PRESSURE_RATIOS[0]
    for T4 in inv.CARPET_T4:
        curve = data[(data["T4_K"] == T4) & (data["cycle"] == "ideal")]
        peak = curve["r_p"].iloc[int(np.argmax(curve["specific_thrust_N_s_per_kg"]))]
        assert abs(peak - optimal_pressure_ratio(T4, 288.15)) <= step


def test_real_optimum_is_below_ideal_and_rises_with_t4(runs):
    optima = runs[1].data["optima"]
    assert (optima["r_p_opt_real_numerical"] < optima["r_p_opt_ideal_analytical"]).all()
    assert np.all(np.diff(optima["r_p_opt_real_numerical"]) > 0)
    assert (optima["specific_thrust_real_peak_N_s_per_kg"] < optima["specific_thrust_ideal_peak_N_s_per_kg"]).all()


def test_tsfc_minimum_lies_beyond_the_thrust_optimum(runs):
    optima = runs[1].data["optima"]
    assert (optima["r_p_min_tsfc_real_on_grid"] > optima["r_p_opt_real_numerical"]).all()


# --- 2. Turbine inlet temperature -----------------------------------------------------------


def test_thrust_and_thermal_efficiency_rise_with_t4(runs):
    data = valid(runs[2].data[""])
    for r_p in inv.T4_SWEEP_PRESSURE_RATIOS:
        curve = data[data["r_p"] == r_p]
        assert np.all(np.diff(curve["thrust_kN"]) > 0)
        assert np.all(np.diff(curve["eta_th"]) > 0)


def test_no_thrust_t4_rises_with_pressure_ratio(runs):
    limits = runs[2].facts["no_thrust_T4"]
    values = [limits[r_p] for r_p in inv.T4_SWEEP_PRESSURE_RATIOS]
    assert np.all(np.diff(values) > 0)


def test_tsfc_has_an_interior_minimum_then_climbs(runs):
    data = valid(runs[2].data[""])
    for r_p in (10.0, 20.0, 30.0):
        curve = data[data["r_p"] == r_p]
        tsfc = curve["tsfc_g_per_kN_s"].to_numpy()
        lowest = int(np.argmin(tsfc))
        assert 0 < lowest < len(tsfc) - 1
        assert np.all(np.diff(tsfc[lowest:]) > 0)
    hottest = data[data["T4_K"] == inv.T4_SWEEP[-1]]
    assert np.all(np.diff(hottest["tsfc_g_per_kN_s"]) < 0)  # higher r_p, lower TSFC at 2000 K


# --- 3. Component efficiency ----------------------------------------------------------------


def test_thrust_never_falls_with_component_efficiency(runs):
    data = runs[3].data[""]
    for (_, _), curve in data.groupby(["operating_point", "component"]):
        assert np.all(np.diff(curve["thrust_kN"]) > 0)


def test_named_most_important_component_has_the_largest_range(runs):
    sensitivity = runs[3].data["sensitivity"]
    for point, key in ((inv.STATIC_POINT[0], "most_important"), (inv.CRUISE_POINT[0], "cruise_most_important")):
        rows = sensitivity[sensitivity["operating_point"] == point]
        assert rows.loc[rows["thrust_range_kN"].idxmax(), "component"] == runs[3].facts[key]
        assert runs[3].facts[key] in runs[3].summary


# --- 4. Flight conditions -----------------------------------------------------------------------


def test_thrust_falls_with_altitude_and_speed(runs):
    data = runs[4].data["altitude"]
    for V0 in inv.FLIGHT_SPEEDS:
        assert np.all(np.diff(data[data["V0_m_s"] == V0]["thrust_kN"]) < 0)
    for _, curve in data.groupby("altitude_m"):
        assert np.all(np.diff(curve.sort_values("V0_m_s")["thrust_kN"]) < 0)
        assert np.all(np.diff(curve.sort_values("V0_m_s")["tsfc_g_per_kN_s"]) > 0)


def test_flight_efficiencies(runs):
    data = runs[4].data["speed"]
    flying = data[data["V0_m_s"] > 0]
    assert np.isnan(data["eta_p"].iloc[0])  # undefined in a static test
    assert np.all(np.diff(flying["eta_p"]) > 0)
    assert np.all(np.diff(flying["eta_th"]) > 0)
    assert np.allclose(flying["eta_o"], flying["eta_p"] * flying["eta_th"], rtol=1e-12)


def test_static_tsfc_rises_with_altitude(runs):
    assert runs[4].facts["tsfc_static_percent"] > 0


# --- 5. Hot vs cold day ---------------------------------------------------------------------------


def test_hot_day_loses_thrust_and_density_scaling_loses_more(runs):
    data = runs[5].data[""]
    for (_, _), curve in data.groupby(["r_p", "air_flow"]):
        assert np.all(np.diff(curve["thrust_kN"]) < 0)
    facts = runs[5].facts
    assert all(scaled < fixed < 0 for scaled, fixed in zip(facts["scaled_loss"], facts["fixed_loss"]))
    assert all(gain > 0 for gain in facts["cold_gain"])
    assert np.all(np.diff(facts["fixed_loss"]) < 0)  # the loss grows with r_p


def test_hot_day_tsfc_direction_matches_the_summary(runs):
    tsfc_hot = runs[5].facts["tsfc_hot"]
    if max(tsfc_hot) < 0:
        assert "TSFC falls" in runs[5].summary
    elif min(tsfc_hot) > 0:
        assert "TSFC rises" in runs[5].summary


# --- 6. Gas model ----------------------------------------------------------------------------------


def test_two_gas_gives_more_thrust_and_more_fuel_than_thrust(runs):
    data = valid(runs[6].data[""])
    assert (data["thrust_difference_percent"] > 0).all()
    assert (data["tsfc_difference_percent"] > 0).all()
    assert (data["fuel_difference_percent"] > data["thrust_difference_percent"]).all()


def test_thrust_gap_widens_with_pressure_ratio_and_is_largest_at_low_t4(runs):
    data = valid(runs[6].data[""])
    for _, curve in data.groupby("T4_K"):
        assert np.all(np.diff(curve["thrust_difference_percent"]) > 0)
    at_top = data[np.isclose(data["r_p"], inv.PRESSURE_RATIOS[-1])].sort_values("T4_K")
    assert np.all(np.diff(at_top["thrust_difference_percent"]) < 0)


# --- 7. Spool-up ------------------------------------------------------------------------------------


def test_histories_are_monotonic_between_throttle_changes(runs):
    data = runs[7].data[""]
    step_time = inv.SCRIPTED_THROTTLE_SCHEDULE[1][0]
    cutback = inv.SCRIPTED_THROTTLE_SCHEDULE[2][0]
    for _, curve in data.groupby("tau_s"):
        rising = curve[(curve["t_s"] >= step_time) & (curve["t_s"] <= cutback)]
        falling = curve[curve["t_s"] >= cutback]
        for column in ("T4_K", "m_dot_a_kg_s", "m_dot_f_kg_s", "thrust_kN"):
            # RK45 output wobbles at its tolerance (atol 1e-6 K on T4) as it settles.
            noise = SOLVER_NOISE_RELATIVE * curve[column].abs().max()
            assert np.all(np.diff(rising[column]) >= -noise), column
            assert np.all(np.diff(falling[column]) <= noise), column
        assert curve["valid"].all()


def test_rise_time_grows_with_tau(runs):
    rise = runs[7].facts["rise_time"]
    reached = [rise[tau] for tau in inv.SPOOL_TAUS if not np.isnan(rise[tau])]
    assert len(reached) >= 2
    assert np.all(np.diff(reached) > 0)
