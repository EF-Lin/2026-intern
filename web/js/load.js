// MiDAS fiber viewer: Fetching the day's files (meta.json, hourly RMS, event waveforms) and moving the cursor.
import { $, S, parseUTC } from "./state.js";
import { ensureEnvelope, envKept } from "./colors.js";
import { buildScene } from "./scene3d.js";
import { syncSettings } from "./panels.js";
import { buildWaterfallImage } from "./timeline.js";
import { stationDistances } from "./eventview.js";

export const setT = (t) => { S.t = Math.min(S.meta.seconds - 0.001, Math.max(0, t)); S.dirty = true; ensureHour(Math.floor(S.t / 3600)); };

// ---------- loading ----------
export async function bin(name, Type) { const r = await fetch(S.base + name); if (!r.ok) throw new Error(name); return new Type(await r.arrayBuffer()); }
export const loading = new Set();
export async function ensureHour(h) {
  if (h < 0 || h > 23 || S.hours[h] || loading.has("h" + h)) return;
  loading.add("h" + h);
  S.hours[h] = await bin(S.meta.rms.files[h], Uint8Array);
  S.dirty = true; status();
}
// after an event switch, while the browser is idle: load the previous / next event and compute their envelopes,
// so the ◀ / ▶ buttons land on ready data
export function prefetchNeighbours(e) {
  const idle = window.requestIdleCallback || ((f) => setTimeout(f, 50));
  for (const n of [S.events[e.i + 1], S.events[e.i - 1]]) {
    if (!n) continue;
    idle(async () => { await ensureEvent(n); if (n.data && S.evmode === "envelope") ensureEnvelope(n); });
  }
}
export async function ensureEvent(e) {
  if (e.data || loading.has(e.file)) return;
  loading.add(e.file);
  e.data = await bin(e.file, Int16Array);
  S.dirty = true; status();
}
export function status() {
  const nh = S.hours.filter(Boolean).length, ne = S.events.filter((e) => e.data).length;
  $("status").textContent = nh === 24 && ne === S.events.length ? `${S.nst} stations · all data loaded` : `loading: ${nh}/24 h, ${ne}/${S.events.length} events`;
}

export async function loadDay(day) {
  S.base = `data/${day}/`;
  const meta = await (await fetch(S.base + "meta.json")).json();
  S.overview = await bin(meta.overview.file, Uint8Array);
  S.meta = meta; S.nst = meta.stations.length; S.hours = new Array(24).fill(null); S.sel = null;
  S.dayMs = parseUTC(meta.start);
  S.k = meta.counts_to_strain_rate || 1; S.unit = meta.counts_to_strain_rate ? "ε/s" : meta.units;
  S.logK = Math.log10(S.k);
  S.range.abs = meta.rms.default_range.map((v) => +(v + S.logK).toFixed(2));
  S.range.rel = [0, 30];
  S.evPin = null; envKept.length = 0;
  S.events = meta.events.map((e, i) => ({ ...e, i, t0: (parseUTC(e.start) - S.dayMs) / 1000, origin: (parseUTC(e.time) - S.dayMs) / 1000, data: null }));
  $("badge").textContent = meta.demo ? "DEMO · synthetic data" : "";
  stationDistances();
  buildScene();
  setT(S.events.length ? Math.max(S.events[0].t0, S.events[0].origin - 20) : 0);
  syncSettings(); buildWaterfallImage(); status();
  // background: every hour from the current one outward, then events
  const h0 = Math.floor(S.t / 3600);
  for (let d = 0; d < 24; d++) for (const h of [h0 + d, h0 - d]) await ensureHour(h);
  for (const e of S.events) await ensureEvent(e);
}
