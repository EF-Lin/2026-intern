// MiDAS fiber viewer: Save the 3D view as PNG.
import { $, S, fmt, hasSel, modeIsEvent } from "./state.js";
import { camera, controls, renderer, scene } from "./scene3d.js";
import { drawColorbar, drawWave } from "./panels.js";

// ---------- save the 3D view as PNG ----------
// The 3D canvas is re-rendered at ≥2× pixel ratio right before reading it (no preserveDrawingBuffer, so the
// normal frame loop stays fast), then a white caption band below gets the time, event, mode and colorbar.
export const SHOT_PR = 2;
export const SHOT_TALL = 1.5; // the PNG's 3D view shows this much more vertically than the screen (more above / below)
export const SHOT_ASPECT = 4 / 3; // widest width : height of the PNG's 3D view; wider screens are cropped at both sides
export function shotName() {
  const e = modeIsEvent(), [d, t] = fmt(S.t).split(" ");
  return `midas_3d_${d.replaceAll("-", "")}_${t.replaceAll(":", "")}${e ? `_E${e.i + 1}` : ""}_UTC+8.png`;
}
export function wrapText(g, text, maxW) {
  const out = []; let line = "";
  for (const w of text.split(" ")) {
    const t = line ? `${line} ${w}` : w;
    if (line && g.measureText(t).width > maxW) { out.push(line); line = w; } else line = t;
  }
  if (line) out.push(line);
  return out;
}
export function composeShot() {
  const el = $("scene"), w = el.clientWidth, h = el.clientHeight, pr0 = renderer.getPixelRatio(), pr = Math.max(SHOT_PR, pr0);
  drawColorbar();
  // taller viewport: widen the vertical field of view by SHOT_TALL, then crop the sides to SHOT_ASPECT
  const fov0 = camera.fov, aspect0 = camera.aspect, hT = Math.round(h * SHOT_TALL), wT = Math.min(w, Math.round(hT * SHOT_ASPECT));
  camera.fov = 2 * Math.atan(Math.tan(fov0 * Math.PI / 360) * hT / h) * 180 / Math.PI;
  camera.aspect = wT / hT; camera.updateProjectionMatrix();
  renderer.setSize(wT, hT, false); renderer.setPixelRatio(pr); controls.update(); renderer.render(scene, camera);
  const W = renderer.domElement.width, H = renderer.domElement.height;
  const shot = document.createElement("canvas"), g = shot.getContext("2d");
  // caption text (same words as the page)
  const cbt = $("cb-title"), u = pr;
  const head = [`MiDAS fiber · ${fmt(S.t)} (UTC+8)`];
  const title = (cbt.firstElementChild ? cbt.firstElementChild.textContent : cbt.textContent).trim();
  const pad = 8 * u, lh = 16 * u, cbH = 14 * u, gap = 16 * u, font = `${13 * u}px "Courier New", Courier, monospace`;
  g.font = font;
  // right column: the selected station's waveform panel (same canvas as the "station" box)
  drawWave();
  const wv = $("wave");
  const hasWave = hasSel() && $("wave-title").textContent !== "";
  const wvW = hasWave ? Math.min(wv.clientWidth * u, (W - 2 * pad) / 2) : 0, wvH = hasWave ? wvW * wv.clientHeight / wv.clientWidth : 0;
  const leftW = W - 2 * pad - (hasWave ? wvW + gap : 0), cbW = Math.min(leftW, 480 * u);
  const titleLines = wrapText(g, title, leftW);
  const wvHead = hasWave ? $("station").textContent.split("\n")[0] : "";
  const wvLines = hasWave ? wrapText(g, $("wave-title").textContent, wvW) : [];
  const leftH = head.length * lh + 4 * u + cbH + lh + titleLines.length * lh;
  const rightH = hasWave ? lh + wvH + 2 * u + wvLines.length * lh : 0;
  const band = pad + leftH + pad;
  // the black frame wraps only the bottom-left caption (time, colorbar, unit)
  const boxW = Math.min(W, 2 * pad + Math.max(cbW, ...head.map((t) => g.measureText(t).width), ...titleLines.map((t) => g.measureText(t).width)));
  shot.width = W; shot.height = H + band;
  g.fillStyle = "#fff"; g.fillRect(0, 0, W, shot.height);
  g.drawImage(renderer.domElement, 0, 0);
  // restore the on-screen size right away (same task, so the page never shows the big frame)
  camera.fov = fov0; camera.aspect = aspect0; camera.updateProjectionMatrix();
  renderer.setSize(w, h, false); renderer.setPixelRatio(pr0); renderer.render(scene, camera);
  g.lineWidth = u; g.strokeStyle = "#000"; g.strokeRect(u / 2, H + u / 2, boxW - u, band - u);
  g.fillStyle = "#000"; g.font = font; g.textBaseline = "top";
  let y = H + pad;
  for (const t of head) { g.fillText(t, pad, y); y += lh; }
  y += 4 * u;
  g.imageSmoothingEnabled = false; g.drawImage($("colorbar"), pad, y, cbW, cbH);
  g.lineWidth = u; g.strokeRect(pad + u / 2, y + u / 2, cbW - u, cbH - u);
  y += cbH + 2 * u;
  const lo = $("cb-lo").textContent, mid = $("cb-mid").textContent, hi = $("cb-hi").textContent;
  g.textAlign = "left"; g.fillText(lo, pad, y);
  g.textAlign = "center"; g.fillText(mid, pad + cbW / 2, y);
  g.textAlign = "right"; g.fillText(hi, pad + cbW, y);
  g.textAlign = "left"; y += lh;
  for (const t of titleLines) { g.fillText(t, pad, y); y += lh; }
  if (hasWave) { // bottom-right corner, drawn over the 3D view on a white backdrop: station name, waveform, its caption
    const x0 = W - pad - wvW;
    y = shot.height - pad - rightH;
    g.fillStyle = "#fff"; g.fillRect(x0 - pad, y - pad, wvW + 2 * pad, rightH + 2 * pad); g.fillStyle = "#000";
    g.fillText(wrapText(g, wvHead, wvW)[0], x0, y); y += lh;
    g.imageSmoothingEnabled = true; g.drawImage(wv, x0, y, wvW, wvH);
    g.strokeRect(x0 + u / 2, y + u / 2, wvW - u, wvH - u);
    y += wvH + 2 * u;
    for (const t of wvLines) { g.fillText(t, x0, y); y += lh; }
  }
  return shot;
}
export async function saveScene() {
  if (!S.meta) return;
  if (S.playing) $("play").click(); // freeze the time so the file name matches the picture
  const name = shotName();
  let handle = null;
  if (window.showSaveFilePicker) {
    try {
      handle = await window.showSaveFilePicker({ suggestedName: name, types: [{ description: "PNG image", accept: { "image/png": [".png"] } }] });
    } catch (err) {
      if (err.name === "AbortError") return; // user cancelled
      handle = null; // picker refused (e.g. not allowed here): fall back to a download
    }
  }
  const cv = composeShot();
  const blob = await new Promise((r) => cv.toBlob(r, "image/png"));
  if (handle) {
    const wr = await handle.createWritable(); await wr.write(blob); await wr.close();
  } else {
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
  $("status").textContent = `saved ${handle ? handle.name : name} (${cv.width}×${cv.height} px)`;
}
$("shot").onclick = () => saveScene().catch((err) => { $("status").textContent = `save failed: ${err.message}`; });
