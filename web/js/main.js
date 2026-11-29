// MiDAS fiber viewer: Entry point: controls, resize, main loop, start-up.
import { $, EV, S, TZ_H, activeEvent, fmt, modeIsEvent } from "./state.js";
import { ensureEnvelope } from "./colors.js";
import { ensureEvent, loadDay, prefetchNeighbours, setT } from "./load.js";
import { camera, render3D, renderer, sceneReady, syncArrow, update3D } from "./scene3d.js";
import { drawColorbar, drawWave, syncSettings } from "./panels.js";
import { drawTimeline, drawWaterfall } from "./timeline.js";
import "./eventview.js"; // event bar + waterfall pointer handlers
import "./shot.js"; // save PNG button

function resize() {
  const el = $("scene"), w = el.clientWidth, h = el.clientHeight;
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
  for (const id of ["timeline", "waterfall", "colorbar", "wave"]) {
    const cv = $(id); cv.width = cv.clientWidth * devicePixelRatio; cv.height = cv.clientHeight * devicePixelRatio;
  }
  drawColorbar(); S.dirty = true;
}
new ResizeObserver(resize).observe(document.body);

$("wf-h").onchange = (e) => { document.documentElement.style.setProperty("--wf-h", `${e.target.value}px`); EV.Lkey = ""; resize(); };

// ---------- controls ----------
$("play").onclick = () => { S.playing = !S.playing; $("play").textContent = S.playing ? "pause" : "play"; $("play").classList.toggle("on", S.playing); };
$("speed").onchange = (e) => S.speed = +e.target.value;
document.querySelectorAll("input[name=evmode]").forEach((r) => r.onchange = () => { S.evmode = r.value; drawColorbar(); S.dirty = true; });
// settings panel: grey out the scale of the event color not in use, and "arrival times" when the shown event has none
document.querySelectorAll("input[name=envscale]").forEach((r) => r.onchange = () => { S.envscale = r.value; drawColorbar(); S.dirty = true; });
document.querySelectorAll("[data-step]").forEach((b) => b.onclick = () => setT(S.t + +b.dataset.step));
// event navigation. An event's "start" = 20 s before its origin time (where both buttons land).
// ◀: back to the start of the current event (the last one whose start is before the cursor); if the cursor is
// already at that start (within 1 s, or ◀ was pressed on it less than 1.5 s ago, so playback cannot defeat a
// double press), go to the start of the previous event instead.
const evStart = (e) => Math.max(e.t0, e.origin - 20);  // 20 s of lead-in, or the window start if the window is shorter
let lastPrev = null;
// "Current" = the event shown in the event view; outside any window, the last event that started before the cursor.
// (Comparing start times alone breaks when windows overlap: an event can start before the previous one's origin.)
const goEvent = (k) => { S.evPin = S.events[k]; setT(evStart(S.evPin)); };
$("prev-ev").onclick = () => {
  const shown = activeEvent(S.t);
  let cur = shown ? shown.i : -1;
  if (!shown) S.events.forEach((e, k) => { if (evStart(e) <= S.t + 0.01) cur = k; });
  if (cur < 0) return;
  const atStart = S.t - evStart(S.events[cur]) < 1 || (lastPrev && lastPrev.k === cur && performance.now() - lastPrev.at < 1500);
  const k = atStart ? cur - 1 : cur;
  if (k < 0) return;
  goEvent(k); lastPrev = { k, at: performance.now() };
};
$("next-ev").onclick = () => {
  const shown = activeEvent(S.t);
  const k = shown ? shown.i + 1 : S.events.findIndex((e) => evStart(e) > S.t + 0.5);
  if (k >= 0 && k < S.events.length) goEvent(k);
};
$("goto").onchange = (e) => {
  const m = e.target.value.trim().match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
  if (!m) return;
  const local = +m[1] * 3600 + +m[2] * 60 + +(m[3] || 0);
  setT(((local - TZ_H * 3600 - (S.dayMs / 1000) % 86400) % 86400 + 86400) % 86400);
};
document.querySelectorAll("input[name=norm]").forEach((r) => r.onchange = () => { S.norm = r.value; syncSettings(); });
$("gain").oninput = (e) => { S.gain = +e.target.value; $("gain-v").textContent = `×${S.gain.toFixed(1)}`; drawColorbar(); S.dirty = true; };
$("cmap").onchange = (e) => { S.cmap = e.target.value; syncSettings(); };
$("arr-toggle").onchange = (e) => { S.arrivals = e.target.checked; drawColorbar(); S.dirty = true; };
$("day").onchange = (e) => { const u = new URL(location); u.searchParams.set("day", e.target.value); location = u; };
window.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || !S.meta) return;
  if (e.code === "Space") { e.preventDefault(); $("play").click(); }
  else if (e.code === "ArrowLeft" || e.code === "ArrowRight") { e.preventDefault(); setT(S.t + (e.code === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : 0.1)); }
});

// ---------- main loop ----------
let last = performance.now(), lastEvent = undefined;
function frame(now) {
  const dt = (now - last) / 1000; last = now;
  if (S.meta && sceneReady()) {
    if (S.playing) { setT(S.t + dt * S.speed); if (S.t >= S.meta.seconds - 0.01) $("play").click(); }
    const e = activeEvent(S.t);
    if (e) ensureEvent(e);
    const ev = modeIsEvent();
    if (ev !== lastEvent) {
      lastEvent = ev; if (ev && S.evmode === "envelope") ensureEnvelope(ev); drawColorbar();
      if (ev) prefetchNeighbours(ev);
    }
    syncArrow(ev);
    if (S.dirty) {
      update3D(ev);
      $("clock").textContent = `${fmt(S.t)} (UTC+8)`; $("clock").title = `${fmt(S.t, 0)} UTC`;
      drawTimeline(); drawWaterfall(); drawWave();
      S.dirty = false;
    }
    render3D();
  }
  requestAnimationFrame(frame);
}
(async () => {
  const days = await (await fetch("data/index.json")).json();
  const want = new URL(location).searchParams.get("day");
  const day = days.includes(want) ? want : days.filter((d) => d !== "demo").at(-1) || days[0];
  $("day").innerHTML = days.map((d) => `<option ${d === day ? "selected" : ""}>${d}</option>`).join("");
  resize();
  await loadDay(day).catch((err) => { $("status").textContent = `error: ${err.message}`; throw err; });
})();
requestAnimationFrame(frame);
