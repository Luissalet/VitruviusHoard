// What this app adds to the family's gestures (space for a look, Ctrl K, tray, drag): its own actions and how to open its things in place.
import { api } from "./api.js";

const HERE = {
  project: (id) => "#/projects/" + id, "design-system": (id) => "#/tokens/" + id, reference: (id) => "#/gallery/" + id, motion: (id) => "#/motion/" + id,
  diagram: (id) => "#/open?uri=" + encodeURIComponent("hoard://vitruvius/diagram/" + id),
};
const go = (hash) => { window.location.hash = hash; };
const only = (kind) => (things) => things.length === 1 && things[0].app === "vitruvius" && things[0].kind === kind;
const none = (things) => !things.length;
const PLACES = [
  ["projects", "Aplicaciones", "Applications", "proyectos webs"], ["canvas", "Lienzo", "Canvas", "editor pagina"], ["tokens", "Sistemas de diseño", "Design systems", "estilo tema paleta tokens hoard"],
  ["library", "Biblioteca", "Library", "reglas estilos buscar"], ["gallery", "Galería", "Gallery", "referencias capturas"], ["critique", "Revisar una pantalla", "Check a screen", "critica aspecto fallos generada"],
  ["diagrams", "Diagramas", "Diagrams", "esquema flujo"], ["motion", "Movimiento", "Motion", "video animacion"], ["parity", "Comparar dos páginas", "Compare two pages", "paridad pixel"],
  ["remake", "Rehacer una web", "Remake a site", "clonar copiar"], ["audit", "Auditar un sitio", "Audit a site", "seo velocidad"], ["marks", "Probar un logotipo", "Test a logo", "marca"], ["settings", "Ajustes", "Settings", "configuracion"],
];

window.hoardGestures = Object.assign(window.hoardGestures || {}, {
  ctrlK: true,
  open(thing) {
    if (thing.app !== "vitruvius" || !HERE[thing.kind]) return false;
    go(HERE[thing.kind](thing.id));
    return true;
  },
  actions: [
    { id: "canvas", title: { es: "Abrir en el lienzo", en: "Open in the canvas" }, icon: "open", keywords: "editar edit", when: only("project"), run: (things) => go("#/canvas/" + things[0].id) },
    { id: "look", title: { es: "Revisar su aspecto", en: "Check its look" }, icon: "eye", keywords: "critica fallos generada", when: only("project"), run: (things) => go("#/critique?project=" + things[0].id) },
    { id: "mend", title: { es: "Proponer arreglos de aspecto", en: "Propose look fixes" }, icon: "ok", keywords: "corregir contraste degradado", when: only("project"), async run(things) {
      const es = document.documentElement.lang !== "en";
      const made = await api.lookFix({ id: things[0].id, lang: es ? "es" : "en" });
      if (made.proposal) go("#/canvas/" + things[0].id);
      else window.hoardGestures.toast?.(es ? "Nada que se arregle con una regla" : "Nothing a rule can fix");
    } },
    { id: "house", title: { es: "Ponerle el aspecto de la casa", en: "Give it the family's look" }, icon: "moon", keywords: "tema hoard estilo", when: only("project"), async run(things) {
      const es = document.documentElement.lang !== "en";
      const done = await api.houseApply({ project_id: things[0].id, lang: es ? "es" : "en" });
      window.hoardGestures.toast?.(done.changed ? (es ? "Tema puesto" : "Theme applied") : (es ? "Ya lo lleva" : "It already wears it"));
    } },
    { id: "new", title: { es: "Nueva aplicación", en: "New application" }, icon: "plus", keywords: "crear pagina web", when: none, run: () => go("#/projects?new") },
    { id: "new-house", title: { es: "Nueva aplicación con el aspecto de la casa", en: "New application with the family's look" }, icon: "plus", keywords: "crear hoard lista editor tablero visor", when: none, run: () => go("#/tokens") },
    ...PLACES.map(([page, es, en, keywords]) => ({ id: "go-" + page, title: { es, en }, icon: "app", keywords, when: none, run: () => go("#/" + page) })),
  ],
});
