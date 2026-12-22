import type { ReactNode } from "react";
import { Activity, AppWindow, BookOpen, Cpu, LayoutGrid, Library, Search, Settings, ShieldCheck } from "lucide-react";
import type { Lang } from "./i18n";
import { t } from "./i18n";

export const VIEWS = ["search", "libraries", "check", "docsets", "activity", "settings"] as const;
export type View = (typeof VIEWS)[number];

const ITEMS: { view: View; icon: typeof Search; key: Parameters<typeof t>[1] }[] = [
  { view: "search", icon: Search, key: "nav_search" },
  { view: "libraries", icon: Library, key: "nav_libraries" },
  { view: "check", icon: ShieldCheck, key: "nav_check" },
  { view: "docsets", icon: BookOpen, key: "nav_docsets" },
  { view: "activity", icon: Activity, key: "nav_activity" },
  { view: "settings", icon: Settings, key: "nav_settings" },
];

// The other screens of the workshop; they are pages of their own.
const AWAY: { href: string; icon: typeof Search; key: Parameters<typeof t>[1] }[] = [
  { href: "/design/#/projects", icon: AppWindow, key: "nav_apps" },
  { href: "/theseus/", icon: Cpu, key: "nav_reverse" },
  { href: "/modules", icon: LayoutGrid, key: "nav_modules" },
];

export function Sidebar({ view, onChange, lang, setLang, themeButton }: { view: View; onChange: (v: View) => void; lang: Lang; setLang: (l: Lang) => void; themeButton: ReactNode }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <img src="/icon.png" width={20} height={20} alt="" />
        <i className="h-canal" />
        <span>Vitruvius</span>
        <span className="sidebar-brand-more">
          <button type="button" className="h-btn h-btn-0" onClick={() => setLang(lang === "es" ? "en" : "es")}>{lang === "es" ? "EN" : "ES"}</button>
          {themeButton}
        </span>
      </div>
      <nav className="nav" aria-label={t(lang, "nav_sections")}>
        <h2>{t(lang, "nav_docs")}</h2>
        {ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.view}
              className={`nav-item${view === item.view ? " active" : ""}`}
              aria-current={view === item.view ? "page" : undefined}
              onClick={() => onChange(item.view)}
            >
              <Icon size={15} />
              <span>{t(lang, item.key)}</span>
            </button>
          );
        })}
        <h2>{t(lang, "nav_workshop")}</h2>
        {AWAY.map((item) => {
          const Icon = item.icon;
          return (
            <a key={item.href} className="nav-item nav-away" href={item.href}>
              <Icon size={15} />
              <span>{t(lang, item.key)}</span>
            </a>
          );
        })}
      </nav>
      <div className="sidebar-footer">
        <div className="h-seg" role="group" aria-label={t(lang, "settings_language")}>
          {(["es", "en"] as const).map((id) => (
            <button key={id} type="button" aria-pressed={lang === id} onClick={() => setLang(id)}>{id.toUpperCase()}</button>
          ))}
        </div>
        {themeButton}
      </div>
    </aside>
  );
}
