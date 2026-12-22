import { frame, node } from "/workbench/frame.js";

const $ = (selector) => document.querySelector(selector);
const WORDS = {
  es: { skip: "Ir al contenido", title: "Escaparate", find: "Buscar", references: "Referencias", recipes: "Recetas", empty: "Ninguna receta con esa búsqueda", open: "Abrir", download: "Descargar", copy: "Copiar instrucción", preview: "Vista previa", construction: "Construcción", checks: "Comprobaciones", sources: "Vistas en",
    again: "Rehacer", method: "Método", modeCopy: "Copiar la composición", modeRebuild: "Reconstruir con el modelo", remake: "Rehacer", enable: "Encender Diseño", history: "Anteriores", instruction: "Instrucción", skill: "Instrucciones para agentes", source: "Código de entrada",
    light: "Luz", rhythm: "Ritmo", typography: "Tipografía", interaction: "Interacción", why: "Por qué", copied: "Copiado", frame: "Fotograma", video: (id, second) => `Vídeo ${id}, segundo ${second}`, starting: "Empezando…", parity: "Paridad", report: "Informe", result: "Resultado", queued: "En cola", running: "En marcha", done: "Hecho", error: "Con error", cancelled: "Cancelado" },
  en: { skip: "Skip to content", title: "Showcase", find: "Search", references: "References", recipes: "Recipes", empty: "No recipe fits that search", open: "Open", download: "Download", copy: "Copy instruction", preview: "Preview", construction: "Construction", checks: "Checks", sources: "Seen in",
    again: "Remake", method: "Method", modeCopy: "Copy the composition", modeRebuild: "Rebuild with the model", remake: "Remake", enable: "Turn Design on", history: "Earlier ones", instruction: "Instruction", skill: "Instructions for agents", source: "Entry code",
    light: "Light", rhythm: "Rhythm", typography: "Typography", interaction: "Interaction", why: "Why", copied: "Copied", frame: "Frame", video: (id, second) => `Video ${id}, second ${second}`, starting: "Starting…", parity: "Parity", report: "Report", result: "Result", queued: "Queued", running: "Running", done: "Done", error: "Failed", cancelled: "Cancelled" },
};
let selected, version = 0, poll, last;

async function request(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || body.detail || response.statusText);
  return body;
}
const call = (name, arguments_) => request("/api/ui/call", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, arguments: arguments_ }) });
const shell = frame({ current: "/craft/", words: WORDS, onLang: () => { document.title = `${say("title")}, Vitruvius`; search($("#query").value); if (last) showRun(last); } });
const say = (key) => WORDS[shell.lang][key];
const name = (recipe) => (shell.lang === "en" && recipe.title_en) || recipe.title;
document.title = `${say("title")}, Vitruvius`;

async function choose(id) {
  const current = ++version, moved = selected?.id !== id;
  clearTimeout(poll);
  $("#status").textContent = "";
  try {
    const recipe = await request("/api/showcase/" + id);
    if (current !== version) return;
    selected = recipe;
    $("#selected").hidden = false;
    $("#title").textContent = name(recipe);
    $("#summary").textContent = recipe.summary;
    $("#open").href = recipe.reference_url;
    $("#download").href = recipe.download_url;
    if (moved) { $("#preview").src = recipe.reference_url; $("#run").replaceChildren(); last = null; }
    $("#prompt").value = recipe.prompt;
    $("#skill").textContent = recipe.skill;
    $("#decisions").replaceChildren(...Object.entries(recipe.decisions).flatMap(([key, value]) => [node("dt", {}, say(key) || key), node("dd", {}, value)]));
    $("#implementation").replaceChildren(...recipe.implementation.map((value) => node("li", {}, value)));
    $("#checkpoints").replaceChildren(...recipe.checkpoints.map((value) => node("li", {}, value)));
    const away = (href, label) => node("a", { href, target: "_blank", rel: "noopener" }, label);
    $("#sources").replaceChildren(...recipe.sources.map((source) => node("div", { className: "source" }, node("p", {}, source.observed),
      node("div", { className: "row" }, away(source.url, say("video")(source.darwin_id, source.frame_seconds)), away(source.frame_url, say("frame"))))));
    document.querySelectorAll("#recipes button").forEach((button) => button.setAttribute("aria-current", String(button.dataset.id === id)));
    history.replaceState(null, "", "?recipe=" + id);
    const source = await request("/api/showcase/" + id + "/source");
    if (current === version) $("#source").textContent = source.text;
  } catch (error) {
    $("#status").textContent = error.message;
  }
}

async function search(query = "") {
  try {
    const found = await request("/api/showcase?query=" + encodeURIComponent(query));
    $("#recipes").replaceChildren(...found.recipes.map((recipe) => {
      const button = node("button", { type: "button", className: "h-fila" }, node("span", { className: "h-crece" }, name(recipe)));
      button.dataset.id = recipe.id;
      button.onclick = () => choose(recipe.id);
      return button;
    }));
    $("#empty").hidden = found.recipes.length > 0;
    if (!found.recipes.length) { $("#selected").hidden = true; return; }
    const desired = new URLSearchParams(location.search).get("recipe");
    await choose(found.recipes.some((recipe) => recipe.id === desired) ? desired : found.recipes[0].id);
  } catch (error) {
    $("#status").textContent = error.message;
  }
}
async function design() {
  try { const state = await call("software_modules", {}); $("#enable").hidden = state.modules.some((m) => m.module === "design" && m.enabled); } catch { $("#enable").hidden = false; }
}

let wait;
$("#query").oninput = () => { clearTimeout(wait); wait = setTimeout(() => search($("#query").value), 160); };
$("#search").onsubmit = (event) => { event.preventDefault(); clearTimeout(wait); search($("#query").value); };
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#prompt").value);
    $("#copy").textContent = say("copied");
    setTimeout(() => { $("#copy").textContent = say("copy"); }, 1400);
  } catch {
    $("#prompt").focus();
    $("#prompt").select();
  }
};
$("#enable").onclick = async () => {
  $("#enable").disabled = true;
  try { await call("software_module_set", { module: "design", enabled: true }); await design(); }
  catch (error) { $("#status").textContent = error.message; }
  finally { $("#enable").disabled = false; }
};
function showRun(run) {
  last = run;
  const links = [["report", run.report_url], ["result", run.site_url]].filter(([, url]) => url).map(([label, url]) => node("a", { className: "h-btn", href: "/design" + url, target: "_blank", rel: "noopener" }, say(label)));
  $("#run").replaceChildren(...[
    node("p", { title: run.id }, [say(run.status) || run.status, run.phase !== run.status && run.phase].filter(Boolean).join(", ")),
    run.best_score !== null && run.best_score !== undefined && node("p", {}, `${say("parity")} ${Number(run.best_score).toFixed(2)} %`),
    run.error && node("p", {}, run.error), links.length > 0 && node("div", { className: "row" }, ...links)].filter(Boolean));
}
async function progress(id, current) {
  if (current !== version) return;
  try {
    const run = await call("remake_get", { id });
    if (current !== version) return;
    showRun(run);
    if (["queued", "running"].includes(run.status) || run.running) poll = setTimeout(() => progress(id, current), 1800);
  } catch (error) {
    $("#run").textContent = error.message;
  }
}
$("#remake").onclick = async () => {
  if (!selected) return;
  const current = version;
  $("#remake").disabled = true;
  $("#run").textContent = say("starting");
  try {
    const result = await call("showcase_remake", { id: selected.id, mode: $("#mode").value });
    if (current !== version) return;
    showRun(result.remake);
    poll = setTimeout(() => progress(result.remake.id, current), 1000);
  } catch (error) {
    $("#run").textContent = error.message;
  } finally {
    $("#remake").disabled = false;
  }
};
window.addEventListener("pagehide", () => clearTimeout(poll));
design();
await search();
