import { useEffect, useState } from "react";
import { api } from "./api";
import type { Theme } from "./hooks";
import type { Lang } from "./i18n";
import { t } from "./i18n";
import { ModelsPanel } from "./ModelsPanel";
import type { HealthInfo } from "./types";

export function SettingsPage({
  lang,
  setLang,
  theme,
  setTheme,
}: {
  lang: Lang;
  setLang: (l: Lang) => void;
  theme: Theme;
  setTheme: (t: Theme) => void;
}) {
  const [health, setHealth] = useState<HealthInfo | null>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  return (
    <div className="stack-gap">
      <ModelsPanel lang={lang} />

      <div className="card">
        <div className="section-title">{t(lang, "settings_theme")}</div>
        <div className="h-seg" role="group" aria-label={t(lang, "settings_theme")}>
          {(["light", "dark", "system"] as const).map((id) => (
            <button key={id} type="button" aria-pressed={theme === id} onClick={() => setTheme(id)}>{t(lang, `settings_theme_${id}`)}</button>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="section-title">{t(lang, "settings_language")}</div>
        <div className="h-seg" role="group" aria-label={t(lang, "settings_language")}>
          {([["es", "Español"], ["en", "English"]] as const).map(([id, name]) => (
            <button key={id} type="button" aria-pressed={lang === id} onClick={() => setLang(id)}>{name}</button>
          ))}
        </div>
      </div>

      {health && (
        <div className="card">
          <div className="section-title">{t(lang, "settings_version")} {health.version}</div>
          <p className="text-dim" style={{ margin: 0 }}>{t(lang, "search_indexed", { libs: health.libraries, entries: health.entries.toLocaleString() })}</p>
        </div>
      )}
    </div>
  );
}
