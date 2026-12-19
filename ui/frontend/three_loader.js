/*
 * Loads the vendored Three.js once per frame: window.TC_THREE() returns a promise of the module.
 * It is fetched as text and imported from a Blob, because a server may send .js files with a type
 * that browsers refuse for modules.
 */
window.TC_THREE = (function () {
  "use strict";
  var loading = null;
  return function () {
    if (!loading) {
      loading = fetch("vendor/three/three.module.min.js").then(function (answer) { return answer.text(); }).then(function (text) {
        var url = URL.createObjectURL(new Blob([text], { type: "text/javascript" }));
        return import(url).then(function (T) { URL.revokeObjectURL(url); return T; });
      });
    }
    return loading;
  };
})();
