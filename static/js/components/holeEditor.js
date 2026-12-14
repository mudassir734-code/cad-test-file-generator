// Editable hole list plus quick patterns (4 corners, center).

import { el, num } from "../utils.js";

const round = (v) => Math.round(v * 10000) / 10000;

/** `blankSize()` gives the flat blank to place patterns on (a bent part's comes from the preview). */
export function mountHoleEditor({ root, list, counter, store, blankSize = () => store.get() }) {
  const diameterInput = root.querySelector("#pattern-diameter");
  const insetInput = root.querySelector("#pattern-inset");

  const setHoles = (holes) => store.update({ holes });

  function render() {
    const { holes } = store.get();
    counter.textContent = holes.length;
    if (!holes.length) {
      list.replaceChildren(el("div", { class: "holes__empty", text: "No holes. Add one or use a pattern." }));
      return;
    }
    const head = el("div", { class: "hole holes__head" }, [
      el("span", { text: "#" }), el("span", { text: "X" }), el("span", { text: "Y" }),
      el("span", { text: "Ø" }), el("span"),
    ]);
    const rows = holes.map((hole, index) =>
      el("div", { class: "hole", role: "listitem", "data-index": index }, [
        el("span", { class: "hole__id", text: `H${index + 1}` }),
        numberInput("x", hole.x),
        numberInput("y", hole.y),
        numberInput("diameter", hole.diameter),
        el("button", { type: "button", class: "btn btn--icon", title: "Remove hole", "data-remove": index, text: "✕" }),
      ]),
    );
    list.replaceChildren(head, ...rows);
  }

  function numberInput(key, value) {
    return el("input", {
      class: "input", type: "number", step: "0.0625", value, "data-key": key, "aria-label": key,
    });
  }

  // Edits inside a row update the store without re-rendering (keeps focus).
  list.addEventListener("input", (event) => {
    const row = event.target.closest(".hole[data-index]");
    if (!row) return;
    const holes = store.get().holes.slice();
    const index = Number(row.dataset.index);
    holes[index] = { ...holes[index], [event.target.dataset.key]: num(event.target.value) };
    setHoles(holes);
  });

  list.addEventListener("click", (event) => {
    const index = event.target.dataset.remove;
    if (index === undefined) return;
    setHoles(store.get().holes.filter((_, i) => i !== Number(index)));
    render();
  });

  root.addEventListener("click", (event) => {
    const { action, pattern } = event.target.dataset;
    const s = { holes: store.get().holes, ...blankSize() };
    const d = num(diameterInput.value, 0.5);
    const inset = num(insetInput.value, 1);
    if (action === "add-hole") {
      setHoles([...s.holes, { x: round(s.length / 2), y: round(s.width / 2), diameter: d }]);
    } else if (action === "clear-holes") {
      setHoles([]);
    } else if (pattern === "corners") {
      setHoles([
        ...s.holes,
        { x: inset, y: inset, diameter: d },
        { x: round(s.length - inset), y: inset, diameter: d },
        { x: inset, y: round(s.width - inset), diameter: d },
        { x: round(s.length - inset), y: round(s.width - inset), diameter: d },
      ]);
    } else if (pattern === "center") {
      setHoles([...s.holes, { x: round(s.length / 2), y: round(s.width / 2), diameter: d }]);
    } else {
      return;
    }
    render();
  });

  return { render };
}
