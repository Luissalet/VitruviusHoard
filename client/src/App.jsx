import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { initialLang, makeT, saveLang } from "./i18n.js";
import { Icon } from "./components/ui.jsx";
import { useCopilotRefresh } from "./copilot-hooks.js";
import Library from "./pages/Library.jsx";
import Critique from "./pages/Critique.jsx";
import Tokens from "./pages/Tokens.jsx";
import Gallery from "./pages/Gallery.jsx";
import Settings from "./pages/Settings.jsx";
import Motion from "./pages/Motion.jsx";
import Diagrams from "./pages/Diagrams.jsx";
import Projects from "./pages/Projects.jsx";
import ProjectCompare from "./pages/ProjectCompare.jsx";
import Canvas from "./pages/Canvas.jsx";
import Audit from "./pages/Audit.jsx";
import Marks from "./pages/Marks.jsx";
import Protocols from "./pages/Protocols.jsx";
import Studies from "./pages/Studies.jsx";
import Parity from "./pages/Parity.jsx";
import Remake from "./pages/Remake.jsx";
import OpenItem from "./pages/OpenItem.jsx";

const PAGES = [
  { path: "projects", key: "nav_projects", icon: "M3 5h18v14H3zM3 9h18M7 13h4M7 16h7", component: Projects, group: "make", own: true },
  { path: "canvas", key: "nav_canvas", icon: "M4 4l6 16 2.3-6.7L19 11z", component: Canvas, group: "make" },
  { path: "motion", key: "nav_motion", icon: "M4 4h16v16H4zM9 8l7 4-7 4z", component: Motion, group: "make", own: true },
  { path: "diagrams", key: "nav_diagrams", icon: "M3 4h6v5H3zM15 4h6v5h-6zM9 15h6v5H9zM6 9v3h12V9M12 12v3", component: Diagrams, group: "make", own: true },
  { path: "studies", key: "nav_studies", icon: "M4 20V10M10 20V4M16 20v-7M22 20H2", component: Studies, group: "make", own: true },
  { path: "tokens", key: "nav_tokens", icon: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM16.5 13v7M13 16.5h7", component: Tokens, group: "style", own: true },
  { path: "library", key: "nav_library", icon: "M4 19.5A2.5 2.5 0 016.5 17H20M4 19.5A2.5 2.5 0 006.5 22H20V4H6.5A2.5 2.5 0 004 6.5v13z", component: Library, group: "style", own: true },
  { path: "gallery", key: "nav_gallery", icon: "M4 5h16v14H4zM4 15l4-4 3 3 5-5 4 4", component: Gallery, group: "style", own: true },
  { path: "critique", key: "nav_critique", icon: "M9 3H5a2 2 0 00-2 2v4m18 0V5a2 2 0 00-2-2h-4m0 18h4a2 2 0 002-2v-4M3 15v4a2 2 0 002 2h4", component: Critique, group: "review", own: true },
  { path: "parity", key: "nav_parity", icon: "M3 5h8v14H3zM13 5h8v14h-8zM11 12h2", component: Parity, group: "review", own: true },
  { path: "remake", key: "nav_remake", icon: "M4 4v6h6M20 20v-6h-6M5.6 15a7 7 0 0011.9 2.4M18.4 9A7 7 0 006.5 6.6", component: Remake, group: "review", own: true },
  { path: "audit", key: "nav_audit", icon: "M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-4.3-4.3M8 11h6M11 8v6", component: Audit, group: "review", own: true },
  { path: "marks", key: "nav_marks", icon: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 3v18M4 7.5l8 4.5 8-4.5", component: Marks, group: "review", own: true },
  { path: "protocols", key: "nav_protocols", icon: "M5 4v16M19 4v16M5 8h14M19 12H5M5 16h14", component: Protocols, group: "review", own: true },
  { path: "settings", key: "nav_settings", icon: "M4 7h10M18 7h2M4 17h2M10 17h10M14 4v6M6 14v6", component: Settings, group: "more", own: true },
];
const GROUPS = [["make", { es: "Crear", en: "Make" }], ["style", { es: "Estilo", en: "Style" }], ["review", { es: "Revisar", en: "Review" }]];
// The recipes, guides and old-code search have their own page, next to the rest of the style.
const REFERENCES = { href: "/craft/", icon: "M6 3h12v18l-6-4-6 4zM9 8h6", name: { es: "Referencias", en: "References" } };
// The other two modules of the workshop have their own pages.
const MODULES = [
  { href: "/babel/", icon: "M5 4h11l3 3v13H5zM9 10h6M9 14h6", name: { es: "Documentación", en: "Documentation" } },
  { href: "/theseus/", icon: "M12 3v18M3 12h18M6 6l12 12M18 6L6 18", name: { es: "Ingeniería inversa", en: "Reverse engineering" } },
  { href: "/modules", icon: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", name: { es: "Módulos", en: "Modules" } },
];

// Not in the navigation: #/open?uri=hoard://vitruvius/... resolves a central-memory item and goes to it.
const OPEN_PAGE = { path: "open", component: OpenItem };
const COMPARE_PAGE = { path: "project-compare", component: ProjectCompare, own: true };

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);

function useHashRoute() {
  const read = () => {
    const [path] = window.location.hash.replace(/^#\/?/, "").split("?");
    const parts = path.split("/");
    return { page: parts[0] || "projects", param: parts[1] || null };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export function Toast({ message, onClose }) {
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(onClose, 5000);
    return () => clearTimeout(timer);
  }, [message, onClose]);
  if (!message) return null;
  return (
    <div className="toast" role="status" onClick={onClose}>
      {message}
    </div>
  );
}

const THEME_KEY = "vitruvius-theme";
function initialTheme() {
  try { return localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark"; } catch { return "dark"; }
}

export default function App() {
  const route = useHashRoute();
  const [lang, setLang] = useState(initialLang);
  const [theme, setTheme] = useState(initialTheme);
  const t = useMemo(() => makeT(lang), [lang]);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [menu, setMenu] = useState(false);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  useEffect(() => {
    if (theme === "light") document.documentElement.dataset.theme = "light";
    else delete document.documentElement.dataset.theme;
    try { localStorage.setItem(THEME_KEY, theme); } catch { /* the choice lasts as long as the page */ }
  }, [theme]);

  const refresh = useCallback(async () => {
    try {
      setHealth(await api.health());
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, []);
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 15000);
    return () => clearInterval(timer);
  }, [refresh]);

  useCopilotRefresh(refresh);

  const notify = useCallback((message) => setToast(message), []);
  const value = useMemo(() => ({ health, refresh, notify, t, lang, theme }), [health, refresh, notify, t, lang, theme]);

  const page = [OPEN_PAGE, COMPARE_PAGE, ...PAGES].find((item) => item.path === route.page) || PAGES[0];
  const Component = page.component;
  const es = lang === "es";
  const title = page.key ? t(page.key) : page.path === "project-compare" ? (lang === "es" ? "Comparar versiones" : "Compare revisions") : "";
  useEffect(() => { document.title = title ? `${title} - Vitruvius` : "Vitruvius"; setMenu(false); }, [title, page.key, route.param]);

  const switchLang = (next) => {
    saveLang(next);
    setLang(next);
  };
  const link = (p) => (
    <a key={p.path} href={`#/${p.path}`} className="nav-link" title={t(p.key)} aria-label={t(p.key)} aria-current={p.path === page.path ? "page" : undefined}
      onClick={() => setMenu(false)}>
      <Icon d={p.icon} />
      <span className="app-nav-name">{t(p.key)}</span>
    </a>
  );
  const outside = (m) => <a key={m.href} className="nav-link" href={m.href} title={m.name[lang]} aria-label={m.name[lang]}><Icon d={m.icon} /><span className="app-nav-name">{m.name[lang]}</span></a>;
  const body = <Component key={page.path === COMPARE_PAGE.path ? route.param : undefined} param={route.param} />;

  return (
    <AppContext.Provider value={value}>
      <div className="app-shell" data-view={page.path}>
        <aside className="app-navigation" data-open={menu || undefined}>
          <div className="app-brand">
            <img src="/icon-192.png" alt="" width="20" height="20" />
            <i className="h-canal" />
            <span className="app-brand-name">Vitruvius</span>
            <span className="app-brand-page md:hidden help">{title}</span>
            <button type="button" className="app-menu-toggle h-btn h-btn-0 h-btn-i" aria-expanded={menu} aria-label={es ? "Secciones" : "Sections"} onClick={() => setMenu(!menu)}>
              <Icon d={menu ? "M5 5l14 14M19 5L5 19" : "M4 7h16M4 12h16M4 17h16"} />
            </button>
          </div>
          <nav aria-label={es ? "Secciones" : "Sections"}>
            {GROUPS.map(([id, name]) => <React.Fragment key={id}><h2 className="app-nav-name">{name[lang]}</h2>{PAGES.filter((p) => p.group === id).map(link)}{id === "style" && outside(REFERENCES)}</React.Fragment>)}
            <h2 className="app-nav-name">{es ? "Taller" : "Workshop"}</h2>
            {MODULES.map(outside)}
            {PAGES.filter((p) => p.group === "more").map(link)}
          </nav>
          <div className="app-nav-footer">
            <div className="h-seg app-language-label" role="group" aria-label={t("language")}>
              {["es", "en"].map((id) => <button key={id} type="button" aria-pressed={lang === id} onClick={() => switchLang(id)}>{id.toUpperCase()}</button>)}
            </div>
            <button type="button" className="h-btn h-btn-0 app-language-short" onClick={() => switchLang(es ? "en" : "es")} aria-label={es ? "English" : "Español"}>{es ? "EN" : "ES"}</button>
            <button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={theme === "light" ? (es ? "Tema oscuro" : "Dark theme") : (es ? "Tema claro" : "Light theme")}
              title={theme === "light" ? (es ? "Tema oscuro" : "Dark theme") : (es ? "Tema claro" : "Light theme")} onClick={() => setTheme(theme === "light" ? "dark" : "light")}>
              <Icon size={16} d={theme === "light" ? "M20 14.5A8.5 8.5 0 019.5 4a8.5 8.5 0 1010.5 10.5z" : "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"} />
            </button>
          </div>
        </aside>
        <main className="app-main" data-canvas={page.path === "canvas" || undefined}>
          {error && (
            <div className="h-aviso" role="alert">
              <span className="h-crece">{t("unreachable")}: {error}</span>
              <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={refresh}>{t("retry")}</button>
            </div>
          )}
          {page.own || page.path === "canvas" ? body : <div className="page">{body}</div>}
        </main>
      </div>
      <Toast message={toast} onClose={() => setToast(null)} />
    </AppContext.Provider>
  );
}
