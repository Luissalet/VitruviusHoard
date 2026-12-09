import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { initialLang, makeT, saveLang } from "./i18n.js";
import { CopyButton, Icon } from "./components/ui.jsx";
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
import ProjectMemoryAction from "./components/ProjectMemoryAction.jsx";
import SharedWorkspaceAction from "./components/SharedWorkspaceAction.jsx";
import Canvas from "./pages/Canvas.jsx";
import Audit from "./pages/Audit.jsx";
import Marks from "./pages/Marks.jsx";
import Protocols from "./pages/Protocols.jsx";
import Studies from "./pages/Studies.jsx";
import Parity from "./pages/Parity.jsx";
import Remake from "./pages/Remake.jsx";
import OpenItem from "./pages/OpenItem.jsx";

const PAGES = [
  { path: "motion", key: "nav_motion", icon: "M4 4h16v16H4zM9 8l7 4-7 4z", component: Motion },
  { path: "library", key: "nav_library", icon: "M4 19.5A2.5 2.5 0 016.5 17H20M4 19.5A2.5 2.5 0 006.5 22H20V4H6.5A2.5 2.5 0 004 6.5v13z", component: Library },
  { path: "critique", key: "nav_critique", icon: "M9 3H5a2 2 0 00-2 2v4m18 0V5a2 2 0 00-2-2h-4m0 18h4a2 2 0 002-2v-4M3 15v4a2 2 0 002 2h4", component: Critique },
  { path: "audit", key: "nav_audit", icon: "M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-4.3-4.3M8 11h6M11 8v6", component: Audit },
  { path: "marks", key: "nav_marks", icon: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 3v18M4 7.5l8 4.5 8-4.5", component: Marks },
  { path: "protocols", key: "nav_protocols", icon: "M5 4v16M19 4v16M5 8h14M19 12H5M5 16h14", component: Protocols },
  { path: "studies", key: "nav_studies", icon: "M4 20V10M10 20V4M16 20v-7M22 20H2", component: Studies },
  { path: "parity", key: "nav_parity", icon: "M3 5h8v14H3zM13 5h8v14h-8zM11 12h2", component: Parity },
  { path: "remake", key: "nav_remake", icon: "M4 4v6h6M20 20v-6h-6M5.6 15a7 7 0 0011.9 2.4M18.4 9A7 7 0 006.5 6.6", component: Remake },
  { path: "tokens", key: "nav_tokens", icon: "M12 2l2.5 5 5.5.8-4 3.9.9 5.5L12 14.7 7.1 17.2l.9-5.5-4-3.9L9.5 7z", component: Tokens },
  { path: "diagrams", key: "nav_diagrams", icon: "M3 4h6v5H3zM15 4h6v5h-6zM9 15h6v5H9zM6 9v3h12V9M12 12v3", component: Diagrams },
  { path: "gallery", key: "nav_gallery", icon: "M4 5h16v14H4zM4 15l4-4 3 3 5-5 4 4", component: Gallery },
  { path: "projects", key: "nav_projects", icon: "M3 5h18v14H3zM3 9h18M7 13h4M7 16h7", component: Projects },
  { path: "canvas", key: "nav_canvas", icon: "M3 4h18v13H3zM8 21h8M12 17v4M14 8l3 3-3 3", component: Canvas },
  { path: "settings", key: "nav_settings", icon: "M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-1-3-2 .3-1.4-1.4.3-2-3-1-1 2h-2l-1-2-3 1 .3 2L6.8 7.3 5 7 4 10l2 1v2l-2 1 1 3 2-.3 1.4 1.4-.3 2 3 1 1-2h2l1 2 3-1-.3-2 1.4-1.4 2 .3 1-3-2-1z", component: Settings },
];

// Not in the navigation: #/open?uri=hoard://vitruvius/... resolves a central-memory item and goes to it.
const OPEN_PAGE = { path: "open", component: OpenItem };
const COMPARE_PAGE = { path: "project-compare", component: ProjectCompare };

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);

function useHashRoute() {
  const read = () => {
    const [path] = window.location.hash.replace(/^#\/?/, "").split("?");
    const parts = path.split("/");
    return { page: parts[0] || "library", param: parts[1] || null };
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
    const timer = setTimeout(onClose, 4500);
    return () => clearTimeout(timer);
  }, [message, onClose]);
  if (!message) return null;
  return (
    <div className="toast" role="status" onClick={onClose}>
      {message}
    </div>
  );
}

export default function App() {
  const route = useHashRoute();
  const [lang, setLang] = useState(initialLang);
  const t = useMemo(() => makeT(lang), [lang]);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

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
  const value = useMemo(() => ({ health, refresh, notify, t, lang }), [health, refresh, notify, t, lang]);

  const page = [OPEN_PAGE, COMPARE_PAGE, ...PAGES].find((item) => item.path === route.page) || PAGES[0];
  const Component = page.component;

  const switchLang = () => {
    const next = lang === "es" ? "en" : "es";
    saveLang(next);
    setLang(next);
  };

  return (
    <AppContext.Provider value={value}>
      <div className="app-shell min-h-dvh md:grid md:grid-cols-[216px_minmax(0,1fr)]" data-view={page.path}>
        <aside className="app-navigation sticky top-0 z-10 border-b md:self-start md:h-dvh md:border-b-0 md:border-r" style={{ background: "var(--sidebar)", borderColor: "var(--line)" }}>
          <div className="app-brand flex items-center gap-3 px-4 py-3 md:px-5 md:py-5">
            <img src="/icon-192.png" alt="" width="34" height="34" className="rounded-lg" />
            <div className="app-brand-name leading-tight">
              <div className="text-[15px] font-semibold">Vitruvius's Hoard</div>
            </div>
          </div>
          <nav aria-label={lang === "es" ? "Secciones" : "Sections"} className="flex gap-1 overflow-x-auto px-3 pb-2 md:flex-col">
            {PAGES.map((p) => (
              <a key={p.path} href={`#/${p.path}`} className="nav-link shrink-0 text-[13px]" title={t(p.key)} aria-label={t(p.key)} aria-current={p.path === page.path ? "page" : undefined}>
                <Icon d={p.icon} />
                <span className="app-nav-name">{t(p.key)}</span>
              </a>
            ))}
          </nav>
          <div className="app-nav-footer hidden px-5 pt-4 md:block">
            {health && (
              <div className="app-nav-health help text-[11px]">
                {health.counts?.sources ?? 0} {t("sources_title").toLowerCase()} · {health.counts?.chunks ?? 0} {t("chunks")}
              </div>
            )}
            <button type="button" className="btn btn-sm mt-4" onClick={switchLang} aria-label={t("language")}>
              <span className="app-language-label">{t("language")}</span>
              <span className="app-language-short" aria-hidden="true">{lang === "es" ? "EN" : "ES"}</span>
            </button>
          </div>
        </aside>
        <main className="min-w-0 px-4 py-4 md:px-8 md:py-7">
          {error && (
            <div className="mb-4 rounded-md border p-3 text-[13px]" style={{ background: "var(--danger-bg)", borderColor: "#e5534b66" }} role="alert">
              {t("unreachable")}: {error}. <button type="button" className="btn-link" onClick={refresh}>{t("retry")}</button>
            </div>
          )}
          {page.path === "projects" && route.param && (
            <div className="flex flex-wrap gap-2 mb-4">
              <a className="btn" href={"#/project-compare/" + encodeURIComponent(route.param)}>
                {lang === "es" ? "Comparar versiones" : "Compare revisions"}
              </a>
              <CopyButton t={t} small={false} key={"address-" + route.param}
                value={"hoard://vitruvius/project/" + route.param}
                label={lang === "es" ? "Copiar dirección" : "Copy address"}
                onError={() => notify(lang === "es" ? "No se pudo copiar la dirección." : "Could not copy the address.")} />
              <ProjectMemoryAction key={"memory-" + route.param} id={route.param} lang={lang} />
              <SharedWorkspaceAction key={"workspace-" + route.param} id={route.param} lang={lang} />
            </div>
          )}
          <Component key={page.path === COMPARE_PAGE.path ? route.param : undefined} param={route.param} />
          <div className="mt-8 md:hidden">
            <button type="button" className="btn btn-sm" onClick={switchLang}>{t("language")}</button>
          </div>
        </main>
      </div>
      <Toast message={toast} onClose={() => setToast(null)} />
    </AppContext.Provider>
  );
}
