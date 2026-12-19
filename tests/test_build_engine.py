"""Build the Engine (SPEC 15.4 and 15.7): the arrangement checker, every type of mistake and its explanation."""

import itertools
import random

import pytest

from game import build_engine as b
from thermo import EngineInputs
from ui import content, explorer_missions, pictures
from ui.state import INPUT_DEFAULTS

DESIGN = EngineInputs(**INPUT_DEFAULTS)
WORDS = content.sections("missions", "explorer")


def codes(verdict):
    return [mistake.code for mistake in verdict.mistakes]


@pytest.mark.parametrize("level", b.LEVELS)
def test_the_right_engine_passes_at_every_level(level):
    slots, axis, ports = b.correct_arrangement(level)
    verdict = b.check(level, slots, axis, ports)
    assert verdict.correct and verdict.mistakes == ()
    assert b.hint(verdict) is None


@pytest.mark.parametrize("level", b.LEVELS)
def test_the_right_engine_fits_at_every_level(level):
    slots, axis, ports = b.correct_arrangement(level)
    placed = {f"row{k}": piece for k, piece in enumerate(slots)}
    placed.update({f"port{k}": piece for k, piece in enumerate(ports) if piece})
    if axis:
        placed["axis"] = axis
    assert b.fitting(level, placed) == placed


def test_level_1_is_a_shape_sorter():
    """Every part and every spot: a part fits its own spot and no other, so no full board is wrong."""
    assert b.spots(1) == [f"row{k}" for k in range(5)]
    for k in range(5):
        assert [part for part in b.MAIN_PARTS if b.fits(1, f"row{k}", part)] == [b.MAIN_PARTS[k]]
    for order in itertools.permutations(b.MAIN_PARTS):
        kept = b.fitting(1, {f"row{k}": part for k, part in enumerate(order)})
        assert all(b.MAIN_PARTS[int(spot[3:])] == part for spot, part in kept.items())


def test_level_2_has_one_fuel_spot_and_one_shaft_spot():
    assert [spot for spot in b.spots(2) if not spot.startswith("row")] == [f"port{b.FUEL_SPOT}", "axis"]
    pieces = b.MAIN_PARTS + b.CONNECTORS
    assert [piece for piece in pieces if b.fits(2, f"port{b.FUEL_SPOT}", piece)] == ["fuel_line"]
    assert [piece for piece in pieces if b.fits(2, "axis", piece)] == ["shaft"]
    for k in range(5):  # the order of the five parts is still the puzzle
        assert [piece for piece in pieces if b.fits(2, f"row{k}", piece)] == list(b.MAIN_PARTS)
    assert not b.fits(2, "port0", "fuel_line")


def test_level_3_keeps_its_challenge():
    assert len([spot for spot in b.spots(3) if spot.startswith("port")]) == 5
    for spot in b.spots(3):
        assert all(b.fits(3, spot, piece) for piece in b.MAIN_PARTS + b.CONNECTORS + b.SILLY)


@pytest.mark.parametrize("level", b.LEVELS)
def test_the_board_sends_the_same_fit_rule(level):
    state = {"level": level, "round": 1, "tray": b.tray(level, random.Random(1)), "verdict": None, "seq": 0}
    payload = explorer_missions.build_payload(state)
    assert [slot["id"] for slot in payload["slots"]] == b.spots(level)
    for slot in payload["slots"]:
        for piece in payload["pieces"]:
            assert (piece["kind"] in slot["accepts"]) == b.fits(level, slot["id"], piece["id"])
    assert payload["auto"] == (level == 1)


def test_level_1_matches_by_shape_color_and_name():
    state = {"level": 1, "round": 1, "tray": list(b.MAIN_PARTS), "verdict": None, "seq": 0}
    payload = explorer_missions.build_payload(state)
    pieces = {piece["id"]: piece for piece in payload["pieces"]}
    for slot, part in zip(payload["slots"], b.MAIN_PARTS):
        assert slot["color"] == pieces[part]["color"] and slot["hint"] == pieces[part]["label"]
        silhouette = f'd="{pictures.SHAPES[part][0]}"'
        assert silhouette in slot["outline"] and silhouette in pieces[part]["icon"]
    assert len({path for path, _ in pictures.SHAPES.values()}) == len(set(pictures.SHAPE_COLORS.values())) == 5


@pytest.mark.parametrize("level", b.LEVELS)
def test_an_empty_engine_does_not_pass(level):
    verdict = b.check(level, [None] * 5, None, [None] * 5)
    assert not verdict.correct
    assert codes(verdict).count("missing") == 5
    assert ("no_shaft" in codes(verdict)) == b.LEVELS[level].connectors


def test_the_trays_hold_the_right_pieces():
    rng = random.Random(3)
    assert sorted(b.tray(1, rng)) == sorted(b.MAIN_PARTS)
    assert sorted(b.tray(2, rng)) == sorted(b.MAIN_PARTS + b.CONNECTORS)
    third = b.tray(3, rng)
    assert len(third) == 9 and len([piece for piece in third if piece in b.SILLY]) == 2


@pytest.mark.parametrize("part", b.MAIN_PARTS)
def test_each_missing_part_is_named(part):
    slots = [piece if piece != part else None for piece in b.MAIN_PARTS]
    verdict = b.check(1, slots)
    assert codes(verdict) == ["missing"] and verdict.mistakes[0].piece == part
    assert explorer_missions.mistake_text(verdict.mistakes[0], DESIGN) .startswith(WORDS[f"build.missing.{part}"])


def test_no_compressor_uses_the_model():
    verdict = b.check(1, ["inlet", None, "combustor", "turbine", "nozzle"])
    text = explorer_missions.mistake_text(verdict.mistakes[0], DESIGN)
    assert "zero" in text  # run_cycle at r_p = 1 on the ground gives no thrust


def test_parts_out_of_order_say_which_and_why():
    verdict = b.check(1, ["inlet", "compressor", "turbine", "combustor", "nozzle"])
    assert codes(verdict) == ["order", "order"]
    assert [m.piece for m in verdict.mistakes] == ["turbine", "combustor"]
    text = explorer_missions.mistake_text(verdict.mistakes[0], DESIGN)
    assert WORDS["piece.turbine"] in text and WORDS["order.why.turbine"] in text
    assert explorer_missions.hint_text(verdict.mistakes[0]) == "The Pinwheel goes in spot 4."


def test_silly_pieces_are_spotted_anywhere():
    verdict = b.check(3, ["inlet", "rubber_duck", "combustor", "turbine", "nozzle"], "shaft",
                      [None, None, "fuel_line", None, None])
    assert codes(verdict)[0] == "silly" and verdict.mistakes[0].piece == "rubber_duck"
    assert "missing" in codes(verdict)  # the compressor is not there
    assert explorer_missions.mistake_text(verdict.mistakes[0], DESIGN).startswith("A rubber duck is not an engine part")
    assert codes(b.check(3, list(b.MAIN_PARTS), "pizza", [None, None, "fuel_line", None, None]))[0] == "silly"


def test_the_shaft_must_go_down_the_middle():
    slots, _, ports = b.correct_arrangement(2)
    assert codes(b.check(2, slots, None, ports)) == ["no_shaft"]
    assert codes(b.check(2, slots, "fuel_line", [None] * 5)) == ["not_shaft"]  # the fuel pipe is there, misplaced
    verdict = b.check(2, slots, None, ports)
    assert explorer_missions.mistake_text(verdict.mistakes[0], DESIGN) == WORDS["build.no_shaft"]


def test_the_fuel_must_go_to_the_fire_room():
    slots, axis, _ = b.correct_arrangement(2)
    assert codes(b.check(2, slots, axis, [None] * 5)) == ["no_fuel"]
    wrong = b.check(2, slots, axis, ["fuel_line", None, None, None, None])
    assert codes(wrong) == ["fuel_wrong"] and wrong.mistakes[0].spot == 0
    assert explorer_missions.hint_text(wrong.mistakes[0]) == WORDS["hint.fuel_wrong"]
    assert codes(b.check(2, slots, axis, [None, None, "fuel_line", "shaft", None]))[0] == "not_fuel"


def test_connectors_do_not_go_in_the_row():
    verdict = b.check(2, ["inlet", "compressor", "combustor", "shaft", "nozzle"], None,
                      [None, None, "fuel_line", None, None])
    assert set(codes(verdict)) == {"missing", "wrong_spot", "no_shaft"}


def test_level_1_ignores_the_connector_spots():
    assert b.check(1, list(b.MAIN_PARTS), "pizza", ["fuel_line"] * 5).correct


@pytest.mark.parametrize("code", ["silly", "missing", "order", "wrong_spot", "no_shaft", "not_shaft", "no_fuel",
                                  "fuel_wrong", "not_fuel"])
def test_every_mistake_type_has_an_explanation_and_a_hint(code):
    piece = {"silly": "umbrella", "missing": "nozzle", "order": "nozzle", "wrong_spot": "shaft",
             "not_shaft": "inlet", "not_fuel": "inlet"}.get(code, "fuel_line" if "fuel" in code else "shaft")
    mistake = b.Mistake(code, piece, 0)
    assert explorer_missions.mistake_text(mistake, DESIGN).strip()
    assert "{" not in explorer_missions.hint_text(mistake)


def test_stars_never_zero_and_reward_first_tries_and_speed():
    assert [b.stars(1, tries, 0) for tries in (1, 2, 9)] == [3, 3, 3]  # cannot be got wrong
    assert [b.stars(2, tries, 0) for tries in (1, 2, 3, 9)] == [3, 2, 1, 1]
    assert [b.stars(3, 5, seconds) for seconds in (30, 100, 500)] == [3, 2, 1]
    assert b.HINT_AFTER_TRIES == 2
