// 3D-просмотр: манекен с лицом из фото (avatar.js) или готовая модель GLB.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

let renderer, scene, camera, controls, current, host, autoRotate = true;

export function initViewer(el) {
  host = el;
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  el.appendChild(renderer.domElement);

  scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  camera = new THREE.PerspectiveCamera(32, 1, 0.05, 50);
  camera.position.set(0, 1.25, 4.2);

  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(2.5, 4, 3);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = key.shadow.camera.bottom = -2;
  key.shadow.camera.right = key.shadow.camera.top = 2;
  key.shadow.radius = 6;
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xbfd4ff, 0.7);
  rim.position.set(-3, 2.5, -3);
  scene.add(rim);

  const floor = new THREE.Mesh(new THREE.CircleGeometry(1.6, 64), new THREE.ShadowMaterial({ opacity: 0.22 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 0.95, 0);
  controls.enableDamping = true;
  controls.minDistance = 1.2;
  controls.maxDistance = 7;
  controls.maxPolarAngle = Math.PI * 0.55;
  controls.addEventListener("start", () => (autoRotate = false));

  new ResizeObserver(resize).observe(el);
  resize();
  renderer.setAnimationLoop(() => {
    if (current && autoRotate) current.rotation.y += 0.004;
    controls.update();
    renderer.render(scene, camera);
  });
}

function resize() {
  const w = host.clientWidth, h = host.clientHeight || 420;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

function setObject(obj) {
  if (current) scene.remove(current);
  current = obj;
  scene.add(obj);
}

export function setView(name) {
  autoRotate = false;
  if (current) current.rotation.y = 0;
  if (name === "face") { // крупный план головы
    const y = headY();
    controls.target.set(0, y, 0);
    camera.position.set(0.18, y + 0.02, 1.0);
    return;
  }
  if (controls.target.y > 1.2) { controls.target.set(0, 0.95, 0); camera.position.set(0, 1.25, 4.2); }
  const d = camera.position.distanceTo(controls.target);
  const a = { front: 0, side: Math.PI / 2, back: Math.PI, three: Math.PI / 4 }[name] ?? 0;
  camera.position.set(Math.sin(a) * d, 1.25, Math.cos(a) * d);
}

function headY() {
  const head = current?.getObjectByName("head");
  if (!head) return 1.6;
  return new THREE.Box3().setFromObject(head).getCenter(new THREE.Vector3()).y;
}

export function toggleRotate() { autoRotate = !autoRotate; return autoRotate; }

export function snapshot() { return renderer.domElement.toDataURL("image/png"); }

// Реалистичная модель из файла GLB, приводим к росту ~1.8 и ставим на пол.
export function loadModel(url) {
  return new Promise((resolve, reject) => {
    new GLTFLoader().load(url, (gltf) => {
      const root = gltf.scene;
      root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      const box = new THREE.Box3().setFromObject(root);
      const size = box.getSize(new THREE.Vector3());
      const s = 1.8 / Math.max(size.y, 0.001);
      root.scale.setScalar(s);
      const b2 = new THREE.Box3().setFromObject(root);
      const c = b2.getCenter(new THREE.Vector3());
      root.position.set(-c.x, -b2.min.y, -c.z);
      const g = new THREE.Group();
      g.add(root);
      setObject(g);
      autoRotate = true;
      resolve();
    }, undefined, reject);
  });
}

// Манекен: тело из гладких форм, одежда окрашена в цвета образа.
// Голова с лицом из фото (face — результат buildFace). Единица — ширина лица.
// Сзади и сверху — гладкий череп цвета кожи и причёска цвета волос; обе формы
// «прижаты» за маску лица, чтобы нигде не проступали сквозь неё.
function depthGrid(geo) {
  const p = geo.attributes.position, idx = geo.index.array, N = 72;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (let i = 0; i < p.count; i++) {
    x0 = Math.min(x0, p.getX(i)); x1 = Math.max(x1, p.getX(i));
    y0 = Math.min(y0, p.getY(i)); y1 = Math.max(y1, p.getY(i));
  }
  const pad = 0.35; x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
  const cw = (x1 - x0) / N, ch = (y1 - y0) / N;
  const z = new Float32Array(N * N).fill(-Infinity);
  for (let t = 0; t < idx.length; t += 3) {
    const v = [0, 1, 2].map((k) => [p.getX(idx[t + k]), p.getY(idx[t + k]), p.getZ(idx[t + k])]);
    const gx0 = Math.floor((Math.min(v[0][0], v[1][0], v[2][0]) - x0) / cw), gx1 = Math.ceil((Math.max(v[0][0], v[1][0], v[2][0]) - x0) / cw);
    const gy0 = Math.floor((Math.min(v[0][1], v[1][1], v[2][1]) - y0) / ch), gy1 = Math.ceil((Math.max(v[0][1], v[1][1], v[2][1]) - y0) / ch);
    const d = (v[1][1] - v[2][1]) * (v[0][0] - v[2][0]) + (v[2][0] - v[1][0]) * (v[0][1] - v[2][1]);
    if (Math.abs(d) < 1e-9) continue;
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
  // за краем маски продолжаем поверхность наружу с наклоном назад — без ступенек
  for (let it = 0; it < 26; it++) {
    const nz = z.slice();
    for (let gy = 0; gy < N; gy++) for (let gx = 0; gx < N; gx++) {
      if (z[gy * N + gx] > -Infinity) continue;
      let s = 0, n = 0;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const v = z[(gy + dy) * N + gx + dx];
        if (gx + dx >= 0 && gx + dx < N && gy + dy >= 0 && gy + dy < N && v > -Infinity) { s += v; n++; }
      }
      if (n) nz[gy * N + gx] = s / n - 0.045;
    }
    z.set(nz);
  }
  return (x, y) => {
    const gx = Math.floor((x - x0) / cw), gy = Math.floor((y - y0) / ch);
    if (gx < 0 || gy < 0 || gx >= N || gy >= N) return -Infinity;
    return z[gy * N + gx];
  };
}

function tuckBehind(geo, depth, gap) {
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const lim = depth(p.getX(i), p.getY(i)) - gap;
    if (p.getZ(i) > lim) p.setZ(i, lim);
  }
  geo.computeVertexNormals();
  return geo;
}

function makeHead(face, skinM, hairM, fem) {
  const head = new THREE.Group();
  const faceM = new THREE.MeshStandardMaterial({
    map: face.texture, vertexColors: true, transparent: true, roughness: 0.62,
    emissive: 0xffffff, emissiveMap: face.texture, emissiveIntensity: 0.12,
  });
  const mask = new THREE.Mesh(face.geometry, faceM);
  mask.renderOrder = 2;
  head.add(mask);

  const depth = depthGrid(face.geometry);
  const midY = (face.top + face.chin) / 2, hgt = face.top - face.chin;
  // череп вместе с челюстью: эллипсоид, прижатый за маску
  const skullGeo = new THREE.SphereGeometry(1, 64, 48);
  skullGeo.scale(0.54, hgt * 0.6, 0.74);
  skullGeo.translate(0, midY + 0.04, -0.6);
  head.add(new THREE.Mesh(tuckBehind(skullGeo, depth, 0.035), skinM));
  // уши
  for (const sx of [-1, 1]) {
    const ear = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), skinM);
    ear.scale.set(0.05, 0.16, 0.1);
    ear.position.set(sx * 0.53, midY - 0.02, -0.66);
    head.add(ear);
  }
  // причёска: шапка волос от линии лба назад
  const capGeo = new THREE.SphereGeometry(1, 64, 32, 0, Math.PI * 2, 0, Math.PI * (fem ? 0.64 : 0.54));
  capGeo.rotateX(-0.5); // перед шапки выше (над лбом), зад ниже (затылок)
  capGeo.scale(0.58, hgt * 0.64, 0.79);
  capGeo.translate(0, midY + 0.06, -0.6);
  head.add(new THREE.Mesh(tuckBehind(capGeo, depth, 0.012), hairM));
  if (fem) {
    const backGeo = new THREE.SphereGeometry(1, 32, 24);
    backGeo.scale(0.56, hgt * 0.62, 0.42);
    backGeo.translate(0, midY - 0.14, -1.0);
    head.add(new THREE.Mesh(tuckBehind(backGeo, depth, 0.03), hairM));
  }
  head.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  return head;
}

export function showMannequin({ skin = "#c99a7a", hair = "#1b1410", height = 175, build = "normal", gender = "m", outfit = {}, face = null }) {
  const g = new THREE.Group();
  const mat = (c, r = 0.75) => new THREE.MeshStandardMaterial({ color: new THREE.Color(c), roughness: r, metalness: 0 });
  const add = (geo, m, x, y, z, sx = 1, sy = 1, sz = 1) => {
    const mesh = new THREE.Mesh(geo, m);
    mesh.position.set(x, y, z); mesh.scale.set(sx, sy, sz);
    mesh.castShadow = true; g.add(mesh); return mesh;
  };
  const w = { slim: 0.88, normal: 1, athletic: 1.08, full: 1.2 }[build] || 1;
  const fem = gender === "f";
  const skinM = mat(skin, 0.55);
  const outer = outfit.outer?.color, top = outfit.top?.color || outfit.dress?.color || "#ddd";
  const bottom = outfit.dress ? outfit.dress.color : (outfit.bottom?.color || "#333");
  const torsoM = mat(outer || top, 0.8), shirtM = mat(top, 0.7), legM = mat(bottom, 0.8);
  const shoeM = mat(outfit.shoes?.color || "#111", 0.4);
  const cap = (r, l) => new THREE.CapsuleGeometry(r, l, 8, 24);

  // голова, шея, волосы
  const k = height / 175;
  if (face) {
    const head = makeHead(face, skinM, mat(hair, 0.85), fem);
    head.name = "head";
    head.position.set(0, 1.67, 0.075);
    head.scale.set(0.19, 0.19 / k, 0.19); // ширина лица ≈ 15 см; рост тянет тело, но не голову
    g.add(head);
  } else {
    add(new THREE.SphereGeometry(0.115, 32, 32), skinM, 0, 1.64, 0, 0.9, 1.1, 0.98);
    const hairGeo = new THREE.SphereGeometry(0.12, 32, 16, 0, Math.PI * 2, 0, fem ? Math.PI * 0.75 : Math.PI * 0.48);
    add(hairGeo, mat(hair, 0.9), 0, 1.665, -0.008, 0.95, fem ? 1.25 : 1.05, 1.02);
  }
  add(cap(0.052, 0.12), skinM, 0, 1.5, face ? -0.01 : 0);
  // торс
  add(cap(0.17 * w, 0.38), torsoM, 0, 1.12, 0, fem ? 0.95 : 1.1, 1, 0.62);
  if (outer) add(new THREE.BoxGeometry(0.08, 0.36, 0.02), shirtM, 0, 1.25, 0.11 * w);
  if (outfit.acc && /Галстук/.test(outfit.acc.name)) add(new THREE.BoxGeometry(0.04, 0.32, 0.012), mat(outfit.acc.color, 0.5), 0, 1.22, 0.125 * w);
  // руки
  for (const s of [-1, 1]) {
    const arm = add(cap(0.05 * w, 0.52), torsoM, s * 0.25 * w * (fem ? 0.9 : 1), 1.13, 0);
    arm.rotation.z = s * 0.12;
    add(new THREE.SphereGeometry(0.045, 16, 16), skinM, s * 0.29 * w, 0.8, 0.01);
  }
  // таз и ноги
  if (outfit.dress) {
    add(new THREE.CylinderGeometry(0.17 * w, 0.27 * w, 0.62, 32), legM, 0, 0.66, 0);
    for (const s of [-1, 1]) add(cap(0.045, 0.32), skinM, s * 0.08, 0.27, 0);
  } else {
    add(cap(0.15 * w, 0.04), legM, 0, 0.9, 0, 1, 0.8, 0.62);
    for (const s of [-1, 1]) add(cap(0.065 * w, 0.72), legM, s * 0.09 * w, 0.5, 0);
  }
  for (const s of [-1, 1]) add(new THREE.BoxGeometry(0.1, 0.07, 0.24), shoeM, s * 0.09 * w, 0.035, 0.04);

  g.scale.set(1, k, 1);
  setObject(g);
  autoRotate = true;
}
