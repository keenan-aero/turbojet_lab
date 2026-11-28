"""Textbook reference case for SPEC Section 6 item 7 (Cengel & Boles, ideal jet-propulsion cycle).

TODO(SPEC 6.7): SPEC Section 6 item 7 still holds placeholders, so TEXTBOOK_CASE is
None and the check is reported as SKIPPED. When the numbers from the textbook
example are supplied, fill in TEXTBOOK_CASE below. The validation report and
tests/test_textbook_case.py then run the comparison with no other changes. Never
invent textbook numbers.

How the comparison is set up (see analysis/validation.py, check_textbook_case):
 - The textbook's ideal cycle uses cold-air-standard properties (cp = 1.005
   kJ/(kg*K), k = 1.4), neglects fuel mass, and has every efficiency equal to 1.
   The model is run with exactly those settings.
 - The textbook gives ambient P and T directly. The model takes altitude and a
   hot/cold-day offset, so the altitude comes from P with the inverse ISA and the
   offset is T0 - T_ISA(altitude).
 - Station numbering: if the edition numbers the states 1 (diffuser inlet) through
   6 (nozzle exit), textbook state 1 is station "0" here (SPEC 4.4) and states 2
   to 6 keep their numbers. Enter expected temperatures under the model's station
   labels.
 - Cengel & Boles define propulsive efficiency as propulsive power over heat input
   rate, W_P/Q_in. In this project's terms (SPEC 4.6) that ratio is the overall
   efficiency eta_o, so the textbook's "propulsive efficiency" is compared with
   eta_o, not eta_p = F*V0/dKE. Check this against the definition in the edition used.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TextbookCase:
    """Inputs and expected outputs of one textbook example.

    Fields:
        source: edition and example number, e.g. "Cengel & Boles, 9th ed., Example ...".
        P0: ambient pressure [kPa].
        T0: ambient temperature [K].
        V0: flight speed [m/s].
        r_p: compressor pressure ratio [-].
        T4: turbine inlet temperature [K].
        m_dot_a: air mass flow rate [kg/s].
        expected_T: textbook temperatures [K] keyed by model station label
            ("2", "3", "4", "5", "6"); include only the states the example gives.
        expected_V6: nozzle exit velocity [m/s].
        expected_propulsive_power: W_P = F*V0 [kW].
        expected_propulsive_efficiency: the textbook's W_P/Q_in as a fraction [-]
            (for example 0.25 for 25 %).
        relative_tolerance: allowed relative difference [-]; textbook answers are
            rounded to about three significant figures.
    """

    source: str
    P0: float
    T0: float
    V0: float
    r_p: float
    T4: float
    m_dot_a: float
    expected_T: dict[str, float] = field(default_factory=dict)
    expected_V6: float | None = None
    expected_propulsive_power: float | None = None
    expected_propulsive_efficiency: float | None = None
    relative_tolerance: float = 0.01


# Fill in from the textbook, replacing every "..." (do not guess any value):
#
# TEXTBOOK_CASE = TextbookCase(
#     source="Cengel & Boles, ... edition, Example ...",
#     P0=..., T0=..., V0=..., r_p=..., T4=..., m_dot_a=...,
#     expected_T={"2": ..., "3": ..., "4": ..., "5": ..., "6": ...},
#     expected_V6=...,
#     expected_propulsive_power=...,
#     expected_propulsive_efficiency=...,
# )
TEXTBOOK_CASE = None
