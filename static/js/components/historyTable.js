// Generation history loaded from the database.

import { api } from "../api.js";
import { el, fmt, saveBlob } from "../utils.js";

const dateFmt = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function mountHistory({ body, counter, refreshButton, toast }) {
  async function load() {
    try {
      const jobs = await api.jobs();
      counter.textContent = jobs.length ? `${jobs.length}` : "";
      body.replaceChildren(...(jobs.length ? jobs.map(row) : [emptyRow()]));
    } catch (error) {
      toast.error(`Could not load history: ${error.message}`);
    }
  }

  function emptyRow() {
    return el("tr", {}, el("td", { class: "empty", colspan: 10, text: "No packages generated yet." }));
  }

  function row(job) {
    const m = job.metrics;
    return el("tr", {}, [
      el("td", {}, el("strong", { text: job.part_number })),
      el("td", { class: "num", text: job.quantity }),
      el("td", {}, el("span", { class: "badge", text: job.format })),
      el("td", { text: `${fmt(m.length)} × ${fmt(m.width)} × ${fmt(m.thickness)}` }),
      el("td", { class: "num", text: fmt(m.weight_lb) }),
      el("td", { class: "num", text: fmt(m.cut_length) }),
      el("td", { class: "num", text: m.pierces }),
      el("td", { class: "num", text: m.holes }),
      el("td", { text: dateFmt.format(new Date(job.created_at)) }),
      el("td", { class: "actions" }, [
        el("button", { type: "button", class: "btn btn--ghost btn--sm", text: "Download", onClick: () => download(job) }),
        " ",
        el("button", { type: "button", class: "btn btn--icon", title: "Delete", text: "✕", onClick: () => remove(job) }),
      ]),
    ]);
  }

  async function download(job) {
    try {
      saveBlob(await api.downloadJob(job.id));
    } catch (error) {
      toast.error(error.message);
    }
  }

  async function remove(job) {
    if (!confirm(`Delete ${job.archive_name} from history?`)) return;
    try {
      await api.deleteJob(job.id);
      toast.info(`Deleted ${job.archive_name}`);
      load();
    } catch (error) {
      toast.error(error.message);
    }
  }

  refreshButton.addEventListener("click", load);
  return { load };
}
