import { useEffect, useState } from "react";
import { api, ApiError } from "./api";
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

/** `?open=<kind>:<id>` on a list page: scroll to the row that carries `data-open-id` and mark it until the hash changes. */
export function useOpenHighlight(token: string | null) {
  useEffect(() => {
    if (!token) return;
    let marked: HTMLElement | null = null;
    let tries = 0;
    const find = () => {
      const el = Array.from(document.querySelectorAll<HTMLElement>("[data-open-id]")).find((e) => e.dataset.openId === token);
      if (el) {
        marked = el;
        el.classList.add("open-target");
        el.setAttribute("aria-current", "true");
        el.tabIndex = -1;
        el.scrollIntoView({ block: "center" });
        el.focus({ preventScroll: true });
        return;
      }
      if (++tries < 40) timer = window.setTimeout(find, 100);
    };
    let timer = window.setTimeout(find, 0);
    return () => {
      window.clearTimeout(timer);
      if (marked) {
        marked.classList.remove("open-target");
        marked.removeAttribute("aria-current");
      }
    };
  }, [token]);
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
        if (!cancelled) window.location.replace(res.path);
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
          <div className="text-dim small mono" style={{ marginTop: 8, wordBreak: "break-all" }}>
            {uri}
          </div>
          <a className="btn btn-ghost" style={{ marginTop: 10 }} href="#/search">
            {t(lang, "open_to_search")}
          </a>
        </div>
      )}
    </div>
  );
}
