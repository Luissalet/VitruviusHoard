import { useEffect, useState } from "react";
import { Loader2, Moon, Sun } from "lucide-react";
import { ActivityPage } from "./ActivityPage";
import { api } from "./api";
import { CheckPage } from "./CheckPage";
import { DocsetsPage } from "./DocsetsPage";
import { useHashView, useLang, useTheme } from "./hooks";
import { t } from "./i18n";
import { LibrariesPage } from "./LibrariesPage";
import { OpenPage, useHashRoute, useOpenHighlight } from "./OpenPage";
import { SearchPage } from "./SearchPage";
import { SettingsPage } from "./SettingsPage";
import type { View } from "./Sidebar";
import { Sidebar, VIEWS } from "./Sidebar";
import type { Job } from "./types";

const TITLE_KEY: Record<View, Parameters<typeof t>[1]> = {
  search: "nav_search",
  libraries: "nav_libraries",
  check: "nav_check",
  docsets: "nav_docsets",
  activity: "nav_activity",
  settings: "nav_settings",
};

export default function App() {
  const [view, setView] = useHashView<View>(VIEWS, "search");
  const [lang, setLang] = useLang();
  const [theme, setTheme] = useTheme();
  const [runningJobs, setRunningJobs] = useState<Job[]>([]);
  // #/open?uri=... (from the central memory) resolves first; ?open=<kind>:<id> marks a row on the page it lands on
  const route = useHashRoute();
  const opening = route.path === "open";
  useOpenHighlight(opening ? null : route.params.get("open"), lang);

  useEffect(() => {
    const load = () =>
      api
        .jobs(10)
        .then((jobs) => setRunningJobs(jobs.filter((j) => j.status === "queued" || j.status === "running")))
        .catch(() => {});
    load();
    const id = setInterval(load, 2000);
    return () => clearInterval(id);
  }, []);

  const dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  const themeButton = (
    <button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={t(lang, "toggle_theme")} title={t(lang, "toggle_theme")} onClick={() => setTheme(dark ? "light" : "dark")}>
      {dark ? <Sun size={16} /> : <Moon size={16} />}
    </button>
  );

  return (
    <div className="app-shell">
      <Sidebar view={view} onChange={setView} lang={lang} setLang={setLang} themeButton={themeButton} />
      <div className="main">
        <div className="header">
          <div className="header-title">{t(lang, opening ? "open_title" : TITLE_KEY[view])}</div>
          <div className="header-actions">
            {runningJobs.length > 0 && (
              <span className="badge badge-indexing" title={runningJobs.map((j) => j.message ?? j.kind).join("\n")}>
                <Loader2 size={12} className="spin" />
                {t(lang, "jobs_running")}: {runningJobs.length}
              </span>
            )}
          </div>
        </div>
        <div className="content">
          {opening && <OpenPage lang={lang} params={route.params} />}
          {!opening && view === "search" && <SearchPage lang={lang} />}
          {!opening && view === "libraries" && <LibrariesPage lang={lang} />}
          {!opening && view === "check" && <CheckPage lang={lang} />}
          {!opening && view === "docsets" && <DocsetsPage lang={lang} />}
          {!opening && view === "activity" && <ActivityPage lang={lang} />}
          {!opening && view === "settings" && <SettingsPage lang={lang} setLang={setLang} theme={theme} setTheme={setTheme} />}
        </div>
      </div>
    </div>
  );
}
