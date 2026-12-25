// 3D-просмотр: реалистичный человек (human.js) с лицом из фото (avatar.js) или готовая модель GLB.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { loadHuman, buildHuman } from "./human.js";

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

function headY() { return current?.userData.headY || 1.62; }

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
function primitiveMannequin({ skin = "#c99a7a", hair = "#1b1410", height = 175, build = "normal", gender = "m", outfit = {}, face = null }) {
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
  add(new THREE.SphereGeometry(0.115, 32, 32), skinM, 0, 1.64, 0, 0.9, 1.1, 0.98);
  const hairGeo = new THREE.SphereGeometry(0.12, 32, 16, 0, Math.PI * 2, 0, fem ? Math.PI * 0.75 : Math.PI * 0.48);
  add(hairGeo, mat(hair, 0.9), 0, 1.665, -0.008, 0.95, fem ? 1.25 : 1.05, 1.02);
  add(cap(0.05, 0.08), skinM, 0, 1.47, 0);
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

// Реалистичное тело (MakeHuman). Пока данные грузятся или если не загрузились — простой манекен.
let showToken = 0;
export async function showMannequin(opts) {
  const token = ++showToken;
  let d = null;
  try { d = await loadHuman(); } catch (e) { console.warn("human model", e); }
  if (token !== showToken) return; // пришёл более новый запрос
  if (!d) return primitiveMannequin(opts);
  const g = buildHuman(d, opts);
  const box = new THREE.Group();
  box.add(g);
  box.userData.headY = g.userData.headY;
  setObject(box);
  autoRotate = true;
}
