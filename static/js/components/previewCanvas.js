// SVG preview: dimensioned 2D top view and a shaded isometric 3D view.

import { fmt, svg } from "../utils.js";

const PAD = 56;
const COS30 = Math.cos(Math.PI / 6);
const SIN30 = 0.5;

const toPath = (pts, close = true) =>
  pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join("") + (close ? "Z" : "");

const circlePoints = ({ cx, cy, r }, n = 48) =>
  Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  });

function fit(points, width, height) {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const scale = Math.min((width - 2 * PAD) / (maxX - minX || 1), (height - 2 * PAD) / (maxY - minY || 1));
  const offX = (width - (maxX - minX) * scale) / 2 - minX * scale;
  const offY = (height - (maxY - minY) * scale) / 2 - minY * scale;
  return { scale, map: ([x, y]) => [offX + x * scale, offY + y * scale] };
}

function drawTop(root, g, width, height) {
  const { min_x, min_y, max_x, max_y } = g.bounds;
  // Flip Y so +Y points up like the CAD model.
  const flip = ([x, y]) => [x, -y];
  const t = fit(g.outline.map(flip), width, height);
  const P = (pt) => t.map(flip(pt));

  const holes = g.holes.map((h) => ({ ...h, c: P([h.cx, h.cy]), rs: h.r * t.scale }));
  const cutouts = (g.cutouts || []).map((c) => toPath(c.map(P))).join("");
  const plate = toPath(g.outline.map(P)) + cutouts
    + holes.map((h) => toPath(circlePoints({ cx: h.c[0], cy: h.c[1], r: h.rs }))).join("");
  root.append(svg("path", { d: plate, class: "plate", "fill-rule": "evenodd" }));
  (g.bend_lines || []).forEach(([a, b], i) => {
    const [x1, y1] = P(a);
    const [x2, y2] = P(b);
    root.append(
      svg("line", { x1, y1, x2, y2, class: "bend" }),
      svg("text", { x: x2, y: Math.min(y1, y2) - 6, class: "bend-label", "text-anchor": "middle" }, `B${i + 1}`),
    );
  });

  holes.forEach((h, i) => {
    const [cx, cy] = h.c;
    const ext = h.rs + 6;
    root.append(
      svg("line", { x1: cx - ext, y1: cy, x2: cx + ext, y2: cy, class: "centerline" }),
      svg("line", { x1: cx, y1: cy - ext, x2: cx, y2: cy + ext, class: "centerline" }),
      svg("text", { x: cx - h.rs * 0.72 - 2, y: cy - h.rs * 0.72 - 2, class: "hole-label", "text-anchor": "end" }, `H${i + 1}`),
    );
  });
  g.engraving.forEach((stroke) => root.append(svg("path", { d: toPath(stroke.map(P), false), class: "engrave" })));

  // Overall dimensions
  const [x1, y1] = P([min_x, min_y]);
  const [x2, y2] = P([max_x, max_y]);
  const dimY = y1 + 26;
  const dimX = x1 - 26;
  root.append(
    svg("line", { x1, y1: y1 + 4, x2: x1, y2: dimY + 4, class: "dim" }),
    svg("line", { x1: x2, y1: y1 + 4, x2, y2: dimY + 4, class: "dim" }),
    svg("line", { x1, y1: dimY, x2, y2: dimY, class: "dim", "marker-start": "url(#arrow)", "marker-end": "url(#arrow)" }),
    svg("text", { x: (x1 + x2) / 2, y: dimY - 6, class: "dim-text", "text-anchor": "middle" }, fmt(max_x - min_x)),
    svg("line", { x1: x1 - 4, y1, x2: dimX - 4, y2: y1, class: "dim" }),
    svg("line", { x1: x1 - 4, y1: y2, x2: dimX - 4, y2, class: "dim" }),
    svg("line", { x1: dimX, y1, x2: dimX, y2, class: "dim", "marker-start": "url(#arrow)", "marker-end": "url(#arrow)" }),
    svg("text", {
      x: dimX - 6, y: (y1 + y2) / 2, class: "dim-text", "text-anchor": "middle",
      transform: `rotate(-90 ${dimX - 6} ${(y1 + y2) / 2})`,
    }, fmt(max_y - min_y)),
  );
}

function drawIso(root, g, width, height) {
  if (g.formed) return drawFormedIso(root, g.formed, width, height);
  const iso = (z) => ([x, y]) => [(x - y) * COS30, -((x + y) * SIN30 + z)];
  const T = g.thickness;
  const allPts = [...g.outline.map(iso(0)), ...g.outline.map(iso(T))];
  const t = fit(allPts, width, height);
  const face = (z) => {
    const P = (pt) => t.map(iso(z)(pt));
    return toPath(g.outline.map(P)) + (g.cutouts || []).map((c) => toPath(c.map(P))).join("")
      + g.holes.map((h) => toPath(circlePoints(h).map(P))).join("");
  };
  root.append(
    svg("path", { d: face(0), class: "iso-bottom", "fill-rule": "evenodd" }),
    svg("path", { d: face(T), class: "iso-top", "fill-rule": "evenodd" }),
  );
  const P = (pt) => t.map(iso(T)(pt));
  g.engraving.forEach((stroke) => root.append(svg("path", { d: toPath(stroke.map(P), false), class: "engrave" })));
}

// Bent part: the cross-section (x, z) extruded along y, drawn back-to-front (painter's algorithm).
// The viewer sits towards (-x, -y, +z), so a face is visible when its normal points that way.
const VIEW = [-1, -1, 1];
const facing = (n) => n[0] * VIEW[0] + n[1] * VIEW[1] + n[2] * VIEW[2] > 1e-6;
const depthOf = (pts) => pts.reduce((sum, p) => sum + p[0] * VIEW[0] + p[1] * VIEW[1] + p[2] * VIEW[2], 0) / pts.length;

function drawFormedIso(root, f, width, height) {
  const project = ([x, y, z]) => [(x - y) * COS30, -((x + y) * SIN30 + z)];
  const W = f.width;
  const sec = f.section;
  const signedArea = sec.reduce((s, [x, z], i) => {
    const [nx, nz] = sec[(i + 1) % sec.length];
    return s + x * nz - nx * z;
  }, 0);
  const orient = signedArea > 0 ? 1 : -1; // outward normal of edge (dx, dz) is orient · (dz, -dx)

  const facets = new Set(f.bend_edges || []);
  const faces = sec.map(([x1, z1], i) => {
    const [x2, z2] = sec[(i + 1) % sec.length];
    const len = Math.hypot(x2 - x1, z2 - z1) || 1;
    const normal = [(orient * (z2 - z1)) / len, 0, (-orient * (x2 - x1)) / len];
    const pts = [[x1, 0, z1], [x2, 0, z2], [x2, W, z2], [x1, W, z1]];
    return { pts, normal, edge: [[x1, z1], [x2, z2]], depth: depthOf(pts), items: [], facet: facets.has(i) };
  }).filter((face) => facing(face.normal));

  // Holes and engraving ride on the visible face they belong to, so occlusion stays right.
  const attach = (points, normal, item) => {
    const [cx, cz] = [points.reduce((s, p) => s + p[0], 0) / points.length, points.reduce((s, p) => s + p[2], 0) / points.length];
    let best = null;
    let bestDist = Infinity;
    for (const face of faces) {
      if (face.normal[0] * normal[0] + face.normal[2] * normal[2] < 0.99) continue;
      const d = distanceToSegment([cx, cz], face.edge);
      if (d < bestDist) { best = face; bestDist = d; }
    }
    best?.items.push(item);
  };
  f.holes.forEach((h) => {
    const back = h.normal.map((v) => -v);
    if (facing(h.normal)) attach(h.top, h.normal, { kind: "hole", pts: h.top });
    else if (facing(back)) attach(h.bottom, back, { kind: "hole", pts: h.bottom });
  });
  f.engraving.forEach((s) => { if (facing(s.normal)) attach(s.points, s.normal, { kind: "engrave", pts: s.points }); });

  const front = sec.map(([x, z]) => [x, 0, z]); // the y = 0 end face is always towards the viewer
  const t = fit([...faces.flatMap((face) => face.pts), ...front].map(project), width, height);
  const P = (p) => t.map(project(p));

  faces.sort((a, b) => a.depth - b.depth).forEach((face) => {
    const shade = face.normal[2] > 0.7 ? "iso-top" : "iso-bottom";
    root.append(svg("path", { d: toPath(face.pts.map(P)), class: face.facet ? `${shade} iso-facet` : shade }));
    face.items.forEach((item) => {
      root.append(item.kind === "hole"
        ? svg("path", { d: toPath(item.pts.map(P)), class: "iso-hole" })
        : svg("path", { d: toPath(item.pts.map(P), false), class: "engrave" }));
    });
  });
  root.append(svg("path", { d: toPath(front.map(P)), class: "iso-bottom" }));
}

function distanceToSegment([px, pz], [[ax, az], [bx, bz]]) {
  const dx = bx - ax;
  const dz = bz - az;
  const k = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(px - (ax + k * dx), pz - (az + k * dz));
}

function drawNest(root, g, nest, width, height) {
  const { length, width: sheetW } = nest.sheet;
  const flip = ([x, y]) => [x, -y];
  const t = fit([[0, 0], [length, -sheetW]], width, height);
  const P = (pt) => t.map(flip(pt));
  const { min_x, min_y, max_x, max_y } = g.bounds;
  const partH = max_y - min_y;
  // Part coordinates -> sheet coordinates (0° or 90° counter-clockwise).
  const place = (pl) => ([x, y]) => {
    const px = x - min_x;
    const py = y - min_y;
    return pl.rotated ? [pl.x + (partH - py), pl.y + px] : [pl.x + px, pl.y + py];
  };

  const [sx0, sy0] = P([0, 0]);
  const [sx1, sy1] = P([length, sheetW]);
  root.append(svg("rect", { x: sx0, y: sy1, width: sx1 - sx0, height: sy0 - sy1, class: "sheet" }));

  nest.placements.forEach((pl, i) => {
    const to = place(pl);
    const holes = g.holes.map((h) => toPath(circlePoints(h, 24).map((pt) => P(to(pt))))).join("")
      + (g.cutouts || []).map((c) => toPath(c.map((pt) => P(to(pt))))).join("");
    root.append(svg("path", { d: toPath(g.outline.map((pt) => P(to(pt)))) + holes, class: "plate", "fill-rule": "evenodd" }));
    const w = pl.rotated ? partH : max_x - min_x;
    const h = pl.rotated ? max_x - min_x : partH;
    const [lx, ly] = P([pl.x + w / 2, pl.y + h / 2]);
    root.append(svg("text", { x: lx, y: ly + 4, class: "nest-label", "text-anchor": "middle" }, String(i + 1)));
  });

  root.append(
    svg("text", { x: (sx0 + sx1) / 2, y: sy0 + 20, class: "dim-text", "text-anchor": "middle" },
      `${fmt(length)} × ${fmt(sheetW)} in sheet  ·  ${nest.parts_per_sheet} per sheet  ·  ${nest.sheets_needed} sheet(s)`),
  );
}

export function mountPreview({ stage, svgRoot, empty, tabs }) {
  let geometry = null;
  let nest = null;
  let view = "2d";

  function render() {
    const { width, height } = stage.getBoundingClientRect();
    svgRoot.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const defs = svg("defs");
    const marker = svg("marker", {
      id: "arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 8, markerHeight: 8, orient: "auto-start-reverse",
    });
    marker.append(svg("path", { d: "M0 1L10 5L0 9z", fill: "#64748b" }));
    defs.append(marker);
    svgRoot.replaceChildren(defs);
    empty.hidden = !!geometry;
    if (!geometry || width < 50) return;
    if (view === "nest") drawNest(svgRoot, geometry, nest, width, height);
    else (view === "2d" ? drawTop : drawIso)(svgRoot, geometry, width, height);
  }

  tabs.forEach((tab) =>
    tab.addEventListener("click", () => {
      view = tab.dataset.view;
      tabs.forEach((t) => t.classList.toggle("is-active", t === tab));
      render();
    }),
  );
  new ResizeObserver(render).observe(stage);

  return {
    show(nextGeometry, nextNest) { geometry = nextGeometry; nest = nextNest; render(); },
    clear() { geometry = null; nest = null; render(); },
  };
}
