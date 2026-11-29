// MiDAS fiber viewer: Shared state, DOM helper, time formatting and which event the cursor is in.
export const $ = (id) => document.getElementById(id);
export const TZ_H = 8; // display time zone UTC+8
export const NO_DATA = [0.78, 0.78, 0.78];
export const NOT_LOADED = [0.93, 0.93, 0.93];
export const MARGIN_L = 120, MARGIN_R = 8; // shared x layout of timeline + waterfall
// plot area of a timeline / waterfall canvas of device width W: left edge and width, in device px
export const plotX0 = () => MARGIN_L * devicePixelRatio;
export const plotW = (W) => W - (MARGIN_L + MARGIN_R) * devicePixelRatio;
export const MAIN_COLOR = "#e07000"; // orange: the main shock (events with a label); red / blue belong to the data, red to the cursor

// ---------- state ----------
export const S = {
  meta: null, base: "", nst: 0, hours: [], overview: null, events: [],
  t: 0, playing: false, speed: 10, sel: null, dirty: true,
  norm: "rel", cmap: "seismic", gain: 1, exag: 2, arrivals: false,
  range: { abs: [0, 1], rel: [0, 30] }, k: 1, unit: "counts", logK: 0,
  evmode: "envelope", envscale: "snr", smooth: 0.1, trail: 0.2,
  dayMs: 0, // UTC ms of the day's start
  evPin: null, // the event reached with ◀ / ▶ stays shown while the cursor is inside its window
};

// ---------- time ----------
export const parseUTC = (s) => Date.parse(/Z$/.test(s) ? s : s + "Z");
export const pad2 = (n) => String(n).padStart(2, "0");
export function fmt(t, tz = TZ_H, date = true) {
  const d = new Date(S.dayMs + t * 1000 + tz * 3600e3);
  const hms = `${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}:${pad2(d.getUTCSeconds())}`;
  return date ? `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())} ${hms}` : hms;
}

export const inWindow = (e, t) => t >= e.t0 && t < e.t0 + e.n / e.fs;
export function activeEvent(t) { // windows can overlap (events < 2·half apart): otherwise take the one whose origin is nearest
  if (S.evPin && inWindow(S.evPin, t)) return S.evPin;
  S.evPin = null;
  let best = null;
  for (const e of S.events) if (inWindow(e, t) && (!best || Math.abs(t - e.origin) < Math.abs(t - best.origin))) best = e;
  return best;
}
// short section name for labels: "Surface B (forth)" → "Surface B fwd", "Hole B (down)" → "Hole B down"
export const sectionShort = (n) => n.replace("(forth)", "fwd").replace("(back)", "back").replace(/[()]/g, "");
export const hasSel = () => S.sel !== null && S.sel !== undefined;
export function modeIsEvent() { const e = activeEvent(S.t); return e && e.data ? e : null; }

// event zoom waterfall settings (eventview.js); norm = signed scale, also used by the 3D colors (colors.js)
export const EV = { span: 3, rows: "sections", norm: "all", L: null, Lkey: "", anchor: null, dragEv: false, hide: new Set() }; // hide: section names unticked
