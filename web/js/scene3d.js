// MiDAS fiber viewer: Three.js scene: fiber lines, station points, labels, selection marker, direction arrow, picking.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { $, S, activeEvent, hasSel } from "./state.js";
import { arrivalsOn, stationRGB } from "./colors.js";
import { stationText, valueText } from "./panels.js";

// ---------- 3D scene ----------
export const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(window.devicePixelRatio);
renderer.setClearColor(0xffffff);
$("scene").appendChild(renderer.domElement);
export const scene = new THREE.Scene();
export const camera = new THREE.PerspectiveCamera(40, 1, 1, 50000);
export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = false;
export let lineMats = [], world = null, points = null, marker = null, markerLabel = null, markerFor = null, home = null;
export let anchorPts = null, anchorIdx = [], anchorSurf = 0; // surveyed anchor stations, drawn large while arrival times are shown

export const toV = (x, y, depth) => new THREE.Vector3(x, -depth * S.exag, -y);

export function label(text, pos, h = 0.028) {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  g.font = "28px Courier New, monospace";
  c.width = Math.ceil(g.measureText(text).width) + 8; c.height = 36;
  g.font = "28px Courier New, monospace"; g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = "#000"; g.textBaseline = "middle"; g.fillText(text, 4, 19);
  const tex = new THREE.CanvasTexture(c);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, sizeAttenuation: false }));
  sp.scale.set(h * c.width / c.height, h, 1); sp.position.copy(pos); sp.renderOrder = 10;
  return sp;
}

export function buildScene() {
  if (world) scene.remove(world);
  world = new THREE.Group(); scene.add(world); lineMats = [];
  const m = S.meta, box = new THREE.Box3();

  for (const ln of m.lines) {
    const g = new THREE.BufferGeometry().setFromPoints(ln.points.map((p) => toV(...p)));
    const mat = ln.approx ? new THREE.LineDashedMaterial({ color: 0x000000, dashSize: 12, gapSize: 10 }) : new THREE.LineBasicMaterial({ color: 0x000000 });
    lineMats.push(mat); // depthTest is switched off in envelope mode only (see frame), so the fiber stays visible over white stations
    const line = new THREE.Line(g, mat); line.renderOrder = 3; if (ln.approx) line.computeLineDistances();
    world.add(line); g.computeBoundingBox(); box.union(g.boundingBox);
    const name = ln.section;
    if (/^Hole .*\(down\)/.test(name)) {
      const top = ln.points[0], bot = ln.points[ln.points.length - 1];
      world.add(label(name.replace(" (down)", ""), toV(top[0], top[1], -40 / S.exag)));
      world.add(label(`${bot[2]} m`, toV(bot[0], bot[1], bot[2] + 25 / S.exag), 0.022));
    } else if (!/\((back|up)\)|Hole|lead-in/.test(name)) {
      const mid = ln.points[Math.floor(ln.points.length / 2)];
      world.add(label(name.replace(" (forth)", "") + (ln.approx ? " ?" : ""), toV(mid[0] + 40, mid[1], 0), 0.022));
    }
  }

  const pos = new Float32Array(S.nst * 3);
  m.stations.forEach((s, i) => toV(s.x, s.y, s.depth).toArray(pos, i * 3));
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(S.nst * 3), 3));
  points = new THREE.Points(g, new THREE.PointsMaterial({ size: 8, sizeAttenuation: false, vertexColors: true }));
  points.renderOrder = 2; world.add(points);
  // anchor stations: a black ring (bigger black point) under a big colored point, on top of the normal points
  // surface anchors first: the hole-bottom ones are left out (drawRange) when the fit falls back to surface anchors
  anchorIdx = m.stations.flatMap((s, i) => (s.anchor ? [i] : [])).sort((a, b) => (m.stations[a].anchor.depth > 0) - (m.stations[b].anchor.depth > 0));
  anchorSurf = anchorIdx.filter((i) => !(m.stations[i].anchor.depth > 0)).length;
  const ap = new Float32Array(anchorIdx.length * 3);
  anchorIdx.forEach((i, k) => ap.set(pos.subarray(i * 3, i * 3 + 3), k * 3));
  const ag = new THREE.BufferGeometry();
  ag.setAttribute("position", new THREE.BufferAttribute(ap, 3));
  ag.setAttribute("color", new THREE.BufferAttribute(new Float32Array(anchorIdx.length * 3), 3));
  const ring = new THREE.Points(ag, new THREE.PointsMaterial({ size: 22, sizeAttenuation: false, color: 0x000000, depthTest: false }));
  const fill = new THREE.Points(ag, new THREE.PointsMaterial({ size: 16, sizeAttenuation: false, vertexColors: true, depthTest: false }));
  ring.renderOrder = 3; fill.renderOrder = 4;
  anchorPts = new THREE.Group(); anchorPts.add(ring, fill); anchorPts.visible = false; world.add(anchorPts);
  // selected station: hollow black square drawn on top of everything + a label to its right
  const rc = document.createElement("canvas"); rc.width = rc.height = 64;
  const rg = rc.getContext("2d"); rg.strokeStyle = "#000"; rg.lineWidth = 8; rg.strokeRect(4, 4, 56, 56);
  marker = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(rc), depthTest: false, sizeAttenuation: false }));
  marker.scale.set(0.04, 0.04, 1); marker.renderOrder = 20; marker.visible = false; world.add(marker);
  markerLabel = null; markerFor = null;

  // ground grid (100 m), north arrow, scale note
  const size = Math.ceil(Math.max(box.max.x - box.min.x, box.max.z - box.min.z) / 100 + 4) * 100;
  const c = box.getCenter(new THREE.Vector3());
  const grid = new THREE.GridHelper(size, size / 100, 0xcccccc, 0xe4e4e4);
  grid.position.set(Math.round(c.x / 100) * 100, 0, Math.round(c.z / 100) * 100); world.add(grid);
  const a0 = new THREE.Vector3(box.min.x - 150, 0, box.max.z), a1 = a0.clone().add(new THREE.Vector3(0, 0, -200));
  world.add(new THREE.ArrowHelper(new THREE.Vector3(0, 0, -1), a0, 200, 0x000000, 40, 20));
  world.add(label("N", a1.clone().add(new THREE.Vector3(0, 0, -30))));
  world.add(label("grid 100 m", a0.clone().add(new THREE.Vector3(0, 0, 40)), 0.022));

  home = { c, r: box.getSize(new THREE.Vector3()).length() };
  arrow = null; arrowFor = undefined; // rebuilt by the main loop
  view("reset");
}

export function view(kind) {
  const { c, r } = home;
  controls.target.copy(c);
  if (kind === "top") camera.position.set(c.x, c.y + r * 1.3, c.z + 1);
  else if (kind === "side") camera.position.set(c.x, c.y, c.z + r * 1.3);
  else camera.position.set(c.x + r * 0.5, c.y + r * 0.6, c.z + r * 0.9);
  controls.update();
}
document.querySelectorAll("#views button[data-view]").forEach((b) => b.onclick = () => view(b.dataset.view));

// screen-space picking: nearest station within 12 px
export function pick(ev) {
  if (!points) return null;
  const rect = renderer.domElement.getBoundingClientRect(), mx = ev.clientX - rect.left, my = ev.clientY - rect.top;
  const p = points.geometry.attributes.position.array, v = new THREE.Vector3();
  let best = null, bd = 144;
  for (let i = 0; i < S.nst; i++) {
    v.fromArray(p, i * 3).project(camera);
    if (v.z > 1) continue;
    const dx = (v.x + 1) / 2 * rect.width - mx, dy = (1 - v.y) / 2 * rect.height - my, d = dx * dx + dy * dy;
    if (d < bd) { bd = d; best = i; }
  }
  return best;
}
export let downAt = null;
renderer.domElement.addEventListener("pointerdown", (e) => downAt = [e.clientX, e.clientY]);
renderer.domElement.addEventListener("pointerup", (e) => {
  if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 4) return;
  const i = pick(e); S.sel = i; S.dirty = true;
});
renderer.domElement.addEventListener("pointermove", (e) => {
  const i = pick(e), tip = $("tooltip");
  if (i === null) { tip.hidden = true; return; }
  const rect = renderer.domElement.getBoundingClientRect();
  tip.hidden = false; tip.textContent = stationText(i) + "\n" + valueText(i, S.t);
  tip.style.left = `${e.clientX - rect.left + 14}px`; tip.style.top = `${e.clientY - rect.top + 14}px`;
});
renderer.domElement.addEventListener("pointerleave", () => $("tooltip").hidden = true);

// direction arrow: from the array centre toward where the wave comes from, tilted down by the incidence angle when the
// fit has one (drawn with the same depth exaggeration as the holes, so it lines up with them), with a ±1σ azimuth wedge
export let arrow = null, arrowFor = undefined;
export function updateArrow(e) {
  if (arrow) { world.remove(arrow); arrow = null; }
  arrowFor = e;
  if (!e || !e.arrivals || e.arrivals.baz === undefined) return;
  const a = e.arrivals, c = home.c, L = home.r * 0.3, y = 2;
  const inc = typeof a.incidence === "number" ? a.incidence : 90; // degrees from vertical; 90 = along the ground
  const dirOf = (deg) => { // unit vector toward the source: azimuth deg, down by the incidence (scene axes: x east, y up, z south)
    const b = deg * Math.PI / 180, i = inc * Math.PI / 180;
    return new THREE.Vector3(Math.sin(i) * Math.sin(b), -Math.cos(i) * S.exag, -Math.sin(i) * Math.cos(b)).normalize();
  };
  const o = new THREE.Vector3(c.x, y, c.z), d = dirOf(a.baz);
  arrow = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({ color: 0x000000 }), head = L * 0.12, rad = L * 0.012;
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(rad, rad, L - head, 12), mat);
  const cone = new THREE.Mesh(new THREE.ConeGeometry(rad * 4, head, 16), mat);
  const up = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d); // both meshes are built along +y
  shaft.quaternion.copy(up); shaft.position.copy(o).addScaledVector(d, (L - head) / 2);
  cone.quaternion.copy(up); cone.position.copy(o).addScaledVector(d, L - head / 2);
  arrow.add(shaft, cone);
  if (inc < 90) { // plumb line from the tip to the ground, so the tilt reads in any view
    const tipP = o.clone().addScaledVector(d, L), g = new THREE.BufferGeometry().setFromPoints([tipP, new THREE.Vector3(tipP.x, y, tipP.z), o]);
    const ln = new THREE.Line(g, new THREE.LineDashedMaterial({ color: 0x999999, dashSize: 8, gapSize: 8 }));
    ln.computeLineDistances(); arrow.add(ln);
  }
  if (a.baz_err < 90) for (const s of [-1, 1]) {
    const g = new THREE.BufferGeometry().setFromPoints([o, o.clone().add(dirOf(a.baz + s * a.baz_err).multiplyScalar(L))]);
    const ln = new THREE.Line(g, new THREE.LineDashedMaterial({ color: 0x000000, dashSize: 15, gapSize: 12 }));
    ln.computeLineDistances(); arrow.add(ln);
  }
  const tip = o.clone().add(d.clone().multiplyScalar(L * 1.08));
  arrow.add(label(`wave from ${a.baz.toFixed(0)}°±${a.baz_err.toFixed(0)}° (dashed ±1σ)`, tip, 0.024));
  const lb2 = label(`v_app ${a.v_app.toFixed(0)}±${a.v_app_err.toFixed(0)} m/s` + (inc < 90 ? `, incidence ${inc.toFixed(0)}° from vertical` : ""), tip, 0.024);
  lb2.center.set(0.5, 1.6); arrow.add(lb2);
  if (e.source) { // demo only: the true source direction, gray, to judge the estimate
    const g = new THREE.BufferGeometry().setFromPoints([o, o.clone().add(dirOf(e.source.azimuth).multiplyScalar(L * 0.8))]);
    arrow.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0x999999 })));
    const lt = label(`demo truth ${e.source.azimuth.toFixed(0)}°`, o.clone().add(dirOf(e.source.azimuth).multiplyScalar(L * 0.85)), 0.02);
    arrow.add(lt);
  }
  world.add(arrow);
}

// per-frame 3D updates, called by the main loop
export const sceneReady = () => !!points;
export function syncArrow(ev) { if (ev !== arrowFor) updateArrow(ev); }
export function update3D(ev) { // station colors, fiber depth test, selection marker
  const top = !!(ev && S.evmode === "envelope" && !arrivalsOn(ev));
  for (const m of lineMats) m.depthTest = !top;
  const col = points.geometry.attributes.color;
  const e = activeEvent(S.t); // once per frame, not per station
  for (let i = 0; i < S.nst; i++) col.array.set(stationRGB(i, S.t, e), i * 3);
  col.needsUpdate = true;
  anchorPts.visible = !!(ev && e && e.data && arrivalsOn(ev));
  if (anchorPts.visible) {
    const ac = anchorPts.children[1].geometry.attributes.color;
    anchorIdx.forEach((i, k) => ac.array.set(col.array.subarray(i * 3, i * 3 + 3), k * 3));
    ac.needsUpdate = true;
    const v = e.arrivals && e.arrivals.vertical; // undefined: no two-step option; null / not applied: surface anchors only
    anchorPts.children[1].geometry.setDrawRange(0, v === undefined || (v && v.applied) ? anchorIdx.length : anchorSurf);
  }
  const has = hasSel();
  if (markerFor !== (has ? S.sel : null)) {
    if (markerLabel) world.remove(markerLabel);
    markerLabel = null; markerFor = has ? S.sel : null;
    if (has) {
      const s = S.meta.stations[S.sel];
      marker.position.fromArray(points.geometry.attributes.position.array, S.sel * 3);
      markerLabel = label(`◀ #${S.sel} ch ${s.ch0}–${s.ch1}`, marker.position, 0.026);
      markerLabel.center.set(-0.08, 0.5); markerLabel.renderOrder = 21; world.add(markerLabel);
    }
  }
  marker.visible = has;
}
export function render3D() { controls.update(); renderer.render(scene, camera); }
