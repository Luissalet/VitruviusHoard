import { useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { isModuleHash, markFamilyArrival } from "../../client/src/familyArrival.js";
import type { Lang } from "./i18n";
import { t } from "./i18n";

/** The hash route split into its path (`search`) and its query (`?entry=...`), re-read on every hash change. */
export function useHashRoute(): { path: string; params: URLSearchParams } {
  const read = () => {
    const [path, query] = window.location.hash.replace(/^#\/?/, "").split("?");
    return { path: path ?? "", params: new URLSearchParams(query ?? "") };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onHash = () => setRoute(read());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  return route;
}

/** Let the owning view load its rows before focusing the exact destination. */
export function useOpenHighlight(token: string | null, lang: Lang) {
  useEffect(() => {
    if (!token) return;
    let cleanup: (() => void) | undefined;
    const find = () => {
      const row = Array.from(document.querySelectorAll<HTMLElement>("[data-open-id]"))
        .find((element) => element.dataset.openId === token);
      if (!row) return false;
      cleanup = markFamilyArrival(row, row.querySelector(".lib-name")?.textContent?.trim() || "", lang);
      return true;
    };
    if (find()) return cleanup;
    const observer = new MutationObserver(() => {
      if (find()) observer.disconnect();
    });
    const main = document.querySelector(".content");
    if (main) observer.observe(main, { childList: true, subtree: true });
    return () => {
      observer.disconnect();
      cleanup?.();
    };
  }, [token, lang]);
}

/** #/open?uri=hoard://babel/...&locator=... : asks the module where that memory item lives and goes there. */
export function OpenPage({ lang, params }: { lang: Lang; params: URLSearchParams }) {
  const uri = params.get("uri") ?? "";
  const locator = params.get("locator") ?? "";
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    if (!uri) {
      setError(t(lang, "open_missing"));
      return;
    }
    api
      .openUri(uri, locator || undefined)
      .then((res) => {
        if (cancelled) return;
        if (!isModuleHash(res.path)) throw new Error(t(lang, "open_failed"));
        window.location.replace(res.path);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof ApiError && e.status === 404 ? t(lang, "open_not_found") : String(e?.message ?? e));
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [uri, locator]);

  return (
    <div className="page stack-gap" data-testid="open-item">
      {!error && (
        <div className="text-dim" role="status">
          {t(lang, "open_resolving")}
        </div>
      )}
      {error && (
        <div className="card" role="alert">
          <div>{error}</div>
          <a className="btn btn-ghost" style={{ marginTop: 10 }} href="#/search">
            {t(lang, "open_to_search")}
          </a>
        </div>
      )}
    </div>
  );
}
