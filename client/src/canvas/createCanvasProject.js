import { api } from "../api.js";
import { rememberProject } from "./recentProject.js";

export function createCanvasProject({ choice, name, description, lang, uiLang = lang }) {
  if (choice) return api.templateCreate(choice.id, { name, description, style: choice.style, lang });
  const label = lang === "es" ? "Lienzo" : "Canvas";
  return api.appProjectCreate({
    template: "static-page", name, description, lang,
    files: {
      "layout.html": `<!doctype html><html lang="${lang === "es" ? "es" : "en"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{{name}}</title><link rel="stylesheet" href="/assets/style.css"></head><body>{{content}}</body></html>`,
      "pages/index.html": `<main data-vid="canvas" data-canvas-page aria-label="${label}"></main>`,
      "assets/style.css": `:root { --surface: #fff; --ink: #263231; --accent: #315a54; --line: #c4cfcc; --radius: .5rem; --space-2: .5rem; --space-3: .75rem; --space-4: 1rem; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface); color: var(--ink); font: 1rem/1.5 system-ui, sans-serif; }
[data-canvas-page] { min-height: 100vh; display: flex; flex-direction: column; align-items: flex-start; gap: var(--space-3); }
[data-canvas-page] > :is(header, section, article, form, hr) { align-self: stretch; }
button, input, select, textarea { font: inherit; }
button { padding: .45em .9em; border: 1px solid var(--accent); border-radius: var(--radius); background: var(--accent); color: white; cursor: pointer; }
:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
`,
    },
  }, uiLang);
}

export async function openCreatedCanvas(id, origin, notify) {
  if (window.location.hash !== origin) return;
  rememberProject(id);
  try {
    await api.appProjectPreview(id, { operation: "start" });
  } catch (error) {
    notify(error.message);
  }
  if (window.location.hash === origin) window.location.hash = "#/canvas/" + id;
}
