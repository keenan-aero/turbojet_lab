"""Build the Engine, Explorer's first mission (SPEC 15.4). Pure functions.

The child puts the parts into five spots along the engine axis. From level 2 the
Spin Rod (shaft) goes down the middle and the Fuel Pipe onto the fuel spot of one
of the five parts; from level 3 the tray also holds silly things that are not
engine parts. Level 1 is a shape sorter: a part fits only its own spot, so it cannot
be got wrong (SPEC 17.2). In level 2 the shaft and the fuel line each have one spot of
their own; level 3 offers five fuel spots and takes anything anywhere. fits() is the
one rule for what a spot takes: the browser bounces back a piece that does not fit, and
the page applies the rule again to what the browser sends. check() lists every mistake in the order a child should fix them,
each with a code the page turns into a kid-friendly explanation
(content/explorer/missions.md). The page uses the engine model wherever it can
compute the case (no compressor is r_p = 1, which gives no thrust on the ground).

Arrangement (what the browser sends):
    slots: five piece keys (or None), front to back.
    axis: the piece on the middle (shaft) spot, or None.
    ports: five piece keys (or None), the fuel spot above each of the five spots.
"""

import random
from dataclasses import dataclass

MAIN_PARTS = ("inlet", "compressor", "combustor", "turbine", "nozzle")  # front to back, the air's path
CONNECTORS = ("shaft", "fuel_line")
SILLY = ("rubber_duck", "umbrella", "pizza")  # clearly not engine parts
FUEL_SPOT = MAIN_PARTS.index("combustor")  # the fuel goes to the Fire Room
FAST_SECONDS = (60.0, 120.0)  # s, level 3: three stars within 60 s, two within 120 s
HINT_AFTER_TRIES = 2  # a hint after two wrong Test Runs


@dataclass(frozen=True)
class Level:
    """A level of the mission.

    Fields:
        number: the level (1 to 3).
        labels: names on the pieces.
        connectors: the shaft and the fuel line are in the tray.
        silly: how many silly pieces are in the tray.
        sorter: each part fits only its own spot, and a full engine starts by itself.
        dedicated: the shaft and the fuel line each have one spot that takes only them.
    """

    number: int
    labels: bool
    connectors: bool
    silly: int
    sorter: bool = False
    dedicated: bool = False


LEVELS = {
    1: Level(1, labels=True, connectors=False, silly=0, sorter=True),
    2: Level(2, labels=False, connectors=True, silly=0, dedicated=True),
    3: Level(3, labels=False, connectors=True, silly=2),
}


@dataclass(frozen=True)
class Mistake:
    """One thing wrong with an arrangement.

    Fields:
        code: "silly", "missing", "order", "wrong_spot", "no_shaft", "not_shaft",
            "no_fuel", "fuel_wrong" or "not_fuel".
        piece: the piece concerned (or None).
        spot: the spot index concerned (or None).
    """

    code: str
    piece: str | None = None
    spot: int | None = None


@dataclass(frozen=True)
class Verdict:
    """The result of a Test Run: correct when there are no mistakes."""

    level: int
    mistakes: tuple

    @property
    def correct(self):
        return not self.mistakes

    def has(self, code, piece=None):
        """Return True if a mistake with this code (and piece) is present."""
        return any(m.code == code and (piece is None or m.piece == piece) for m in self.mistakes)


def tray(level, rng=None):
    """Return the shuffled pieces of a level's tray (the five parts, the connectors, the silly ones)."""
    rng = rng or random.Random()
    spec = LEVELS[level]
    pieces = list(MAIN_PARTS)
    if spec.connectors:
        pieces += list(CONNECTORS)
    pieces += rng.sample(SILLY, spec.silly)
    rng.shuffle(pieces)
    return pieces


def spots(level):
    """Return the spot names of a level's board: "row0".."row4", then "port<i>" and "axis"."""
    spec = LEVELS[level]
    names = [f"row{index}" for index in range(len(MAIN_PARTS))]
    if spec.connectors:
        ports = (FUEL_SPOT,) if spec.dedicated else range(len(MAIN_PARTS))
        names += [f"port{index}" for index in ports] + ["axis"]
    return names


def fits(level, spot, piece):
    """Return True if a spot takes a piece (SPEC 17.2).

    Level 1: each row spot takes only its own part. Level 2: the row takes any main
    part, the fuel spot only the fuel line and the middle spot only the shaft.
    Level 3: every spot takes everything.
    """
    if spot not in spots(level):
        return False
    spec = LEVELS[level]
    if spot.startswith("row"):
        if spec.sorter:
            return piece == MAIN_PARTS[int(spot[3:])]
        return piece in MAIN_PARTS or not spec.dedicated
    if spec.dedicated:
        return piece == ("shaft" if spot == "axis" else "fuel_line")
    return True


def fitting(level, placed):
    """Return {spot: piece} with only the pieces that fit their spots."""
    return {spot: piece for spot, piece in placed.items() if piece and fits(level, spot, piece)}


def correct_arrangement(level):
    """Return the right (slots, axis, ports) for a level."""
    spec = LEVELS[level]
    ports = [None] * len(MAIN_PARTS)
    if spec.connectors:
        ports[FUEL_SPOT] = "fuel_line"
    return list(MAIN_PARTS), ("shaft" if spec.connectors else None), ports


def _normalize(values, length):
    values = list(values or [])
    return (values + [None] * length)[:length]


def check(level, slots, axis=None, ports=None):
    """Check an arrangement and list its mistakes, most important first.

    Order: silly pieces anywhere; missing parts; parts in the wrong spot (each
    misplaced part); connectors in the row; then (levels 2-3) the shaft and the fuel
    line. A level without connectors ignores the middle and fuel spots.

    Output:
        Verdict.
    """
    spec = LEVELS[level]
    slots = _normalize(slots, len(MAIN_PARTS))
    ports = _normalize(ports, len(MAIN_PARTS)) if spec.connectors else [None] * len(MAIN_PARTS)
    axis = axis if spec.connectors else None
    mistakes = []
    for index, piece in enumerate(slots):
        if piece in SILLY:
            mistakes.append(Mistake("silly", piece, index))
    if axis in SILLY:
        mistakes.append(Mistake("silly", axis))
    for index, piece in enumerate(ports):
        if piece in SILLY:
            mistakes.append(Mistake("silly", piece, index))
    for part in MAIN_PARTS:
        if part not in slots:
            mistakes.append(Mistake("missing", part, MAIN_PARTS.index(part)))
    for index, piece in enumerate(slots):
        if piece in MAIN_PARTS and piece != MAIN_PARTS[index]:
            mistakes.append(Mistake("order", piece, index))
        elif piece in CONNECTORS:
            mistakes.append(Mistake("wrong_spot", piece, index))
    if spec.connectors:
        if axis is None:
            mistakes.append(Mistake("no_shaft", "shaft"))
        elif axis != "shaft" and axis not in SILLY:
            mistakes.append(Mistake("not_shaft", axis))
        for index, piece in enumerate(ports):
            if piece is not None and piece != "fuel_line" and piece not in SILLY:
                mistakes.append(Mistake("not_fuel", piece, index))
        if "fuel_line" not in ports:
            if "fuel_line" not in slots and axis != "fuel_line":
                mistakes.append(Mistake("no_fuel", "fuel_line"))
        elif ports.index("fuel_line") != FUEL_SPOT:
            mistakes.append(Mistake("fuel_wrong", "fuel_line", ports.index("fuel_line")))
    return Verdict(level, tuple(mistakes))


def stars(level, tries, seconds):
    """Return the stars for a correct engine (1 to 3; never zero, SPEC 15.4 "stars, not failure").

    Level 1: always three, because it cannot be got wrong.
    Level 2: three stars on the first Test Run, two on the second, one after.
    Level 3: stars for speed (FAST_SECONDS).
    """
    if level == 3:
        return 3 if seconds <= FAST_SECONDS[0] else 2 if seconds <= FAST_SECONDS[1] else 1
    if LEVELS[level].sorter:
        return 3
    return 3 if tries <= 1 else 2 if tries == 2 else 1


def hint(verdict):
    """Return the mistake a hint should point at (the first one), or None when the engine is right."""
    return verdict.mistakes[0] if verdict.mistakes else None
