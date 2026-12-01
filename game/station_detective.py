"""Station Detective, a Pilot mission (SPEC 15.5). Pure functions.

The player drags scrambled temperature and pressure readings onto the parts of the
engine; each reading belongs to the air leaving a part (stations 2 to 6). The check
compares the values against the live model (run_cycle at the bench's settings and
throttle), so two equal readings (for example the inlet and nozzle exit pressures,
both ambient on the ground) are interchangeable.
"""

import random

KELVIN_OFFSET = 273.15  # K at 0 deg C
DEGREE = "\u00b0"  # degree sign (escape keeps the source ASCII)

PARTS = ("inlet", "compressor", "combustor", "turbine", "nozzle")
LEAVING = {"inlet": "2", "compressor": "3", "combustor": "4", "turbine": "5", "nozzle": "6"}
KINDS = ("T", "P")


def reading_text(kind, station):
    """Return how a reading card shows a station's value: T in deg C (whole degrees), P in kPa (0.1)."""
    if kind == "T":
        return f"{station.T - KELVIN_OFFSET:,.0f} {DEGREE}C"
    return f"{station.P:,.1f} kPa"


def answer_key(result):
    """Return {slot id: reading text} for the model's operating point: slots "T:<part>" and "P:<part>"."""
    return {f"{kind}:{part}": reading_text(kind, result.stations[LEAVING[part]]) for kind in KINDS for part in PARTS}


def cards(result, rng=None):
    """Return the shuffled reading cards: [{"id", "kind", "label"}], one per slot."""
    rng = rng or random.Random()
    deck = [{"id": f"card{index}", "kind": slot.split(":")[0], "label": text}
            for index, (slot, text) in enumerate(answer_key(result).items())]
    rng.shuffle(deck)
    return deck


def check(placed, deck, result):
    """Check a placement against the model.

    Inputs:
        placed: {slot id: card id}.
        deck: the cards (cards()).
        result: CycleResult at the bench's operating point.
    Output:
        {slot id: True/False} for every slot (False when empty or wrong).
    """
    labels = {card["id"]: card["label"] for card in deck}
    key = answer_key(result)
    return {slot: labels.get(placed.get(slot)) == text for slot, text in key.items()}


def solved(marks):
    """Return True when every slot holds a right reading."""
    return bool(marks) and all(marks.values())
