import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { LINKS_ENDPOINT, loadFamilyLinks } from "../familyLinks.js";

export default function MemorySearch({ query, lang }) {
  const es = lang === "es";
  const list = useRef(null);
  const [submitted, setSubmitted] = useState(null);
  const [result, setResult] = useState(null);
  const active = submitted?.query === query.trim();

  useEffect(() => {
    if (!active || !submitted) return undefined;
    let current = true;
    api.memorySearch(submitted.query).then((response) => {
      if (current) setResult(response);
    }).catch(() => {
      if (current) setResult({ ok: false });
    });
    return () => { current = false; };
  }, [active, submitted]);

  useEffect(() => {
    if (!active || !result?.items?.length || !list.current) return undefined;
    const element = list.current;
    let handle;
    let mounted = true;
    loadFamilyLinks().then((links) => {
      if (mounted && links && element.isConnected) handle = links.enhance(element, { endpoint: LINKS_ENDPOINT, lang, describe: false });
    });
    return () => { mounted = false; handle?.disconnect(); };
  }, [active, result, lang]);

  const search = () => {
    setResult(null);
    setSubmitted({ query: query.trim() });
  };

  return <section className="min-w-0">
    <button type="button" className="btn"
      disabled={!query.trim() || (active && !result)} onClick={search}>
      {es ? "Buscar en la memoria central" : "Search central memory"}
    </button>
    {active && <div className="mt-3">
      {!result && <p className="help" role="status">{es ? "Buscando en las otras aplicaciones…" : "Looking in the other apps…"}</p>}
      {result && !result.ok && <div role="alert">
        {result.kind === "not_running"
          ? (es ? "La memoria central no está en marcha." : "The central memory is not running.")
          : (es ? "La memoria central no ha podido contestar." : "The central memory could not answer.")}{" "}
        <button type="button" className="btn-link" onClick={search}>{es ? "Reintentar" : "Retry"}</button>
      </div>}
      {result?.cached && <p className="help">{es ? "Resultados de la última consulta" : "Results from the last search"}</p>}
      {result?.ok && !result.items.length && <p className="help" role="status">
        {es ? "No hay resultados en la memoria central." : "No results in central memory."}
      </p>}
      {!!result?.items?.length && <ul className="flex flex-col gap-3" ref={list} aria-label={es ? "Resultados de la memoria central" : "Central memory results"}>
        {result.items.map(({ uri, title, app, snippet, locator }) => {
          const href = locator ? `${uri}#${encodeURIComponent(locator)}` : uri;
          return <li key={href} className="min-w-0">
            <a className="btn-link break-words" href={href}>{title || (es ? `Elemento de ${app}` : `Item from ${app}`)}</a>
            <span className="help ml-2">{app}</span>
            {snippet && <p className="help break-words">{snippet}</p>}
          </li>;
        })}
      </ul>}
    </div>}
  </section>;
}
