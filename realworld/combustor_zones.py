"""Empirical combustor-zone data and rules for the Combustor Lab (SPEC 16.2.1).

APPROXIMATE, and kept apart from the validated cycle (SPEC 16.1). The cycle in
thermo/ treats the combustor as one energy balance; this module adds what the
cycle does not model: how the air is split between the zones, how hot a flame
really gets, and when a flame goes out. Every number here comes from
realworld/data.py (with its source) or from the flame table generated from NASA
data (realworld/flame_table.py). The few values that only shape the drawing or
the falloff of efficiency are labeled ILLUSTRATIVE where they are defined.

Sources (details and access dates in realworld/data.py):
    Air split and lean limit: J. M. Seitzman, Aircraft Combustors, Georgia Tech
        AE 4451 lecture notes (2020), slides 4 and 10.
    Flame temperatures: chemical equilibrium with NASA data (McBride, Gordon and
        Reno, 1993, NASA TM-4513) for the Jet A of NASA TP-2359 (1984); see
        tools/flame_equilibrium.py.
"""

from realworld import data, flame_table

ATM_KPA = 101.325  # kPa per standard atmosphere (exact)

# --- Air split (sourced defaults and typical ranges) -------------------------------------------
PRIMARY_DEFAULT = data.value("combustor_primary_air")  # -, swirler plus primary holes
INTERMEDIATE_DEFAULT = data.value("combustor_intermediate_air")  # -, intermediate plus wall-cooling holes
DILUTION_DEFAULT = data.value("combustor_dilution_air")  # -, dilution holes
PRIMARY_TYPICAL = (data.DATA["combustor_primary_air"].low, data.DATA["combustor_primary_air"].high)
INTERMEDIATE_TYPICAL = (data.DATA["combustor_intermediate_air"].low, data.DATA["combustor_intermediate_air"].high)
DILUTION_TYPICAL = (data.DATA["combustor_dilution_air"].low, data.DATA["combustor_dilution_air"].high)

# Limits of the lab's sliders. These are not facts about engines: they let an Engineer
# explore outside the typical ranges above (which the lab marks) without breaking the model.
PRIMARY_LIMITS = (0.10, 0.50)  # -
INTERMEDIATE_LIMITS = (0.10, 0.75)  # -
DILUTION_MIN = 0.0  # -, the dilution share is whatever air is left

# --- Pressure loss ------------------------------------------------------------------------------
LOSS_DEFAULT = data.value("combustor_pressure_loss")  # -, dP/P3 of an annular combustor
LOSS_TYPICAL = (data.DATA["combustor_pressure_loss"].low, data.DATA["combustor_pressure_loss"].high)

# --- Lean limit ---------------------------------------------------------------------------------
LEAN_BLOWOUT = data.DATA["premixed_lean_limit"].low  # primary-zone equivalence ratio: the flame goes out
LEAN_UNSTABLE = data.DATA["premixed_lean_limit"].high  # below this, combustion efficiency starts to fall

RESIDENCE_TIME_TEXT = "a few milliseconds"  # Seitzman (2020), slide 2: "few ms to complete combustion"
RESIDENCE_TIME_SOURCE = "J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes (2020), slide 2"

# --- Drawing geometry (ILLUSTRATIVE) ------------------------------------------------------------
# Positions along the liner as a fraction of its length. Real lengths vary from engine to
# engine; these follow the layout of Seitzman's slide 4 figure and only place the zones.
PRIMARY_END = 0.30  # end of the primary zone
INTERMEDIATE_SPAN = (0.30, 0.55)  # intermediate and cooling air enter here
INTERMEDIATE_END = 0.62  # end of the intermediate zone
DILUTION_SPAN = (0.62, 0.85)  # dilution air enters and mixes in here
FLAME_FRONT = 0.06  # length over which the spray evaporates and lights (drawing only)


def efficiency_factor(phi_primary):
    """Return combustion efficiency as a fraction of its design value [-].

    ILLUSTRATIVE shape between sourced end points: 1 when the primary zone is at or
    above the top of the lean band (0.43), 0 (blowout) at its bottom (0.35), and a
    smooth step in between. Rich mixtures return 1: fuel that cannot burn in the
    primary zone finishes in the intermediate zone (see SPEC 16.7 item 4).

    Equation:
        s = (phi_p - 0.35)/(0.43 - 0.35), clipped to [0, 1];  factor = 3*s^2 - 2*s^3.
    """
    s = (phi_primary - LEAN_BLOWOUT) / (LEAN_UNSTABLE - LEAN_BLOWOUT)
    s = min(max(s, 0.0), 1.0)
    return s * s * (3.0 - 2.0 * s)


def flame_temperature(far, T_air, P_kPa):
    """Return the equilibrium adiabatic flame temperature [K] of a Jet A-air mixture.

    Inputs:
        far: local fuel-air mass ratio of the fuel that burns [-].
        T_air: combustor inlet air temperature [K].
        P_kPa: pressure [kPa].
    Output:
        Flame temperature [K], from realworld/flame_table.py (clamped at the table's edges).
    Equation:
        phi_chem = far/F_ST (F_ST = 0.06823 for the tabulated Jet A and dry air).
    """
    return flame_table.flame_temperature(far / flame_table.F_ST, T_air, P_kPa / ATM_KPA)


def in_table(far, T_air, P_kPa):
    """Return True when a flame-temperature lookup needs no clamping."""
    return flame_table.in_range(far / flame_table.F_ST, T_air, P_kPa / ATM_KPA)

# Hole rows of the drawing (ILLUSTRATIVE positions along the liner, inside the zones above)
HOLE_ROWS = {
    "primary": (0.20,),
    "intermediate": (0.36, 0.48),
    "dilution": (0.66, 0.78),
    "cooling": (0.08, 0.27, 0.57, 0.88),  # wall-cooling slots (their air is part of the intermediate share)
}
