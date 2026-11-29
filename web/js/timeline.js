// MiDAS fiber viewer: Timeline and the day waterfall (shared x axis: the whole day).
import { $, MAIN_COLOR, NO_DATA, S, TZ_H, fmt, hasSel, modeIsEvent, plotW, plotX0, sectionShort } from "./state.js";
import { rmsNorm, rmsRGB } from "./colors.js";
import { setT } from "./load.js";
import { drawEventView, evUI } from "./eventview.js";

// ---------- timeline + 2D waterfall (shared x axis: whole day) ----------
export const xOf = (t, W) => plotX0() + t / S.meta.seconds * plotW(W);
export const tOf = (px, W) => (px * devicePixelRatio - plotX0()) / plotW(W) * S.meta.seconds; // px: css px
export let wfImage = null, maxCurve = null;

export function buildWaterfallImage() {
  const n = S.nst, ov = S.overview, img = new ImageData(1440, n);
  maxCurve = new Float32Array(1440);
  for (let m = 0; m < 1440; m++) {
    let mx = 0;
    for (let s = 0; s < n; s++) {
      const q = ov[m * n + s], o = (s * 1440 + m) * 4;
      let c = NO_DATA;
      if (q && S.meta.stations[s].has_data) { c = rmsRGB(rmsNorm(q, s)); if (q > mx) mx = q; }
      img.data[o] = c[0] * 255; img.data[o + 1] = c[1] * 255; img.data[o + 2] = c[2] * 255; img.data[o + 3] = 255;
    }
    maxCurve[m] = mx;
  }
  wfImage = document.createElement("canvas"); wfImage.width = 1440; wfImage.height = n;
  wfImage.getContext("2d").putImageData(img, 0, 0);
  $("wf-title").textContent = `2D waterfall: stations in fiber order (rows) × time (UTC+8). Per-minute max of the 1 s RMS, same color scale as above. Click or drag to move the crosshair (time + station).`;
}

export function timeTicks(g, W, H, y) {
  const dpr = devicePixelRatio;
  g.fillStyle = "#000"; g.strokeStyle = "#000"; g.font = `${11 * dpr}px Courier New`;
  for (let h = 0; h <= 24; h += 2) {
    const x = xOf(h * 3600, W);
    g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + 4 * dpr); g.stroke();
    if (h < 24) g.fillText(fmt(h * 3600, TZ_H, false).slice(0, 5), x + 2, y + 13 * dpr);
  }
}

export function drawTimeline() {
  const cv = $("timeline"), g = cv.getContext("2d"), W = cv.width, H = cv.height, dpr = devicePixelRatio;
  g.clearRect(0, 0, W, H);
  const top = 4 * dpr, bot = H - 18 * dpr;
  // event windows: gray; labelled events (main shock) orange, on top. Labels go over the RMS curve; event numbers
  // that would overlap the previous one are skipped (57 events in a day); the main-shock label always shows, boxed.
  const evX0 = (e) => xOf(e.t0, W), evX1 = (e) => xOf(e.t0 + e.n / e.fs, W);
  g.fillStyle = "#e0e0e0";
  for (const e of S.events) g.fillRect(evX0(e), top, Math.max(2, evX1(e) - evX0(e)), bot - top);
  g.fillStyle = MAIN_COLOR;
  for (const e of S.events) if (e.label) g.fillRect(evX0(e) - dpr, top, Math.max(4 * dpr, evX1(e) - evX0(e)), bot - top);
  if (maxCurve) {
    g.strokeStyle = "#000"; g.lineWidth = 1; g.beginPath();
    for (let m = 0; m < 1440; m++) { const x = xOf(m * 60 + 30, W), y = bot - maxCurve[m] / 255 * (bot - top); m ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.stroke();
  }
  g.font = `${10 * dpr}px Courier New`; g.fillStyle = "#000";
  let free = -Infinity;
  for (const e of S.events) {
    const txt = `E${e.i + 1}`, x = evX1(e) + 2 * dpr;
    if (!e.label && x >= free) { g.fillText(txt, x, top + 10 * dpr); free = x + g.measureText(txt).width + 3 * dpr; }
  }
  g.font = `bold ${10 * dpr}px Courier New`;
  for (const e of S.events) {
    if (!e.label) continue;
    const txt = `E${e.i + 1} ${e.label}`, w = g.measureText(txt).width, x = Math.min(evX1(e) + 3 * dpr, W - w - 2 * dpr), y = top + 10 * dpr;
    g.fillStyle = "#fff"; g.fillRect(x - 2 * dpr, y - 9 * dpr, w + 4 * dpr, 12 * dpr);
    g.fillStyle = MAIN_COLOR; g.fillText(txt, x, y);
  }
  g.strokeStyle = "#000"; g.beginPath(); g.moveTo(xOf(0, W), bot); g.lineTo(xOf(S.meta.seconds, W), bot); g.stroke();
  timeTicks(g, W, H, bot);
  g.fillStyle = "#000"; g.font = `${11 * dpr}px Courier New`;
  g.fillText("max RMS", 4, top + 12 * dpr); g.fillText("(all stations)", 4, top + 26 * dpr); g.fillText("UTC+8", 4, bot + 13 * dpr);
  const x = xOf(S.t, W); g.fillStyle = "#d00"; g.fillRect(x - dpr, 0, 2 * dpr, H);
}

export function drawWaterfall() {
  const e = modeIsEvent();
  evUI(e);
  if (e) return drawEventView(e);
  const cv = $("waterfall"), g = cv.getContext("2d"), W = cv.width, H = cv.height, dpr = devicePixelRatio;
  g.clearRect(0, 0, W, H);
  if (!wfImage) return;
  const x0 = xOf(0, W), x1 = xOf(S.meta.seconds, W);
  g.imageSmoothingEnabled = false; g.drawImage(wfImage, x0, 0, x1 - x0, H);
  // section boundaries + names in the left margin
  g.font = `${10 * dpr}px Courier New`; g.fillStyle = "#000"; g.strokeStyle = "#000";
  let prev = null, lastY = -1e9;
  S.meta.stations.forEach((s, i) => {
    if (s.section === prev) return; prev = s.section;
    const y = i / S.nst * H; g.beginPath(); g.moveTo(x0 - 6 * dpr, y); g.lineTo(x0, y); g.stroke();
    if (y - lastY < 10 * dpr) return; // too short to label without overlap
    g.fillText(sectionShort(s.section).slice(0, 18), 2, y + 9 * dpr); lastY = y;
  });
  const x = xOf(S.t, W); g.fillStyle = "#000"; g.fillRect(x - dpr / 2, 0, dpr, H);
  if (hasSel()) { const y = (S.sel + 0.5) / S.nst * H; g.fillRect(x0, y - dpr / 2, x1 - x0, dpr); }
}

export function dragTime(cv) {
  const at = (e) => { const r = cv.getBoundingClientRect(); setT(tOf(e.clientX - r.left, cv.width)); };
  cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); at(e); });
  cv.addEventListener("pointermove", (e) => { if (cv.hasPointerCapture(e.pointerId)) at(e); });
}
dragTime($("timeline"));
