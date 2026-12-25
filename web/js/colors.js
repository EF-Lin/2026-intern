// MiDAS fiber viewer: Colormaps, RMS / envelope / signed values and the color of each station.
import { EV, NOT_LOADED, NO_DATA, S, activeEvent } from "./state.js";
import { drawColorbar } from "./panels.js";

// ---------- colormaps ----------
// matplotlib "seismic": (0,0,.3) (0,0,1) (1,1,1) (1,0,0) (.5,0,0) at 0, .25, .5, .75, 1
export const SEISMIC = [[0, 0, 0.3], [0, 0, 1], [1, 1, 1], [1, 0, 0], [0.5, 0, 0]];
// linear interpolation between 5 equally spaced color stops, x in [0,1]
function ramp(stops, x) {
  x = Math.min(1, Math.max(0, x));
  const p = x * 4, i = Math.min(3, Math.floor(p)), f = p - i, a = stops[i], b = stops[i + 1];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}
export function cmapRGB(x) { // x in [0,1]
  if (S.cmap === "gray") { const g = 1 - Math.min(1, Math.max(0, x)); return [g, g, g]; }
  return ramp(SEISMIC, x);
}
// RMS uses the upper half of seismic (white → red); gray goes white → black
export const rmsRGB = (n) => S.cmap === "gray" ? cmapRGB(n) : cmapRGB(0.5 + 0.5 * Math.min(1, Math.max(0, n)));
// signed event amplitude uses the full map, n in [-1, 1]
export const sigRGB = (n) => cmapRGB((n + 1) / 2);
// arrival times: sequential "viridis" (matplotlib), early = dark purple, late = yellow
export const VIRIDIS = [[0.267, 0.005, 0.329], [0.229, 0.322, 0.546], [0.128, 0.567, 0.551], [0.369, 0.789, 0.383], [0.993, 0.906, 0.144]];
export const seqRGB = (x) => ramp(VIRIDIS, x);

// ---------- values ----------
export const logOf = (q) => S.meta.rms.qmin + (q - 1) / 254 * (S.meta.rms.qmax - S.meta.rms.qmin) + S.logK;
// RMS of station s in the units of S.norm: log10 RMS ("abs") or dB re. the station's daily median ("rel")
export const rmsValue = (q, s) => S.norm === "abs" ? logOf(q) : 20 * (logOf(q) - S.logK - S.meta.stations[s].median);
export function rmsNorm(q, s) { // q (uint8) → [0,1] under current norm/range
  const [lo, hi] = S.range[S.norm];
  return (rmsValue(q, s) - lo) / (hi - lo);
}
// 1 s RMS byte of station s at second t: undefined = that hour is not loaded (yet), 0 = no data
export function hourQ(t, s) {
  const h = t >= 0 ? S.hours[Math.floor(t / 3600)] : null;
  return h ? h[(Math.floor(t) % 3600) * S.nst + s] : undefined;
}
// event sample k of station s in counts (or ε/s)
export const sampleAt = (e, k, s) => e.data[k * S.nst + s] * e.scale[s] / e.full * S.k;
// sample position u = (t - t0)·fs is fractional: values are linearly interpolated between the 50 Hz samples,
// so slow-motion playback moves smoothly instead of stepping every 20 ms.
export function lerpAt(arr, e, s, u) {
  const i = Math.max(0, Math.min(e.n - 1, Math.floor(u))), j = Math.min(e.n - 1, i + 1), f = Math.max(0, Math.min(1, u - i));
  return arr[i * S.nst + s] * (1 - f) + arr[j * S.nst + s] * f;
}
export function eventValue(e, s, t) { // counts (or ε/s), null if not loaded
  if (!e.data) return null;
  return lerpAt(e.data, e, s, (t - e.t0) * e.fs) * e.scale[s] / e.full * S.k;
}

// ---------- envelope (computed in the browser from the int16 waveform) ----------
// env = sqrt(centred moving mean of x² over S.smooth seconds), in counts. Computed only for the event under the
// cursor (Float32, n × n_st ≈ 40 MB for a 600 s window of 336 stations) in one O(n) pass, instead of shipping a
// second file per event. Color scale either in counts (median .. 99.9th pct of all stations) or, per station, as
// SNR in dB = 20·log10(env / its pre-event noise) over SNR_DB (top ÷ gain), so loud surface stations and
// quiet borehole stations light up alike (a linear scale is set by the strong borehole arrivals and leaves the
// surface white).
export const NOISE_S = 200, SNR_DB = [6, 26];
export const ENV_KEEP = 8, envKept = []; // envelopes of the last few events (~2 MB each at ±15 s), so switching back is free
export function keepEnvelope(e) {
  const k = envKept.indexOf(e); if (k >= 0) envKept.splice(k, 1);
  envKept.push(e);
  while (envKept.length > ENV_KEEP) envKept.shift().env = null;
}
export function ensureEnvelope(e) {
  if (!e.data) return null;
  if (e.env && e.envSmooth === S.smooth) { keepEnvelope(e); return e.env; }
  const n = e.n, ns = S.nst, w = Math.max(1, Math.round(S.smooth * e.fs)), h = Math.floor(w / 2);
  const env = new Float32Array(n * ns), sq = new Float64Array(n + 1);
  for (let s = 0; s < ns; s++) {
    const c = e.scale[s] / e.full;
    if (!c) continue;
    for (let i = 0; i < n; i++) { const x = e.data[i * ns + s] * c; sq[i + 1] = sq[i] + x * x; }
    for (let i = 0; i < n; i++) {
      const a = Math.max(0, Math.min(n - w, i - h)), b = a + w;
      env[i * ns + s] = Math.sqrt(Math.max(0, (sq[b] - sq[a]) / w));
    }
  }
  // statistics from every 7th / 31st sample (enough for percentiles, keeps this fast).
  // noise[s] = median envelope of station s before the origin (at most the first NOISE_S seconds of the window).
  const noise = new Float64Array(ns), nNoise = Math.max(1, Math.min(n, Math.round(Math.min(NOISE_S, e.origin - e.t0) * e.fs)));
  for (let s = 0; s < ns; s++) {
    if (!e.scale[s]) continue;
    const v = []; for (let i = 0; i < nNoise; i += 7) v.push(env[i * ns + s]);
    v.sort((a, b) => a - b); noise[s] = v[v.length >> 1] || 1;
  }
  const all = [];
  for (let i = 0; i < n; i += 31) for (let s = 0; s < ns; s++) if (e.scale[s]) all.push(env[i * ns + s]);
  all.sort((a, b) => a - b);
  const pct = (p) => all[Math.min(all.length - 1, Math.floor(p / 100 * all.length))];
  Object.assign(e, { env, noise, envSmooth: S.smooth, envCounts: [pct(50), pct(99.9)] });
  keepEnvelope(e);
  setTimeout(drawColorbar);
  return env;
}
export const envValue = (e, s, t) => lerpAt(e.env, e, s, (t - e.t0) * e.fs) * S.k; // counts (or ε/s)
export function envLoHi(e) { // color range in the units of S.envscale (counts / ε/s, or dB re. station noise)
  if (S.envscale === "snr") return [SNR_DB[0], SNR_DB[0] + (SNR_DB[1] - SNR_DB[0]) / S.gain];
  const [lo, top] = e.envCounts;
  return [lo * S.k, Math.max(lo * 1.5, top / S.gain) * S.k];
}
export function envNorm(e, s, t) { // [0,1] over the color range, with an optional fading trail (peak hold over S.trail s)
  const [lo, hi] = envLoHi(e), snr = S.envscale === "snr", div = e.noise[s] * S.k;
  const n = (v) => ((snr ? 20 * Math.log10(Math.max(1e-9, v / div)) : v) - lo) / (hi - lo);
  let best = n(envValue(e, s, t));
  if (S.trail > 0) {
    const dt = 1 / e.fs;
    for (let a = dt; a < S.trail; a += dt) best = Math.max(best, n(envValue(e, s, t - a)) * (1 - a / S.trail));
  }
  return Math.max(0, Math.min(1, best));
}
// ---------- arrival times (events[k].arrivals, written by midas/web/arrivals.py) ----------
export const arrivalsOn = (e) => S.arrivals && e && e.arrivals;
// only the picks the plane-wave fit used are shown: stations outside fit_stations / vertical_stations and
// trimmed outliers get null. rel = ms after the earliest used pick, first = that pick (s after the window start)
export function arrivalUsed(e) {
  if (e._arrUsed) return e._arrUsed;
  const a = e.arrivals, out = new Set(a.outlier || []), fit = a.fit_stations ? new Set([...a.fit_stations, ...(a.vertical_stations || [])]) : null;
  const raw = a.rel_ms.map((v, i) => (v === null || out.has(i) || (fit && !fit.has(i)) ? null : v));
  const vs = raw.filter((v) => v !== null), mn = vs.length ? Math.min(...vs) : 0;
  return (e._arrUsed = { rel: raw.map((v) => (v === null ? null : v - mn)), first: a.first + mn / 1000, max: Math.max(1, ...vs.map((v) => v - mn)) });
}
export const arrivalMax = (e) => arrivalUsed(e).max; // colour range: latest used pick
export function stationRGB(s, t, e = activeEvent(t)) { // e: the event at t, passed in when coloring every station
  const st = S.meta.stations[s];
  if (!st.has_data) return NO_DATA;
  if (e && e.data && arrivalsOn(e)) { const u = arrivalUsed(e), v = u.rel[s]; return v === null ? NO_DATA : seqRGB(v / u.max); }
  if (e && e.data && S.evmode === "envelope" && ensureEnvelope(e)) return rmsRGB(envNorm(e, s, t));
  if (e && e.data) return sigRGB(Math.max(-1, Math.min(1, eventValue(e, s, t) / (signedClip(e, s) * S.k / S.gain))));
  const q = hourQ(t, s);
  if (q === undefined) return NOT_LOADED;
  return q ? rmsRGB(rmsNorm(q, s)) : NO_DATA;
}


// "per section" signed scale: like the all-station scale (99th pct of |amplitude| over the window after the origin, `clip_window`), but computed
// separately for each fiber section / leg, so quiet sections (the holes) use their own scale. Precomputed in meta.json
// (events[k].section_clip); older exports without it are computed here once per event.
export function sectionClip(e, s) {
  if (!e._secClip && e.section_clip) e._secClip = e.section_clip;
  if (!e._secClip) {
    const cw = e.clip_window || [0, (e.n / e.fs) - (e.origin - e.t0)];
    const i0 = Math.max(0, Math.round((e.origin - e.t0 + cw[0]) * e.fs)), i1 = Math.min(e.n, Math.round((e.origin - e.t0 + cw[1]) * e.fs));
    const groups = {};
    S.meta.stations.forEach((st, j) => { if (st.has_data && e.scale[j]) (groups[st.section] ||= []).push(j); });
    e._secClip = {};
    for (const [name, idx] of Object.entries(groups)) {
      const v = new Float32Array((i1 - i0) * idx.length);
      let p = 0;
      for (let i = i0; i < i1; i++) for (const j of idx) v[p++] = Math.abs(e.data[i * S.nst + j] * e.scale[j] / e.full);
      v.sort();
      e._secClip[name] = v[Math.min(v.length - 1, Math.floor(0.99 * v.length))] || e.vmax;
    }
  }
  return e._secClip[S.meta.stations[s].section] || e.vmax;
}
// signed scale used by the signed colors (3D stations and the event waterfall): one setting for both
export const signedClip = (e, s) => (EV.norm === "section" ? sectionClip(e, s) : e.vmax);
