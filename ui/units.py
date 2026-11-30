"""Units, vocabulary and everyday comparisons for each level (SPEC 14.2).

Pure functions, no Streamlit. Every comparison is computed from the model's output
and a sourced reference value in realworld/data.py, for example
"pushes as hard as 2.1 cars weigh" = F/(m_car*g_n). The words come from the content
files (ui/content.py). Every conversion here is linear, so the browser component
gets each one as a scale and an offset (linear_spec) and applies value*scale + offset
to the live playback, and the tests recompute the same numbers here.
"""

from realworld import data
from ui import content

KELVIN_OFFSET = 273.15  # K at 0 deg C
FAHRENHEIT_PER_KELVIN = 1.8  # deg F per K (or per deg C)
FAHRENHEIT_AT_ZERO_C = 32.0  # deg F at 0 deg C
SECONDS_PER_HOUR = 3600.0  # s/h
SECONDS_PER_MINUTE = 60.0  # s/min
LITERS_PER_M3 = 1000.0  # L/m^3
N_PER_KN = 1000.0  # N/kN
PERCENT = 100.0  # % per unit fraction
DEGREE = "\u00b0"  # degree sign, kept as an escape so the source stays ASCII

COMPARISON_MASSES = ("horse_mass", "car_mass", "elephant_mass")  # smallest to largest
TEMPERATURE_REFERENCES = (  # sourced reference temperatures [deg C], checked hottest first
    "superalloy_melting",
    "lava_temperature",
    "yellow_glow_temperature",
    "red_glow_temperature",
    "oven_max_temperature",
)

# --- Temperature --------------------------------------------------------------------------------


def celsius(T):
    """Convert kelvin to degrees Celsius: C = T - 273.15."""
    return T - KELVIN_OFFSET


def fahrenheit(T):
    """Convert kelvin to degrees Fahrenheit: F = 1.8*(T - 273.15) + 32."""
    return FAHRENHEIT_PER_KELVIN * celsius(T) + FAHRENHEIT_AT_ZERO_C


def reference_range_K(key):
    """Return a sourced reference temperature range (low, high) in kelvin."""
    entry = data.DATA[key]
    return entry.low + KELVIN_OFFSET, entry.high + KELVIN_OFFSET


def temperature_comparison(T):
    """Return the everyday comparison for a temperature, or None below the coolest reference.

    Input:
        T: temperature [K].
    Output:
        (reference key, "hotter" or "about"): "hotter" when T is above the whole
        reference range, "about" when it is inside it. References are checked from
        the hottest down, so the first match is the most telling one.
    """
    for key in sorted(TEMPERATURE_REFERENCES, key=lambda name: -data.DATA[name].high):
        low, high = reference_range_K(key)
        if T > high:
            return key, "hotter"
        if T >= low:
            return key, "about"
    return None


def temperature_phrase(T):
    """Return the Explorer phrase for a temperature, e.g. "about as hot as lava from a volcano", or ""."""
    match = temperature_comparison(T)
    if match is None:
        return ""
    key, relation = match
    words = content.sections("comparisons", "explorer")
    return content.fill(words[relation], {"thing": words[f"thing.{key}"]})


def format_temperature(T, level):
    """Format a temperature [K] the way a level shows it.

    Explorer: deg C with deg F; Pilot: deg C with K; Engineer: K.
    """
    if level == "explorer":
        return f"{celsius(T):,.0f} {DEGREE}C ({fahrenheit(T):,.0f} {DEGREE}F)"
    if level == "pilot":
        return f"{celsius(T):,.0f} {DEGREE}C ({T:,.0f} K)"
    return f"{T:,.1f} K"


# --- Thrust -------------------------------------------------------------------------------------------


def weight_N(key):
    """Return the weight of a sourced reference mass [N]: W = m*g_n."""
    return data.value(key) * data.value("standard_gravity")


def thrust_comparison(thrust):
    """Return (reference key, count) for a thrust [N].

    The object is the largest one whose weight the thrust matches at least once
    (horse, car, elephant), so the count is usually between 1 and 10; a thrust
    below one horse's weight is given in horses (count below 1).
    Equation: count = F/(m*g_n).
    """
    for key in reversed(COMPARISON_MASSES):
        count = thrust / weight_N(key)
        if count >= 1.0:
            return key, count
    smallest = COMPARISON_MASSES[0]
    return smallest, thrust / weight_N(smallest)


def thrust_phrase(thrust):
    """Return the Explorer sentence for a thrust [N], e.g. "It pushes as hard as 2.1 cars weigh."."""
    words = content.sections("comparisons", "explorer")
    key, count = thrust_comparison(thrust)
    if count < 1.0:
        return content.fill(words["push.weak"], {"thing": words[f"single.{key}"]})
    return content.fill(words["push"], {"count": f"{count:.1f}", "thing": words[f"plural.{key}"]})


# --- Fuel ----------------------------------------------------------------------------------------------


def fuel_liters_per_hour(m_dot_f):
    """Return the fuel flow as a volume [L/h]: m_dot_f*3600/rho*1000, rho = Jet A density."""
    return m_dot_f * SECONDS_PER_HOUR / data.value("jet_a_density") * LITERS_PER_M3


def fuel_buckets_per_minute(m_dot_f):
    """Return the fuel flow in 5-gallon buckets per minute [1/min]."""
    return m_dot_f * SECONDS_PER_MINUTE / data.value("jet_a_density") * LITERS_PER_M3 / data.value("bucket_volume")


def fuel_bathtubs_per_hour(m_dot_f):
    """Return the fuel flow in full bathtubs per hour [1/h]."""
    return fuel_liters_per_hour(m_dot_f) / data.value("bathtub_volume")


def fuel_cost_per_hour(m_dot_f, price_per_gallon):
    """Return the fuel cost [US$/h]: (L/h)/(L per US gal)*price [US$/gal]."""
    return fuel_liters_per_hour(m_dot_f) / data.value("us_gallon") * price_per_gallon


def co2_kg_per_hour(m_dot_f):
    """Return the CO2 made [kg/h]: m_dot_f*3600*3.16 (ICAO factor)."""
    return m_dot_f * SECONDS_PER_HOUR * data.value("co2_per_kg_fuel")


def default_fuel_price():
    """Return the sourced default jet fuel price [US$/US gal]."""
    return data.value("jet_fuel_price")


# --- Linear conversions for the browser component --------------------------------------------------


def linear_spec(conversion, fuel_price=None):
    """Return {"scale", "offset"} so that shown = raw*scale + offset.

    Inputs:
        conversion: one of
            "none"        any quantity, unchanged
            "celsius"     K -> deg C
            "cars"        thrust [kN] -> number of average cars whose weight it matches
            "L_per_h"     fuel flow [kg/s] -> L/h
            "buckets"     fuel flow [kg/s] -> 5-gallon buckets per minute
            "usd_per_h"   fuel flow [kg/s] -> US$/h at fuel_price [US$/gal]
            "co2_per_h"   fuel flow [kg/s] -> kg of CO2 per hour
            "percent"     fraction -> %
        fuel_price: US$/US gal, for "usd_per_h".
    Output:
        dict with float scale and offset.
    """
    scales = {
        "none": 1.0,
        "celsius": 1.0,
        "cars": N_PER_KN / weight_N("car_mass"),
        "L_per_h": fuel_liters_per_hour(1.0),
        "buckets": fuel_buckets_per_minute(1.0),
        "usd_per_h": fuel_cost_per_hour(1.0, default_fuel_price() if fuel_price is None else fuel_price),
        "co2_per_h": co2_kg_per_hour(1.0),
        "percent": PERCENT,
    }
    return {"scale": scales[conversion], "offset": -KELVIN_OFFSET if conversion == "celsius" else 0.0}


def apply(spec, raw):
    """Apply a linear_spec() to a raw value."""
    return raw * spec["scale"] + spec["offset"]


# --- Names of the engine's parts and stations ---------------------------------------------------------

SECTION_TERMS = {  # section label in the drawing -> glossary term
    "inlet": "intake",
    "compressor": "compressor",
    "combustor": "combustor",
    "turbine": "turbine",
    "nozzle": "nozzle",
    "exhaust plume": "exhaust",
}
STATION_TERMS = {"0": "ambient", "2": "intake", "3": "compressor", "4": "combustor", "5": "turbine", "6": "nozzle"}
STATION_NAMES = {  # Engineer and Pilot names (SPEC 4.4)
    "0": "ambient freestream",
    "2": "compressor inlet",
    "3": "compressor exit",
    "4": "turbine inlet",
    "5": "turbine exit",
    "6": "nozzle exit",
}
EXPLORER_STATION_NAMES = {  # where each station sits, in Explorer words
    "0": "outside air",
    "2": "after the Air Scoop",
    "3": "after the Squeezer",
    "4": "after the Fire Room",
    "5": "after the Pinwheel",
    "6": "out of the Jet Nozzle",
}


def section_labels(level):
    """Return the drawing's section labels for a level: {section: {"name", "real"}}.

    Engineer keeps the original labels; Pilot uses the glossary terms; Explorer uses
    the friendly name with the real name underneath.
    """
    labels = {}
    for section, term in SECTION_TERMS.items():
        entry = content.glossary()[term]
        if level == "explorer":
            labels[section] = {"name": entry.get("explorer_name") or entry["term"].capitalize(),
                               "real": entry["term"] if entry.get("explorer_name") else ""}
        elif level == "pilot":
            labels[section] = {"name": entry["term"], "real": ""}
        else:
            labels[section] = {"name": section, "real": ""}
    return labels


def station_vocabulary(level):
    """Return {station: {"name", "definition"}} for the station badges and their tooltips."""
    names = EXPLORER_STATION_NAMES if level == "explorer" else STATION_NAMES
    return {
        key: {"name": names[key], "definition": content.definition(term, level)}
        for key, term in STATION_TERMS.items()
    }
