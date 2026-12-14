// Binds the plate, engraving and output inputs to the store.

import { num } from "../utils.js";

const PLATE_FIELDS = ["length", "width", "corner_radius"];
const ENGRAVING_FIELDS = { engraving_text: "text", engraving_height: "height", engraving_x: "x", engraving_y: "y" };
// Nested groups: input name prefix -> state key. Numeric keys are parsed as numbers.
const GROUPS = {
  order: { numeric: ["quantity"] },
  sheet: { numeric: ["length", "width", "part_gap", "edge_margin"] },
};

function groupOf(name) {
  const prefix = Object.keys(GROUPS).find((g) => name?.startsWith(`${g}_`));
  return prefix ? { group: prefix, key: name.slice(prefix.length + 1) } : null;
}

export function mountPlateForm({ form, materialSelect, formatSelect, formatHint, thicknessDisplay, store, onMaterial }) {
  // namedItem() avoids clashes with collection properties such as `length`.
  const field = (name) => form.elements.namedItem(name);
  const engravingBox = form.querySelector("#engraving-fields");

  function fillFromState() {
    const s = store.get();
    field("part_number").value = s.part_number;
    PLATE_FIELDS.forEach((name) => { field(name).value = s[name]; });
    field("engraving_enabled").checked = s.engraving.enabled;
    Object.entries(ENGRAVING_FIELDS).forEach(([input, key]) => { field(input).value = s.engraving[key]; });
    engravingBox.hidden = !s.engraving.enabled;
    for (const group of Object.keys(GROUPS)) {
      for (const [key, value] of Object.entries(s[group])) field(`${group}_${key}`).value = value;
    }
  }

  let materials = [];
  function showMaterial(id) {
    const current = materials.find((m) => m.id === id) || materials[0];
    if (!current) return undefined;
    thicknessDisplay.value = `${current.thickness_in.toFixed(3)} in`;
    onMaterial?.(current);
    return current;
  }

  form.addEventListener("input", (event) => {
    const { name, value, checked } = event.target;
    const s = store.get();
    const grouped = groupOf(name);
    if (grouped) {
      const { group, key } = grouped;
      const parsed = GROUPS[group].numeric.includes(key)
        ? (key === "quantity" ? Math.trunc(num(value, 1)) : num(value))
        : value;
      store.update({ [group]: { ...s[group], [key]: parsed } });
    } else if (name === "part_number") store.update({ part_number: value });
    else if (PLATE_FIELDS.includes(name)) store.update({ [name]: num(value) });
    else if (name === "engraving_enabled") {
      engravingBox.hidden = !checked;
      store.update({ engraving: { ...s.engraving, enabled: checked } });
    } else if (name in ENGRAVING_FIELDS) {
      const key = ENGRAVING_FIELDS[name];
      store.update({ engraving: { ...s.engraving, [key]: key === "text" ? value : num(value) } });
    } else if (name === "material_id") {
      store.update({ material_id: Number(value) });
      showMaterial(Number(value));
    }
  });

  formatSelect.addEventListener("change", () => {
    store.update({ format: formatSelect.value });
    formatHint.textContent = formatSelect.value;
  });

  return {
    fillFromState,
    setMaterials(list) {
      materials = list;
      materialSelect.replaceChildren(
        ...list.map((m) => new Option(`${m.label}  ·  ${m.grade}  ·  ${m.raw_material_code}`, m.id, false,
          m.id === store.get().material_id)),
      );
      return showMaterial(store.get().material_id);
    },
    setFormats(formats) {
      formatSelect.replaceChildren(
        ...formats.map((f) => new Option(`${f.value}  —  ${f.description}`, f.value, false, f.value === store.get().format)),
      );
      formatHint.textContent = store.get().format;
    },
  };
}
