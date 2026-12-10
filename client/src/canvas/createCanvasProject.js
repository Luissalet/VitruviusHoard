import { api } from "../api.js";
import { rememberProject } from "./recentProject.js";

export function createCanvasProject({ choice, name, description, lang, uiLang = lang }) {
  if (choice) return api.templateCreate(choice.id, { name, description, style: choice.style, lang });
  const label = lang === "es" ? "Lienzo" : "Canvas";
  return api.appProjectCreate({
    template: "static-page", name, description, lang,
    files: { "pages/index.html": `<section data-vid="canvas" aria-label="${label}" style="min-height:60vh"></section>` },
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
