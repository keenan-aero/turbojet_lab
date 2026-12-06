"""Textbook reference case for SPEC Section 6 item 7.

Source: Borgnakke & Sonntag, Fundamentals of Thermodynamics, 10th ed., Example 10.5
(Section 10.5): the ideal jet-propulsion cycle. The book's copy is kept in reference/
(git-ignored, never committed). Only the example's numbers are entered here.

The example in short: an ideal (reversible, adiabatic) static turbojet. Air enters
the compressor at 100 kPa and 288.2 K, the compressor pressure ratio is 10, the
turbine inlet temperature is 1373.2 K, the turbine makes just enough work to drive
the compressor, and the nozzle expands the gas back to 100 kPa. The book uses
constant specific heats (cp = 1.004 kJ/(kg*K), k = 1.4) and does not add fuel mass.

How the comparison is set up (see analysis/validation.py, check_textbook_case):
 - The ideal cycle is run with every efficiency 1, no combustor pressure loss,
   cold-air-standard properties and no fuel mass.
 - The book uses cp = 1.004 kJ/(kg*K) for air; the model uses the SPEC value 1.005
   (thermo/constants.py, not an input). Both use k = 1.4.
 - The book gives P and T entering the engine directly. The model takes altitude and
   a hot/cold-day offset, so the altitude comes from P0 with the inverse ISA and the
   offset is T0 - T_ISA(altitude).
 - Station numbering: the book's Fig. 10.11 numbers the cycle 1 = compressor inlet,
   2 = compressor exit, 3 = turbine inlet, 4 = turbine exit (nozzle inlet),
   5 = nozzle exit. Those are stations "2", "3", "4", "5", "6" in this model
   (SPEC 4.4). The example is static (V0 = 0), so the compressor inlet state is also
   the ambient state, station "0".
 - Tolerance: the book carries rounded intermediate results from state to state
   (its T2 = 556.8 K, where k = 1.4 gives 556.4 K exactly) and uses cp = 1.004, so
   the model differs from it by up to about 0.12 % (P5). The check allows 0.5 %.
 - Propulsive efficiency: textbooks disagree on its definition, so
   propulsive_efficiency_definition records the formula the book prints:
     EFFICIENCY_OVER_HEAT_INPUT ("W_P/Q_in")  ->  compared with eta_o = F*V0/(m_dot_f*LHV)
     EFFICIENCY_OVER_KE_GAIN    ("W_P/dKE")   ->  compared with eta_p = F*V0/dKE
     NOT_APPLICABLE ("not applicable")        ->  the example gives none (Example 10.5
                                                  is static, so W_P = F*V0 = 0)
   If the example gives a propulsive efficiency and this field is not one of the two
   formulas, the check fails with a message saying so.
"""

from dataclasses import dataclass, field

EFFICIENCY_OVER_HEAT_INPUT = "W_P/Q_in"  # propulsive power / heat input rate = this model's eta_o
EFFICIENCY_OVER_KE_GAIN = "W_P/dKE"  # propulsive power / kinetic-energy gain = this model's eta_p
EFFICIENCY_DEFINITIONS = (EFFICIENCY_OVER_HEAT_INPUT, EFFICIENCY_OVER_KE_GAIN)
NOT_APPLICABLE = "not applicable"  # the example gives no propulsive efficiency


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
        expected_P: textbook pressures [kPa] keyed by model station label; include
            only the states the example works out (not the given ones).
        expected_w_c: compressor specific work [kJ/kg air].
        expected_V6: nozzle exit velocity [m/s].
        expected_propulsive_power: W_P = F*V0 [kW].
        expected_propulsive_efficiency: the book's propulsive efficiency as a fraction [-].
        propulsive_efficiency_definition: EFFICIENCY_OVER_HEAT_INPUT or
            EFFICIENCY_OVER_KE_GAIN, matching the book's formula, or NOT_APPLICABLE
            when the example gives none.
        book_states: the book's state number for each model station label, used to
            label the comparison table (for example {"3": "2"}).
        relative_tolerance: allowed relative difference [-]; textbook answers are
            rounded to about three or four significant figures.
    """

    source: str
    P0: float
    T0: float
    V0: float
    r_p: float
    T4: float
    m_dot_a: float
    expected_T: dict[str, float] = field(default_factory=dict)
    expected_P: dict[str, float] = field(default_factory=dict)
    expected_w_c: float | None = None
    expected_V6: float | None = None
    expected_propulsive_power: float | None = None
    expected_propulsive_efficiency: float | None = None
    propulsive_efficiency_definition: str | None = None
    book_states: dict[str, str] = field(default_factory=dict)
    relative_tolerance: float = 0.01


# Borgnakke & Sonntag, 10th ed., Example 10.5 (numbers only; book states in comments).
TEXTBOOK_CASE = TextbookCase(
    source="Borgnakke & Sonntag, 10th ed., Example 10.5",
    P0=100.0,  # kPa, book state 1 (0.1 MPa)
    T0=288.2,  # K, book state 1 (15 deg C)
    V0=0.0,  # m/s, static example
    r_p=10.0,  # -, book state 2 is 1.0 MPa
    T4=1373.2,  # K, book state 3 (1100 deg C)
    m_dot_a=1.0,  # kg/s, the example is per kg of air
    expected_T={
        "3": 556.8,  # K, book T2
        "5": 1104.6,  # K, book T4
        "6": 710.8,  # K, book T5
    },
    expected_P={"5": 466.8},  # kPa, book P4 = 0.4668 MPa
    expected_w_c=269.5,  # kJ/kg, book w_c
    expected_V6=889.0,  # m/s, book V5
    propulsive_efficiency_definition=NOT_APPLICABLE,  # static example: gives none
    book_states={"2": "1", "3": "2", "4": "3", "5": "4", "6": "5"},
    relative_tolerance=0.005,
)
