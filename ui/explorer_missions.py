"""The Explorer missions (SPEC 15.4 and 15.5): Build the Engine, Follow the Air, First Flight.

Stars, never a harsh failure: every mistake gets a short, kid-friendly explanation,
a hint appears after two wrong tries, and every success earns at least one star.
The engine model is used wherever it can compute the case: a correct engine shows
its real push and fire heat, and a missing compressor is run at r_p = 1, which the
model shows gives no push on the ground. The words are in content/explorer/missions.md.
"""

import random
from dataclasses import replace

import streamlit as st

from game import budget_missions, build_engine, explorer_missions
from game.missions import steady_point
from realworld import budget, data, models
from thermo import EngineInputs
from ui import (badges, budget_view, content, controls, current_engine, engine_diagram, engine_view, failure_view, guide, layout,
                level_missions, levels, mission_state, pictures, shell, tc_component, theme, tokens, units)
from ui.state import MISSION

LEVEL = levels.EXPLORER
MISSIONS = ("build_engine", "follow_air", "first_flight", "dont_melt", "pick_parts", "fuel_trip")
PERCENT = 100.0
N_PER_KN = 1000.0

BUILD = "tc_build"  # {"level", "round", "tray", "tries", "verdict", "seq", "stars", "seconds", "celebrate"}
FOLLOW = "tc_follow"  # {"done", "wrong", "message", "good"}
FLIGHT = "tc_flight"  # {"result"}
MELT = "tc_melt"  # {"result", "notice"}
PICK = "tc_pick"  # {"choice", "outcome", "passed"}
TRIP = "tc_trip"  # {"step", "legs", "left", "done", "stars", "failed"}
TRIP_LEVER = "trip_lever"
PICK_OPTIONS = ("cast_uncooled", "single_crystal", "single_crystal_tbc")
MELT_FIRE_KEY = "melt_fire_c"  # the fire-size lever, in deg C
KELVIN = 273.15  # K at 0 deg C


def words():
    """Return the Explorer mission words (content/explorer/missions.md)."""
    return content.sections("missions", LEVEL)


def _design():
    """Return the engine the Explorer level runs on the mission bench (every hidden input at its default)."""
    return levels.level_design(MISSION.design_inputs(), LEVEL)


def _speak(text, key):
    page = content.sections("part_page", LEVEL)
    tc_component.speak_button(content.plain(text), key, engine_diagram.theme_colors(),
                              {"label": page["read_label"], "stop": page["read_stop"],
                               "unavailable": page["read_unavailable"]})


# --- Build the Engine ---------------------------------------------------------------------------------------


def _new_round(level):
    old = st.session_state.get(BUILD, {})
    st.session_state[BUILD] = {
        "level": level, "round": old.get("round", 0) + 1, "tray": build_engine.tray(level, random.Random()),
        "tries": 0, "verdict": None, "seq": 0, "stars": None, "seconds": None, "celebrate": False,
    }


def set_up_build():
    """Start Build the Engine at level 1 with a fresh, shuffled tray."""
    _new_round(1)


def _piece_name(key):
    return words()[f"piece.{key}"]


def _board_slot(spec, spot, tray):
    """Return one spot of the board: its label, what it takes and, in level 1, its outline."""
    w = words()
    slot = {"id": spot, "accepts": [key for key in tray if build_engine.fits(spec.number, spot, key)]}
    if spot == "axis":
        return {**slot, "group": "axis", "label": w["build_engine.axis"], "hint": w["build_engine.axis"]}
    index = int(spot[-1])
    if spot.startswith("port"):
        if spec.dedicated:
            return {**slot, "group": "ports", "label": w["build_engine.port"], "hint": w["build_engine.port"],
                    "column": index + 1}
        return {**slot, "group": "ports", "label": f"{w['build_engine.port']} {index + 1}", "hint": "\u25cb"}
    slot.update(group="row", label=f"{index + 1}", hint=f"{index + 1}")
    if spec.sorter:
        part = build_engine.MAIN_PARTS[index]
        slot.update(label=content.fill(w["build_engine.spot_for"], {"part": _piece_name(part)}),
                    hint=_piece_name(part), outline=pictures.shape(part, outline=True), color=pictures.SHAPE_COLORS[part])
    return slot


def build_payload(state):
    """Return the drag-and-drop board for the current Build the Engine round."""
    spec = build_engine.LEVELS[state["level"]]
    w = words()
    slots = [_board_slot(spec, spot, state["tray"]) for spot in build_engine.spots(spec.number)]
    pieces = [{"id": key, "kind": key, "name": _piece_name(key), "label": _piece_name(key),
               "icon": pictures.shape(key) if spec.sorter else pictures.PICTURES[key], "show_label": spec.labels,
               "color": pictures.SHAPE_COLORS[key] if spec.sorter else None}
              for key in state["tray"]]
    verdict = state["verdict"]
    result = None
    if verdict is not None:
        marks = {}
        for mistake in verdict.mistakes:
            if mistake.spot is not None and mistake.code in ("silly", "order", "wrong_spot"):
                marks[f"row{mistake.spot}"] = False
            if mistake.code in ("fuel_wrong", "not_fuel") and mistake.spot is not None:
                marks[f"port{mistake.spot}"] = False
            if mistake.code in ("not_shaft",):
                marks["axis"] = False
        if verdict.correct:
            marks = {slot["id"]: True for slot in slots if slot["group"] == "row"}
            if spec.connectors:
                marks.update({"axis": True, f"port{build_engine.FUEL_SPOT}": True})
        result = {"state": "correct" if verdict.correct else "wrong", "marks": marks, "seq": state["seq"]}
    return {
        "board": "build", "round": state["round"], "layout": "engine", "colors": engine_diagram.theme_colors(),
        "caption": w["build_engine.row"], "auto": spec.sorter, "dedicated": spec.dedicated, "slots": slots, "pieces": pieces, "action": "test_run", "result": result,
        "words": {"tray": w["build_engine.tray"], "action": w["build_engine.test_run"], "reset": w["build_engine.reset"],
                  "empty": "empty", "picked": "{piece}: now pick a spot.", "placed": w["build_engine.fits"] if spec.sorter else "{piece} is in {spot}.",
                  "not_here": w["build_engine.nudge"]},
    }


def _arrangement(placed):
    """Turn the board's {spot: piece} into (slots, axis, ports) for game.build_engine.check."""
    count = len(build_engine.MAIN_PARTS)
    slots = [placed.get(f"row{index}") for index in range(count)]
    ports = [placed.get(f"port{index}") for index in range(count)]
    return slots, placed.get("axis"), ports


def on_build_event(event):
    """A Test Run from the board: judge the engine and keep the result (runs before the page draws).

    Pieces that do not fit their spot are dropped first (the browser never places them).
    Level 1 starts by itself when it is full, so a part-filled board is not a try.
    """
    state = st.session_state.get(BUILD)
    if not state or event.get("event") != "test_run" or event.get("round") != state["round"]:
        return
    placed = build_engine.fitting(state["level"], event.get("placed") or {})
    if build_engine.LEVELS[state["level"]].sorter and len(placed) < len(build_engine.MAIN_PARTS):
        return
    slots, axis, ports = _arrangement(placed)
    verdict = build_engine.check(state["level"], slots, axis, ports)
    state["tries"] += 1
    state["seq"] += 1
    state["verdict"] = verdict
    if verdict.correct:
        state["seconds"] = float(event.get("elapsed") or 0.0)
        state["stars"] = build_engine.stars(state["level"], state["tries"], state["seconds"])
        state["celebrate"] = True
        level_missions.record(LEVEL, "build_engine", True, state["stars"], sublevel=state["level"])
        badges.award("engine_builder")
        if current_engine.is_standard():  # the child's own engine now stands in the hangar and flies
            current_engine.install(EngineInputs(), current_engine.tau(), "built", content.section("test_flight", "engine.built", LEVEL))
    st.session_state[BUILD] = state


def mistake_text(mistake, design):
    """Return the kid-friendly explanation of one mistake (with the model's number where it has one)."""
    w = words()
    if mistake.code == "silly":
        return content.fill(w["build.silly"], {"thing": _piece_name(mistake.piece)})
    if mistake.code == "missing":
        text = w[f"build.missing.{mistake.piece}"]
        if mistake.piece == "compressor":
            thrust = steady_point(replace(design, r_p=1.0), PERCENT).performance.thrust / N_PER_KN
            push = "zero" if thrust < 1e-3 else f"{thrust:.1f} kN"
            text += " " + content.fill(w["build.model_no_squeeze"], {"push": push})
        return text
    if mistake.code == "order":
        return content.fill(w["build.order"], {"part": _piece_name(mistake.piece), "why": w[f"order.why.{mistake.piece}"]})
    if mistake.code == "wrong_spot":
        return content.fill(w["build.wrong_spot"], {"part": _piece_name(mistake.piece)})
    return w[f"build.{mistake.code}"]


def hint_text(mistake):
    """Return the hint for the first mistake."""
    w = words()
    values = {"part": _piece_name(mistake.piece) if mistake.piece else "",
              "thing": _piece_name(mistake.piece) if mistake.piece else "",
              "spot": (build_engine.MAIN_PARTS.index(mistake.piece) + 1) if mistake.piece in build_engine.MAIN_PARTS
              else ""}
    return content.fill(w[f"hint.{mistake.code}"], values)


def _pick_level(level):
    _new_round(level)


def render_build():
    """Draw Build the Engine: the level buttons, the board, the verdict and the celebration."""
    w = words()
    state = st.session_state.get(BUILD) or {}
    if not state:
        set_up_build()
        state = st.session_state[BUILD]
    main, side = shell.workspace(first=True)
    with side:
        words_now = w[f"build_engine.guide.{state['level']}"]
        guide.say(content.render(words_now, LEVEL))
        _speak(words_now, "speak_build")
        entry = level_missions.progress(LEVEL, "build_engine")
        st.caption(w["build_engine.level_label"])
        with theme.button_row("build_levels"):
            for level in build_engine.LEVELS:
                earned = entry["levels"].get(level, 0)
                label = f"{level}  {level_missions.stars_text(earned)}" if earned else str(level)
                st.button(label, key=f"build_level_{level}", on_click=_pick_level, args=(level,),
                          type="primary" if level == state["level"] else "secondary")
        _render_verdict(w, state)
    with main:
        level_name = w["build_engine.level." + str(state["level"])]
        st.markdown(f"**{level_name}**")
        tc_component.show("slots", build_payload(state), "board_build", on_build_event)


def _render_verdict(w, state):
    """Draw what the Test Run found: the celebration, or the mistakes and a hint."""
    verdict = state["verdict"]
    design = _design()
    if verdict is None:
        return
    if verdict.correct:
        if state.pop("celebrate", False):
            st.balloons()
        result = steady_point(design, PERCENT)
        T4 = result.stations["4"].T
        st.success(w["build_engine.correct"], icon=":material/celebration:")
        key, count = units.thrust_comparison(result.performance.thrust)
        thing = content.section("comparisons", f"plural.{key}", LEVEL)
        st.markdown(content.fill(w["build_engine.numbers"], {
            "push": f"{count:.1f} {thing} weigh",
            "heat": units.temperature_phrase(T4) or units.format_temperature(T4, LEVEL),
        }))
        text = content.fill(w["build_engine.stars"], {"stars": level_missions.stars_text(state["stars"]),
                                                      "level": state["level"]})
        if state["level"] == 3:
            text += " " + content.fill(w["build_engine.fast"], {"seconds": f"{state['seconds']:.0f}"})
        st.markdown(f"### {text}")
        return
    st.info(w["build_engine.try_again"], icon=":material/build:")
    shown = []
    for mistake in verdict.mistakes:
        text = mistake_text(mistake, design)
        if text not in shown:
            shown.append(text)
    for text in shown[:4]:
        st.markdown(f"- {text}")
    if state["tries"] >= build_engine.HINT_AFTER_TRIES:
        st.warning(f"**{w['hint.title']}:** {hint_text(build_engine.hint(verdict))}", icon=":material/lightbulb:")


# --- Follow the Air -----------------------------------------------------------------------------------------


def set_up_follow():
    """Start Follow the Air with no parts tapped yet."""
    st.session_state[FOLLOW] = {"done": (), "wrong": 0, "message": None, "good": None}


def _follow_tap(part):
    """A tap on a part (drawing or button): check it against the air's path."""
    state = st.session_state.get(FOLLOW) or {"done": (), "wrong": 0, "message": None, "good": None}
    w = words()
    if explorer_missions.follow_finished(state["done"]):
        return
    if part in explorer_missions.NOT_ON_THE_AIR_PATH:
        name = _piece_name(part)
        state.update(message=content.fill(w["follow_air.side"], {"part": name[:1].lower() + name[1:]}), good=False)
        state["wrong"] += 1
    else:
        right, done = explorer_missions.follow_tap(state["done"], part)
        if right:
            step = explorer_missions.air_step(steady_point(_design(), MISSION.throttle_percent()), part)
            values = {"T_in": units.format_temperature(step["T_in"], LEVEL),
                      "T_out": units.format_temperature(step["T_out"], LEVEL),
                      "ratio": f"{step['P_out'] / step['P_in']:.0f}", "speed": f"{step['V_out']:,.0f}"}
            state.update(done=done, message=content.fill(w[f"follow_air.right.{part}"], values), good=True)
            if explorer_missions.follow_finished(done):
                level_missions.record(LEVEL, "follow_air", True, explorer_missions.follow_stars(state["wrong"]))
        else:
            state.update(message=w["follow_air.wrong"], good=False)
            state["wrong"] += 1
    st.session_state[FOLLOW] = state


def on_follow_event(event):
    """A tap on the engine drawing in Follow the Air (runs before the page draws)."""
    if event.get("event") == "tap":
        _follow_tap(event.get("part"))


def render_follow():
    """Draw Follow the Air: the engine in follow mode, the part buttons and the air's story so far."""
    w = words()
    state = st.session_state.get(FOLLOW)
    if state is None:
        set_up_follow()
        state = st.session_state[FOLLOW]
    design = _design()
    tau = levels.level_tau(MISSION.spool_tau(), LEVEL)
    main, side = shell.workspace(first=True)
    with side:
        guide.say(content.render(w["follow_air.guide"], LEVEL))
        _speak(w["follow_air.guide"], "speak_follow")
        throttle = controls.render_explorer_console(MISSION, design, tau)
        if not MISSION.is_running():
            st.info(w["follow_air.start"], icon=":material/power_settings_new:")
        if state["message"]:
            (st.success if state["good"] else st.info)(state["message"])
        if explorer_missions.follow_finished(state["done"]):
            stars = explorer_missions.follow_stars(state["wrong"])
            st.markdown(f"### {w['follow_air.done']} {level_missions.stars_text(stars)}")
            st.button(w["follow_air.again"], key="follow_again", on_click=set_up_follow)
    with main:
        interactive = engine_diagram.interaction(LEVEL, mode="follow", done=state["done"],
                                                 values=engine_view.part_values(design))
        engine_view.render_engine_component(MISSION, design, throttle, MISSION.is_running(), level=LEVEL, tau=tau,
                                            key="engine_follow", interactive=interactive, on_event=on_follow_event)
        engine_view.render_part_buttons(LEVEL, "follow", None, _follow_tap, w["follow_air.buttons"])


# --- First Flight ---------------------------------------------------------------------------------------------


def set_up_flight():
    """Start First Flight at idle on the mission bench."""
    MISSION.reset({"throttle": explorer_missions.FLIGHT_START_THROTTLE})
    st.session_state[FLIGHT] = {"result": None, "notice": None}


def _take_off():
    """Take off! button: score the settled engine against the take-off line."""
    state = st.session_state.setdefault(FLIGHT, {"result": None, "notice": None})
    ok, _ = mission_state.ready_to_score()  # the settle check is shared with the Engineer missions
    w = words()
    if not ok:
        state["notice"] = w["first_flight.start"] if not MISSION.is_running() else w["first_flight.wait"]
        return
    result = explorer_missions.flight_check(_design(), MISSION.throttle_percent())
    state.update(result=result, notice=None)
    level_missions.record(LEVEL, "first_flight", result.took_off, result.stars)


def _thrust_bar(thrust, required, full):
    """Return an HTML bar of the engine's push with the take-off line."""
    fraction = min(thrust / full, 1.0) * PERCENT
    line = min(required / full, 1.0) * PERCENT
    color = theme.STATUS_GOOD if thrust >= required else theme.SERIES[0]
    return (f'<div style="position:relative;height:34px;border-radius:10px;background:{theme.GRID};margin:6px 0 4px;">'
            f'<div style="position:absolute;left:0;top:0;bottom:0;width:{fraction:.1f}%;background:{color};'
            f'border-radius:10px;transition:width .4s;"></div>'
            f'<div style="position:absolute;left:{line:.1f}%;top:-6px;bottom:-6px;width:4px;background:{tokens.GOLD};"></div>'
            f'</div>')


def render_flight():
    """Draw First Flight: the power lever, the engine, the thrust bar and the take-off line."""
    w = words()
    state = st.session_state.setdefault(FLIGHT, {"result": None, "notice": None})
    design = _design()
    tau = levels.level_tau(MISSION.spool_tau(), LEVEL)
    main, side = shell.workspace(first=True)
    with side:
        guide.say(content.render(w["first_flight.guide"], LEVEL))
        _speak(w["first_flight.guide"] + " " + w["first_flight.wings"], "speak_flight")
        throttle = controls.render_explorer_console(MISSION, design, tau)
        st.button(w["first_flight.take_off"], key="flight_take_off", type="primary", on_click=_take_off,
                  **theme.button_icon(":material/flight_takeoff:"))
        if state.get("notice"):
            st.info(state["notice"], icon=":material/hourglass_top:")
        result = state.get("result")
        if result is not None:
            values = {"thrust": f"{result.thrust:.1f}", "required": f"{result.required:.1f}"}
            if result.took_off:
                st.success(content.fill(w["first_flight.flying"], values), icon=":material/flight_takeoff:")
                st.markdown(f"### {level_missions.stars_text(result.stars)}")
                st.markdown(w["first_flight.three"] if result.stars == 3 else w["first_flight.fewer"])
            else:
                st.info(content.fill(w["first_flight.not_yet"], values), icon=":material/trending_up:")
    with main:
        engine_view.render_engine_component(MISSION, design, throttle, MISSION.is_running(), level=LEVEL, tau=tau,
                                            key="engine_flight")
        required = models.takeoff_thrust_required() / N_PER_KN
        thrust = steady_point(design, throttle).performance.thrust / N_PER_KN
        full = steady_point(design, PERCENT).performance.thrust / N_PER_KN
        with st.container(border=True):
            st.markdown(f"**{w['first_flight.bar']}**: {thrust:.1f} kN &nbsp;&nbsp; | &nbsp;&nbsp; "
                        f"**{w['first_flight.line']}**: {required:.1f} kN")
            st.markdown(_thrust_bar(thrust, required, full), unsafe_allow_html=True)
            st.caption(content.fill(w["first_flight.model"],
                                    {"ratio": f"{data.value('airliner_thrust_to_weight'):.2f}"})
                       + f" ({models.RULE_OF_THUMB_LABEL}; {data.citation('airliner_thrust_to_weight')})")
        st.caption(w["first_flight.wings"])


# --- Don't Melt It (SPEC 14.8) ------------------------------------------------------------------------------------


def set_up_melt():
    """Start Don't Melt It at idle with the default fire size."""
    MISSION.reset(dict(explorer_missions.MELT_START))
    st.session_state[MELT_FIRE_KEY] = round(explorer_missions.MELT_START["T4"] - KELVIN)
    st.session_state[MELT] = {"result": None, "notice": None}


def _fire_changed():
    """The fire-size lever sets the engine's maximum turbine inlet temperature (deg C on the lever)."""
    MISSION.set_controls({"T4": float(st.session_state[MELT_FIRE_KEY]) + KELVIN})


def _melt_design():
    """The Explorer engine with the fire size (maximum T4) from the lever."""
    return replace(_design(), T4=float(st.session_state[MISSION.control_key("T4")]))


def _melt_check():
    state = st.session_state.setdefault(MELT, {"result": None, "notice": None})
    ok, _ = mission_state.ready_to_score()
    w = words()
    if not ok:
        state["notice"] = w["dont_melt.start"] if not MISSION.is_running() else w["dont_melt.wait"]
        return
    result = explorer_missions.melt_check(_melt_design(), MISSION.throttle_percent())
    state.update(result=result, notice=None)
    level_missions.record(LEVEL, "dont_melt", result.stars > 0, result.stars)
    if result.stars:
        badges.award("cool_headed")


def render_melt():
    """Draw Don't Melt It: the fire-size lever, the engine, the push bar and the blade heat meter."""
    w = words()
    state = st.session_state.setdefault(MELT, {"result": None, "notice": None})
    if MELT_FIRE_KEY not in st.session_state:
        st.session_state[MELT_FIRE_KEY] = round(float(st.session_state[MISSION.control_key("T4")]) - KELVIN)
    main, side = shell.workspace(first=True)
    with side:
        guide.say(content.render(w["dont_melt.guide"], LEVEL))
        _speak(w["dont_melt.guide"] + " " + w["dont_melt.why"], "speak_melt")
        low, high = (round(value - KELVIN) for value in explorer_missions.MELT_FIRE_RANGE)
        st.slider(w["dont_melt.fire"], low, high, step=10, key=MELT_FIRE_KEY, on_change=_fire_changed,
                  format="%d \u00b0C", help=w["dont_melt.fire_help"])
        design = _melt_design()
        tau = levels.level_tau(MISSION.spool_tau(), LEVEL)
        throttle = controls.render_explorer_console(MISSION, design, tau)
        st.button(w["dont_melt.check"], key="melt_check", type="primary", on_click=_melt_check,
                  **theme.button_icon(":material/thermostat:"))
        if state.get("notice"):
            st.info(state["notice"], icon=":material/hourglass_top:")
        result = state.get("result")
        if result is not None:
            values = {"thrust": f"{result.thrust:.1f}", "goal": f"{result.goal:.0f}"}
            if result.melted:
                st.warning(content.fill(w["dont_melt.too_hot"], values), icon=":material/local_fire_department:")
            elif not result.reached:
                st.info(content.fill(w["dont_melt.more"], values), icon=":material/trending_up:")
            else:
                st.success(content.fill(w["dont_melt.done"], values), icon=":material/ac_unit:")
                st.markdown(f"### {level_missions.stars_text(result.stars)}")
                st.markdown(w["dont_melt.three"] if result.stars == 3 else w["dont_melt.fewer"])
    with main:
        engine_view.render_engine_component(MISSION, design, throttle, MISSION.is_running(), level=LEVEL, tau=tau,
                                            key="engine_melt")
        point = steady_point(design, throttle)
        thrust = point.performance.thrust / N_PER_KN
        full = max(steady_point(design, PERCENT).performance.thrust / N_PER_KN, explorer_missions.MELT_GOAL * 1.2)
        with st.container(border=True):
            st.markdown(f"**{w['dont_melt.bar']}**: {thrust:.1f} kN &nbsp;&nbsp; | &nbsp;&nbsp; "
                        f"**{w['dont_melt.goal']}**: {explorer_missions.MELT_GOAL:.0f} kN")
            st.markdown(_thrust_bar(thrust, explorer_missions.MELT_GOAL, full), unsafe_allow_html=True)
            failure_view.render_blade_meter(point, LEVEL)
        st.caption(w["dont_melt.why"])


# --- Pick Your Parts (SPEC 14.7.3 and 14.8) ------------------------------------------------------------------------


def set_up_pick():
    """Start Pick Your Parts with nothing picked."""
    st.session_state[PICK] = {"choice": None, "outcome": None, "passed": None}


def _pick(key):
    st.session_state.setdefault(PICK, {})
    st.session_state[PICK].update(choice=key, outcome=None, passed=None)


def _pick_choices(key):
    return {"blades": key, "quality": "standard", "stages": "6"}


def _test_pick():
    state = st.session_state.setdefault(PICK, {"choice": None, "outcome": None, "passed": None})
    if state.get("choice") is None:
        state["passed"] = "none"
        return
    outcome = budget_missions.evaluate(budget_view.base_design(), _pick_choices(state["choice"]), units.default_fuel_price())
    passed, _ = budget_missions.check(budget_missions.TARGETS["explorer"], outcome)
    state.update(outcome=outcome, passed=passed)
    level_missions.record(LEVEL, "pick_parts", passed, 3 if passed else 0)


def render_pick():
    """Draw Pick Your Parts: three blade choices with their coins, the test and the result."""
    w = words()
    state = st.session_state.setdefault(PICK, {"choice": None, "outcome": None, "passed": None})
    main, side = shell.workspace(first=True)
    with side:
        guide.say(content.render(w["pick_parts.guide"], LEVEL))
        _speak(w["pick_parts.guide"] + " " + w["pick_parts.why"], "speak_pick")
        st.button(w["pick_parts.test"], key="pick_test", type="primary", on_click=_test_pick,
                  **theme.button_icon(":material/rocket_launch:"))
        if state.get("passed") == "none":
            st.info(w["pick_parts.choose_first"], icon=":material/touch_app:")
        elif state.get("outcome") is not None:
            outcome = state["outcome"]
            values = {"push": f"{outcome.thrust:.1f}", "coins": f"{outcome.cost:g}"}
            if state["passed"]:
                st.success(content.fill(w["pick_parts.done"], values), icon=":material/celebration:")
                st.markdown(f"### {level_missions.stars_text(3)}")
            elif outcome.thrust < budget_missions.TARGETS["explorer"].thrust:
                st.info(content.fill(w["pick_parts.weak"], values), icon=":material/trending_up:")
            else:
                st.info(content.fill(w["pick_parts.costly"], values), icon=":material/savings:")
    with main:
        cards = layout.grid("pick")
        for key in PICK_OPTIONS:
            with cards, layout.panel(f"pick_{key}"):
                st.markdown(f"**{w[f'pick_parts.option.{key}']}**")
                st.markdown(w[f"pick_parts.blurb.{key}"])
                coins = budget.build_cost(_pick_choices(key))
                st.caption(content.fill(w["pick_parts.coins"], {"coins": f"{coins:g}"}))
                picked = state.get("choice") == key
                st.button(w["pick_parts.picked"] if picked else w["pick_parts.pick"], key=f"pick_{key}", on_click=_pick,
                          args=(key,), type="primary" if picked else "secondary", **theme.stretch_button())
        st.caption(w["pick_parts.why"])
        st.caption(w["pick_parts.illustration"])


# --- Fuel for the Trip (SPEC 14.3 Flight Adventure and 14.8) ---------------------------------------------------


def set_up_trip():
    """Start Fuel for the Trip on the ground with a full tank."""
    st.session_state[TRIP] = {"step": 0, "legs": [], "left": models.TRIP_TANK, "done": False, "stars": 0,
                              "failed": None}
    st.session_state[TRIP_LEVER] = 0


def _fly_phase():
    """Fly the current phase at the lever's setting; the tank drains at the model's fuel flow."""
    state = st.session_state.setdefault(TRIP, None) or {}
    if not state or state["done"] or state["failed"]:
        return
    phase = models.TRIP_PHASES[state["step"]]
    leg = explorer_missions.trip_leg(_design(), phase, float(st.session_state[TRIP_LEVER]))
    state["legs"] = state["legs"] + [leg]
    state["left"] -= leg.fuel
    if state["left"] <= 0.0:
        state["failed"] = "empty"
    elif not leg.ok:
        state["failed"] = phase
    elif state["step"] + 1 == len(models.TRIP_PHASES):
        state["done"] = True
        state["stars"] = explorer_missions.trip_stars(state["left"])
        level_missions.record(LEVEL, "fuel_trip", True, state["stars"])
        badges.award("fuel_expert")
    else:
        state["step"] += 1


def _tank_bar(left):
    share = max(left, 0.0) / models.TRIP_TANK * PERCENT
    color = theme.STATUS_GOOD if share >= 10.0 else theme.STATUS_WARNING if share > 0 else theme.STATUS_CRITICAL
    return (f'<div role="meter" aria-label="fuel tank" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{share:.0f}" '
            f'style="height:28px;border-radius:10px;background:{theme.GRID};margin:6px 0 4px;">'
            f'<div style="width:{share:.1f}%;height:100%;border-radius:10px;background:{color};transition:width .5s;"></div></div>')


def render_trip():
    """Draw Fuel for the Trip: the tank, the flight so far and the next phase's lever."""
    w = words()
    state = st.session_state.get(TRIP)
    if state is None:
        set_up_trip()
        state = st.session_state[TRIP]
    main, side = shell.workspace(first=True)
    with side:
        guide.say(content.render(w["fuel_trip.guide"], LEVEL))
        _speak(w["fuel_trip.guide"] + " " + w["fuel_trip.model"], "speak_trip")
    with main:
        left = state["left"]
        st.markdown(f"**{w['fuel_trip.tank']}**: {max(left, 0.0):,.0f} kg ({max(left, 0.0) / models.TRIP_TANK:.0%})")
        st.markdown(_tank_bar(left), unsafe_allow_html=True)
        for leg in state["legs"]:
            values = {"thrust": f"{leg.thrust:.1f}", "needed": f"{leg.needed:.1f}", "fuel": f"{leg.fuel:,.0f}",
                      "power": f"{leg.throttle:.0f}"}
            st.markdown("- " + content.fill(w[f"fuel_trip.done.{leg.phase}"], values))
        if state["done"]:
            st.success(content.fill(w["fuel_trip.landed"], {"left": f"{state['left']:,.0f}"}), icon=":material/flight_land:")
            st.markdown(f"### {level_missions.stars_text(state['stars'])}")
        elif state["failed"]:
            st.warning(w[f"fuel_trip.failed.{state['failed']}"], icon=":material/info:")
            st.button(w["fuel_trip.again"], key="trip_again", on_click=set_up_trip, **theme.button_icon(":material/replay:"))
        else:
            phase = models.TRIP_PHASES[state["step"]]
            st.markdown(f"#### {w[f'fuel_trip.step.{phase}']}")
            st.markdown(w[f"fuel_trip.hint.{phase}"])
            st.slider(w["fuel_trip.lever"], 0, 100, step=5, key=TRIP_LEVER, format="%d %%")
            st.button(w[f"fuel_trip.go.{phase}"], key="trip_fly", type="primary", on_click=_fly_phase,
                      **theme.button_icon(":material/flight:"))
        st.caption(w["fuel_trip.model"])


# --- The page ----------------------------------------------------------------------------------------------------

SET_UPS = {"build_engine": set_up_build, "follow_air": set_up_follow, "first_flight": set_up_flight,
           "dont_melt": set_up_melt, "pick_parts": set_up_pick, "fuel_trip": set_up_trip}
RENDER = {"build_engine": render_build, "follow_air": render_follow, "first_flight": render_flight,
          "dont_melt": render_melt, "pick_parts": render_pick, "fuel_trip": render_trip}


def render():
    """Draw the Explorer Missions page: the select screen, or the mission being played."""
    key = level_missions.active(LEVEL)
    if key not in RENDER:
        level_missions.render_select(LEVEL, MISSIONS, SET_UPS)
        return
    level_missions.back_button(LEVEL, MISSION.shut_down_engine)
    st.title(words()[f"{key}.title"])
    RENDER[key]()
