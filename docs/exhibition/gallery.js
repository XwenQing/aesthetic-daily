"use strict";

const { files, translations } = exhibition;
const get = id => document.getElementById(id);
const language = get("language");
const art = get("art");
const viewer = get("viewer");
const pan = get("pan");
const detail = get("detail");
const params = new URLSearchParams(location.search);
const requested = params.get("lang");
const locale = navigator.language.split("-")[0].toLowerCase();
const available = code => Object.hasOwn(translations, code);
let lang = available(requested) ? requested : available(locale) ? locale : "zh";
let index = Math.max(0, files.findIndex((_, i) => String(i + 1) === params.get("work")));
const source = i => "exhibition/images/" + files[i];
const number = i => String(i + 1).padStart(2, "0");

function label(element, text) {
  element.setAttribute("aria-label", text);
  element.title = text;
}

for (const [key, data] of Object.entries(translations)) {
  const option = new Option(data.name, key);
  option.lang = data.lang;
  language.add(option);
}

const thumbnails = files.map((_, i) => {
  const button = document.createElement("button");
  const image = new Image();
  image.alt = "";
  image.decoding = "async";
  image.fetchPriority = "low";
  button.append(image);
  button.addEventListener("click", () => show(i));
  get("thumbs").append(button);
  return button;
});

function localize() {
  const copy = translations[lang];
  const { ui } = copy;
  document.documentElement.lang = copy.lang;
  document.title = copy.title + (lang === "zh" ? " · A Breath Apart — 审美日更" : " — Aesthetic Daily");
  document.querySelector('meta[name="description"]').content = copy.intro;
  language.value = lang;
  get("language-name").textContent = copy.name;
  get("title").textContent = copy.title;
  const sub = get("subtitle");
  sub.lang = lang === "zh" ? "en" : "zh-Hans";
  sub.textContent = lang === "zh" ? translations.en.title : translations.zh.title;
  const intro = get("introduction");
  intro.textContent = copy.intro;
  if (lang === "zh") {
    const second = document.createElement("span");
    second.textContent = copy.intro.slice(copy.intro.indexOf("。") + 1);
    intro.textContent = copy.intro.slice(0, copy.intro.indexOf("。") + 1);
    intro.append(second);
  }
  label(language, ui.language);
  label(get("github"), ui.repo);
  label(get("close"), ui.close);
  get("thumbs").setAttribute("aria-label", ui.index);
  get("retry").textContent = ui.retry;
  get("original").textContent = ui.original + " ↗";
  document.querySelectorAll("[data-step]").forEach(button => {
    label(button, button.dataset.step === "1" ? ui.next : ui.previous);
  });
  thumbnails.forEach((button, i) => label(button, number(i) + " · " + copy.works[i][0]));
}

// Keep direct links language- and work-specific without adding a history entry per click.
function show(i, updateAddress = true) {
  index = (i + files.length) % files.length;
  const { works, ui } = translations[lang];
  const [name, note, description] = works[index];
  const src = source(index);
  if (art.getAttribute("src") !== src) {
    get("open").setAttribute("aria-busy", "true");
    get("retry").hidden = true;
    art.src = src;
  }
  art.alt = description;
  get("number").textContent = number(index);
  get("work-title").textContent = name;
  get("caption").textContent = note;
  get("viewer-title").textContent = number(index) + " / 04　" + name;
  get("original").href = src;
  label(get("open"), ui.open + " · " + name);
  thumbnails.forEach((button, j) => {
    if (index === j) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  });
  if (viewer.open) displayDetail();
  if (updateAddress) {
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    url.searchParams.set("work", index + 1);
    if (location.protocol !== "file:") history.replaceState(null, "", url);
  }
}

// Show the selected PNG first, then reuse each full image for its small preview.
function loadPreviews() {
  thumbnails.forEach((button, i) => {
    const image = button.firstElementChild;
    if (!image.hasAttribute("src")) image.src = source(i);
  });
}

art.addEventListener("load", () => {
  get("open").removeAttribute("aria-busy");
  get("retry").hidden = true;
  loadPreviews();
  if (!thumbnails[index].firstElementChild.naturalWidth) {
    thumbnails[index].firstElementChild.src = art.src;
  }
});
art.addEventListener("error", () => {
  get("open").removeAttribute("aria-busy");
  get("retry").hidden = false;
  loadPreviews();
});
get("retry").addEventListener("click", () => {
  art.removeAttribute("src");
  show(index);
});
language.addEventListener("change", () => {
  lang = language.value;
  localize();
  show(index);
  language.blur();
});
document.querySelectorAll("[data-step]").forEach(button => {
  button.addEventListener("click", () => show(index + Number(button.dataset.step)));
});
document.addEventListener("keydown", event => {
  if (event.target === language || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
  event.preventDefault();
  show(index + (event.key === "ArrowRight" ? 1 : -1));
});

function setZoom(zoom, x = 0.5, y = 0.5) {
  pan.classList.toggle("zoomed", zoom);
  const ui = translations[lang].ui;
  get("zoom").textContent = zoom ? ui.fit : ui.zoom;
  get("zoom").setAttribute("aria-pressed", String(zoom));
  if (zoom) {
    pan.scrollLeft = x * pan.scrollWidth - pan.clientWidth / 2;
    pan.scrollTop = y * pan.scrollHeight - pan.clientHeight / 2;
  }
}
function displayDetail() {
  detail.src = art.src;
  detail.alt = art.alt;
  setZoom(false);
}
get("open").addEventListener("click", () => {
  if (!get("retry").hidden) return;
  viewer.showModal();
  displayDetail();
});
get("close").addEventListener("click", () => viewer.close());
get("zoom").addEventListener("click", () => setZoom(!pan.classList.contains("zoomed")));
viewer.addEventListener("close", () => setZoom(false));
detail.addEventListener("click", event => {
  if (dragged) return;
  if (pan.classList.contains("zoomed")) return setZoom(false);
  const rect = detail.getBoundingClientRect();
  const scale = Math.min(rect.width / detail.naturalWidth, rect.height / detail.naturalHeight);
  if (!scale || !Number.isFinite(scale)) return;
  const x = (event.clientX - rect.left - rect.width / 2) / (detail.naturalWidth * scale) + 0.5;
  const y = (event.clientY - rect.top - rect.height / 2) / (detail.naturalHeight * scale) + 0.5;
  if (x >= 0 && x <= 1 && y >= 0 && y <= 1) setZoom(true, x, y);
});

// Mouse drag in the magnified view. Touch panning uses browser scrolling.
let dragStart;
let dragged = false;
pan.addEventListener("pointerdown", event => {
  dragged = false;
  if (event.pointerType !== "mouse" || event.button !== 0 || !pan.classList.contains("zoomed")) return;
  dragStart = { x: event.clientX, y: event.clientY, left: pan.scrollLeft, top: pan.scrollTop };
});
pan.addEventListener("pointermove", event => {
  if (!dragStart || !event.buttons) return;
  const dx = dragStart.x - event.clientX;
  const dy = dragStart.y - event.clientY;
  if (!dragged && Math.hypot(dx, dy) < 4) return;
  dragged = true;
  pan.setPointerCapture(event.pointerId);
  pan.scrollTo(dragStart.left + dx, dragStart.top + dy);
});
for (const end of ["pointerup", "pointercancel"]) {
  pan.addEventListener(end, () => { dragStart = null; });
}

for (const surface of [get("open"), pan]) {
  let start;
  surface.addEventListener("touchstart", event => {
    start = event.touches.length === 1 && !pan.classList.contains("zoomed") ? event.touches[0] : null;
  }, { passive: true });
  surface.addEventListener("touchend", event => {
    if (!start) return;
    const dx = event.changedTouches[0].clientX - start.clientX;
    const dy = event.changedTouches[0].clientY - start.clientY;
    start = null;
    if (Math.abs(dx) > 44 && Math.abs(dx) > 1.6 * Math.abs(dy)) {
      if (event.cancelable) event.preventDefault();
      show(index + (dx < 0 ? 1 : -1));
    }
  }, { passive: false });
}
localize();
show(index, false);
