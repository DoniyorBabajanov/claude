import { ITEMS, SHOPS, SEASONS, RATES, CURRENCY, STYLE_NAMES } from "./data.js";
import { initViewer, showMannequin, loadModel, setView, toggleRotate } from "./viewer.js";
import { buildFace, preloadFace } from "./avatar.js";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

const state = {
  photo: null, analysis: null, outfits: [], active: 0,
  currency: safeGet("cur") || "UZS", cart: [], backend: false, job: null, face: null, img: null,
};

function safeGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function safeSet(k, v) { try { localStorage.setItem(k, v); } catch {} }

// ---------- деньги ----------
function money(usd) {
  const c = CURRENCY[state.currency];
  let v = usd * RATES[state.currency];
  v = c.dec ? v : Math.round(v / c.round) * c.round;
  const s = v.toLocaleString("ru-RU", { minimumFractionDigits: c.dec, maximumFractionDigits: c.dec });
  return state.currency === "USD" || state.currency === "EUR" ? `${c.sign}${s}` : `${s} ${c.sign}`;
}

// ---------- анализ фото ----------
function rgb2hsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2;
  let h = 0, s = 0;
  if (mx !== mn) {
    const d = mx - mn;
    s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
    h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    h *= 60;
  }
  return { h, s, l };
}
const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");

// Похоже ли на кожу (классическое правило для RGB + YCbCr).
function isSkin(r, g, b) {
  const cb = 128 - 0.1687 * r - 0.3313 * g + 0.5 * b;
  const cr = 128 + 0.5 * r - 0.4187 * g - 0.0813 * b;
  return r > 60 && g > 30 && b > 15 && r > g && r > b && r - Math.min(g, b) > 12 && cr > 135 && cr < 180 && cb > 85 && cb < 135;
}

function analyzeImage(img) {
  const W = 240, H = Math.round((img.naturalHeight / img.naturalWidth) * W);
  const cv = document.createElement("canvas");
  cv.width = W; cv.height = H;
  const ctx = cv.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, W, H);
  const px = ctx.getImageData(0, 0, W, H).data;
  const at = (x, y) => { const i = (y * W + x) * 4; return [px[i], px[i + 1], px[i + 2]]; };

  // 1) находим лицо: самая «кожаная» область в верхней половине кадра.
  const cell = 8, cols = Math.floor(W / cell), rows = Math.floor(H / 2 / cell);
  let best = null;
  const grid = [];
  for (let gy = 0; gy < rows; gy++) for (let gx = 0; gx < cols; gx++) {
    let n = 0;
    for (let y = gy * cell; y < gy * cell + cell; y++) for (let x = gx * cell; x < gx * cell + cell; x++) if (isSkin(...at(x, y))) n++;
    grid.push(n / (cell * cell));
  }
  // окно 4x5 клеток — примерно лицо
  for (let gy = 0; gy + 5 <= rows; gy++) for (let gx = 0; gx + 4 <= cols; gx++) {
    let sum = 0;
    for (let y = gy; y < gy + 5; y++) for (let x = gx; x < gx + 4; x++) sum += grid[y * cols + x];
    const centerBias = 1 - Math.abs(gx + 2 - cols / 2) / cols;
    const score = sum * (0.7 + 0.3 * centerBias);
    if (!best || score > best.score) best = { score, gx, gy };
  }
  const face = best && best.score > 4
    ? { x: best.gx * cell, y: best.gy * cell, w: 4 * cell, h: 5 * cell }
    : { x: W * 0.35, y: H * 0.12, w: W * 0.3, h: H * 0.18 };

  // 2) цвет кожи: медиана пикселей кожи внутри лица
  const skinPx = [];
  for (let y = face.y; y < face.y + face.h; y++) for (let x = face.x; x < face.x + face.w; x++) {
    const p = at(Math.min(W - 1, x | 0), Math.min(H - 1, y | 0));
    if (isSkin(...p)) skinPx.push(p);
  }
  const med = (arr) => {
    if (!arr.length) return [190, 150, 125];
    return [0, 1, 2].map((k) => arr.map((p) => p[k]).sort((a, b) => a - b)[arr.length >> 1]);
  };
  const skin = med(skinPx);

  // 3) волосы: тёмная/некожаная полоса над лицом
  const hairPx = [];
  const hy0 = Math.max(0, face.y - face.h * 0.45), hy1 = face.y + face.h * 0.1;
  for (let y = hy0 | 0; y < hy1; y++) for (let x = (face.x + face.w * 0.15) | 0; x < face.x + face.w * 0.85; x++) {
    const p = at(Math.min(W - 1, x), Math.min(H - 1, y));
    const { l } = rgb2hsl(...p);
    if (!isSkin(...p) && l < 0.55) hairPx.push(p);
  }
  const hair = med(hairPx.length > 20 ? hairPx : [[40, 30, 25]]);

  // 4) цветотип
  const S = rgb2hsl(...skin), Hh = rgb2hsl(...hair);
  const warm = skin[0] - skin[2] > 62 || (S.h > 22 && S.h < 40); // жёлто-персиковый подтон
  const contrast = Math.abs(S.l - Hh.l);
  const deep = Hh.l < 0.22;
  let season;
  if (deep && contrast > 0.35) season = warm ? "autumn" : "winter";
  else if (deep) season = "autumn";
  else season = warm ? "spring" : "summer";
  // очень тёмные волосы + высокий контраст при нейтральном подтоне — «зима»
  if (deep && contrast > 0.45 && Math.abs(skin[0] - skin[2]) < 75) season = "winter";

  return {
    skin: hex(skin), hair: hex(hair), season, warm, contrast: +contrast.toFixed(2),
    face, faceFound: !!(best && best.score > 4), W, H,
  };
}

// ---------- стилист ----------
function buildOutfits(a, p) {
  const g = p.gender;
  const cold = p.weather === "cold", cool = p.weather === "cool", hot = p.weather === "hot";
  const budgetMax = { low: 250, mid: 600, high: 5000 }[p.budget];
  const styles = [p.style, ...["classic", "casual", "evening", "sport"].filter((s) => s !== p.style)].slice(0, 3);

  const pick = (slot, style, avoid = []) => {
    let list = ITEMS.filter((i) => i.g === g && i.slot === slot && i.style.includes(style) && !avoid.includes(i.id));
    if (!list.length) list = ITEMS.filter((i) => i.g === g && i.slot === slot && !avoid.includes(i.id));
    const score = (i) =>
      (i.pal.includes(a.season) ? 10 : 0) +
      (cold ? i.warm * 2 : cool ? (i.warm >= 1 && i.warm <= 3 ? 3 : 0) : hot ? -i.warm * 3 : 0) +
      (i.price * 3 < budgetMax ? 2 : -4) + Math.random();
    return list.sort((x, y) => score(y) - score(x))[0];
  };

  const used = [];
  return styles.map((style) => {
    const o = { style, items: {} };
    const useDress = g === "f" && style === "evening";
    if (useDress) o.items.dress = pick("dress", style, used);
    else { o.items.top = pick("top", style, used); o.items.bottom = pick("bottom", style, used); }
    if (!hot) o.items.outer = pick("outer", style, used);
    o.items.shoes = pick("shoes", style, used);
    o.items.acc = pick("acc", style, used);
    Object.values(o.items).forEach((i) => i && used.push(i.id));
    o.total = Object.values(o.items).reduce((s, i) => s + (i ? i.price : 0), 0);
    o.why = explain(o, a, p);
    return o;
  });
}

function explain(o, a, p) {
  const s = SEASONS[a.season];
  const good = Object.values(o.items).filter((i) => i && i.pal.includes(a.season)).length;
  const parts = [`${good} из ${Object.values(o.items).filter(Boolean).length} вещей — из палитры «${s.name}» (${s.desc}).`];
  if (p.weather === "cold") parts.push("Утеплённый верх под холодную погоду.");
  if (p.build === "full") parts.push("Прямые силуэты и тёмный низ вытягивают фигуру.");
  if (p.build === "slim") parts.push("Многослойность добавляет объём плечам.");
  if (p.height < 168) parts.push("Один цвет верха и низа визуально добавляет рост.");
  return parts.join(" ");
}

// Магазины для вещи: 2–3 варианта, цена и наличие стабильно зависят от id.
function offers(item) {
  let h = 0;
  for (const ch of item.id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const fit = SHOPS.filter((s) => !(item.g === "m" && s.id === "s4") && !(item.g === "f" && s.id === "s3"));
  const n = 2 + (h % 2);
  return fit.map((s, k) => ({ s, k }))
    .sort((x, y) => ((h >> x.k) & 7) - ((h >> y.k) & 7))
    .slice(0, n)
    .map(({ s, k }) => {
      const f = 0.88 + (((h >> (k * 3)) & 15) / 15) * 0.3;
      return { shop: s, price: Math.round(item.price * f), stock: ((h >> (k + 2)) & 3) === 0 ? "под заказ" : "в наличии" };
    })
    .sort((a, b) => a.price - b.price);
}

// ---------- отрисовка ----------
function renderAnalysis() {
  const a = state.analysis, s = SEASONS[a.season];
  $("#analysis").innerHTML = `
    <div class="swatches">
      <div><span class="dot" style="background:${a.skin}"></span>Кожа</div>
      <div><span class="dot" style="background:${a.hair}"></span>Волосы</div>
      <div><span class="dot">${a.warm ? "☀" : "❄"}</span>${a.warm ? "Тёплый подтон" : "Холодный подтон"}</div>
    </div>
    <p class="season">Цветотип: <b>${s.name}</b> — ${s.desc}${a.faceFound ? "" : " <small>(лицо не найдено точно — проверьте цвета вручную)</small>"}</p>
    <div class="palette">${s.colors.map((c) => `<span style="background:${c}" title="${c}"></span>`).join("")}</div>
    <details><summary>Поправить вручную</summary>
      <label>Кожа <input type="color" id="fixSkin" value="${a.skin}"></label>
      <label>Волосы <input type="color" id="fixHair" value="${a.hair}"></label>
      <label>Цветотип <select id="fixSeason">${Object.entries(SEASONS).map(([k, v]) => `<option value="${k}" ${k === a.season ? "selected" : ""}>${v.name}</option>`).join("")}</select></label>
    </details>`;
  $("#fixSkin").oninput = (e) => { a.skin = e.target.value; draw3D(); };
  $("#fixHair").oninput = (e) => { a.hair = e.target.value; draw3D(); };
  $("#fixSeason").onchange = (e) => { a.season = e.target.value; renderAnalysis(); generate(); };
}

function renderOutfits() {
  $("#outfits").innerHTML = state.outfits.map((o, i) => `
    <button class="look ${i === state.active ? "on" : ""}" data-i="${i}">
      <span class="look-name">Образ ${i + 1}: ${STYLE_NAMES[o.style]}</span>
      <span class="look-colors">${Object.values(o.items).filter(Boolean).map((it) => `<i style="background:${it.color}"></i>`).join("")}</span>
      <span class="look-price">от ${money(o.total)}</span>
    </button>`).join("");
  $$("#outfits .look").forEach((b) => (b.onclick = () => { state.active = +b.dataset.i; renderOutfits(); renderItems(); draw3D(); }));
  renderItems();
}

const SLOT = { outer: "Верхний слой", top: "Верх", dress: "Платье", bottom: "Низ", shoes: "Обувь", acc: "Аксессуар" };

function renderItems() {
  const o = state.outfits[state.active];
  $("#why").textContent = o.why;
  $("#items").innerHTML = Object.entries(o.items).filter(([, i]) => i).map(([slot, it]) => `
    <article class="item">
      <div class="item-head"><span class="sw" style="background:${it.color}"></span>
        <div><small>${SLOT[slot]}</small><h4>${it.name}</h4></div></div>
      <ul class="offers">${offers(it).map((of) => `
        <li><div><b>${of.shop.name}</b> <span class="muted">★ ${of.shop.rating} · ${of.shop.address}</span><br>
          <span class="${of.stock === "в наличии" ? "ok" : "warn"}">${of.stock}</span> ·
          <span class="muted">доставка ${of.shop.delivery.courier ? money(of.shop.delivery.courier) : "бесплатно"}, ${of.shop.days} дн.${of.shop.delivery.pickup === 0 ? " · самовывоз бесплатно" : ""}</span></div>
          <div class="buy"><b>${money(of.price)}</b><button data-add="${it.id}|${of.shop.id}|${of.price}">В корзину</button></div></li>`).join("")}
      </ul></article>`).join("");
  $$("[data-add]").forEach((b) => (b.onclick = () => {
    const [id, shop, price] = b.dataset.add.split("|");
    state.cart.push({ id, shop, price: +price });
    renderCart(); toast("Добавлено в корзину");
  }));
  $("#buyLook").onclick = () => {
    Object.values(o.items).filter(Boolean).forEach((it) => { const of = offers(it)[0]; state.cart.push({ id: it.id, shop: of.shop.id, price: of.price }); });
    renderCart(); toast("Весь образ в корзине (лучшие цены)");
  };
}

function renderCart() {
  $("#cartCount").textContent = state.cart.length;
  const goods = state.cart.reduce((s, c) => s + c.price, 0);
  const shops = [...new Set(state.cart.map((c) => c.shop))];
  const method = $("input[name=del]:checked")?.value || "courier";
  const delivery = method === "courier" ? shops.reduce((s, id) => s + SHOPS.find((x) => x.id === id).delivery.courier, 0) : 0;
  $("#cartList").innerHTML = state.cart.length ? state.cart.map((c, i) => {
    const it = ITEMS.find((x) => x.id === c.id), sh = SHOPS.find((x) => x.id === c.shop);
    return `<li><span class="sw" style="background:${it.color}"></span><div>${it.name}<br><small class="muted">${sh.name}</small></div><b>${money(c.price)}</b><button class="x" data-rm="${i}" aria-label="Убрать">×</button></li>`;
  }).join("") : `<li class="muted">Корзина пуста</li>`;
  $$("[data-rm]").forEach((b) => (b.onclick = () => { state.cart.splice(+b.dataset.rm, 1); renderCart(); }));
  $("#sumGoods").textContent = money(goods);
  $("#sumDel").textContent = delivery ? money(delivery) : "бесплатно";
  $("#sumAll").textContent = money(goods + delivery);
  $("#checkout").disabled = !state.cart.length;
}

function toast(t) {
  const el = $("#toast"); el.textContent = t; el.classList.add("on");
  clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("on"), 1800);
}

// ---------- 3D ----------
const DEFAULT_OUTFIT = { outer: { color: "#1F2A44" }, top: { color: "#A9C4E0" }, bottom: { color: "#1F2A44" }, shoes: { color: "#111" } };

// Бесплатная 3D-модель: лицо из фото на 3D-голове, тело по анкете.
async function makeFaceModel() {
  const box = $("#realStatus");
  if (!state.img) { box.textContent = "Сначала загрузите фото выше."; return; }
  $("#makeReal").disabled = true;
  box.textContent = "Строю 3D-модель по фото…";
  try {
    const face = await buildFace(state.img);
    if (!face) {
      box.textContent = "На фото не нашлось лица. Нужен снимок, где лицо видно спереди и хорошо освещено.";
      return;
    }
    state.face?.geometry.dispose(); state.face?.texture.dispose();
    state.face = face;
    state.job = null;
    draw3D();
    setView("front");
    box.textContent = "Готово: 3D-модель с вашим лицом. Вращайте пальцем или мышью, переключайте образы ниже.";
  } catch (e) {
    console.error(e);
    box.textContent = "Не получилось построить модель: " + (e.message || e);
  } finally {
    $("#makeReal").disabled = false;
  }
}

function draw3D() {
  if (state.job?.model) return;
  const p = prefs();
  const outfit = state.outfits[state.active]?.items || DEFAULT_OUTFIT;
  showMannequin({ skin: state.face?.skin || state.analysis.skin, hair: state.analysis.hair, height: p.height, build: p.build, gender: p.gender, outfit, face: state.face });
}

function outfitPrompt() {
  const o = state.outfits[state.active];
  if (!o) return ""; // образы ещё не подобраны — одежда как на фото
  const who = prefs().gender === "f" ? "woman" : "man";
  const en = (it) => it ? `${it.name} (colour ${it.color})` : "";
  return `Realistic ${who} wearing: ${Object.values(o.items).filter(Boolean).map(en).join("; ")}. Keep the face, skin tone and hair from the photo. Natural fabric texture.`;
}

async function makeMeshyModel() {
  const box = $("#realStatus");
  if (!state.photo) { box.textContent = "Сначала загрузите фото выше."; return; }
  $("#makeMeshy").disabled = true;
  box.textContent = "Отправляю фото…";
  try {
    const r = await fetch("api/model", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ photo: state.photo, outfit: outfitPrompt(), code: $("#accessCode").value }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.status);
    state.job = { id: d.job };
    pollJob();
  } catch (e) {
    box.textContent = "Не получилось: " + e.message;
    $("#makeMeshy").disabled = false;
  }
}

async function pollJob() {
  const box = $("#realStatus");
  const r = await fetch(`api/model/${state.job.id}`);
  const j = await r.json();
  if (j.status === "SUCCEEDED" && j.model) {
    box.textContent = "Готово! Загружаю 3D-модель…";
    state.job.model = j.model;
    await loadModel(j.model);
    box.textContent = "Реалистичная модель по вашему фото. Вращайте пальцем или мышью.";
    $("#makeMeshy").disabled = false;
    return;
  }
  if (["FAILED", "CANCELED", "ERROR"].includes(j.status)) {
    box.textContent = "Ошибка: " + (j.error || j.status);
    $("#makeMeshy").disabled = false;
    return;
  }
  box.innerHTML = `Строю 3D-модель по фото… ${j.progress || 0}% <small class="muted">(обычно 2–4 минуты)</small><progress max="100" value="${j.progress || 0}"></progress>`;
  setTimeout(pollJob, 4000);
}

// ---------- поток ----------
function prefs() {
  return {
    gender: $("#gender").value, height: +$("#height").value, build: $("#build").value,
    style: $("#style").value, weather: $("#weather").value, budget: $("#budget").value,
  };
}

function generate() {
  if (!state.analysis) return;
  state.outfits = buildOutfits(state.analysis, prefs());
  state.active = 0;
  state.job = state.job?.model ? state.job : null;
  $("#result").hidden = false;
  renderOutfits();
  draw3D();
}

function loadPhoto(file) {
  if (!file || !/^image\/(jpeg|png|webp)/.test(file.type)) return toast("Нужно фото JPG или PNG");
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => {
      // уменьшаем до 1600px и сохраняем как JPEG — для анализа и отправки
      const k = Math.min(1, 1600 / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      state.photo = c.toDataURL("image/jpeg", 0.9);
      $("#preview").src = state.photo;
      $("#preview").hidden = false;
      $("#dropHint").hidden = true;
      state.analysis = analyzeImage(img);
      state.job = null;
      state.img = img;
      makeFaceModel(); // бесплатно и сразу: лицо из фото на 3D-модели
      renderAnalysis();
      $("#go").disabled = false;
      $("#analysisBox").hidden = false;
    };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
}

function setupCheckout() {
  const dlg = $("#payDlg");
  $("#checkout").onclick = () => { $("#payTotal").textContent = $("#sumAll").textContent; dlg.showModal(); };
  $("#payForm").onsubmit = (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const card = String(f.get("card")).replace(/\s/g, "");
    if (card.length < 16) return toast("Номер карты — 16 цифр");
    const n = "ORD-" + Date.now().toString().slice(-6);
    dlg.close();
    $("#doneText").innerHTML = `Заказ <b>${n}</b> оформлен (демо-режим, деньги не списаны).<br>Доставка: ${f.get("addr") || "самовывоз"}.`;
    $("#doneDlg").showModal();
    state.cart = []; renderCart();
  };
  $$("[data-close]").forEach((b) => (b.onclick = () => b.closest("dialog").close()));
  $$("input[name=del]").forEach((r) => (r.onchange = renderCart));
}

async function main() {
  initViewer($("#viewer"));
  $("#currency").value = state.currency;
  $("#currency").onchange = (e) => { state.currency = e.target.value; safeSet("cur", state.currency); if (state.outfits.length) renderOutfits(); renderCart(); };
  $("#file").onchange = (e) => loadPhoto(e.target.files[0]);
  const drop = $("#drop");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); loadPhoto(e.dataTransfer.files[0]); };
  $("#go").onclick = () => { generate(); $("#result").scrollIntoView({ behavior: "smooth" }); };
  $$("#prefs select, #prefs input").forEach((el) => (el.onchange = () => state.outfits.length && generate()));
  $$("[data-view]").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
  $("#spin").onclick = () => { $("#spin").classList.toggle("on", toggleRotate()); };
  $("#makeReal").onclick = makeFaceModel;
  $("#makeMeshy").onclick = makeMeshyModel;
  preloadFace();
  $("#cartBtn").onclick = () => $("#cart").scrollIntoView({ behavior: "smooth" });
  setupCheckout();
  renderCart();

  try {
    const r = await fetch("api/status");
    const st = r.ok ? await r.json() : {};
    state.backend = !!st.generation;
    $("#codeBox").hidden = !st.code;
    $("#meshyBox").hidden = !state.backend;
    if (state.backend) $("#meshyLeft").textContent = `Сегодня осталось: ${st.left}.`;
  } catch { state.backend = false; }

  // пример реалистичной модели, если есть (models/demo.glb)
  const demo = await fetch("models/demo.glb", { method: "HEAD" }).then((r) => r.ok).catch(() => false);
  if (demo) {
    await loadModel("models/demo.glb").catch(() => {});
    $("#realStatus").textContent = "Пример: реалистичная 3D-модель, построенная по одному фото.";
  } else {
    showMannequin({ outfit: DEFAULT_OUTFIT });
  }
}
main();
