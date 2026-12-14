// Metric cards for one part and for the whole order (Pcs), plus design-rule issues.

import { el, fmt } from "../utils.js";

const PART_CARDS = [
  { label: (m) => (m.bends ? "Flat blank" : "Size"), wide: true, value: (m) => `${fmt(m.length)} × ${fmt(m.width)}`, unit: "in" },
  { label: "Thickness", value: (m) => fmt(m.thickness), unit: "in" },
  { label: "Weight", accent: true, value: (m) => fmt(m.weight_lb), unit: "lb" },
  { label: "Cut length", accent: true, value: (m) => fmt(m.cut_length), unit: "in" },
  { label: "Pierces", value: (m) => m.pierces },
  { label: "Holes", value: (m) => m.holes, unit: (m) => (m.cutouts ? `+ ${m.cutouts} cutout${m.cutouts > 1 ? "s" : ""}` : "") },
  { label: "Bends", value: (m) => m.bends },
  { label: "Surface", value: (m) => m.surface_ft2.toFixed(4), unit: "ft²" },
  { label: "Proc. time", value: (m, p) => p.part_time, unit: "est." },
  { label: "Engraving", wide: true, value: (m, p, text) => (text ? `"${text}"` : "None"),
    unit: (m) => (m.engraving_length ? `${fmt(m.engraving_length)} in` : "") },
];

const PRODUCTION_CARDS = [
  { label: "Pcs", accent: true, value: (p) => p.quantity },
  { label: "Sheets", value: (p) => p.sheets_needed, unit: (p) => `${p.parts_per_sheet}/sheet` },
  { label: "Total weight", value: (p) => fmt(p.total_part_weight_lb), unit: "lb" },
  { label: "Total cut", value: (p) => fmt(p.total_cut_length, 1), unit: "in" },
  { label: "Total pierces", value: (p) => p.total_pierces },
  { label: "Runtime", value: (p) => p.total_time, unit: "est." },
  { label: "Scrap", value: (p) => fmt(p.scrap_percent, 2), unit: "%" },
  { label: "Sheet weight", value: (p) => fmt(p.material_weight_lb, 1), unit: "lb" },
];

function card(def, args) {
  const resolve = (v) => (typeof v === "function" ? v(...args) : v);
  const unit = resolve(def.unit);
  return el("div", { class: `metric${def.wide ? " metric--wide" : ""}${def.accent ? " metric--accent" : ""}` }, [
    el("dt", { text: resolve(def.label) }),
    el("dd", {}, [String(def.value(...args)), unit ? el("small", { text: ` ${unit}` }) : ""]),
  ]);
}

export function mountMetrics({ root, productionRoot, productionPcs, issuesBox }) {
  const roots = [root, productionRoot];
  return {
    show(metrics, production, engravingText) {
      roots.forEach((r) => r.classList.remove("is-stale"));
      root.replaceChildren(...PART_CARDS.map((d) => card(d, [metrics, production, engravingText])));
      productionRoot.replaceChildren(...PRODUCTION_CARDS.map((d) => card(d, [production])));
      productionPcs.textContent = `${production.quantity} pcs`;
    },
    markStale() { roots.forEach((r) => r.classList.add("is-stale")); },
    showIssues(title, issues) {
      issuesBox.hidden = false;
      issuesBox.replaceChildren(el("strong", { text: title }), el("ul", {}, issues.map((i) => el("li", { text: i }))));
    },
    clearIssues() { issuesBox.hidden = true; issuesBox.replaceChildren(); },
  };
}
