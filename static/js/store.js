// Minimal observable store holding the plate being edited.

const DEFAULT_PLATE = {
  part_number: "PL-1001",
  material_id: 1,
  format: "DXF",
  length: 12,
  width: 8,
  corner_radius: 0.5,
  holes: [
    { x: 1, y: 1, diameter: 0.5 },
    { x: 11, y: 1, diameter: 0.5 },
    { x: 1, y: 7, diameter: 0.5 },
    { x: 11, y: 7, diameter: 0.5 },
    { x: 6, y: 4.5, diameter: 1.5 },
  ],
  engraving: { enabled: true, text: "PL-1001", height: 0.375, x: 6, y: 1.75 },
  order: { quantity: 1, description: "", drawing_number: "", revision: "", order_number: "", customer: "" },
  sheet: { length: 120, width: 60, part_gap: 0.25, edge_margin: 0.2 },
};

export function createStore(initial = DEFAULT_PLATE) {
  let state = structuredClone(initial);
  const listeners = new Set();

  return {
    get: () => state,
    update(patch) {
      state = { ...state, ...patch };
      listeners.forEach((fn) => fn(state));
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
  };
}

/** Converts UI state into the API request body. */
export function toRequest(state) {
  const { engraving, ...rest } = state;
  return {
    ...rest,
    engraving: engraving.enabled && engraving.text.trim()
      ? { text: engraving.text, height: engraving.height, x: engraving.x, y: engraving.y }
      : null,
  };
}
