// Реалистичное тело человека: открытая модель MakeHuman (CC0), мужская и женская
// фигура, телосложение, рост. Одежда — слои поверх тела по зонам (торс, руки,
// ноги, стопы). Лицо из фото (avatar.js) встаёт на голову по положению глаз.
import * as THREE from "three";

const BASE = new URL("../vendor/human/", import.meta.url).href;
const L = { SKIN: 0, TOP: 1, PELVIS: 2, UARM: 3, LARM: 4, HAND: 5, THIGH: 6, SHIN: 7, FOOT: 8 };
let dataP;

export function loadHuman() {
  dataP ??= Promise.all([
    fetch(BASE + "human.json").then((r) => r.json()),
    fetch(BASE + "human.bin").then((r) => r.arrayBuffer()),
  ]).then(([meta, buf]) => {
    const d = {
      meta,
      pos: new Float32Array(buf, meta.pos, meta.nv * 3),
      tri: new Uint16Array(buf, meta.tri, meta.nt * 3),
      lab: new Uint8Array(buf, meta.lab, meta.nv),
      targets: {},
    };
    for (const [k, t] of Object.entries(meta.targets)) {
      d.targets[k] = { idx: new Uint16Array(buf, t.idx, t.n), vec: new Int16Array(buf, t.vec, t.n * 3), joints: t.joints };
    }
    return d;
  });
  dataP.catch(() => (dataP = null));
  return dataP;
}

// ---------- лицо поверх головы: карта глубины маски ----------
export function depthGrid(geo, unit = 1) {
  const p = geo.attributes.position, idx = geo.index.array, N = 72;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (let i = 0; i < p.count; i++) {
    x0 = Math.min(x0, p.getX(i)); x1 = Math.max(x1, p.getX(i));
    y0 = Math.min(y0, p.getY(i)); y1 = Math.max(y1, p.getY(i));
  }
  const pad = 0.35 * unit; x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
  const cw = (x1 - x0) / N, ch = (y1 - y0) / N;
  const z = new Float32Array(N * N).fill(-Infinity);
  for (let t = 0; t < idx.length; t += 3) {
    const v = [0, 1, 2].map((k) => [p.getX(idx[t + k]), p.getY(idx[t + k]), p.getZ(idx[t + k])]);
    const gx0 = Math.floor((Math.min(v[0][0], v[1][0], v[2][0]) - x0) / cw), gx1 = Math.ceil((Math.max(v[0][0], v[1][0], v[2][0]) - x0) / cw);
    const gy0 = Math.floor((Math.min(v[0][1], v[1][1], v[2][1]) - y0) / ch), gy1 = Math.ceil((Math.max(v[0][1], v[1][1], v[2][1]) - y0) / ch);
    const d = (v[1][1] - v[2][1]) * (v[0][0] - v[2][0]) + (v[2][0] - v[1][0]) * (v[0][1] - v[2][1]);
    if (Math.abs(d) < 1e-12) continue;
    for (let gy = gy0; gy <= gy1; gy++) for (let gx = gx0; gx <= gx1; gx++) {
      if (gx < 0 || gy < 0 || gx >= N || gy >= N) continue;
      const x = x0 + (gx + 0.5) * cw, y = y0 + (gy + 0.5) * ch;
      const l0 = ((v[1][1] - v[2][1]) * (x - v[2][0]) + (v[2][0] - v[1][0]) * (y - v[2][1])) / d;
      const l1 = ((v[2][1] - v[0][1]) * (x - v[2][0]) + (v[0][0] - v[2][0]) * (y - v[2][1])) / d;
      const l2 = 1 - l0 - l1;
      if (l0 < -0.05 || l1 < -0.05 || l2 < -0.05) continue;
      const zz = l0 * v[0][2] + l1 * v[1][2] + l2 * v[2][2];
      if (zz > z[gy * N + gx]) z[gy * N + gx] = zz;
    }
  }
  // за краем маски поверхность уходит назад — без ступенек
  for (let it = 0; it < 26; it++) {
    const nz = z.slice();
    for (let gy = 0; gy < N; gy++) for (let gx = 0; gx < N; gx++) {
      if (z[gy * N + gx] > -Infinity) continue;
      let s = 0, n = 0;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const xx = gx + dx, yy = gy + dy;
        if (xx >= 0 && xx < N && yy >= 0 && yy < N && z[yy * N + xx] > -Infinity) { s += z[yy * N + xx]; n++; }
      }
      if (n) nz[gy * N + gx] = s / n - 0.045 * unit;
    }
    z.set(nz);
  }
  return (x, y) => {
    const gx = Math.floor((x - x0) / cw), gy = Math.floor((y - y0) / ch);
    if (gx < 0 || gy < 0 || gx >= N || gy >= N) return -Infinity;
    return z[gy * N + gx];
  };
}

// ---------- сборка фигуры ----------
const BUILD = { slim: "slim", full: "full", athletic: "athletic" };

function morph(d, gender, build) {
  const fem = gender === "f";
  const g = fem ? "female" : "male";
  const list = [[g, 1]];
  if (BUILD[build]) list.push([`${g}_${build}`, 1]);
  if (fem) list.push(["female_cup", 0.2]);
  const pos = Float32Array.from(d.pos);
  const joints = {};
  for (const [j, v] of Object.entries(d.meta.joints)) joints[j] = new THREE.Vector3(...v);
  for (const [name, w] of list) {
    const t = d.targets[name];
    for (let k = 0; k < t.idx.length; k++) {
      const i = t.idx[k] * 3;
      pos[i] += t.vec[k * 3] * 1e-4 * w;
      pos[i + 1] += t.vec[k * 3 + 1] * 1e-4 * w;
      pos[i + 2] += t.vec[k * 3 + 2] * 1e-4 * w;
    }
    for (const [j, v] of Object.entries(t.joints)) joints[j].add(new THREE.Vector3(...v).multiplyScalar(w));
  }
  return { pos, joints };
}

function geomFrom(pos, index) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setIndex(index);
  g.computeVertexNormals();
  return g;
}

// слой одежды: треугольники тела из нужных зон. Сглаживаем (Таубин — без усадки),
// чтобы ткань не повторяла мышцы и края были ровными, затем раздуваем по нормали.
function layer(pos, tri, keep, thick, extraDrop, smooth = 4) {
  const idx = [];
  for (let t = 0; t < tri.length; t += 3) {
    const a = tri[t], b = tri[t + 1], c = tri[t + 2];
    if (keep(a) && keep(b) && keep(c) && !(extraDrop && extraDrop(a, b, c))) idx.push(a, b, c);
  }
  if (!idx.length) return null;
  const p = Float32Array.from(pos);
  const nb = new Map();
  const link = (a, b) => { if (!nb.has(a)) nb.set(a, new Set()); nb.get(a).add(b); };
  for (let t = 0; t < idx.length; t += 3) for (let e = 0; e < 3; e++) { link(idx[t + e], idx[t + (e + 1) % 3]); link(idx[t + (e + 1) % 3], idx[t + e]); }
  const verts = [...nb.keys()], tmp = new Float32Array(p.length);
  for (let it = 0; it < smooth * 2; it++) {
    const f = it % 2 ? -0.53 : 0.5;
    for (const v of verts) {
      let x = 0, y = 0, z = 0;
      const n = nb.get(v);
      for (const u of n) { x += p[u * 3]; y += p[u * 3 + 1]; z += p[u * 3 + 2]; }
      const k = n.size;
      tmp[v * 3] = p[v * 3] + f * (x / k - p[v * 3]);
      tmp[v * 3 + 1] = p[v * 3 + 1] + f * (y / k - p[v * 3 + 1]);
      tmp[v * 3 + 2] = p[v * 3 + 2] + f * (z / k - p[v * 3 + 2]);
    }
    for (const v of verts) { p[v * 3] = tmp[v * 3]; p[v * 3 + 1] = tmp[v * 3 + 1]; p[v * 3 + 2] = tmp[v * 3 + 2]; }
  }
  const g = geomFrom(p, idx);
  const n = g.attributes.normal.array;
  for (const v of verts) for (let k = 0; k < 3; k++) p[v * 3 + k] += n[v * 3 + k] * thick;
  g.attributes.position.needsUpdate = true;
  g.computeVertexNormals();
  return g;
}

const fabric = (c, rough = 0.85, sheen = 0.6) => new THREE.MeshPhysicalMaterial({
  color: new THREE.Color(c), roughness: rough, metalness: 0, sheen, sheenRoughness: 0.8,
  sheenColor: new THREE.Color(c).lerp(new THREE.Color("#ffffff"), 0.35),
});

/**
 * Собирает человека. Возвращает THREE.Group, стоящую на полу (y = 0), лицом к +z.
 * outfit: { top, bottom, dress, outer, shoes, acc } — у каждой вещи есть color и name.
 */
export function buildHuman(d, { gender = "m", build = "normal", height = 175, skin = "#c99a7a", hair = "#1b1410", outfit = {}, face = null }) {
  const fem = gender === "f";
  const { pos, joints } = morph(d, gender, build);
  const tri = d.tri, lab = d.lab, nv = d.meta.nv;
  const J = (n) => joints[`joint-${n}`];
  const neckY = J("neck").y, pelY = J("pelvis").y;
  const waistY = pelY + 0.2 * (neckY - pelY);
  const eyeL = J("l-eye"), eyeR = J("r-eye");
  const eyeMid = eyeL.clone().add(eyeR).multiplyScalar(0.5);
  const group = new THREE.Group();

  const skinM = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(skin), roughness: 0.55, metalness: 0, sheen: 0.25, sheenRoughness: 0.5,
    sheenColor: new THREE.Color("#ffd9c7"), clearcoat: 0.05,
  });
  const hairM = fabric(hair, 0.7, 0.9);

  // --- лицо из фото: ставим маску по глазам и прячем под ней лицо модели ---
  let maskMesh = null;
  if (face) {
    const mp = face.geometry.attributes.position;
    const at = (i) => new THREE.Vector3(mp.getX(i), mp.getY(i), mp.getZ(i));
    const mR = at(33).add(at(133)).multiplyScalar(0.5);   // правый глаз человека (слева на фото)
    const mL = at(362).add(at(263)).multiplyScalar(0.5);
    const mMid = mL.clone().add(mR).multiplyScalar(0.5);
    const s = eyeL.distanceTo(eyeR) / mL.distanceTo(mR) * 1.02;
    const geo = face.geometry.clone();
    geo.translate(-mMid.x, -mMid.y, -mMid.z);
    geo.scale(s, s, s * 0.9);
    geo.translate(eyeMid.x, eyeMid.y + 0.002, eyeMid.z + 0.009);
    geo.computeVertexNormals();
    const depth = depthGrid(geo, s);
    for (let i = 0; i < nv; i++) {
      if (lab[i] !== L.SKIN || pos[i * 3 + 1] < neckY) continue;
      const lim = depth(pos[i * 3], pos[i * 3 + 1]) - 0.0025;
      if (Number.isFinite(lim) && pos[i * 3 + 2] > lim) pos[i * 3 + 2] = lim;
    }
    const faceM = new THREE.MeshStandardMaterial({
      map: face.texture, vertexColors: true, transparent: true, roughness: 0.6,
      emissive: 0xffffff, emissiveMap: face.texture, emissiveIntensity: 0.12,
    });
    maskMesh = new THREE.Mesh(geo, faceM);
    maskMesh.renderOrder = 2;
  }

  const body = geomFrom(pos, Array.from(tri));
  const bodyMesh = new THREE.Mesh(body, skinM);
  group.add(bodyMesh);
  if (maskMesh) group.add(maskMesh);
  else {
    // без фото — глаза модели
    for (const e of [eyeL, eyeR]) {
      const ball = new THREE.Mesh(new THREE.SphereGeometry(0.0118, 24, 16), new THREE.MeshPhysicalMaterial({ color: "#f4f1ec", roughness: 0.15, clearcoat: 1 }));
      ball.position.copy(e);
      const iris = new THREE.Mesh(new THREE.CircleGeometry(0.0055, 24), new THREE.MeshStandardMaterial({ color: "#3b2a1e", roughness: 0.3 }));
      iris.position.set(0, 0, 0.0117);
      ball.add(iris);
      group.add(ball);
    }
  }

  // --- волосы: кожа головы выше линии лба, к затылку ниже ---
  const P = (i, k) => pos[i * 3 + k];
  const isHair = (i) => {
    if (lab[i] !== L.SKIN || P(i, 1) < neckY) return false;
    const back = Math.min(1, Math.max(0, (eyeMid.z - 0.03 - P(i, 2)) / 0.15));
    const side = Math.min(1, Math.abs(P(i, 0)) / 0.075);
    return P(i, 1) > eyeMid.y + (fem ? 0.04 : 0.05) - 0.075 * Math.max(back, side * 0.5) - (fem ? 0.05 * back : 0);
  };
  const hairGeo = layer(pos, tri, isHair, fem ? 0.012 : 0.006, null, 3);
  if (hairGeo) group.add(new THREE.Mesh(hairGeo, hairM));
  if (fem) { // объём волос сзади до плеч
    const head = J("head-2");
    const back = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 28), hairM);
    back.scale.set(0.085, 0.13, 0.06);
    back.position.set(0, eyeMid.y - 0.07, head.z - 0.075);
    group.add(back);
  }

  // --- одежда ---
  const it = outfit;
  const longSleeve = !!(it.outer || it.dress == null);
  const top = it.dress || it.top;
  const sleeveSet = new Set([L.UARM, ...(longSleeve ? [L.LARM] : [])]);
  if (top) {
    const isTop = (i) => lab[i] === L.TOP || sleeveSet.has(lab[i]) || (it.dress && lab[i] === L.PELVIS);
    const g = layer(pos, tri, isTop, 0.005, null, fem ? 9 : 6);
    if (g) group.add(new THREE.Mesh(g, fabric(top.color, 0.8, 0.5)));
  }
  if (it.dress) { // юбка: конус от бёдер до колен
    const hip = J("l-upper-leg"), knee = J("l-knee");
    let hipR = 0;
    for (let i = 0; i < nv; i++) if (Math.abs(P(i, 1) - hip.y) < 0.02 && (lab[i] === L.THIGH || lab[i] === L.PELVIS)) hipR = Math.max(hipR, Math.hypot(P(i, 0), (P(i, 2) - hip.z) * 1.25));
    const y0 = waistY - 0.03, y1 = knee.y - 0.06;
    const pts = [];
    for (let k = 0; k <= 12; k++) {
      const t = k / 12;
      pts.push(new THREE.Vector2(hipR * (0.9 + 0.12 * Math.sin(Math.min(1, t * 2.2) * Math.PI / 2)) + t * 0.07 + 0.006, y0 + (y1 - y0) * t));
    }
    const skirt = new THREE.Mesh(new THREE.LatheGeometry(pts, 64), fabric(it.dress.color, 0.75, 0.6));
    skirt.material.side = THREE.DoubleSide;
    skirt.scale.z = 0.8;
    skirt.position.z = hip.z;
    group.add(skirt);
  } else if (it.bottom) {
    const isBottom = (i) => lab[i] === L.PELVIS || lab[i] === L.THIGH || lab[i] === L.SHIN || (lab[i] === L.TOP && P(i, 1) < waistY + 0.03);
    const g = layer(pos, tri, isBottom, 0.008, null, 6);
    if (g) group.add(new THREE.Mesh(g, fabric(it.bottom.color, 0.85, 0.45)));
  }
  if (it.outer) { // распахнутый жакет/пальто: по центру спереди видна рубашка
    const chestZ = J("neck").z;
    const open = (a, b, c) => [a, b, c].every((i) => {
      const y = P(i, 1), x = Math.abs(P(i, 0)), z = P(i, 2);
      if (z < chestZ || y < waistY + 0.02) return false;
      const t = Math.min(1, (y - waistY) / (neckY - waistY));
      return x < 0.012 + 0.07 * t;
    });
    const isOuter = (i) => lab[i] === L.TOP || lab[i] === L.UARM || lab[i] === L.LARM || lab[i] === L.PELVIS;
    const puff = /Пуховик/i.test(it.outer.name || ""), coat = /Пальто|Тренч|Плащ/i.test(it.outer.name || "");
    const g = layer(pos, tri, isOuter, puff ? 0.03 : coat ? 0.02 : 0.015, open, puff ? 14 : 10);
    if (g) {
      const mat = fabric(it.outer.color, 0.8, 0.4);
      mat.side = THREE.DoubleSide;
      group.add(new THREE.Mesh(g, mat));
      // полы жакета/пальто ниже талии, спереди разрез
      let rx = 0, z0 = Infinity, z1 = -Infinity;
      for (let i = 0; i < nv; i++) {
        if (Math.abs(P(i, 1) - waistY) > 0.015 || !(lab[i] === L.TOP || lab[i] === L.PELVIS)) continue;
        rx = Math.max(rx, Math.abs(P(i, 0))); z0 = Math.min(z0, P(i, 2)); z1 = Math.max(z1, P(i, 2));
      }
      const long = /Пальто|Тренч|Плащ/i.test(it.outer.name || "");
      const yEnd = long ? J("l-knee").y - 0.04 : J("l-upper-leg").y - 0.1;
      const r0 = rx + 0.016, pts = [];
      for (let k = 0; k <= 10; k++) {
        const t = k / 10;
        pts.push(new THREE.Vector2(r0 * (1 + 0.16 * Math.sin(Math.min(1, t * 2) * Math.PI / 2)) + (long ? t * 0.04 : 0), waistY + 0.01 - (waistY + 0.01 - yEnd) * t));
      }
      const hem = new THREE.Mesh(new THREE.LatheGeometry(pts, 56, 0.22, Math.PI * 2 - 0.44), mat);
      hem.scale.z = (z1 - z0 + 0.03) / (2 * r0);
      hem.position.z = (z0 + z1) / 2;
      group.add(hem);
    }
  }
  if (it.acc && /Галстук/.test(it.acc.name || "")) {
    let zf = -1;
    for (let i = 0; i < nv; i++) if (Math.abs(P(i, 0)) < 0.015 && Math.abs(P(i, 1) - (neckY - 0.12)) < 0.02 && lab[i] === L.TOP) zf = Math.max(zf, P(i, 2));
    const tie = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.34, 0.006), fabric(it.acc.color, 0.45, 0.3));
    tie.position.set(0, neckY - 0.22, zf + 0.012);
    tie.rotation.x = -0.12;
    group.add(tie);
  }
  if (it.shoes) {
    const ankle = J("l-ankle").y;
    const isShoe = (i) => lab[i] === L.FOOT || (lab[i] === L.SHIN && P(i, 1) < ankle + 0.025);
    const g = layer(pos, tri, isShoe, 0.007, null, 3);
    if (g) group.add(new THREE.Mesh(g, new THREE.MeshPhysicalMaterial({ color: it.shoes.color, roughness: 0.35, clearcoat: 0.6, clearcoatRoughness: 0.4 })));
  }

  // --- рост и пол ---
  body.computeBoundingBox();
  const bb = body.boundingBox;
  const k = (height / 100) / (bb.max.y - bb.min.y);
  group.scale.setScalar(k);
  group.position.y = -bb.min.y * k;
  group.userData.headY = (eyeMid.y - bb.min.y) * k + 0.03;
  group.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return group;
}
