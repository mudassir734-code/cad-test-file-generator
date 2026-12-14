// Application bootstrap: wires components to the store and the API.

import { api, ApiError } from "./api.js";
import { mountHistory } from "./components/historyTable.js";
import { mountBendEditor } from "./components/bendEditor.js";
import { mountHoleEditor } from "./components/holeEditor.js";
import { mountMetrics } from "./components/metricsPanel.js";
import { mountPlateForm } from "./components/plateForm.js";
import { mountPreview } from "./components/previewCanvas.js";
import { mountToasts } from "./components/toast.js";
import { createStore, toRequest } from "./store.js";
import { debounce, saveBlob } from "./utils.js";

const $ = (selector) => document.querySelector(selector);

const store = createStore();
const toast = mountToasts($("#toasts"));

const form = mountPlateForm({
  form: $("#plate-form"),
  materialSelect: $("#material-select"),
  formatSelect: $("#format-select"),
  formatHint: $("#format-hint"),
  thicknessDisplay: $("#thickness-display"),
  store,
  onMaterial: (m) => { $("#material-chip").textContent = `${m.label} · ${m.grade} · ${m.density_lb_per_in3} lb/in³`; },
});
// Size of the blank holes are placed on: typed in for a flat plate, unfolded by the server for a bent part.
let flatBlank = null;
const blankSize = () => {
  const s = store.get();
  return s.bending.enabled && flatBlank ? flatBlank : { length: s.length, width: s.width };
};
const holes = mountHoleEditor({
  root: $("#hole-list").closest(".section"),
  list: $("#hole-list"),
  counter: $("#hole-count"),
  store,
  blankSize,
});
const bends = mountBendEditor({
  form: $("#plate-form"),
  typeSwitch: $("#part-type"),
  section: $("#bend-section"),
  list: $("#bend-list"),
  counter: $("#bend-count"),
  summary: $("#bend-summary"),
  widthLabel: $("#width-label"),
  store,
  onTypeChange: () => { form.fillFromState(); holes.render(); },
});
const preview = mountPreview({
  stage: $("#preview-stage"),
  svgRoot: $("#preview-svg"),
  empty: $("#preview-empty"),
  tabs: [...document.querySelectorAll("[data-view]")],
});
const metrics = mountMetrics({
  root: $("#metrics"),
  productionRoot: $("#production"),
  productionPcs: $("#production-pcs"),
  issuesBox: $("#issues"),
});
const history = mountHistory({
  body: $("#history-body"),
  counter: $("#history-count"),
  refreshButton: $("#history-refresh"),
  toast,
});

// ── Live preview ────────────────────────────────────────────────
let previewSeq = 0;

async function refreshPreview() {
  const seq = ++previewSeq;
  const state = store.get();
  try {
    const result = await api.preview(toRequest(state));
    if (seq !== previewSeq) return; // a newer request superseded this one
    metrics.clearIssues();
    flatBlank = { length: result.metrics.length, width: result.metrics.width };
    bends.showSummary(result.geometry.formed);
    metrics.show(result.metrics, result.production, state.engraving.enabled ? state.engraving.text.trim() : "");
    preview.show(result.geometry, result.nest);
  } catch (error) {
    if (seq !== previewSeq) return;
    metrics.markStale();
    preview.clear();
    metrics.showIssues(error.message, error instanceof ApiError ? error.issues : [String(error)]);
  }
}

const schedulePreview = debounce(refreshPreview, 220);
store.subscribe(() => {
  metrics.markStale();
  schedulePreview();
});

// ── Generate ───────────────────────────────────────────────────
const generateButton = $("#generate-btn");

generateButton.addEventListener("click", async () => {
  generateButton.disabled = true;
  generateButton.classList.add("is-loading");
  try {
    const file = await api.generate(toRequest(store.get()));
    saveBlob(file);
    toast.success(`Downloaded ${file.filename}`);
    history.load();
  } catch (error) {
    const issues = error instanceof ApiError ? error.issues : [];
    if (issues.length) metrics.showIssues(error.message, issues);
    toast.error(`Generation failed: ${error.message}`);
  } finally {
    generateButton.disabled = false;
    generateButton.classList.remove("is-loading");
  }
});

// ── Startup ────────────────────────────────────────────────────
async function init() {
  const status = $("#api-status");
  try {
    const [health, materials, formats] = await Promise.all([api.health(), api.materials(), api.formats()]);
    status.classList.add("is-ok");
    status.lastChild.textContent = `API v${health.version}`;
    form.setMaterials(materials);
    form.setFormats(formats);
  } catch (error) {
    status.classList.add("is-down");
    toast.error(`API unavailable: ${error.message}`);
    return;
  }
  form.fillFromState();
  holes.render();
  bends.render();
  refreshPreview();
  history.load();
}

init();
