import * as React from "react";
import { createRoot } from "react-dom/client";
import css from "./np_ui.css";
import * as Tremor from "./ui_tremor.jsx";
import * as Magic from "./ui_magic.jsx";

// Both engine families share one React root + one injected Tailwind stylesheet.
function injectCss() {
  if (document.getElementById("np-ui-css")) return;
  const s = document.createElement("style");
  s.id = "np-ui-css";
  s.textContent = css;
  document.head.appendChild(s);
}

function mount(host, w, h, el) {
  injectCss();
  if (host.__npUiRoot) {
    try { host.__npUiRoot.unmount(); } catch (e) {}
    host.__npUiRoot = null;
  }
  const root = createRoot(host);
  root.render(el);
  host.__npUiRoot = root;
  return { root, rerender: (next) => root.render(next) };
}

window.NPTremor = Object.assign({ React, h: React.createElement, mount }, Tremor);
window.NPMagicUI = Object.assign({ React, h: React.createElement, mount }, Magic);
