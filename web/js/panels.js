// MiDAS fiber viewer: Side panels: colorbar + its caption, arrival-fit text, station text and waveform, settings state.
import { $, EV, S, activeEvent, fmt, hasSel, modeIsEvent } from "./state.js";
import { NOISE_S, SNR_DB, arrivalMax, arrivalUsed, arrivalsOn, envLoHi, envValue, eventValue, hourQ, rmsRGB, rmsValue, sampleAt, sectionClip, seqRGB, sigRGB } from "./colors.js";
import { buildWaterfallImage } from "./timeline.js";

export const stationText = (i) => {
  const s = S.meta.stations[i];
  return `#${i} ${s.section}\nch ${s.ch0}–${s.ch1}  ${s.depth > 0 ? `depth ${s.depth.toFixed(0)} m` : "surface"}${s.approx ? "  (route approx.)" : ""}${s.has_data ? "" : "\nno data"}`;
};

export function valueText(i, t) {
  const s = S.meta.stations[i];
  if (!s.has_data) return "";
  const e = activeEvent(t);
  if (e && e.data) {
    let txt = `amplitude ${eventValue(e, i, t).toFixed(1)} ${S.unit}`;
    if (e.env && S.evmode === "envelope") txt += `\nenvelope ${envValue(e, i, t).toFixed(1)} ${S.unit} (SNR ${(20 * Math.log10(envValue(e, i, t) / (e.noise[i] * S.k))).toFixed(1)} dB)`;
    if (e.arrivals) {
      const v = arrivalUsed(e).rel[i]; // only picks used by the fit
      if (v !== null) txt += `\narrival +${v.toFixed(1)} ms`;
    }
    return txt;
  }
  const q = hourQ(t, i);
  if (!q) return "";
  return S.norm === "abs" ? `log10 RMS ${rmsValue(q, i).toFixed(2)} (${S.unit})` : `${rmsValue(q, i).toFixed(1)} dB re. daily median`;
}

// ---------- colorbar & labels ----------
export function drawColorbar() {
  const cv = $("colorbar"), g = cv.getContext("2d"), w = cv.width, e = modeIsEvent();
  const arr = arrivalsOn(e);
  for (let x = 0; x < w; x++) {
    const n = x / (w - 1), c = arr ? seqRGB(n) : e && S.evmode !== "envelope" ? sigRGB(n * 2 - 1) : rmsRGB(n);
    g.fillStyle = `rgb(${c.map((v) => Math.round(v * 255))})`; g.fillRect(x, 0, 1, cv.height);
  }
  const band = S.meta ? `${S.meta.filter.frequency[0]}–${S.meta.filter.frequency[1]} Hz bandpass` : "";
  syncControls(e);
  renderArrivals($("arr-text"), e);
  if (arr) {
    const mx = arrivalMax(e);
    $("cb-lo").textContent = "0"; $("cb-mid").textContent = (mx / 2).toFixed(0); $("cb-hi").textContent = mx.toFixed(0);
    $("cb-title").textContent = `Arrival time relative to first pick (ms), E${e.i + 1}. Only the picks used by the plane-wave fit are shown; gray = not used / no pick / no data. First pick ${fmt(e.t0 + arrivalUsed(e).first)} (UTC+8).`;
    $("mode-line").textContent = `MODE: event E${e.i + 1} arrival times`;
  } else if (e && S.evmode === "envelope" && e.env) {
    const [lo, hi] = envLoHi(e), snr = S.envscale === "snr";
    const f = (v) => snr ? v.toFixed(1) : v.toPrecision(3);
    $("cb-lo").textContent = f(lo); $("cb-mid").textContent = f((lo + hi) / 2); $("cb-hi").textContent = f(hi);
    const env = [`envelope: sqrt of the centred moving mean of x² over ${S.smooth} s, linear between ${e.fs} Hz samples`, [`filter: ${band}`]];
    const trail = S.trail ? [[`trail: peak of the last ${S.trail} s, fading linearly to 0`]] : [];
    renderList($("cb-title"), snr ? "Envelope SNR (dB)" : `Envelope of filtered amplitude (${S.unit})`, snr
      ? [[`SNR = 20·log10(envelope / station noise)`], env, [`station noise: median envelope from the window start to the origin (${Math.min(NOISE_S, e.origin - e.t0).toFixed(0)} s)`],
         [`envelope scale (SNR): ${SNR_DB[0]}–${SNR_DB[1]} dB, top ÷ gain ${S.gain}`], ...trail]
      : [env, [`envelope scale (counts): median envelope of this event window to its 99.9th percentile ÷ gain ${S.gain}`], ...trail]);
    $("mode-line").textContent = `MODE: event envelope E${e.i + 1}`;
  } else if (e) {
    const v = e.vmax * S.k / S.gain, win = e.clip_window ? `${e.clip_window[0]} to +${e.clip_window[1]} s after the origin` : "the whole window";
    if (EV.norm === "section") {
      $("cb-lo").textContent = "−scale"; $("cb-mid").textContent = "0"; $("cb-hi").textContent = "+scale";
      sectionClip(e, 0); // fills e._secClip
      const fmtC = (c) => `${(c * S.k / S.gain).toPrecision(3)} ${S.unit}`;
      renderList($("cb-title"), `Filtered amplitude, ${band}, ${e.fs} Hz samples, per section`, [
        [`signed scale (per section) = each fiber section's own 99th pct of |amplitude| from ${win}, ÷ gain ${S.gain}`, Object.entries(e._secClip).map(([n, c]) => `${n}: ${fmtC(c)}`)],
        [`colors compare amplitudes only within a section`],
      ]);
    } else {
      $("cb-lo").textContent = (-v).toPrecision(3); $("cb-mid").textContent = "0"; $("cb-hi").textContent = v.toPrecision(3);
      $("cb-title").textContent = `Filtered amplitude (${S.unit}), ${band}, ${e.fs} Hz samples. Signed scale (all stations) = 99th pct of |amplitude| of all stations from ${win}, ÷ gain ${S.gain}`;
    }
    $("mode-line").textContent = `MODE: event waveform E${e.i + 1}`;
  } else {
    const [lo, hi] = S.range[S.norm];
    $("cb-lo").textContent = lo; $("cb-mid").textContent = ((lo + hi) / 2).toFixed(1); $("cb-hi").textContent = hi;
    $("cb-title").textContent = S.norm === "abs"
      ? `log10 RMS amplitude (${S.unit}), ${band}, 1 s window`
      : `RMS / station daily median (dB), ${band}, 1 s window`;
    $("mode-line").textContent = "MODE: 1 s RMS";
  }
}

export const angDiff = (a, b) => ((a - b + 540) % 360) - 180;
// plane-wave fit summary as a heading + bullet list (sub-bullets for the ± breakdown)
export function arrivalList(e) {
  const a = e.arrivals, title = `E${e.i + 1} plane-wave fit to first-arrival picks`;
  if (a.baz === undefined) return { title, items: [[`not enough picks (${a.n_picked})`]] };
  const items = [
    [`wave comes FROM: ${a.baz.toFixed(0)}° ± ${a.baz_err.toFixed(0)}° (clockwise from N)`,
      [`from picks: ±${a.baz_err_pick.toFixed(0)}°`, `from ±${a.pos_sigma} m ${a.fit_stations ? "surveyed-point" : "channel"} positions: ±${a.baz_err_position.toFixed(0)}°`]],
    [`apparent velocity: ${a.v_app.toFixed(0)} ± ${a.v_app_err.toFixed(0)} m/s`],
  ];
  const v = a.vertical;
  if (v && v.applied) items.push([`vertical (two steps): q ${v.q.toFixed(3)} ± ${v.q_err.toFixed(3)} s/km from ${v.n_used} / ${v.n_picked} hole picks`,
    [`direction and apparent velocity: surveyed anchors after removing q·depth`]]);
  else if (v) items.push([`vertical: hole q ${v.q.toFixed(3)} s/km is not up-going, so surface anchors only (no incidence)`]);
  else if (a.vertical === null) items.push([`vertical: too few hole picks, so surface anchors only (no incidence)`]);
  if (a.incidence !== undefined && a.incidence !== null) items.push([`incidence: ${a.incidence.toFixed(0)}° from vertical`]);
  items.push([`fit residual: ${a.residual_ms.toFixed(1)} ms rms`]);
  items.push([a.fit_stations
    ? `picks used for direction: ${a.n_used} / ${a.n_fit_picked} at surveyed channels (${a.fit_stations.length} stations, shown large; ${a.n_picked} picked in all)`
    : `picks used: ${a.n_used} / ${a.n_picked}`]);
  if (a.fs) items.push([`picked on ${a.fs} Hz samples`]);
  items.push([`note: the fiber is mostly a NNW–SSE line, so directions across it are weakly resolved`]);
  if (e.source) items.push([`DEMO truth: ${e.source.azimuth.toFixed(0)}° (error ${angDiff(a.baz, e.source.azimuth).toFixed(1)}°)`]);
  return { title, items };
}
// heading + bullet list; items = [[text, [sub-bullet, …]?], …]
export function renderList(el, title, items) {
  const ul = (rows) => {
    const u = document.createElement("ul");
    for (const [text, sub] of rows) {
      const li = document.createElement("li"); li.textContent = text;
      if (sub) li.append(ul(sub.map((t) => [t])));
      u.append(li);
    }
    return u;
  };
  const h = document.createElement("div"); h.textContent = title;
  el.replaceChildren(h, ul(items));
}
export function renderArrivals(el, e) {
  if (!e || !e.arrivals) { el.replaceChildren(); return; }
  const { title, items } = arrivalList(e);
  renderList(el, title, items);
}

// ---------- station waveform panel (±30 s) ----------
export function drawWave() {
  const cv = $("wave"), g = cv.getContext("2d"), W = cv.width, H = cv.height, dpr = devicePixelRatio;
  g.clearRect(0, 0, W, H);
  const i = S.sel;
  if (!hasSel()) { $("station").textContent = "click a station on the fiber"; $("wave-title").textContent = ""; return; }
  $("station").textContent = stationText(i) + "\n" + valueText(i, S.t);
  if (!S.meta.stations[i].has_data) { $("wave-title").textContent = ""; return; }
  const e = modeIsEvent(), xs = [], ys = [];
  if (e) {
    const a = Math.max(0, Math.floor((S.t - 30 - e.t0) * e.fs)), b = Math.min(e.n, Math.ceil((S.t + 30 - e.t0) * e.fs));
    for (let k = a; k < b; k++) { xs.push(e.t0 + k / e.fs - S.t); ys.push(sampleAt(e, k, i)); }
    $("wave-title").textContent = `filtered waveform (${S.unit}), ${S.meta.filter.frequency.join("–")} Hz, ±30 s around cursor`;
  } else {
    for (let d = -30; d <= 30; d++) {
      const q = hourQ(Math.floor(S.t) + d, i);
      if (q) { xs.push(d); ys.push(rmsValue(q, i)); }
    }
    $("wave-title").textContent = S.norm === "abs" ? `log10 RMS (${S.unit}), 1 s window, ±30 s around cursor` : "RMS re. daily median (dB), 1 s window, ±30 s";
  }
  if (!ys.length) return;
  let lo = Math.min(...ys), hi = Math.max(...ys);
  if (e) { hi = Math.max(Math.abs(lo), Math.abs(hi)) || 1; lo = -hi; }
  if (hi === lo) { hi += 1; lo -= 1; }
  const px = (x) => (x + 30) / 60 * W, py = (y) => H - 14 * dpr - (y - lo) / (hi - lo) * (H - 28 * dpr);
  g.strokeStyle = "#bbb"; g.lineWidth = 1; g.beginPath(); g.moveTo(px(0), 0); g.lineTo(px(0), H); g.stroke();
  g.strokeStyle = "#000"; g.beginPath();
  xs.forEach((x, k) => k ? g.lineTo(px(x), py(ys[k])) : g.moveTo(px(x), py(ys[k]))); g.stroke();
  if (e && e.env && S.evmode === "envelope") {
    g.strokeStyle = "#888"; g.beginPath();
    xs.forEach((x, k) => { const y = py(envValue(e, i, x + S.t)); k ? g.lineTo(px(x), y) : g.moveTo(px(x), y); }); g.stroke();
    $("wave-title").textContent += `; gray = envelope (smoothing ${S.smooth} s)`;
  }
  g.fillStyle = "#000"; g.font = `${11 * dpr}px Courier New`;
  g.fillText(hi.toPrecision(3), 2, 11 * dpr); g.fillText(lo.toPrecision(3), 2, H - 2 * dpr);
  g.fillText("cursor", px(0) + 3 * dpr, 11 * dpr);
  if (e && e.arrivals && arrivalUsed(e).rel[i] !== null) { // this station's first-arrival pick, if the fit used it
    const u = arrivalUsed(e), x = px(e.t0 + u.first + u.rel[i] / 1000 - S.t);
    if (x >= 0 && x <= W) {
      g.setLineDash([4 * dpr, 3 * dpr]); g.beginPath(); g.moveTo(x, 14 * dpr); g.lineTo(x, H); g.stroke(); g.setLineDash([]);
      g.fillText("pick", x + 3 * dpr, 24 * dpr);
    }
  }
}

// settings panel: grey out the scale of the event color not in use, and "arrival times" when the shown event has none
export function syncControls(e) {
  $("env-scale").classList.toggle("off", S.evmode !== "envelope");
  $("sig-scale").classList.toggle("off", S.evmode !== "signed");
  const has = !!(e && e.arrivals);
  $("arr-toggle").disabled = !has; $("arr-row").classList.toggle("off", !has);
  $("arr-row").title = has ? "" : "Only inside an event window that has picks";
}
// day-view color settings changed: rebuild the day waterfall image and the colorbar
export function syncSettings() {
  buildWaterfallImage(); drawColorbar(); S.dirty = true;
}
