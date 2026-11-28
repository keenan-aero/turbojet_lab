"""Textbook reference case for SPEC Section 6 item 7.

Source: Borgnakke & Sonntag, Fundamentals of Thermodynamics, 10th ed., the
air-standard jet-propulsion cycle.

TODO(SPEC 6.7): TEXTBOOK_CASE is None until the numbers from the book are entered
below (the student fills this in). Until then the check is reported as SKIPPED and
tests/test_textbook_case.py is skipped. Once it is filled in, both run with no other
changes. Never invent textbook numbers.

How the comparison is set up (see analysis/validation.py, check_textbook_case):
 - The ideal cycle is run with every efficiency 1, no combustor pressure loss,
   cold-air-standard properties and no fuel mass. Pick an example that uses
   constant specific heats; one solved with the air tables (variable cp) will
   differ by a few percent.
 - The book uses cp = 1.004 kJ/(kg*K) for air; the model uses the SPEC value 1.005.
   That 0.1 % difference is well inside the default 1 % tolerance.
 - The book gives P and T entering the engine directly. The model takes altitude and
   a hot/cold-day offset, so the altitude comes from P0 with the inverse ISA and the
   offset is T0 - T_ISA(altitude).
 - Station numbering: the Borgnakke & Sonntag solution manual (6th ed., Fig. 12.9)
   numbers the jet cycle 1 = compressor inlet, 2 = compressor exit, 3 = turbine
   inlet, 4 = turbine exit (nozzle inlet), 5 = nozzle exit. Those are stations
   "2", "3", "4", "5", "6" in this model (SPEC 4.4). Check the 10th-edition figure
   and map by physical location if it differs. In a static example (no flight
   speed), the compressor inlet state is the ambient state (P0, T0).
 - Propulsive efficiency: textbooks disagree on its definition, so set
   propulsive_efficiency_definition to match the formula printed in the book:
     EFFICIENCY_OVER_HEAT_INPUT ("W_P/Q_in")  ->  compared with eta_o = F*V0/(m_dot_f*LHV)
     EFFICIENCY_OVER_KE_GAIN    ("W_P/dKE")   ->  compared with eta_p = F*V0/dKE
   If the example gives a propulsive efficiency and this field is not set, the check
   fails with a message saying so.
"""

from dataclasses import dataclass, field

EFFICIENCY_OVER_HEAT_INPUT = "W_P/Q_in"  # propulsive power / heat input rate = this model's eta_o
EFFICIENCY_OVER_KE_GAIN = "W_P/dKE"  # propulsive power / kinetic-energy gain = this model's eta_p
EFFICIENCY_DEFINITIONS = (EFFICIENCY_OVER_HEAT_INPUT, EFFICIENCY_OVER_KE_GAIN)


@dataclass(frozen=True)
class TextbookCase:
    """Inputs and expected outputs of one textbook example.

    Fields:
        source: edition and example or problem number.
        P0: pressure entering the engine [kPa].
        T0: temperature entering the engine [K].
        V0: flight speed [m/s]; 0 for a static example.
        r_p: compressor pressure ratio [-].
        T4: turbine inlet temperature [K].
        m_dot_a: air mass flow rate [kg/s]; any positive value if the example is per kg.
        expected_T: textbook temperatures [K] keyed by model station label
            ("2", "3", "4", "5", "6"); include only the states the example gives.
        expected_V6: nozzle exit velocity [m/s].
        expected_propulsive_power: W_P = F*V0 [kW].
        expected_propulsive_efficiency: the book's propulsive efficiency as a fraction [-].
        propulsive_efficiency_definition: EFFICIENCY_OVER_HEAT_INPUT or
            EFFICIENCY_OVER_KE_GAIN, matching the book's formula.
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
    propulsive_efficiency_definition: str | None = None
    relative_tolerance: float = 0.01


# Fill in from the textbook, replacing every "..." (do not guess any value). Leave out
# the fields the example does not give.
#
# TEXTBOOK_CASE = TextbookCase(
#     source="Borgnakke & Sonntag, Fundamentals of Thermodynamics, 10th ed., Example/Problem ...",
#     P0=..., T0=..., V0=..., r_p=..., T4=..., m_dot_a=...,
#     expected_T={"2": ..., "3": ..., "4": ..., "5": ..., "6": ...},
#     expected_V6=...,
#     expected_propulsive_power=...,
#     expected_propulsive_efficiency=...,
#     propulsive_efficiency_definition=EFFICIENCY_OVER_HEAT_INPUT,  # or EFFICIENCY_OVER_KE_GAIN
# )
TEXTBOOK_CASE = None
