// 3D-лицо по фото — бесплатно, прямо в браузере, без ключей и серверов.
// MediaPipe Face Landmarker находит 478 точек лица с глубиной; по ним строим
// сетку лица и натягиваем на неё само фото. Цвет кожи берём со щёк и лба.
import * as THREE from "three";

const base = (p) => new URL(`../vendor/mediapipe/${p}`, import.meta.url).href;
let landmarkerP, trisP;

function getLandmarker() {
  landmarkerP ??= (async () => {
    const { FilesetResolver, FaceLandmarker } = await import(base("vision_bundle.mjs"));
    const files = await FilesetResolver.forVisionTasks(base("wasm"));
    return FaceLandmarker.createFromOptions(files, {
      baseOptions: { modelAssetPath: base("face_landmarker.task"), delegate: "CPU" },
      runningMode: "IMAGE", numFaces: 1,
    });
  })();
  landmarkerP.catch(() => (landmarkerP = null));
  return landmarkerP;
}
const getTris = () => (trisP ??= fetch(base("face_tris.json")).then((r) => r.json()));

// Заранее грузим модель (≈4 МБ), чтобы кнопка срабатывала быстрее.
export function preloadFace() { getLandmarker().catch(() => {}); getTris().catch(() => {}); }

const med = (arr) => [0, 1, 2].map((k) => arr.map((p) => p[k]).sort((a, b) => a - b)[arr.length >> 1]);
const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");

/**
 * Строит сетку лица по фото.
 * Возвращает { geometry, texture, skin, hair?, ok } или null, если лица нет.
 * Размеры нормированы: ширина лица (скула–скула) = 1.
 */
export async function buildFace(img) {
  const [lm, tris] = await Promise.all([getLandmarker(), getTris()]);
  const W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
  // копия фото на холсте: и для текстуры, и для замера цвета
  const k = Math.min(1, 1600 / Math.max(W, H));
  const cv = document.createElement("canvas");
  cv.width = Math.round(W * k); cv.height = Math.round(H * k);
  const ctx = cv.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, cv.width, cv.height);

  const res = lm.detect(cv);
  const pts = res.faceLandmarks?.[0];
  if (!pts) return null;
  const w = cv.width, h = cv.height;
  const P = pts.slice(0, 468).map((p) => [p.x * w, p.y * h, p.z * w]);

  // выравниваем наклон головы по линии глаз
  const roll = Math.atan2(P[263][1] - P[33][1], P[263][0] - P[33][0]);
  const cos = Math.cos(-roll), sin = Math.sin(-roll);
  const cx = (P[234][0] + P[454][0]) / 2, cy = (P[234][1] + P[454][1]) / 2;
  const faceW = Math.hypot(P[454][0] - P[234][0], P[454][1] - P[234][1]);
  const s = 1 / faceW;
  const z0 = P[6][2];

  const pos = new Float32Array(468 * 3), uv = new Float32Array(468 * 2);
  P.forEach(([x, y, z], i) => {
    const dx = x - cx, dy = y - cy;
    pos[i * 3] = (dx * cos - dy * sin) * s;
    pos[i * 3 + 1] = -(dx * sin + dy * cos) * s;
    pos[i * 3 + 2] = -(z - z0) * s;
    uv[i * 2] = x / w;
    uv[i * 2 + 1] = 1 - y / h;
  });

  // край маски плавно растворяем в коже головы: альфа растёт от края к центру
  const edges = new Map();
  const key = (a, b) => (a < b ? a * 1000 + b : b * 1000 + a);
  for (let t = 0; t < tris.length; t += 3) for (let e = 0; e < 3; e++) {
    const kk = key(tris[t + e], tris[t + (e + 1) % 3]);
    edges.set(kk, (edges.get(kk) || 0) + 1);
  }
  const adj = Array.from({ length: 468 }, () => []);
  const dist = new Array(468).fill(Infinity);
  const queue = [];
  for (const [kk, n] of edges) {
    const a = Math.floor(kk / 1000), b = kk % 1000;
    adj[a].push(b); adj[b].push(a);
    if (n === 1) { dist[a] = 0; dist[b] = 0; }
  }
  for (let i = 0; i < 468; i++) if (dist[i] === 0) queue.push(i);
  while (queue.length) {
    const a = queue.shift();
    for (const b of adj[a]) if (dist[b] > dist[a] + 1) { dist[b] = dist[a] + 1; queue.push(b); }
  }
  const col = new Float32Array(468 * 4);
  for (let i = 0; i < 468; i++) {
    col.set([1, 1, 1, Math.min(1, dist[i] / 3) ** 1.5], i * 4);
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geometry.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  geometry.setAttribute("color", new THREE.BufferAttribute(col, 4));
  // MediaPipe даёт треугольники по часовой для нашей системы координат — разворачиваем
  const idx = [];
  for (let t = 0; t < tris.length; t += 3) idx.push(tris[t], tris[t + 2], tris[t + 1]);
  geometry.setIndex(idx);
  geometry.computeVertexNormals();
  // проверим направление нормалей: у кончика носа (1) нормаль должна смотреть на зрителя
  if (geometry.attributes.normal.getZ(1) < 0) {
    for (let t = 0; t < idx.length; t += 3) [idx[t + 1], idx[t + 2]] = [idx[t + 2], idx[t + 1]];
    geometry.setIndex(idx);
    geometry.computeVertexNormals();
  }

  const texture = new THREE.CanvasTexture(cv);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;

  // цвет кожи: щёки и лоб
  const sample = [];
  for (const i of [50, 280, 151, 101, 330, 108, 337]) {
    const [x, y] = P[i];
    const d = ctx.getImageData(Math.max(0, (x | 0) - 3), Math.max(0, (y | 0) - 3), 7, 7).data;
    for (let j = 0; j < d.length; j += 4) sample.push([d[j], d[j + 1], d[j + 2]]);
  }
  const skin = hex(med(sample));

  // где кончается лицо по вертикали (для причёски)
  const top = pos[10 * 3 + 1], chin = pos[152 * 3 + 1];
  return { geometry, texture, skin, top, chin, noseZ: pos[1 * 3 + 2] };
}
