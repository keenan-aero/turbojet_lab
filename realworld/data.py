"""Sourced real-world reference values (SPEC 14.1 rule 3 and 14.7).

Every number the app shows that does not come from the thermodynamic model lives
here, with its units, its source, the source's year, and a flag that says whether
it is approximate or illustrative. Values with real spread carry a low-high range.
No value is invented: each was looked up on the date in ACCESSED, and the note says
how it was read. tests/test_realworld_data.py checks that every entry is complete,
and tests/test_units.py recomputes every comparison the app shows from these values.

Temperatures are in degrees Celsius here because that is how the sources state
them; ui/units.py converts them to kelvin where it compares them with the model.
"""

from dataclasses import dataclass

ACCESSED = "2026-11-29"  # date the sources below were read


@dataclass(frozen=True)
class SourcedValue:
    """One real-world reference value.

    Fields:
        label: what the value describes, in plain words.
        value: the value used by the app [units].
        low, high: range of the value [units]; equal to value when there is no spread.
        units: units of value, low and high.
        source: who publishes it, and the document.
        url: where it was read.
        year: year of the source (or of access, for an undated page; see note).
        approximate: True when the value is approximate or illustrative.
        note: how the value was read, and its limits.
    """

    label: str
    value: float
    low: float
    high: float
    units: str
    source: str
    url: str
    year: int
    approximate: bool
    note: str = ""


# --- Unit definitions (exact) ------------------------------------------------------------------
POUND_KG = 0.45359237  # kg per avoirdupois pound (exact, NIST Handbook 44)
US_GALLON_L = 3.785411784  # L per US gallon (exact, NIST Handbook 44)
BARREL_US_GALLONS = 42.0  # US gallons per barrel of petroleum (EIA)
FOOT_M = 0.3048  # m per foot (exact, NIST Handbook 44)
SQUARE_FOOT_M2 = FOOT_M**2  # m^2 per square foot
FAHRENHEIT_ZERO = 32.0  # deg F at 0 deg C
FAHRENHEIT_PER_CELSIUS = 1.8  # deg F per deg C


def _celsius(fahrenheit):
    """Convert a temperature from deg F to deg C: C = (F - 32)/1.8."""
    return (fahrenheit - FAHRENHEIT_ZERO) / FAHRENHEIT_PER_CELSIUS


NIST_HANDBOOK_44 = "https://www.nist.gov/pml/owm/nist-handbook-44-current-edition"
USGS_HAWAII_FAQ = "https://www.usgs.gov/faqs/how-hot-a-hawaiian-volcano"
ANDERSON_APD = "Anderson, Aircraft Performance and Design, McGraw-Hill (ISBN 0-07-001971-1)"
ANDERSON_APD_URL = "https://openlibrary.org/isbn/0070019711"  # catalog entry for the book
SEITZMAN_COMBUSTORS = "https://seitzman.gatech.edu/classes/ae4451/combustors.pdf"

DATA = {
    # --- Definitions ------------------------------------------------------------------------------
    "standard_gravity": SourcedValue(
        label="standard acceleration of gravity, g_n",
        value=9.80665, low=9.80665, high=9.80665, units="m/s^2",
        source="NIST, CODATA 2022 recommended values (exact by definition)",
        url="https://physics.nist.gov/cgi-bin/cuu/Value?gn", year=2022, approximate=False,
        note="Turns a mass into its weight, W = m*g_n.",
    ),
    "pound": SourcedValue(
        label="one pound (avoirdupois)", value=POUND_KG, low=POUND_KG, high=POUND_KG, units="kg",
        source="NIST Handbook 44, Appendix C (exact definition)", url=NIST_HANDBOOK_44, year=2024,
        approximate=False,
    ),
    "us_gallon": SourcedValue(
        label="one US gallon", value=US_GALLON_L, low=US_GALLON_L, high=US_GALLON_L, units="L",
        source="NIST Handbook 44, Appendix C (exact definition)", url=NIST_HANDBOOK_44, year=2024,
        approximate=False,
    ),
    "barrel": SourcedValue(
        label="one barrel of petroleum", value=BARREL_US_GALLONS, low=BARREL_US_GALLONS, high=BARREL_US_GALLONS,
        units="US gal", source="U.S. Energy Information Administration, Units and calculators explained",
        url="https://www.eia.gov/energyexplained/units-and-calculators/", year=2026, approximate=False,
    ),
    # --- Masses for thrust comparisons ---------------------------------------------------------------
    "horse_mass": SourcedValue(
        label="an adult riding horse", value=1133.0 * POUND_KG, low=937.0 * POUND_KG, high=1300.0 * POUND_KG,
        units="kg",
        source="University of Minnesota Extension, Estimating horse bodyweight (breed averages measured on "
               "livestock scales, 2011-2017; page reviewed 2024)",
        url="https://extension.umn.edu/horse-health/estimating-horse-bodyweight", year=2024, approximate=True,
        note="Value: saddle-type average, 1133 lb. Range: Arabian (937 lb) to warmblood (1300 lb) averages.",
    ),
    "car_mass": SourcedValue(
        label="an average new car", value=4354.0 * POUND_KG, low=4354.0 * POUND_KG, high=4372.0 * POUND_KG,
        units="kg",
        source="U.S. EPA, 2025 Automotive Trends Report (EPA-420-R-26-001): average new U.S. light-duty vehicle, "
               "model year 2024",
        url="https://www.epa.gov/automotive-trends/highlights-automotive-trends-report", year=2026, approximate=True,
        note="4354 lb (model year 2024) to 4372 lb (model year 2023), including SUVs and pickups. The EPA page "
             "shows the weight in a figure, so the pound values were read from a news report of the EPA data "
             "(Jalopnik, 2026).",
    ),
    "elephant_mass": SourcedValue(
        label="an adult African savanna elephant (male)", value=6000.0, low=2800.0, high=6000.0, units="kg",
        source="San Diego Zoo Wildlife Alliance Library, African Elephant fact sheet: Characteristics "
               "(after Wittemyer 2011)",
        url="https://ielc.libguides.com/sdzg/factsheets/african_elephant/characteristics", year=2026,
        approximate=True,
        note="Average adult body weight: male 6000 kg, female 2800 kg.",
    ),
    # --- Reference temperatures (deg C, as published) -------------------------------------------------
    "oven_max_temperature": SourcedValue(
        label="a home oven at its hottest bake setting", value=_celsius(550.0), low=_celsius(500.0),
        high=_celsius(550.0), units="deg C",
        source="GE Appliances, Range and Wall Oven: Oven Temperature Limits",
        url="https://products.geappliances.com/appliance/gea-support-search-content?contentId=18501", year=2026,
        approximate=True,
        note="Bake range 170-550 F on most ranges and wall ovens, 170-500 F on some. The page is undated, so "
             "the year is the access year.",
    ),
    "red_glow_temperature": SourcedValue(
        label="rock glowing red-hot", value=700.0, low=600.0, high=800.0, units="deg C",
        source="U.S. Geological Survey FAQ, How hot is a Hawaiian volcano? (color of incandescent rock)",
        url=USGS_HAWAII_FAQ, year=2026, approximate=True,
        note="USGS: red indicates about 600-800 C. Color is only a rough guide to temperature.",
    ),
    "yellow_glow_temperature": SourcedValue(
        label="rock glowing yellow-hot", value=1100.0, low=1000.0, high=1200.0, units="deg C",
        source="U.S. Geological Survey FAQ, How hot is a Hawaiian volcano? (color of incandescent rock)",
        url=USGS_HAWAII_FAQ, year=2026, approximate=True,
        note="USGS: yellow indicates about 1000-1200 C.",
    ),
    "lava_temperature": SourcedValue(
        label="erupting lava from Kilauea volcano", value=1170.0, low=1140.0, high=1250.0, units="deg C",
        source="U.S. Geological Survey FAQ, How hot is a Hawaiian volcano?",
        url=USGS_HAWAII_FAQ, year=2026, approximate=True,
        note="Eruption temperature about 1170 C; lava in tubes about 1250 C; lava reaching the ocean about 1140 C.",
    ),
    "superalloy_melting": SourcedValue(
        label="nickel superalloy, the metal of the engine's hot parts, as it starts to melt",
        value=1260.0, low=1260.0, high=1336.0, units="deg C",
        source="Special Metals Corporation, INCONEL alloy 718 technical bulletin (melting range)",
        url="https://www.specialmetals.com/documents/technical-bulletins/inconel/inconel-alloy-718.pdf", year=2007,
        approximate=True,
        note="Melting range 2300-2437 F (1260-1336 C), so it starts to melt at 1260 C. Cast turbine-blade alloys "
             "melt in a similar range (IN-713C about 1260-1290 C in supplier datasheets). The bulletin year is "
             "approximate.",
    ),
    # --- Volumes for fuel comparisons ------------------------------------------------------------------
    "bucket_volume": SourcedValue(
        label="a big 5-gallon bucket", value=5.0 * US_GALLON_L, low=5.0 * US_GALLON_L, high=5.0 * US_GALLON_L,
        units="L", source="Nominal 5 US gallon pail; the gallon from NIST Handbook 44, Appendix C",
        url=NIST_HANDBOOK_44, year=2024, approximate=False,
    ),
    "bathtub_volume": SourcedValue(
        label="a full bathtub", value=70.0 * US_GALLON_L, low=70.0 * US_GALLON_L, high=70.0 * US_GALLON_L,
        units="L", source="U.S. EPA WaterSense (archived page): a full bathtub requires about 70 gallons",
        url="https://webarchive.library.unt.edu/eot2008/20080916161824/http:/www.epa.gov/watersense/water/simple.htm",
        year=2008, approximate=True, note="About 70 US gallons; real bathtubs vary in size.",
    ),
    # --- Fuel ------------------------------------------------------------------------------------------
    "jet_a_density": SourcedValue(
        label="Jet A fuel density at 15 C", value=800.0, low=775.0, high=840.0, units="kg/m^3",
        source="ASTM D1655 limits for Jet A and Jet A-1, as listed on the ExxonMobil Jet Fuel product data sheet",
        url="https://www.mobil.com/en-us/commercial-fuel/pds/gl-xx-jetfuel-series", year=2026, approximate=True,
        note="The specification allows 775-840 kg/m^3; 800 kg/m^3 is a typical value inside it.",
    ),
    "co2_per_kg_fuel": SourcedValue(
        label="CO2 made by burning one kilogram of jet fuel", value=3.16, low=3.157, high=3.16, units="kg/kg",
        source="ICAO Carbon Emissions Calculator Methodology (3.157 in the passenger methodology; 3.16 in the "
               "freighter methodology 1.0, 2023)",
        url="https://applications.icao.int/icec/Freighter_Methodology_1.0.pdf", year=2023, approximate=False,
        note="CO2 from the engine exhaust only, with no other climate effects.",
    ),
    "jet_fuel_price": SourcedValue(
        label="jet fuel price (global weekly average)", value=154.76 / BARREL_US_GALLONS,
        low=154.76 / BARREL_US_GALLONS, high=169.82 / BARREL_US_GALLONS, units="USD/US gal",
        source="IATA Jet Fuel Price Monitor: global average jet fuel price for the week before 2026-11-23",
        url="https://www.iata.org/en/publications/economics/fuel-monitor/", year=2026, approximate=True,
        note="$154.76/bbl, 8.9 % below the week before (about $169.8/bbl), divided by 42 US gal per barrel. "
             "Prices change every week, and airlines pay more once taxes and delivery are added, so the app "
             "lets you change it.",
    ),
    "airliner_thrust_to_weight": SourcedValue(
        label="thrust-to-weight ratio of jet airliners at take-off", value=0.2229, low=0.2229, high=0.360, units="-",
        source="Wikipedia, Thrust-to-weight ratio, Examples: Aircraft table (Airbus A340-300 Enhanced 0.2229 to "
               "Tupolev 154B 0.360, each at maximum take-off weight and full power)",
        url="https://en.wikipedia.org/wiki/Thrust-to-weight_ratio", year=2026, approximate=True,
        note="Read on 2026-11-30 (page edited 2026-09-28). Maximum static sea-level thrust divided by maximum "
             "take-off weight. The lowest airliner value is used as the least thrust-to-weight that still takes "
             "off; a real take-off also depends on the wing, the runway and the air.",
    ),
    # --- Combustor (Combustor Lab, SPEC 16.2.1; read 2026-12-01) ----------------------------------
    "combustor_primary_air": SourcedValue(
        label="share of combustor air entering the primary zone (swirler plus primary holes)",
        value=0.20, low=0.20, high=0.40, units="-",
        source="J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes, slide 4 (air staging "
               "fractions for mid-generation combustors)",
        url=SEITZMAN_COMBUSTORS, year=2020, approximate=True,
        note="Read on 2026-12-01 from the slide's figure: primary air swirler and primary holes about 20-40 %. "
             "The lab uses the low end, 20 %, so the cycle's very lean idle (overall equivalence ratio 0.093) "
             "keeps its primary zone above the lean limit.",
    ),
    "combustor_intermediate_air": SourcedValue(
        label="share of combustor air entering through the intermediate and wall-cooling holes",
        value=0.60, low=0.40, high=0.60, units="-",
        source="J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes, slide 4",
        url=SEITZMAN_COMBUSTORS, year=2020, approximate=True,
        note="Read on 2026-12-01 from the slide's figure: intermediate holes and cooling holes together about "
             "40-60 %. The source does not split cooling from intermediate air, so the lab keeps them together.",
    ),
    "combustor_dilution_air": SourcedValue(
        label="share of combustor air entering through the dilution holes",
        value=0.20, low=0.20, high=0.20, units="-",
        source="J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes, slide 4",
        url=SEITZMAN_COMBUSTORS, year=2020, approximate=True,
        note="Read on 2026-12-01 from the slide's figure: dilution holes about 20 %.",
    ),
    "premixed_lean_limit": SourcedValue(
        label="lean flammability limit of premixed jet fuel and air at typical combustor inlet temperatures",
        value=0.35, low=0.35, high=0.43, units="equivalence ratio",
        source="J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes, slide 4",
        url=SEITZMAN_COMBUSTORS, year=2020, approximate=True,
        note="Read on 2026-12-01: \"for premixed jet fuel-air at typical T3 values, can't sustain a flame "
             "(without help) below E.R. ~ 0.35-0.43\". The lab applies the band to the primary zone: combustion "
             "efficiency falls across it (an illustrative shape) and the flame blows out at 0.35. Real spray "
             "flames held by recirculation can burn somewhat leaner on a zone average.",
    ),
    "combustor_pressure_loss": SourcedValue(
        label="combustor total-pressure loss as a share of the inlet pressure",
        value=0.05, low=0.05, high=0.07, units="-",
        source="J. M. Seitzman, Aircraft Combustors, Georgia Tech AE 4451 lecture notes, slide 10",
        url=SEITZMAN_COMBUSTORS, year=2020, approximate=True,
        note="Read on 2026-12-01: annular combustors lowest, about 5 %; can-annular about 6 %; can about 7 %. "
             "The lab starts at the annular value.",
    ),
    "jet_a_stoichiometric_far": SourcedValue(
        label="stoichiometric fuel-air mass ratio of ASTM Jet A in dry air",
        value=0.06824, low=0.06824, high=0.06824, units="-",
        source="NASA TP-2359 (Jones, Trout, Wear and McBride, Combustion Gas Properties I - ASTM Jet A Fuel "
               "and Dry Air), table I listings",
        url="https://ntrs.nasa.gov/citations/19850001757", year=1984, approximate=True,
        note="Read on 2026-12-01 as F/A divided by the equivalence ratio in the listings (0.05800/0.85, "
             "0.08189/1.2). The cycle's F_STOICHIOMETRIC = 0.068 agrees to 0.4 %.",
    ),
    # --- Failure modes (SPEC 14.7.4; read 2026-12-01) --------------------------------------------------
    "blade_life_halving": SourcedValue(
        label="hot-part temperature rise that halves creep life",
        value=15.0, low=10.0, high=25.0, units="K",
        source="TU Graz ITTM and A. Rossmann, Aeroengine Safety, 12.5.1 Fundamentals of Creep Behavior",
        url="https://aeroenginesafety.tugraz.at/doku.php?id=12%3A125%3A1251%3A1251", year=2020, approximate=True,
        note="Read on 2026-12-01 (page last modified 2020-08-18): \"a temperature increase of about 15 \u00b0C "
             "reduces the creep life of a part by half\", and every further 15 \u00b0C halves it again (a 45 "
             "\u00b0C rise is about a factor of 10), for hot-part materials used near their limits; creep life "
             "scatters by about 50 %. Other sources give 10-15 \u00b0C or 20-25 \u00b0C. The lab applies it to the "
             "turbine inlet temperature, assuming the blade cooling is unchanged, so metal and gas temperatures "
             "rise together.",
    ),
    # --- What it takes to build an engine (SPEC 14.7.2; read 2026-12-01) ---------------------------------
    "leap_nozzle_parts": SourcedValue(
        label="parts welded and brazed together in the fuel nozzle tip that the LEAP engine 3D-prints as one",
        value=20.0, low=20.0, high=20.0, units="parts",
        source="GE Reports, World's First Plant to Print Jet Engine Nozzles in Mass Production (and related GE "
               "Reports articles on the LEAP fuel nozzle)",
        url="https://www.ge.com/news/reports/worlds-first-plant-to-print-jet-engine-nozzles-in", year=2014,
        approximate=True,
        note="Read on 2026-12-01: the tip had been \"more than 20\" parts welded and brazed together; additive "
             "manufacturing prints it as one piece. Manufacturer claim (GE is part of CFM, the LEAP's maker).",
    ),
    "leap_nozzle_weight_saving": SourcedValue(
        label="weight saved by the 3D-printed LEAP fuel nozzle tip compared with its predecessor",
        value=0.25, low=0.25, high=0.25, units="-",
        source="GE Reports articles on the LEAP fuel nozzle (2014-2017)",
        url="https://www.ge.com/news/reports/worlds-first-plant-to-print-jet-engine-nozzles-in", year=2014,
        approximate=True,
        note="Read on 2026-12-01: 25 percent lighter than its predecessors, and more than five times as durable. "
             "Manufacturer claim.",
    ),
    "leap_nozzle_durability": SourcedValue(
        label="durability of the 3D-printed LEAP fuel nozzle tip relative to the previous design",
        value=5.0, low=5.0, high=5.0, units="times",
        source="GE Reports articles on the LEAP fuel nozzle (2014-2017)",
        url="https://www.ge.com/news/reports/worlds-first-plant-to-print-jet-engine-nozzles-in", year=2014,
        approximate=True,
        note="Read on 2026-12-01: \"five times more durable than the previous model\". Manufacturer claim; a "
             "Fortune article gives \"five times stronger\", a different measure.",
    ),
    "gas_turbine_blade_cost_share": SourcedValue(
        label="share of an industrial gas turbine's cost that is in its blades",
        value=0.30, low=0.30, high=0.30, units="-",
        source="Thunder Said Energy, Gas turbines: cost breakdown by component (data file)",
        url="https://thundersaidenergy.com/downloads/gas-turbine-breakdown-by-component/", year=2024,
        approximate=True,
        note="Read on 2026-12-01: blades are \"c30% of the total cost and c7% of the total mass\" of an industrial "
             "gas turbine (an estimate). Aero-engine part costs are not public; the app quotes this as the closest "
             "sourced figure, for an industrial machine, not a jet engine.",
    ),
    "airliner_lift_to_drag": SourcedValue(
        label="lift-to-drag ratio of a jet airliner in cruise", value=17.7, low=15.3, high=20.0, units="-",
        source="Wikipedia, Lift-to-drag ratio (Boeing 747 in cruise, 17.7; jetliner table 15.3-15.5 for 747 "
               "variants; about 20 for the newest airliners)",
        url="https://en.wikipedia.org/wiki/Lift-to-drag_ratio", year=2026, approximate=True,
        note="Read on 2026-12-01. In steady level cruise thrust equals drag, so the thrust needed is the weight "
             "divided by L/D. Used for Fuel for the Trip with the illustrative small jet.",
    ),
    # --- Aircraft for Test Flight (SPEC 17.5); read on 2026-12-19 ---------------------------------------
    "jet_zero_lift_drag": SourcedValue(
        label="zero-lift drag coefficient of a streamlined multiengine jet", value=0.015, low=0.015, high=0.015,
        units="-", source=ANDERSON_APD + ", Example 5.1, p. 203-204", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="C_D,0 = 0.015, \"a generic value typical of streamlined, multiengine jet aircraft\"; the author calls "
             "the polar \"only an educated guess\".",
    ),
    "jet_drag_due_to_lift": SourcedValue(
        label="drag-due-to-lift factor K of the same jet, in C_D = C_D,0 + K*C_L^2", value=0.08, low=0.08, high=0.08,
        units="-", source=ANDERSON_APD + ", Example 5.1, p. 203-204", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="K = 0.02 + 0.06 = 0.08 at an aspect ratio of 5.92, which is an Oswald efficiency of 0.67.",
    ),
    "jet_aspect_ratio": SourcedValue(
        label="wing aspect ratio of the same jet", value=5.92, low=5.92, high=5.92, units="-",
        source=ANDERSON_APD + ", Example 5.1, p. 203-204", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="The example aircraft is modeled on a Gulfstream IV; used with the two drag values above so that the "
             "polar stays consistent.",
    ),
    "airfoil_lift_slope": SourcedValue(
        label="lift slope of a NACA 2412 airfoil section", value=0.105, low=0.105, high=0.105, units="1/deg",
        source=ANDERSON_APD + ", Chapter 2", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="a_0 = 0.105 per degree. The wing's slope follows from a = a_0/(1 + a_0/(pi*e_1*AR)), Eq. 2.15.",
    ),
    "airfoil_zero_lift_angle": SourcedValue(
        label="zero-lift angle of attack of a NACA 2412 airfoil section", value=-2.2, low=-2.2, high=-2.2, units="deg",
        source=ANDERSON_APD + ", Chapter 2", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="alpha at zero lift = -2.2 degrees, a typical cambered section.",
    ),
    "business_jet_takeoff_CL_max": SourcedValue(
        label="maximum lift coefficient of a business jet at takeoff", value=1.6, low=1.6, high=2.2, units="-",
        source="Scholz, Aircraft Design lecture notes, Chapter 5, Table 5.1 (after Roskam I), HAW Hamburg",
        url="https://www.fzt.haw-hamburg.de/pers/Scholz/HOOU/AircraftDesign_5_PreliminarySizing.pdf", year=2015,
        approximate=True,
        note="Business jet: clean 1.4-1.8, takeoff 1.6-2.2, landing 1.6-2.6. Test Flight does not model flaps, so it "
             "uses one value that lies in all three ranges. The notes are undated; the year is approximate.",
    ),
    "business_jet_wing_loading": SourcedValue(
        label="wing loading of a 12.7 t business jet", value=74.9 * POUND_KG / SQUARE_FOOT_M2,
        low=74.9 * POUND_KG / SQUARE_FOOT_M2, high=74.9 * POUND_KG / SQUARE_FOOT_M2, units="kg/m^2",
        source="AOPA Pilot, Raytheon Hawker 800XP, specification table (October 1995)",
        url="https://www.aopa.org/news-and-media/all-news/1995/october/pilot/raytheon-hawker-800xp", year=1995,
        approximate=True,
        note="Wing loading 74.9 lb/sq ft at a takeoff weight of 28,000 lb. One aircraft, used as a typical value.",
    ),
    "business_jet_empty_fraction": SourcedValue(
        label="empty weight as a share of takeoff weight, business jet", value=16100.0 / 28000.0, low=16100.0 / 28000.0,
        high=16100.0 / 28000.0, units="-",
        source="AOPA Pilot, Raytheon Hawker 800XP, specification table (October 1995)",
        url="https://www.aopa.org/news-and-media/all-news/1995/october/pilot/raytheon-hawker-800xp", year=1995,
        approximate=True, note="Empty weight 16,100 lb of 28,000 lb takeoff weight.",
    ),
    "business_jet_fuel_fraction": SourcedValue(
        label="usable fuel as a share of takeoff weight, business jet", value=10000.0 / 28000.0, low=10000.0 / 28000.0,
        high=10000.0 / 28000.0, units="-",
        source="AOPA Pilot, Raytheon Hawker 800XP, specification table (October 1995)",
        url="https://www.aopa.org/news-and-media/all-news/1995/october/pilot/raytheon-hawker-800xp", year=1995,
        approximate=True, note="10,000 lb of usable fuel of 28,000 lb takeoff weight.",
    ),
    "runway_rolling_friction": SourcedValue(
        label="rolling friction coefficient, dry concrete or asphalt, brakes off", value=0.04, low=0.03, high=0.05,
        units="-", source=ANDERSON_APD + ", Table 6.1, p. 358", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="Typical range 0.03-0.05; the app uses the middle.",
    ),
    "runway_braking_friction": SourcedValue(
        label="friction coefficient, dry concrete or asphalt, brakes on", value=0.4, low=0.3, high=0.5, units="-",
        source=ANDERSON_APD + ", Table 6.1, p. 358", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="Typical range 0.3-0.5; the app uses the middle.",
    ),
    "grass_rolling_friction": SourcedValue(
        label="rolling friction coefficient on soft turf, brakes off", value=0.07, low=0.05, high=0.08, units="-",
        source=ANDERSON_APD + ", Table 6.1, p. 358", url=ANDERSON_APD_URL, year=1999, approximate=True,
        note="Hard turf 0.05, soft turf 0.07, wet grass 0.08.",
    ),
    "landing_sink_limit": SourcedValue(
        label="limit descent velocity for landing loads, transport airplanes", value=10.0 * FOOT_M, low=10.0 * FOOT_M,
        high=10.0 * FOOT_M, units="m/s", source="14 CFR 25.473(a)(2), eCFR",
        url="https://www.ecfr.gov/current/title-14/part-25/section-25.473", year=2026, approximate=False,
        note="A limit descent velocity of 10 fps at the design landing weight. Faster is a hard landing here.",
    ),
    "korn_technology_factor": SourcedValue(
        label="airfoil technology factor of the Korn equation", value=0.95, low=0.87, high=0.95, units="-",
        source="Mason, Configuration Aerodynamics, Chapter 7, Eqs. 7-3 to 7-9, Virginia Tech",
        url="https://archive.aoe.vt.edu/mason/Mason_f/ConfigAeroTransonics.pdf", year=2006, approximate=True,
        note="0.87 for a NACA 6-series section, 0.95 for a supercritical section. The same chapter gives Lock's "
             "fourth-power drag rise, C_D = 20*(M - M_crit)^4.",
    ),
    "small_jet_runway": SourcedValue(
        label="runway length below which many business jets can take off (sea level, 59 F)", value=5000.0 * FOOT_M,
        low=5000.0 * FOOT_M, high=5000.0 * FOOT_M, units="m",
        source="FAA Advisory Circular 150/5325-4B, Runway Length Requirements for Airport Design, Chapter 3",
        url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_150_5325-4B.pdf", year=2005,
        approximate=True,
        note="Table 3-1 lists business jets that require less than 5,000 feet; Table 3-2 those that need at least that.",
    ),
}


def value(key):
    """Return the value of a reference entry [its units]."""
    return DATA[key].value


def citation(key):
    """Return a one-line citation for a reference entry: source, year, and whether it is approximate."""
    entry = DATA[key]
    flag = "approximate" if entry.approximate else "exact or standard value"
    return f"{entry.label}: {entry.source} ({entry.year}; {flag})."
