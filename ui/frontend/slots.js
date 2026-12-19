/*
 * Jet Engine Test Cell: drag-and-drop boards (SPEC 15.4 and 15.5), the "slots" kind of
 * the two-way component (ui/tc_component.py).
 *
 * Used by Build the Engine (pieces into the spots along the engine axis, the middle
 * spot and the fuel spots) and by Station Detective (reading cards into a grid of
 * temperature and pressure spots). Three ways to play, all with real buttons:
 *  - drag a piece with the mouse or a finger (Pointer Events) onto a spot;
 *  - tap (or click) a piece, then tap a spot;
 *  - keyboard: Tab to a piece, Enter, Tab to a spot, Enter.
 * A spot takes only the pieces it "accepts". Any other piece glides back to where it came
 * from with a friendly nudge, and nothing is sent to Python (SPEC 17.2). With "auto" the
 * board has no action button: it sends its arrangement when the last spot is filled.
 * A spot that already holds a piece swaps it back to the tray. Tapping a filled spot
 * picks its piece up again; tapping the tray puts a picked-up piece back.
 *
 * The arrangement lives here, in window.TC_KEEP, so it survives Streamlit reruns; a
 * new "round" from Python starts a fresh board. The action button (Test Run, Check)
 * sends the arrangement to Python, which judges it with the model and sends back a
 * result: spots marked right or wrong, and a celebration when everything is right.
 * Python never trusts anything here except which piece is in which spot.
 */
window.TC_MODULES = window.TC_MODULES || {};
window.TC_MODULES.slots = function (P) {
  "use strict";

  var C = P.colors;
  var W = P.words;
  var KEEP = window.TC_KEEP;
  var DRAG_START_PX = 6; // pointer travel before a press becomes a drag
  var CELEBRATE_MS = 1800;
  var STAR_COUNT = 14;
  var GLIDE_MS = 260; // a piece that does not fit glides back
  var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var nudges = 0;
  var boards = KEEP.boards || (KEEP.boards = {});
  var state = boards[P.board];
  if (!state || state.round !== P.round) {
    state = boards[P.board] = { round: P.round, placed: {}, started: Date.now(), selected: null, shown: null };
  }
  var pieces = {};
  P.pieces.forEach(function (piece) { pieces[piece.id] = piece; });
  var slots = {};
  P.slots.forEach(function (slot) { slots[slot.id] = slot; });

  // --- Styles ----------------------------------------------------------------------------------------
  var style = document.createElement("style");
  style.textContent = [
    "html, body { margin: 0; padding: 0; background: transparent; color: " + C.ink_primary + "; font-family: " + C.font + "; }",
    ".board { background: " + C.surface + "; border: 1px solid " + C.axis + "; border-radius: 12px; padding: 12px;",
    "  box-sizing: border-box; position: relative; overflow: hidden; }",
    ".caption { font-size: 13px; color: " + C.ink_secondary + "; margin: 0 0 6px; }",
    ".engine { position: relative; border: 2px solid " + C.ink_muted + "; border-radius: 40px 18px 18px 40px;",
    "  padding: 10px 10px 12px; background: " + C.page + "; }",
    ".engine.lit { box-shadow: 0 0 24px rgba(250, 178, 25, 0.55); border-color: " + C.warning + "; transition: box-shadow 0.6s; }",
    ".ports, .row { display: flex; gap: 6px; }",
    ".ports { margin-bottom: 6px; }",
    ".ports .slot { min-height: 44px; border-radius: 22px; }",
    ".row .slot { min-height: 92px; }",
    ".axis { display: flex; margin-top: 6px; }",
    ".axis .slot { flex: 1; min-height: 48px; }",
    // Level 2: the fuel spot sits over its own column; the shaft spot lies on the center line.
    ".dedicated .ports { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); margin-bottom: 0; }",
    ".dedicated .ports .slot { position: relative; border-color: " + C.warning + "; margin-bottom: 14px; }",
    ".dedicated .ports .slot::after { content: ''; position: absolute; left: 50%; top: 100%; height: 14px;",
    "  border-left: 3px solid " + C.warning + "; }",
    ".dedicated .axis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; margin-top: 0;",
    "  padding-top: 14px; position: relative; }",
    ".dedicated .axis::before { content: ''; position: absolute; left: -4px; right: -4px; top: calc(50% + 7px); height: 2px;",
    "  background: repeating-linear-gradient(90deg, " + C.ink_muted + " 0 14px, transparent 14px 18px, " + C.ink_muted
      + " 18px 21px, transparent 21px 25px); }",
    ".dedicated .axis .slot { grid-column: 2 / span 3; position: relative; background: " + C.page + "; }",
    ".dedicated .axis .slot::before, .dedicated .axis .slot::after { content: ''; position: absolute; bottom: 100%;",
    "  height: 14px; border-left: 3px solid " + C.ink_muted + "; }",
    ".dedicated .axis .slot::before { left: 16.6%; }",
    ".dedicated .axis .slot::after { right: 16.6%; }",
    // Level 1: silhouettes.
    ".slot.shaped { min-height: 112px; color: " + C.ink_secondary + "; }",
    ".slot.shaped svg, .slot.shaped .piece svg { width: 100%; max-width: 84px; height: 62px; pointer-events: none; }",
    ".piece.shaped svg { width: 76px; height: 57px; }",
    "@media (max-width: 480px) { .engine { padding: 8px 6px 10px; } .ports, .row { gap: 4px; }",
    "  .slot.shaped { padding: 4px 1px; justify-content: flex-start; font-size: 10px; } .slot.shaped .piece { font-size: 10px; } }",
    ".slot span { overflow-wrap: anywhere; text-align: center; line-height: 1.15; }",
    ".slot { flex: 1 1 0; min-width: 0; border: 2px dashed " + C.ink_muted + "; border-radius: 10px; background: transparent;",
    "  color: " + C.ink_muted + "; font: 12px " + C.font + "; cursor: pointer; padding: 4px; display: flex;",
    "  flex-direction: column; align-items: center; justify-content: center; gap: 2px; transition: border-color 0.2s, background 0.2s; }",
    ".slot.filled { border-style: solid; border-color: " + C.ink_secondary + "; color: " + C.ink_primary + "; }",
    ".slot.over, .slot.target { border-color: " + C.series[0] + "; background: rgba(57, 135, 229, 0.12); }",
    ".slot.good { border-color: " + C.good + "; background: rgba(12, 163, 12, 0.14); }",
    ".slot.bad { border-color: " + C.critical + "; background: rgba(208, 59, 59, 0.16); animation: tc-shake 0.4s; }",
    "@keyframes tc-shake { 25% { transform: translateX(-4px); } 75% { transform: translateX(4px); } }",
    ".grid { display: grid; gap: 6px; align-items: stretch; }",
    ".grid .head { font-size: 12px; color: " + C.ink_secondary + "; text-align: center; align-self: end; }",
    ".grid .rowlabel { font-size: 12px; color: " + C.ink_secondary + "; align-self: center; }",
    ".grid .slot { min-height: 52px; }",
    ".tray-title { font-size: 13px; color: " + C.ink_secondary + "; margin: 12px 0 6px; }",
    ".tray { display: flex; flex-wrap: wrap; gap: 8px; min-height: 64px; padding: 6px; border-radius: 10px;",
    "  border: 1px dashed " + C.axis + "; }",
    ".tray.target { border-color: " + C.series[0] + "; }",
    ".piece { min-height: 56px; min-width: 56px; border-radius: 10px; border: 1px solid " + C.ink_secondary + ";",
    "  background: " + C.surface_raised + "; color: " + C.ink_primary + "; font: 600 13px " + C.font + "; cursor: grab;",
    "  display: inline-flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;",
    "  padding: 4px 8px; touch-action: none; user-select: none; -webkit-user-select: none; }",
    ".slot .piece { min-height: 0; min-width: 0; width: 100%; border: none; background: transparent; padding: 0; }",
    ".piece svg { width: 44px; height: 32px; pointer-events: none; }",
    ".slot .piece svg { width: 100%; max-width: 54px; height: 34px; }",
    ".piece .label { pointer-events: none; line-height: 1.15; text-align: center; overflow-wrap: anywhere; }",
    ".piece[aria-pressed='true'] { outline: 3px solid " + C.series[0] + "; outline-offset: 2px; }",
    ".piece.dragging { opacity: 0.35; }",
    "button:focus-visible { outline: 3px solid " + C.ink_primary + "; outline-offset: 2px; }",
    ".ghost { position: fixed; pointer-events: none; z-index: 20; opacity: 0.9; transform: translate(-50%, -50%) scale(1.05); }",
    ".actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }",
    ".action { min-height: 48px; padding: 8px 22px; border-radius: 10px; cursor: pointer; font: 700 16px " + C.font + ";",
    "  border: 1px solid " + C.axis + "; background: " + C.surface_raised + "; color: " + C.ink_primary + "; }",
    ".action.primary { background: " + C.series[1] + "; border-color: " + C.series[1] + "; color: #ffffff; }",
    ".status.nudge { font-size: 15px; font-weight: 600; color: " + C.warning + "; }",
    ".status { font-size: 13px; color: " + C.ink_secondary + "; min-height: 18px; margin-top: 6px; }",
    ".stars { position: absolute; left: 50%; top: 40%; pointer-events: none; }",
    ".stars span { position: absolute; font-size: 26px; color: " + C.warning + "; opacity: 0;",
    "  animation: tc-star " + CELEBRATE_MS + "ms ease-out forwards; }",
    "@keyframes tc-star { 0% { opacity: 1; transform: translate(0, 0) scale(0.4); }",
    "  100% { opacity: 0; transform: translate(var(--dx), var(--dy)) scale(1.3) rotate(160deg); } }",
    "@media (prefers-reduced-motion: reduce) { .stars span, .slot.bad { animation: none; } }",
  ].join("\n");
  document.head.appendChild(style);

  // --- Structure ---------------------------------------------------------------------------------------
  var root = document.getElementById("root");
  var board = document.createElement("div");
  board.className = "board";
  root.appendChild(board);
  var status = document.createElement("div");
  status.className = "status";
  status.setAttribute("aria-live", "polite");

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function pieceButton(piece) {
    var button = el("button", "piece");
    button.type = "button";
    button.setAttribute("data-piece", piece.id);
    button.setAttribute("aria-label", piece.name);
    button.setAttribute("aria-pressed", state.selected === piece.id ? "true" : "false");
    if (piece.icon) button.insertAdjacentHTML("beforeend", piece.icon);
    if (piece.show_label || !piece.icon) button.appendChild(el("span", "label", piece.label));
    button.title = piece.show_label ? "" : piece.name;
    if (piece.color) {
      button.classList.add("shaped");
      button.style.borderColor = piece.color;
    }
    bindPiece(button, piece.id);
    return button;
  }

  function slotOf(pieceId) {
    var ids = Object.keys(state.placed);
    for (var k = 0; k < ids.length; k++) if (state.placed[ids[k]] === pieceId) return ids[k];
    return null;
  }

  function accepts(slot, piece) {
    return !slot.accepts || slot.accepts.indexOf(piece.kind) >= 0;
  }

  var marks = (P.result && P.result.marks) || {};

  // A spot is a focusable div with the button role (a placed piece is a real button inside
  // it, and buttons must not be nested); Enter and Space act like a click.
  function slotButton(slot) {
    var button = el("div", "slot");
    button.setAttribute("role", "button");
    button.tabIndex = 0;
    button.setAttribute("data-slot", slot.id);
    if (slot.column) button.style.gridColumn = String(slot.column);
    if (slot.outline) {
      button.classList.add("shaped");
      button.style.borderColor = slot.color;
    }
    button.addEventListener("keydown", function (event) {
      if (event.target !== button || (event.key !== "Enter" && event.key !== " ")) return;
      event.preventDefault();
      onSlot(slot.id);
    });
    var pieceId = state.placed[slot.id];
    if (pieceId && pieces[pieceId]) {
      button.classList.add("filled");
      button.appendChild(pieceButton(pieces[pieceId]));
      button.setAttribute("aria-label", slot.label + ": " + pieces[pieceId].name);
    } else {
      if (slot.outline) button.insertAdjacentHTML("beforeend", slot.outline);
      button.appendChild(el("span", "", slot.hint || slot.label));
      button.setAttribute("aria-label", slot.label + ": " + W.empty);
    }
    if (marks[slot.id] === true) button.classList.add("good");
    if (marks[slot.id] === false) button.classList.add("bad");
    if (state.selected && !pieceId && accepts(slot, pieces[state.selected])) button.classList.add("target");
    button.addEventListener("click", function (event) {
      if (event.target.closest(".piece") && !state.selected) return; // the piece's own handler picks it up
      onSlot(slot.id);
    });
    return button;
  }

  function render() {
    board.innerHTML = "";
    if (P.caption) board.appendChild(el("div", "caption", P.caption));
    if (P.layout === "engine") {
      var engine = el("div", P.dedicated ? "engine dedicated" : "engine");
      if (P.result && P.result.state === "correct") engine.classList.add("lit");
      var groups = { ports: [], row: [], axis: [] };
      P.slots.forEach(function (slot) { groups[slot.group].push(slot); });
      ["ports", "row", "axis"].forEach(function (name) {
        if (!groups[name].length) return;
        var line = el("div", name);
        groups[name].forEach(function (slot) { line.appendChild(slotButton(slot)); });
        engine.appendChild(line);
      });
      board.appendChild(engine);
    } else {
      var grid = el("div", "grid");
      grid.style.gridTemplateColumns = "minmax(64px, auto) repeat(" + P.columns.length + ", minmax(0, 1fr))";
      grid.appendChild(el("div", "head", ""));
      P.columns.forEach(function (column) { grid.appendChild(el("div", "head", column.label)); });
      P.rows.forEach(function (row) {
        grid.appendChild(el("div", "rowlabel", row.label));
        P.columns.forEach(function (column) { grid.appendChild(slotButton(slots[row.id + ":" + column.id])); });
      });
      board.appendChild(grid);
    }
    board.appendChild(el("div", "tray-title", W.tray));
    var tray = el("div", "tray");
    tray.setAttribute("data-tray", "1");
    if (state.selected && slotOf(state.selected)) tray.classList.add("target");
    P.pieces.forEach(function (piece) {
      if (!slotOf(piece.id)) tray.appendChild(pieceButton(piece));
    });
    tray.addEventListener("click", function (event) {
      if (event.target === tray && state.selected) {
        delete state.placed[slotOf(state.selected)];
        state.selected = null;
        render();
      }
    });
    board.appendChild(tray);
    var actions = el("div", "actions");
    var run = el("button", "action primary", W.action);
    run.type = "button";
    run.addEventListener("click", submit);
    var reset = el("button", "action", W.reset);
    reset.type = "button";
    reset.addEventListener("click", function () {
      state.placed = {};
      state.selected = null;
      marks = {};
      render();
    });
    if (!P.auto) actions.appendChild(run);
    actions.appendChild(reset);
    board.appendChild(actions);
    board.appendChild(status);
    window.__slots = { board: P.board, round: P.round, placed: state.placed, selected: state.selected,
      nudges: nudges };
  }

  function submit() {
    state.selected = null;
    window.TCHost.send({ event: P.action, board: P.board, round: P.round, placed: state.placed,
      elapsed: (Date.now() - state.started) / 1000 });
  }

  // --- Tap and keyboard --------------------------------------------------------------------------------
  function say(text, isNudge) {
    status.textContent = text || "";
    status.className = isNudge ? "status nudge" : "status";
  }

  // A piece on a spot that does not take it: a friendly word, never a mistake.
  function nudge() {
    nudges += 1;
    if (window.__slots) window.__slots.nudges = nudges;
    say(W.not_here, true);
  }

  // Picking a piece moves the focus to the first open spot that takes it, so a keyboard
  // user can press Enter again to place it (Tab and Shift+Tab choose another spot).
  function select(pieceId) {
    state.selected = state.selected === pieceId ? null : pieceId;
    render();
    if (!state.selected) {
      var again = board.querySelector('[data-piece="' + pieceId + '"]');
      if (again) again.focus();
      return;
    }
    say(W.picked.replace("{piece}", pieces[pieceId].name));
    var open = P.slots.filter(function (slot) { return !state.placed[slot.id] && accepts(slot, pieces[pieceId]); });
    var target = board.querySelector('[data-slot="' + (open.length ? open[0].id : P.slots[0].id) + '"]');
    if (target) target.focus();
  }

  function place(pieceId, slotId) {
    var slot = slots[slotId];
    var piece = pieces[pieceId];
    if (!slot || !piece || !accepts(slot, piece)) {
      nudge();
      return false;
    }
    var from = slotOf(pieceId);
    if (from) delete state.placed[from];
    var occupant = state.placed[slotId];
    if (occupant && from) state.placed[from] = occupant; // swap two placed pieces
    state.placed[slotId] = pieceId;
    delete marks[slotId];
    state.selected = null;
    render();
    say(W.placed.replace("{piece}", piece.name).replace("{spot}", slot.label));
    if (P.auto && P.slots.every(function (item) { return state.placed[item.id]; })) {
      submit(); // the last part is in: the engine starts by itself
      return true;
    }
    // Then on to the next piece in the tray, or to the action button when the tray is empty.
    var next = board.querySelector(".tray .piece") || board.querySelector(".action.primary");
    if (next) next.focus();
    return true;
  }

  function onSlot(slotId) {
    if (state.selected) {
      place(state.selected, slotId);
    } else if (state.placed[slotId]) {
      select(state.placed[slotId]);
    }
  }

  // --- Drag (mouse and touch) ----------------------------------------------------------------------------
  var drag = null;
  var suppressClick = false;

  function bindPiece(button, pieceId) {
    button.addEventListener("click", function (event) {
      if (suppressClick) {
        suppressClick = false;
        event.stopPropagation();
        return;
      }
      if (state.selected && state.selected !== pieceId) {
        var slotId = slotOf(pieceId);
        if (slotId) {
          event.stopPropagation();
          place(state.selected, slotId); // tap a filled spot with a piece in hand: swap
          return;
        }
      }
      event.stopPropagation();
      select(pieceId);
    });
    button.addEventListener("pointerdown", function (event) {
      if (event.button !== undefined && event.button !== 0) return;
      drag = { id: pieceId, x: event.clientX, y: event.clientY, source: button, ghost: null, moved: false };
      button.setPointerCapture(event.pointerId);
    });
    button.addEventListener("pointermove", function (event) {
      if (!drag || drag.id !== pieceId) return;
      if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < DRAG_START_PX) return;
      if (!drag.moved) {
        drag.moved = true;
        drag.ghost = button.cloneNode(true);
        drag.ghost.classList.add("ghost");
        document.body.appendChild(drag.ghost);
        button.classList.add("dragging");
      }
      drag.ghost.style.left = event.clientX + "px";
      drag.ghost.style.top = event.clientY + "px";
      Array.prototype.forEach.call(board.querySelectorAll(".slot.over"), function (node) { node.classList.remove("over"); });
      var under = document.elementFromPoint(event.clientX, event.clientY);
      var slot = under && under.closest(".slot");
      if (slot && accepts(slots[slot.getAttribute("data-slot")], pieces[pieceId])) slot.classList.add("over");
    });
    // Glide the dragged copy back over the piece it came from, then remove it.
    function glideBack(ghost) {
      var home = button.getBoundingClientRect();
      function done() {
        ghost.remove();
        button.classList.remove("dragging");
      }
      if (reducedMotion) {
        done();
        return;
      }
      ghost.style.transition = "left " + GLIDE_MS + "ms ease-out, top " + GLIDE_MS + "ms ease-out";
      ghost.style.left = home.left + home.width / 2 + "px";
      ghost.style.top = home.top + home.height / 2 + "px";
      window.setTimeout(done, GLIDE_MS);
    }
    function finish(event, cancelled) {
      if (!drag || drag.id !== pieceId) return;
      var moved = drag.moved;
      var ghost = drag.ghost;
      Array.prototype.forEach.call(board.querySelectorAll(".slot.over"), function (node) { node.classList.remove("over"); });
      var under = cancelled ? null : document.elementFromPoint(event.clientX, event.clientY);
      drag = null;
      if (!moved) return;
      suppressClick = true;
      window.setTimeout(function () { suppressClick = false; }, 0);
      var slot = under && under.closest(".slot");
      if (slot && !accepts(slots[slot.getAttribute("data-slot")], pieces[pieceId])) {
        nudge();
        glideBack(ghost);
        return;
      }
      ghost.remove();
      button.classList.remove("dragging");
      if (slot) {
        place(pieceId, slot.getAttribute("data-slot"));
      } else if (under && under.closest("[data-tray]")) {
        delete state.placed[slotOf(pieceId)];
        render();
      } else {
        render();
      }
    }
    button.addEventListener("pointerup", function (event) { finish(event, false); });
    button.addEventListener("pointercancel", function (event) { finish(event, true); });
  }

  // --- Result from Python ------------------------------------------------------------------------------------
  render();
  if (P.result && P.result.state === "correct" && state.shown !== P.result.seq) {
    state.shown = P.result.seq;
    var burst = el("div", "stars");
    for (var k = 0; k < STAR_COUNT; k++) {
      var star = el("span", "", "\u2605");
      var angle = (k / STAR_COUNT) * 2 * Math.PI;
      star.style.setProperty("--dx", Math.round(Math.cos(angle) * 160) + "px");
      star.style.setProperty("--dy", Math.round(Math.sin(angle) * 90) + "px");
      star.style.animationDelay = (k % 3) * 80 + "ms";
      burst.appendChild(star);
    }
    board.appendChild(burst);
    window.setTimeout(function () { burst.remove(); }, CELEBRATE_MS + 400);
  }
  if (P.result && P.result.message) say(P.result.message);
};
