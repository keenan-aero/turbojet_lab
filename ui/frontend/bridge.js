/*
 * Jet Engine Test Cell: the two-way link between this component and Streamlit
 * (SPEC 15.2 technical note).
 *
 * The component is declared in ui/tc_component.py with
 * streamlit.components.v1.declare_component and served from this folder, so it needs
 * no build step. This file speaks Streamlit's component messages directly:
 *  - "streamlit:componentReady" once, when the page has loaded;
 *  - "streamlit:render" from Streamlit, carrying the arguments of each Python call;
 *  - "streamlit:setComponentValue" to send an event (a click) back to Python, which
 *    reruns the script in the same session, so no state is lost;
 *  - "streamlit:setFrameHeight" so the frame fits its content.
 */
window.TCBridge = (function () {
  "use strict";

  var listeners = [];
  var lastHeight = -1;

  function post(type, fields) {
    var message = { isStreamlitMessage: true, type: type };
    Object.keys(fields || {}).forEach(function (key) { message[key] = fields[key]; });
    window.parent.postMessage(message, "*");
  }

  window.addEventListener("message", function (event) {
    var data = event.data;
    if (!data || data.type !== "streamlit:render") return;
    listeners.forEach(function (listener) { listener(data.args || {}); });
  });

  return {
    onRender: function (listener) { listeners.push(listener); },
    ready: function () { post("streamlit:componentReady", { apiVersion: 1 }); },
    send: function (value) { post("streamlit:setComponentValue", { value: value, dataType: "json" }); },
    setHeight: function (height, again) { // again: send it even if it was sent before
      var rounded = Math.ceil(height);
      if (rounded === lastHeight && !again) return;
      lastHeight = rounded;
      post("streamlit:setFrameHeight", { height: rounded });
    },
  };
})();
