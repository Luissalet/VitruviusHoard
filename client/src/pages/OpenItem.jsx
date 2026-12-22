import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { ColorSwatch, LicenseBadge, StatusPill } from "../components/ui.jsx";
import LinkedText from "../components/LinkedText.jsx";
import FamilyRelated from "../components/FamilyRelated.jsx";
import { isModuleHash, markFamilyArrival } from "../familyArrival.js";

// Query parameters of the hash route (#/page/param?a=1&b=2), re-read on every hash change.
export function useHashQuery() {
  const read = () => new URLSearchParams(window.location.hash.split("?")[1] || "");
  const [params, setParams] = useState(read);
  useEffect(() => {
    const onChange = () => setParams(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return params;
}

// #/open?uri=hoard://vitruvius/...&locator=... : asks the module where that memory item lives and goes there.
export default function OpenItem() {
  const { t } = useApp();
  const params = useHashQuery();
  const uri = params.get("uri") || "";
  const locator = params.get("locator") || "";
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    if (!uri) {
      setError(t("open_missing"));
      return undefined;
    }
    api.openUri(uri, locator || undefined)
      .then((res) => {
        if (cancelled) return;
        if (!isModuleHash(res.path)) throw new Error(t("open_failed"));
        window.location.replace(res.path);
      })
      .catch((e) => { if (!cancelled) setError(e.status === 404 ? t("open_not_found") : e.message); });
    return () => { cancelled = true; };
  }, [uri, locator]);

  return (
    <div className="flex flex-col gap-4" data-testid="open-item">
      <h1 className="text-[20px] font-semibold">{t("open_title")}</h1>
      {!error && <div className="help" role="status">{t("open_resolving")}</div>}
      {error && (
        <div className="panel" role="alert">
          <div className="text-[13px]">{error}</div>
          <a className="btn btn-sm mt-3 inline-block" href="#/library">{t("open_to_library")}</a>
        </div>
      )}
    </div>
  );
}

function Field({ label, children }) {
  if (children === undefined || children === null || children === "" || children === false) return null;
  return (
    <div className="flex gap-2 text-[13px]">
      <span className="help shrink-0" style={{ minWidth: 96 }}>{label}</span>
      <span className="min-w-0 break-words">{children}</span>
    </div>
  );
}

// #/library/item?kind=document&id=12&chunk=34 : one item of the design library, a document with its passage marked.
export function LibraryItem() {
  const { t, lang } = useApp();
  const params = useHashQuery();
  const kind = params.get("kind") || "";
  const id = params.get("id") || "";
  const chunk = params.get("chunk") || "";
  // The answer is kept with the item it belongs to: right after a hash change the page renders the new kind once
  // before the new answer arrives, and the previous item's answer must not be read as the new kind's.
  const [loaded, setLoaded] = useState(null);
  const data = loaded && loaded.key === `${kind}:${id}` ? loaded.res : null;
  const [error, setError] = useState(null);
  const target = useRef(null);
  const heading = useRef(null);

  useEffect(() => {
    let cancelled = false;
    setLoaded(null);
    setError(null);
    api.libraryItem(kind, id)
      .then((res) => { if (!cancelled) setLoaded({ key: `${kind}:${id}`, res }); })
      .catch((e) => { if (!cancelled) setError(e.status === 404 ? t("open_not_found") : e.message); });
    return () => { cancelled = true; };
  }, [kind, id]);

  useEffect(() => {
    if (data) return markFamilyArrival(target.current ?? heading.current, data.title, lang);
  }, [data, chunk, lang]);

  const item = data?.item || {};
  return (
    <section className="page library-item" aria-labelledby="library-item-title" data-testid="library-item" data-kind={kind} data-id={id}>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 flex-wrap min-w-0">
          <span className="chip">{t(`item_kind_${kind.replace("-", "_")}`)}</span>
          <h2 ref={heading} id="library-item-title" className="min-w-0 text-[16px] font-semibold break-words">{data?.title || (error ? "" : t("open_resolving"))}</h2>
        </div>
        <a className="btn btn-sm" href="#/library">{t("close")}</a>
      </div>
      {error && <div className="help mt-3" role="alert" style={{ color: "var(--danger)" }}>{error}</div>}
      {data && (
        <div className="mt-3 mb-4 flex flex-col gap-2">
          {kind === "source" && (
            <>
              <Field label={t("item_url")}>{data.source.url && <span className="mono">{data.source.url}</span>}</Field>
              <Field label={t("item_status")}><StatusPill status={data.source.status} t={t} /></Field>
              <Field label={t("item_license")}>{data.source.license && <LicenseBadge license={data.source.license} t={t} />}</Field>
              <Field label={t("item_category")}>{data.source.category}</Field>
              <Field label={t("item_counts")}>{`${data.source.docs ?? 0} ${t("docs")}, ${data.source.chunks ?? 0} ${t("chunks")}`}</Field>
              <Field label={t("item_note")}>{data.source.note && <LinkedText text={data.source.note} lang={lang} />}</Field>
            </>
          )}
          {kind !== "source" && <Field label={t("item_source")}>{data.source_id}</Field>}
          {kind === "document" && (
            <>
              <Field label={t("item_path")}>{data.path && <span className="mono">{data.path}</span>}</Field>
              <ol className="mt-2 flex flex-col gap-2" aria-label={t("chunks")}>
                {data.chunks.map((c) => {
                  const hit = String(c.id) === chunk;
                  return (
                    <li key={c.id} id={"chunk-" + c.id} ref={hit ? target : undefined}
                        className="library-chunk" aria-current={hit ? "location" : undefined}>
                      {c.heading && <div className="text-[12px] font-semibold" style={{ color: "var(--light)" }}>{c.heading}</div>}
                      <LinkedText as="div" className="mt-1 text-[13px] whitespace-pre-wrap break-words" style={{ color: "var(--ink)" }} text={c.text} lang={lang} />
                    </li>
                  );
                })}
              </ol>
            </>
          )}
          {kind === "style" && (
            <>
              <Field label={t("item_description")}>{item.description && <LinkedText text={item.description} lang={lang} />}</Field>
              {!!item.keywords?.length && <div className="flex flex-wrap gap-1">{item.keywords.map((k) => <span key={k} className="chip">{k}</span>)}</div>}
              {!!item.colors?.length && <div className="flex flex-wrap gap-1">{item.colors.slice(0, 12).map((c, i) => <span key={i} className="swatch" style={{ background: c, width: 20, height: 20, display: "inline-block" }} title={c} />)}</div>}
              <Field label={t("item_css")}>{item.css_hints && <span className="mono">{item.css_hints}</span>}</Field>
            </>
          )}
          {kind === "palette" && (
            <>
              <Field label={t("item_product")}>{item.product_type}</Field>
              <div className="flex flex-wrap gap-3">{(item.colors || []).map((c, i) => <ColorSwatch key={i} hex={c.hex} label={c.role} />)}</div>
              <Field label={t("item_note")}>{item.notes && <LinkedText text={item.notes} lang={lang} />}</Field>
            </>
          )}
          {kind === "font-pairing" && (
            <>
              <div className="text-[18px]" style={{ fontFamily: "Georgia, serif" }}>{item.heading || "—"}</div>
              <div className="text-[13px]">{item.body || "—"}</div>
              {item.mono && <div className="mono">{item.mono}</div>}
              <Field label={t("item_category")}>{item.category}</Field>
              <Field label={t("item_mood")}>{item.mood}</Field>
              <Field label={t("item_note")}>{item.notes && <LinkedText text={item.notes} lang={lang} />}</Field>
            </>
          )}
          {kind === "rule" && (
            <>
              <Field label={t("item_area")}>{item.area}</Field>
              <Field label={t("item_severity")}>{item.severity}</Field>
              <Field label={t("item_check")}>{item.check_id && <span className="mono">{item.check_id}</span>}</Field>
              <LinkedText as="div" className="text-[13px] whitespace-pre-wrap break-words" text={item.text} lang={lang} />
            </>
          )}
        </div>
      )}
      {data && kind === "document" && (
        <FamilyRelated uri={data.uri} title={data.related_title} lang={lang}
          endpoint={"/design/api/library/documents/" + data.id + "/related"} />
      )}
    </section>
  );
}
