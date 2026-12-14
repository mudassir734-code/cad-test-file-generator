// Transient notifications.

import { el } from "../utils.js";

export function mountToasts(root) {
  function show(message, variant, ms = 3500) {
    const node = el("div", { class: `toast${variant ? ` toast--${variant}` : ""}`, role: "status", text: message });
    root.append(node);
    setTimeout(() => node.remove(), ms);
  }
  return {
    info: (m) => show(m),
    success: (m) => show(m, "success"),
    error: (m) => show(m, "error", 6000),
  };
}
