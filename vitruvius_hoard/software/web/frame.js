// The frame of every page of the workshop outside the design application.
import { initialLanguage, storeLanguage } from "./language.js";
// The same sections as the design screens, so the frame does not change when a module opens.
const sections = [
  [{es:'Crear',en:'Make'},[['/design/#/projects','M3 5h18v14H3zM3 9h18M7 13h4M7 16h7',{es:'Aplicaciones',en:'Applications'}],['/design/#/canvas','M4 4l6 16 2.300-6.700L19 11z',{es:'Lienzo',en:'Canvas'}],['/design/#/motion','M4 4h16v16H4zM9 8l7 4-7 4z',{es:'Movimiento',en:'Motion'}],['/design/#/diagrams','M3 4h6v5H3zM15 4h6v5h-6zM9 15h6v5H9zM6 9v3h12V9M12 12v3',{es:'Diagramas',en:'Diagrams'}],['/design/#/studies','M4 20V10M10 20V4M16 20v-7M22 20H2',{es:'Alternativas',en:'Alternatives'}]]],
  [{es:'Estilo',en:'Style'},[['/design/#/tokens','M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM16.500 13v7M13 16.500h7',{es:'Sistemas de diseño',en:'Design systems'}],['/design/#/library','M4 19.500A2.500 2.500 0 016.500 17H20M4 19.500A2.500 2.500 0 006.500 22H20V4H6.500A2.500 2.500 0 004 6.500v13z',{es:'Biblioteca',en:'Library'}],['/design/#/gallery','M4 5h16v14H4zM4 15l4-4 3 3 5-5 4 4',{es:'Galería',en:'Gallery'}],['/craft/','M6 3h12v18l-6-4-6 4zM9 8h6',{es:'Referencias',en:'References'}]]],
  [{es:'Revisar',en:'Review'},[['/design/#/critique','M9 3H5a2 2 0 00-2 2v4m18 0V5a2 2 0 00-2-2h-4m0 18h4a2 2 0 002-2v-4M3 15v4a2 2 0 002 2h4',{es:'Crítica',en:'Critique'}],['/design/#/parity','M3 5h8v14H3zM13 5h8v14h-8zM11 12h2',{es:'Paridad',en:'Parity'}],['/design/#/remake','M4 4v6h6M20 20v-6h-6M5.6 15a7 7 0 0011.9 2.4M18.4 9A7 7 0 006.5 6.6',{es:'Rehacer',en:'Remake'}],['/design/#/audit','M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-4.3-4.3M8 11h6M11 8v6',{es:'Auditoría',en:'Audit'}],['/design/#/marks','M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 3v18M4 7.5l8 4.5 8-4.5',{es:'Logotipos',en:'Logos'}],['/design/#/protocols','M5 4v16M19 4v16M5 8h14M19 12H5M5 16h14',{es:'Protocolos',en:'Protocols'}]]],
  [{es:'Taller',en:'Workshop'},[['/babel/','M5 4h11l3 3v13H5zM9 10h6M9 14h6',{es:'Documentación',en:'Documentation'}],['/theseus/','M12 3v18M3 12h18M6 6l12 12M18 6L6 18',{es:'Ingeniería inversa',en:'Reverse engineering'}],['/modules','M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',{es:'Módulos',en:'Modules'}],['/design/#/settings','M4 7h10M18 7h2M4 17h2M10 17h10M14 4v6M6 14v6',{es:'Ajustes',en:'Settings'}]]],
];
export const icon=d=>{const g=document.createElementNS('http://www.w3.org/2000/svg','svg');g.setAttribute('viewBox','0 0 24 24');for(const [k,v] of [['fill','none'],['stroke','currentColor'],['stroke-width','1.600'],['stroke-linejoin','round'],['stroke-linecap','round'],['aria-hidden','true']])g.setAttribute(k,v);const p=document.createElementNS(g.namespaceURI,'path');p.setAttribute('d',d);g.append(p);return g;};
/** The headings and links of the side, with the current one marked. */
export function navigation(lang, current) {
  return sections.flatMap(([title, links]) => {
    const heading = document.createElement('h2'); heading.textContent = title[lang];
    return [heading, ...links.map(([href, d, name]) => {
      const a = document.createElement('a'); a.href = href; if (href === current) a.setAttribute('aria-current', 'page');
      const text = document.createElement('span'); text.textContent = name[lang]; a.append(icon(d), text); return a;
    })];
  });
}

/** An element with its properties and children; falsy children are left out. */
export function node(tag, props = {}, ...children) {
  const made = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) if (name in made) made[name] = value; else made.setAttribute(name, value);
  made.append(...children.filter((child) => child !== null && child !== undefined && child !== false && child !== ""));
  return made;
}

/** The code, bold and links inside one line of text. */
export function inline(text) {
  const out = []; let from = 0;
  for (const found of text.matchAll(/`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g)) {
    if (found.index > from) out.push(text.slice(from, found.index));
    out.push(found[1] ? node("code", {}, found[1]) : found[2] ? node("b", {}, found[2]) : /^https?:/.test(found[4]) ? node("a", { href: found[4], target: "_blank", rel: "noopener" }, found[3]) : node("span", {}, ...inline(found[3])));
    from = found.index + found[0].length;
  }
  return [...out, text.slice(from)];
}
/** The blocks of a Markdown text: headings, lists, code and paragraphs. */
export function prose(markdown) {
  const out = [], lines = markdown.replace(/\r/g, "").replace(/^---\n[\s\S]*?\n---\n/, "").split("\n");
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i], fence = line.match(/^\s*(```+|~~~+)/), heading = line.match(/^(#{1,6})\s+(.*)/), item = line.match(/^\s*(?:[-*]|(\d+)\.)\s+(.*)/);
    if (!line.trim()) continue;
    if (fence) { const code = []; while (++i < lines.length && !lines[i].trim().startsWith(fence[1])) code.push(lines[i]); out.push(node("pre", {}, code.join("\n"))); continue; }
    if (heading) { out.push(node(heading[1].length < 3 ? "h2" : "h3", {}, ...inline(heading[2]))); continue; }
    if (item) {
      const tag = item[1] ? "ol" : "ul", last = out.at(-1), list = last?.localName === tag ? last : node(tag);
      if (list !== last) out.push(list);
      let text = item[2]; while (lines[i + 1]?.trim() && !/^\s*(?:[-*]|\d+\.)\s|^#|^\s*```/.test(lines[i + 1])) text += " " + lines[++i].trim();
      list.append(node("li", {}, ...inline(text))); continue;
    }
    let text = line; while (lines[i + 1]?.trim() && !/^\s*(?:[-*]|\d+\.)\s|^#|^\s*```/.test(lines[i + 1])) text += " " + lines[++i].trim();
    out.push(node("p", {}, ...inline(text)));
  }
  return out;
}

const own = { es: { sections: "Secciones", dark: "Tema oscuro", light: "Tema claro" }, en: { sections: "Sections", dark: "Dark theme", light: "Light theme" } };
/** The side of the page with its sections, language and theme. `words` fills `data-t`, `data-label` and `data-hint`. */
export function frame({ current, words, onLang }) {
  const side = document.getElementById("side"), root = document.documentElement;
  const state = { lang: initialLanguage("vitruvius.software.lang") };
  const menu = node("button", { type: "button", id: "menu", className: "h-btn h-btn-0 h-btn-i" }, icon("M4 7h16M4 12h16M4 17h16")); menu.setAttribute("aria-expanded", "false");
  const nav = node("nav"), theme = node("button", { type: "button", className: "h-btn h-btn-0 h-btn-i" }, icon("M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"));
  const languages = ["es", "en"].map((id) => { const b = node("button", { type: "button" }, id.toUpperCase()); b.onclick = () => { state.lang = id; storeLanguage(id); paint(); onLang?.(id); }; b.dataset.lang = id; return b; });
  const group = node("div", { className: "h-seg" }, ...languages); group.setAttribute("role", "group"); group.setAttribute("aria-label", "Idioma / Language");
  side.replaceChildren(node("div", { className: "brand" }, node("img", { src: "/icon.png", alt: "", width: 20, height: 20 }), node("i", { className: "h-canal" }), node("span", {}, "Vitruvius"), menu), nav, node("div", { className: "foot" }, group, theme));
  menu.onclick = () => menu.setAttribute("aria-expanded", String(side.toggleAttribute("data-open")));
  const nameTheme = () => { theme.title = own[state.lang][root.dataset.theme === "light" ? "dark" : "light"]; theme.setAttribute("aria-label", theme.title); };
  theme.onclick = () => { const light = root.dataset.theme !== "light"; if (light) root.dataset.theme = "light"; else delete root.dataset.theme; try { localStorage.setItem("vitruvius-theme", light ? "light" : "dark"); } catch { /* the choice lasts as long as the page */ } nameTheme(); };
  function paint() {
    const { lang } = state, text = words[lang];
    root.lang = lang; nav.setAttribute("aria-label", own[lang].sections); menu.setAttribute("aria-label", own[lang].sections);
    nav.replaceChildren(...navigation(lang, current));
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = text[e.dataset.t];
    for (const e of document.querySelectorAll("[data-label]")) e.setAttribute("aria-label", text[e.dataset.label]);
    for (const e of document.querySelectorAll("[data-hint]")) e.placeholder = text[e.dataset.hint];
    for (const b of languages) b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
    nameTheme();
  }
  paint();
  return state;
}
