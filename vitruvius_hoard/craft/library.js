import { frame, inline, node, prose } from "/workbench/frame.js";

const $ = (id) => document.getElementById(id);
const some = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const WORDS = {
  es: { skip: "Ir al contenido", title: "Referencias", refs: "Recetas", guides: "Guías web", scan: "Código antiguo", showcase: "Escaparate", find: "Buscar", findRefs: "Buscar recetas", findGuides: "Buscar guías", kind: "Tipo", category: "Categoría",
    allKinds: "Todos los tipos", allCategories: "Todas las categorías", path: "Carpeta o archivo", paste: "O pega el código", scanGo: "Buscar", familyGo: "Revisar toda la familia", none: "Nada con esa búsqueda", open: "Abrir", cite: "Copiar cita", css: "Copiar CSS", copied: "Copiado", preview: "Vista previa",
    use_when: "Cuándo", avoid_when: "Mejor no", why: "Por qué", accessibility: "Accesibilidad", structure: "Estructura", interaction: "Interacción", avoid: "Mejor no", standard: "Norma", check: "Comprobar", applies: "Se aplica a", value: "Valores", controls: "Controles", steps: "Pasos", views: "Vistas", section: "Corte", page: "Página", limits: "Límites", runtime: "Tecnología", license: "Licencia", palette: "Paleta", standardTitle: "Lo que debe cumplir", code: "Código", controlsIn: "Controles del estilo",
    pick: "Elegir las vistas del modelo", model: "Modelo (.glb, .gltf, .obj, .fbx, .stl, .blend)", out: "Carpeta de salida", count: "Vistas", pickGo: "Elegir vistas", picking: "Blender está probando cámaras…", picked: (n, of) => `${n} vistas elegidas entre ${of}`,
    clean: (n) => `Nada antiguo en ${some(n, "archivo", "archivos")}`, found: (n, files) => `${some(n, "patrón", "patrones")} en ${some(files, "archivo", "archivos")}`, keep: "Se queda si", line: "línea", scanning: (name, done, total) => `${name}, ${done} de ${total}`, last: (when, apps, files) => `${when}, ${apps} aplicaciones, ${files} archivos`,
    app: "Aplicación", hits: "Patrones", files: "Archivos", family: "La familia", noFamily: "La familia está sin revisar", pattern: "Patrón", apps: "Aplicaciones",
    topics: { accessibility: "Accesibilidad", "built-in-ai": "Modelos del navegador", css: "CSS", forms: "Formularios", html: "HTML", js: "JavaScript", performance: "Rendimiento", privacy: "Privacidad", security: "Seguridad", "user-experience": "Experiencia", pwa: "Aplicaciones instalables", webmcp: "Herramientas para agentes", "ui-atoms": "Piezas", "ui-behaviors": "Comportamientos", "ui-components": "Componentes", "visual-design": "Aspecto", wasm: "WebAssembly" },
    kinds: { texture: "Texturas", hero: "Portadas", scene: "Escenas 3D", "dashboard-rule": "Reglas de panel", "model-site": "Web desde un modelo 3D", scroll: "Desplazamiento", "motion-rule": "Reglas de movimiento", "ui-set": "Estilos de controles", "ui-control": "Controles", threeui: "Catálogo ThreeUI" } },
  en: { skip: "Skip to content", title: "References", refs: "Recipes", guides: "Web guides", scan: "Old code", showcase: "Showcase", find: "Search", findRefs: "Search recipes", findGuides: "Search guides", kind: "Kind", category: "Category",
    allKinds: "Every kind", allCategories: "Every category", path: "Folder or file", paste: "Or paste the code", scanGo: "Search", familyGo: "Check the whole family", none: "Nothing fits that search", open: "Open", cite: "Copy citation", css: "Copy CSS", copied: "Copied", preview: "Preview",
    use_when: "When", avoid_when: "Better not", why: "Why", accessibility: "Accessibility", structure: "Structure", interaction: "Interaction", avoid: "Better not", standard: "Standard", check: "Check", applies: "Applies to", value: "Values", controls: "Controls", steps: "Steps", views: "Views", section: "Section", page: "Page", limits: "Limits", runtime: "Technology", license: "Licence", palette: "Palette", standardTitle: "What it must meet", code: "Code", controlsIn: "Controls in the style",
    pick: "Choose the views of the model", model: "Model (.glb, .gltf, .obj, .fbx, .stl, .blend)", out: "Output folder", count: "Views", pickGo: "Choose views", picking: "Blender is trying cameras…", picked: (n, of) => `${n} views chosen out of ${of}`,
    clean: (n) => `Nothing old in ${some(n, "file", "files")}`, found: (n, files) => `${some(n, "pattern", "patterns")} in ${some(files, "file", "files")}`, keep: "It stays if", line: "line", scanning: (name, done, total) => `${name}, ${done} of ${total}`, last: (when, apps, files) => `${when}, ${apps} applications, ${files} files`,
    app: "Application", hits: "Patterns", files: "Files", family: "The family", noFamily: "The family is still unchecked", pattern: "Pattern", apps: "Applications",
    topics: { "built-in-ai": "Models in the browser", css: "CSS", html: "HTML", js: "JavaScript", pwa: "Installable applications", webmcp: "Tools for agents", "ui-atoms": "Pieces", "ui-behaviors": "Behaviours", "ui-components": "Components", "visual-design": "Look", wasm: "WebAssembly" },
    kinds: { texture: "Textures", hero: "Heroes", scene: "3D scenes", "dashboard-rule": "Dashboard rules", "model-site": "Site from a 3D model", scroll: "Scroll", "motion-rule": "Motion rules", "ui-set": "Control styles", "ui-control": "Controls", threeui: "ThreeUI catalogue" } },
};
let lang, words, chosen = null, guide = null, family = null, timer;
const TABS = ["refs", "guides", "scan"];

async function get(url, body) {
  const answer = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const value = await answer.json();
  if (!answer.ok) throw Error(typeof value.detail === "string" ? value.detail : value.error || String(answer.status));
  return value;
}
const guard = (work) => async (...args) => { try { $("status").textContent = ""; return await work(...args); } catch (error) { $("status").textContent = error.message; } };
const button = (label, press, kind = "") => { const b = node("button", { type: "button", className: "h-btn" + kind }, label); b.onclick = () => press(b); return b; };
const copy = (label, text) => button(label, async (b) => { await navigator.clipboard.writeText(text); b.textContent = words.copied; setTimeout(() => { b.textContent = label; }, 1400); });
const topic = (id) => words.topics[id] || id.replaceAll("-", " ").replace(/^./, (c) => c.toUpperCase());
const local = (url) => typeof url === "string" && url.startsWith("/");
const pick = (item, name) => (lang === "es" && item[name + "_es"]) || (lang === "en" && item[name + "_en"]) || item[name] || item[name + "_es"] || "";

function rows(target, items, current, choose, label, small, group) {
  if (!items.length) return target.replaceChildren(node("div", { className: "h-vacio" }, node("b", {}, words.none)));
  let last;
  target.replaceChildren(...items.flatMap((item) => {
    const row = node("button", { type: "button", className: "h-fila" }, node("span", { className: "h-crece", title: label(item) }, label(item)), small && node("small", {}, small(item)));
    row.setAttribute("aria-current", String(current(item)));
    row.onclick = () => { for (const other of target.querySelectorAll(".h-fila")) other.setAttribute("aria-current", String(other === row)); choose(item); };
    const heading = group && group(item);
    if (!heading || heading === last) return [row];
    last = heading;
    return [node("h2", {}, heading), row];
  }));
}

// ── recipes ──
const previewOf = (item) => ({ texture: `/api/craft/texture/${item.id}/page?lang=${lang}`, scene: `${item.reference_url}?lang=${lang}`, "motion-rule": `/craft/motion/index.html#${item.id}` })[item.kind] || (local(item.reference_url) ? item.reference_url : "");
const loadRefs = guard(async () => {
  const query = $("rq").value.trim();
  const found = await get(`/api/craft?limit=200&lang=${lang}&query=${encodeURIComponent(query)}&kind=${$("rk").value}`);
  const order = Object.keys(words.kinds);
  if (!query) found.items.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  rows($("rlist"), found.items, (i) => chosen && i.kind === chosen.kind && i.id === chosen.id, showRef, (i) => i.title, query && ((i) => words.kinds[i.kind]), !query && ((i) => words.kinds[i.kind]));
  const wanted = chosen ? found.items.find((i) => i.kind === chosen.kind && i.id === chosen.id) : null;
  if (wanted) { $("rlist").querySelector("[aria-current=true]")?.scrollIntoView({ block: "center" }); await showRef(wanted); }
  else if (found.items.length && !query) { $("rlist").querySelector(".h-fila").click(); }
});
function facts(pairs) {
  const real = pairs.filter(([, value]) => value);
  return real.length ? node("dl", { className: "facts" }, ...real.flatMap(([name, value]) => [node("dt", {}, name), node("dd", {}, ...(typeof value === "string" ? inline(value) : [value]))])) : null;
}
function knobs(item, screen) {
  if (item.kind !== "texture" || !item.controls?.length) return null;
  return node("div", { className: "knobs" }, ...item.controls.map((c) => {
    const shown = node("output", {}, String(c.default));
    const slider = node("input", { type: "range", className: "h-des", min: c.min, max: c.max, step: c.step, value: c.default });
    slider.oninput = () => { shown.textContent = slider.value; screen.contentDocument?.querySelector(".stage")?.style.setProperty(c.key, slider.value); };
    return node("label", {}, node("span", {}, (lang === "en" && c.label_en) || c.label), slider, shown);
  }));
}
function viewsForm() {
  const model = node("input", { className: "h-campo", required: true, name: "model", spellcheck: false }), out = node("input", { className: "h-campo", required: true, name: "out_dir", spellcheck: false });
  const count = node("select", { className: "h-sel" }, ...[3, 4, 5, 6].map((n) => new Option(n, n, n === 4, n === 4)));
  const go = node("button", { className: "h-btn h-btn-1" }, words.pickGo), said = node("p", { className: "quiet", role: "status" }), result = node("div");
  const form = node("form", { className: "views" }, node("label", {}, words.model, model), node("label", {}, words.out, out), node("label", {}, words.count, count), go, said);
  form.onsubmit = async (event) => {
    event.preventDefault(); go.disabled = true; said.textContent = words.picking; result.replaceChildren();
    try {
      const r = await get("/api/craft/model-views", { model: model.value.trim(), out_dir: out.value.trim(), count: +count.value });
      said.textContent = words.picked(r.chosen.length, r.candidates.length);
      result.replaceChildren(node("img", { className: "sheet", src: r.sheet_data_url, alt: words.views }), node("ol", {}, ...r.chosen.map((c) => node("li", {}, `${c.azimuth}°, ${c.elevation}°, ${c.score}`))), node("pre", {}, JSON.stringify(r.views, null, 1)));
    } catch (error) { said.textContent = error.message; } finally { go.disabled = false; }
  };
  return node("section", {}, node("h3", {}, words.pick), form, result);
}
const showRef = guard(async (item) => {
  const changed = !chosen || chosen.id !== item.id || chosen.kind !== item.kind;
  chosen = item;
  history.replaceState(null, "", `#${item.kind}/${item.id}`);
  const d = await get(`/api/craft/${item.kind}/${item.id}`);
  if (chosen !== item) return;
  const url = previewOf(item), screen = url ? node("iframe", { className: "shot", src: url, title: `${words.preview}: ${item.title}`, loading: "lazy" }) : null;
  const css = d.css || "", usage = d.usage || "";
  const summary = d.kind === "ui-control" ? pick(d, "use_when") : pick(d, "summary") || d.description || (d.kind === "motion-rule" ? d[lang] : "") || item.summary;
  const links = [url && node("a", { className: "h-btn", href: url, target: "_blank", rel: "noopener" }, words.open), !local(item.reference_url) && item.reference_url && node("a", { className: "h-btn", href: item.reference_url, target: "_blank", rel: "noopener" }, words.open), css && copy(words.css, css), usage && copy(words.code, usage), copy(words.cite, d.cite)].filter(Boolean);
  const decisions = Object.entries(d.decisions || {}).map(([key, value]) => [words[key] || key, value]);
  $("rdetail").replaceChildren(...[
    node("div", { className: "refs-top" }, node("div", {}, node("h2", {}, item.title), node("p", {}, summary)), node("div", { className: "row" }, ...links)),
    screen, screen && knobs(d, screen),
    facts([[words.check, d.check], [words.use_when, d.kind !== "ui-control" && d.use_when], [words.avoid_when, d.avoid_when], ...decisions, [words.why, d.why], [words.accessibility, typeof d.accessibility === "string" && d.accessibility],
      [words.applies, d.applies], [words.value, d.value && JSON.stringify(d.value)], [words.runtime, d.runtime], [words.interaction, d.interaction], [words.controls, d.kind !== "texture" && d.controls?.map((c) => (lang === "en" && c.label_en) || c.title || c.label || c.key).join(", ")], [words.palette, pick(d, "palette")], [words.license, d.license || d.origin?.license]]),
    d.steps && node("h3", {}, words.steps), d.steps && node("ol", {}, ...d.steps.map((s) => node("li", {}, ...inline(s)))),
    d.standard && node("h3", {}, words.standardTitle), d.standard && node("ul", {}, ...d.standard.map((s) => node("li", {}, (lang === "en" && s.en) || s.es))),
    d.kind === "model-site" && viewsForm(),
    (css || usage) && node("h3", {}, words.code), (css || usage) && node("pre", {}, css || usage),
  ].filter(Boolean));
  if (changed) $("rdetail").scrollTop = 0;
});

// ── web guides ──
const loadGuides = guard(async () => {
  const query = $("gq").value.trim(), category = $("gc").value;
  const found = await get("/api/webguide?limit=50" + (query ? "&query=" + encodeURIComponent(query) : "") + (category ? "&category=" + encodeURIComponent(category) : ""));
  if (found.categories && !category) $("gc").replaceChildren(new Option(words.allCategories, ""), ...found.categories.map((c) => new Option(`${topic(c.category)} (${c.guides})`, c.category)));
  const sorted = query ? found.guides : [...found.guides].sort((a, b) => a.category.localeCompare(b.category));
  rows($("glist"), sorted, (g) => guide === g.id, showGuide, (g) => g.title, query && ((g) => topic(g.category)), !query && ((g) => topic(g.category)));
  if (!guide && sorted.length) $("glist").querySelector(".h-fila").click();
});
const showGuide = guard(async (item) => {
  guide = item.id;
  const read = (await get("/api/webguide/" + item.id)).guides[0];
  $("gdetail").replaceChildren(node("div", { className: "row" }, copy(words.cite, read.cite)), ...prose(read.markdown));
  $("gdetail").scrollTop = 0;
});

// ── old code ──
const named = (f) => (lang === "es" && f.name_es) || (f.rule || f.id || "").replaceAll("-", " ").replace(/^./, (c) => c.toUpperCase());
const finding = (f) => node("details", { className: "find" }, node("summary", {}, node("b", {}, named(f)), node("span", {}, f.file), node("small", { className: "num" }, String(f.count))),
  node("div", {}, node("p", {}, (lang === "es" && f.native_es) || f.native || f.native_es), node("p", { className: "quiet" }, `${words.keep}: ${f.keep_when}`), node("pre", {}, f.locations.map((l) => `${words.line} ${l.line}: ${l.snippet}`).join("\n")), node("p", { className: "quiet" }, f.cite)));
$("scan-form").onsubmit = (event) => {
  event.preventDefault();
  guard(async () => {
    const path = $("sp").value.trim(), text = $("st").value;
    if (!path && !text.trim()) return $("sp").focus();
    const r = await get("/api/webguide/scan", path ? { path } : { sources: [{ name: "code.html", text }] });
    $("sres").replaceChildren(node("div", { className: "refs-top" }, node("div", {}, node("h2", {}, r.findings.length ? words.found(r.findings.length, r.files_scanned) : words.clean(r.files_scanned)))), ...r.findings.map(finding));
  })();
};
function showFamily() {
  if (!family) return;
  const r = family.report || {}, job = family.job || {};
  $("fgo").disabled = Boolean(job.running);
  $("fprog").textContent = job.running ? words.scanning(job.current || "…", job.done, job.total || "?") : job.error || "";
  if (!r.at) return $("family").replaceChildren(node("div", { className: "h-vacio" }, node("b", {}, words.noFamily)));
  const most = Math.max(1, ...r.apps.map((a) => a.hits));
  const body = node("tbody", {}, ...r.apps.map((a, n) => {
    const bar = node("i"); bar.style.width = `${(100 * a.hits) / most}%`;
    const open = node("button", { type: "button", className: "h-btn h-btn-0" }, a.app); open.setAttribute("aria-expanded", "false");
    const row = node("tr", {}, node("td", {}, open), node("td", {}, bar), node("td", { className: "num" }, String(a.hits)), node("td", { className: "num" }, String(a.files_scanned)));
    row.dataset.n = n;
    row.onclick = () => {
      const more = row.nextElementSibling?.classList.contains("open");
      if (more) row.nextElementSibling.remove(); else { const cell = node("td", {}, ...(a.top.length ? a.top.map(finding) : [words.clean(a.files_scanned)])); cell.colSpan = 4; row.after(node("tr", { className: "open" }, cell)); }
      open.setAttribute("aria-expanded", String(!more));
    };
    return row;
  }));
  $("family").replaceChildren(node("h3", {}, words.family), node("p", { className: "quiet" }, words.last(r.at.replace("T", " "), r.apps.length, r.files_scanned)),
    node("table", { className: "h-tabla bars" }, node("thead", {}, node("tr", {}, node("th", {}, words.app), node("th"), node("th", { className: "num" }, words.hits), node("th", { className: "num" }, words.files))), body),
    node("h3", {}, words.hits), node("table", { className: "h-tabla" }, node("thead", {}, node("tr", {}, node("th", {}, words.pattern), node("th", { className: "num" }, words.hits), node("th", { className: "num" }, words.apps))),
      node("tbody", {}, ...r.summary.map((s) => node("tr", { title: (lang === "es" && s.native_es) || s.native || "" }, node("td", {}, named(s)), node("td", { className: "num" }, String(s.hits)), node("td", { className: "num" }, String(s.apps)))))));
}
const loadFamily = guard(async () => {
  family = await get("/api/webguide/family"); showFamily();
  clearTimeout(timer);
  if (family.job?.running) timer = setTimeout(loadFamily, 2000);
});
$("fgo").onclick = guard(async () => { await get("/api/webguide/family/scan", {}); await loadFamily(); });

// ── frame ──
function tab(name) {
  for (const b of document.querySelectorAll("[data-tab]")) { b.setAttribute("aria-selected", String(b.dataset.tab === name)); b.tabIndex = b.dataset.tab === name ? 0 : -1; $(b.dataset.tab).hidden = b.dataset.tab !== name; }
  if (name === "refs" && !$("rlist").children.length) loadRefs();
  if (name === "guides" && !$("glist").children.length) loadGuides();
  if (name === "scan") loadFamily();
}
for (const b of document.querySelectorAll("[data-tab]")) {
  b.onclick = () => { history.replaceState(null, "", b.dataset.tab === "refs" ? location.pathname : "#" + b.dataset.tab); tab(b.dataset.tab); };
  b.onkeydown = (event) => { const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]; if (step) { const next = document.querySelector(`[data-tab=${TABS[(TABS.indexOf(b.dataset.tab) + step + 3) % 3]}]`); next.click(); next.focus(); } };
}
function kinds() { const now = $("rk").value; $("rk").replaceChildren(new Option(words.allKinds, ""), ...Object.entries(words.kinds).map(([id, name]) => new Option(name, id))); $("rk").value = now; }
const shell = frame({ current: "/craft/", words: WORDS, onLang(next) { lang = next; words = WORDS[lang]; document.title = `${words.title}, Vitruvius`; if (!shell) return; kinds(); $("gc").replaceChildren(new Option(words.allCategories, "")); loadRefs(); if ($("glist").children.length) loadGuides(); showFamily(); } });
lang = shell.lang; words = WORDS[lang]; document.title = `${words.title}, Vitruvius`; kinds();
let wait;
$("rq").oninput = () => { clearTimeout(wait); wait = setTimeout(loadRefs, 160); };
$("gq").oninput = () => { clearTimeout(wait); wait = setTimeout(loadGuides, 160); };
$("rk").onchange = loadRefs; $("gc").onchange = loadGuides;
function follow() {
  const [first, ...rest] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (first === "todos") return tab("scan");
  if (TABS.includes(first)) return tab(first);
  const known = rest.length && words.kinds[first] ? { kind: first, id: rest.join("/") } : null, listed = $("rlist").children.length;
  if (known) chosen = known;
  tab("refs");
  if (known && listed) loadRefs();
}
window.addEventListener("hashchange", follow);
follow();
