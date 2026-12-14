// Flat plate / bent part switch and the flange + bend editor.

import { el, fmt, num } from "../utils.js";

const DEFAULT_BEND = { angle: 90, direction: "UP" };
const DEFAULT_FLANGE = 2;

export function mountBendEditor({ form, typeSwitch, section, list, counter, summary, widthLabel, store, onTypeChange }) {
  const buttons = [...typeSwitch.querySelectorAll("[data-type]")];
  const flatOnly = [...form.querySelectorAll("[data-flat-only]")];
  const field = (name) => form.elements.namedItem(name);
  // Holes and engraving positions belong to one part type's blank; keep each type's own.
  const saved = { flat: null, bent: null };

  const bending = () => store.get().bending;
  const setBending = (patch) => store.update({ bending: { ...bending(), ...patch } });

  // ── Part type ─────────────────────────────────────────────────
  function applyType() {
    const bent = bending().enabled;
    buttons.forEach((b) => {
      const active = (b.dataset.type === "bent") === bent;
      b.classList.toggle("is-active", active);
      b.setAttribute("aria-checked", String(active));
    });
    flatOnly.forEach((node) => { node.hidden = bent; });
    section.hidden = !bent;
    widthLabel.textContent = bent ? "Width (along bends)" : "Width (Y)";
    if (!bent) summary.replaceChildren();
  }

  function switchTo(type) {
    const s = store.get();
    const leaving = s.bending.enabled ? "bent" : "flat";
    if (type === leaving) return;
    saved[leaving] = { holes: s.holes, engraving: s.engraving };
    const restored = saved[type] ?? (type === "bent" ? bentDefaults(s) : { holes: [], engraving: s.engraving });
    store.update({ ...restored, bending: { ...s.bending, enabled: type === "bent" } });
    applyType();
    render();
    onTypeChange?.();
  }

  // First visit to "Bent part": no holes, engraving centred on the first flange.
  function bentDefaults(s) {
    const first = s.bending.flanges[0];
    return { holes: [], engraving: { ...s.engraving, x: Math.max(first / 2 - 0.25, 0.5), y: s.width / 2 } };
  }

  buttons.forEach((b) => b.addEventListener("click", () => switchTo(b.dataset.type)));

  // ── Flanges and bends ─────────────────────────────────────────
  function render() {
    const { flanges, bends, inside_radius, k_factor } = bending();
    counter.textContent = bends.length;
    const rows = [];
    flanges.forEach((length, i) => {
      rows.push(el("div", { class: "bend-row", role: "listitem" }, [
        el("span", { class: "bend-row__label", text: `Flange ${i + 1}` }),
        el("input", { class: "input", type: "number", step: "0.0625", min: "0.25", value: length,
          "data-flange": i, "aria-label": `Flange ${i + 1} length` }),
        el("span", { class: "bend-row__unit", text: "in" }),
        i === flanges.length - 1 && i > 1
          ? el("button", { type: "button", class: "btn btn--icon", title: "Remove last bend", "data-action": "remove-bend", text: "✕" })
          : el("span"),
      ]));
      if (i < bends.length) rows.push(bendRow(bends[i], i));
    });
    list.replaceChildren(...rows);
    field("bend_inside_radius").value = inside_radius ?? "";
    field("bend_k_factor").value = k_factor;
  }

  function bendRow(bend, i) {
    const direction = el("select", { class: "input", "data-bend": i, "data-key": "direction", "aria-label": `Bend ${i + 1} direction` }, [
      new Option("Up", "UP", false, bend.direction === "UP"),
      new Option("Down", "DOWN", false, bend.direction === "DOWN"),
    ]);
    return el("div", { class: "bend-row bend-row--bend", role: "listitem" }, [
      el("span", { class: "bend-row__label", text: `Bend ${i + 1}` }),
      el("input", { class: "input", type: "number", step: "1", min: "15", max: "150", value: bend.angle,
        "data-bend": i, "data-key": "angle", "aria-label": `Bend ${i + 1} angle` }),
      direction,
      el("span", { class: "bend-row__unit", text: "°" }),
    ]);
  }

  // Edits update the store without re-rendering, so the cursor stays put.
  function onEdit(event) {
    const { flange, bend, key } = event.target.dataset;
    if (flange !== undefined) {
      const flanges = bending().flanges.slice();
      flanges[Number(flange)] = num(event.target.value);
      setBending({ flanges });
    } else if (bend !== undefined) {
      const bends = bending().bends.slice();
      const value = key === "angle" ? num(event.target.value) : event.target.value;
      bends[Number(bend)] = { ...bends[Number(bend)], [key]: value };
      setBending({ bends });
    }
  }
  list.addEventListener("input", onEdit);
  list.addEventListener("change", onEdit); // <select>

  section.addEventListener("input", (event) => {
    const { name, value } = event.target;
    if (name === "bend_inside_radius") setBending({ inside_radius: value.trim() === "" ? null : num(value) });
    else if (name === "bend_k_factor") setBending({ k_factor: num(value, 0.33) });
  });

  section.addEventListener("click", (event) => {
    const { action } = event.target.dataset;
    const { flanges, bends } = bending();
    if (action === "add-bend") {
      setBending({ flanges: [...flanges, DEFAULT_FLANGE], bends: [...bends, { ...DEFAULT_BEND }] });
    } else if (action === "remove-bend" && bends.length > 1) {
      setBending({ flanges: flanges.slice(0, -1), bends: bends.slice(0, -1) });
    } else {
      return;
    }
    render();
  });

  return {
    render() { applyType(); render(); },
    /** Shows the unfolded blank and formed size from the latest preview. */
    showSummary(formed) {
      if (!formed || !bending().enabled) return summary.replaceChildren();
      const [x, y, z] = formed.size;
      summary.replaceChildren(
        "Flat blank ", el("b", { text: `${fmt(formed.flat_length)} × ${fmt(y)} in` }),
        "  ·  formed ", el("b", { text: `${fmt(x)} × ${fmt(y)} × ${fmt(z)} in` }),
      );
    },
  };
}
