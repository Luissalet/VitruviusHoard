import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotForm, useCopilotRefresh } from "../copilot-hooks.js";
import { CopyButton } from "../components/ui.jsx";
import "./library.css";
import "../components/house.css";
import { LibraryItem } from "./OpenItem.jsx";
import MemorySearch from "../components/MemorySearch.jsx";

const KINDS = ["skill", "guide", "rule", "catalog", "reference", "readme", "other"];
const AREAS = ["typography", "color", "layout", "motion", "a11y", "forms", "performance", "content"];
const FILTER_LABELS = {
  es: {
    skill: "Habilidad", guide: "Guía", rule: "Regla", catalog: "Catálogo", reference: "Referencia", readme: "README", other: "Otro",
    typography: "Tipografía", color: "Color", layout: "Composición", motion: "Movimiento", a11y: "Accesibilidad",
    forms: "Formularios", performance: "Rendimiento", content: "Contenido",
  },
  en: {
    skill: "Skill", guide: "Guide", rule: "Rule", catalog: "Catalog", reference: "Reference", readme: "README", other: "Other",
    typography: "Typography", color: "Colour", layout: "Layout", motion: "Motion", a11y: "Accessibility",
    forms: "Forms", performance: "Performance", content: "Content",
  },
};

function EmbeddingsBar({ t, notify }) {
  const [st, setSt] = useState(null);
  const load = async () => {
    try { setSt(await api.embeddings()); } catch (e) { /* older server: no dense search */ }
  };
  useEffect(() => { load(); }, []);
  useCopilotRefresh(load);
  useEffect(() => {
    if (!st || !["queued", "building"].includes(st.build?.state)) return undefined;
    const timer = setTimeout(load, 2000);
    return () => clearTimeout(timer);
  }, [st]);
  if (!st) return null;
  const building = ["queued", "building"].includes(st.build?.state);
  const build = async () => {
    try { await api.embeddingsBuild(); load(); } catch (e) { notify(e.message); }
  };
  return (
    <div>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h3 className="section-title">{t("dense_title")}</h3>
        <button type="button" className="h-btn" onClick={build} disabled={building || st.backend === "none"}>
          {building ? `${t("dense_building")} ${st.build.done}/${st.build.total}` : t("dense_build")}
        </button>
      </div>
      <div className="help mt-1">
        {st.active ? t("dense_on") : t("dense_off")}, {st.vectors}/{st.chunks}
        {st.error ? `, ${st.error}` : ""}{st.build?.error ? `, ${st.build.error}` : ""}
      </div>
    </div>
  );
}

function useSearch() {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [source, setSource] = useState("");
  const [area, setArea] = useState("");
  const [items, setItems] = useState(null);
  const [asked, setAsked] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  useCopilotForm("library-search", { initial: { query: "", kind: "", source: "", area: "" }, current: { query, kind, source, area } });
  const run = async (e, word = query) => {
    e?.preventDefault();
    if (!word.trim() || busy) return;
    setQuery(word);
    setBusy(true);
    setErr(null);
    try {
      const res = await api.librarySearch({ query: word, kind: kind || undefined, source: source || undefined, area: area || undefined, limit: 40 });
      setItems(res.items); setAsked(word);
    } catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  };
  return { query, setQuery, kind, setKind, source, setSource, area, setArea, items, asked, busy, err, run };
}

function SearchPanel({ t, lang, s, sources }) {
  const labels = FILTER_LABELS[lang];
  const es = lang === "es";
  const [at, setAt] = useState(0);
  useEffect(() => setAt(0), [s.items]);
  const item = s.items?.[at];
  return <div className="columns is-fill has-list library-search">
    <div className="column-list">
      <form onSubmit={s.run} className="library-form">
        <input className="h-campo" type="search" autoFocus placeholder={t("library_search_placeholder")} value={s.query} onChange={(e) => s.setQuery(e.target.value)} aria-label={t("library_search_placeholder")} />
        <div className="flex gap-2">
          <select className="h-sel" value={s.kind} onChange={(e) => s.setKind(e.target.value)} aria-label={t("library_kind")}><option value="">{t("library_kind")}</option>{KINDS.map((k) => <option key={k} value={k}>{labels[k]}</option>)}</select>
          <select className="h-sel" value={s.area} onChange={(e) => s.setArea(e.target.value)} aria-label={t("library_area")}><option value="">{t("library_area")}</option>{AREAS.map((a) => <option key={a} value={a}>{labels[a]}</option>)}</select>
        </div>
        <div className="flex gap-2"><select className="h-sel" value={s.source} onChange={(e) => s.setSource(e.target.value)} aria-label={t("library_source")}><option value="">{t("library_source")}</option>{(sources || []).filter((x) => x.chunks).map((x) => <option key={x.id} value={x.id}>{x.id}</option>)}</select>
          <button type="submit" className="h-btn h-btn-1" disabled={s.busy || !s.query.trim()}>{s.busy ? (es ? "Buscando…" : "Searching…") : (es ? "Buscar" : "Search")}</button></div>
      </form>
      {s.err && <div role="alert" className="h-error px-2">{es ? "No se pudo buscar en la biblioteca." : "Could not search the library."} <button type="button" className="btn-link" onClick={s.run}>{t("retry")}</button></div>}
      {s.items?.map((row, i) => <button key={i} type="button" className="library-hit" aria-current={i === at ? "true" : undefined} onClick={() => setAt(i)}>
        <b>{row.heading || row.text.slice(0, 80)}</b><small>{row.source}, {labels[row.kind] || row.kind}</small></button>)}
      {s.items?.length === 0 && <p className="help px-2" role="status">{t("library_no_results")}</p>}
      <div className="px-2 mt-4"><MemorySearch query={s.query} lang={lang} /></div>
    </div>
    <div className="column-main">
      {item ? <article className="library-reading" data-look="content">
        <header><h2>{item.heading || item.source}</h2>
          {item.open_path && <a className="h-btn" href={item.open_path}>{item.open_path.includes("kind=rule") ? (es ? "Abrir regla" : "Open rule") : (es ? "Abrir fragmento" : "Open passage")}</a>}
          <CopyButton value={item.cite} t={t} small={false} label={es ? "Copiar cita" : "Copy citation"} /></header>
        <p>{item.text}</p>
        <footer className="help">{item.source}, {item.license || (es ? "sin licencia" : "no licence")}{item.match && item.match !== "bm25" ? `, ${t(`match_${item.match}`)}` : ""}</footer>
      </article> : <div className="h-vacio library-start"><b>{es ? "Busca una regla, un estilo o una receta" : "Find a rule, a style or a recipe"}</b>
        <div className="flex flex-wrap gap-2">{(es ? ["contraste", "formularios", "brutalista", "easing drawer"] : ["contrast", "forms", "brutalist", "drawer easing"]).map((word) => <button key={word} type="button" className="h-btn" onClick={() => s.run(null, word)}>{word}</button>)}</div></div>}
    </div>
  </div>;
}

function useSources(notify, t) {
  const [sources, setSources] = useState(null);
  const [form, setForm] = useState({ url: "", id: "", license: "", category: "" });
  useCopilotForm("source-draft", { initial: { url: "", id: "", license: "", category: "" }, current: form });
  const [busy, setBusy] = useState(false);
  const load = async () => { try { setSources((await api.sources()).sources); } catch (e) { notify(e.message); } };
  useEffect(() => { load(); }, []);
  useCopilotRefresh(load);
  useEffect(() => {
    if (!sources?.some((s) => ["queued", "cloning", "ingesting"].includes(s.status))) return undefined;
    const timer = setTimeout(load, 2500);
    return () => clearTimeout(timer);
  }, [sources]);
  const ingest = async (id) => { try { await api.sourceIngest(id); load(); } catch (e) { notify(e.message); } };
  const ingestAll = async () => {
    for (const s of sources || []) await api.sourceIngest(s.id).catch((e) => notify(e.message)); // one after another: they share the disk
    load();
  };
  const addSource = async (e) => {
    e.preventDefault();
    if (!form.url.trim()) return;
    setBusy(true);
    try {
      await api.sourceAdd({ url: form.url, id: form.id || undefined, license: form.license, category: form.category });
      setForm({ url: "", id: "", license: "", category: "" });
      notify(t("saved"));
      load();
    } catch (err) { notify(err.message); } finally { setBusy(false); }
  };
  return { sources, form, setForm, busy, ingest, ingestAll, addSource };
}

function SourcesPanel({ t, notify, lang, s }) {
  const es = lang === "es";
  const { sources, form, setForm } = s;
  return <div className="columns is-fill has-side">
    <div className="column-main" style={{ padding: 0 }}>
      <table className="h-tabla library-sources"><thead><tr><th>{t("sources_title")}</th><th>{es ? "Estado" : "State"}</th><th className="h-num">{t("docs")}</th><th className="h-num">{t("chunks")}</th><th>{es ? "Licencia" : "Licence"}</th><th /></tr></thead>
        <tbody>{sources?.map((row) => <tr key={row.id}><td title={row.url}>{row.id}</td><td>{row.error ? <span className="h-ins h-ins-x" title={row.error}>{es ? "Error" : "Error"}</span> : t(`status_${row.status}`)}</td>
          <td className="h-num">{row.docs || ""}</td><td className="h-num">{row.chunks || ""}</td><td>{row.license === "check" ? <span className="h-ins h-ins-on">{t("license_check")}</span> : <span title={row.license}>{row.license}</span>}</td>
          <td className="h-num"><button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => s.ingest(row.id)} disabled={["cloning", "ingesting", "queued"].includes(row.status)}>{t("sources_ingest")}</button></td></tr>)}</tbody></table>
    </div>
    <aside className="column-side" aria-label={t("sources_add_title")}>
      <EmbeddingsBar t={t} notify={notify} />
      <button type="button" className="h-btn mt-4" onClick={s.ingestAll} disabled={!sources?.length}>{t("sources_ingest_all")}</button>
      <form onSubmit={s.addSource} className="mt-6">
        <h3 className="section-title">{t("sources_add_title")}</h3>
        {[["url", t("sources_add_url")], ["id", t("sources_add_id")], ["license", t("sources_add_license")], ["category", t("sources_add_category")]].map(([key, label]) =>
          <label key={key} className="h-dato"><span>{label}</span><input className="h-campo" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></label>)}
        <button type="submit" className="h-btn h-btn-1 mt-2" disabled={s.busy || !form.url.trim()}>{t("add")}</button>
      </form>
    </aside>
  </div>;
}

function CatalogPanel({ t, kind, lang }) {
  const [rows, setRows] = useState(null);
  const [query, setQuery] = useState("");
  const es = lang === "es";
  useEffect(() => {
    setRows(null);
    const [call, key] = { styles: [api.catalogStyles, "styles"], palettes: [api.catalogPalettes, "palettes"], fonts: [api.catalogFonts, "fonts"] }[kind];
    call(200).then((r) => setRows(r[key])).catch(() => setRows([]));
  }, [kind]);
  const shown = (rows || []).filter((r) => JSON.stringify([r.name, r.description, r.keywords, r.product_type, r.heading, r.body, r.mood, r.category]).toLowerCase().includes(query.trim().toLowerCase()));
  return <div className="page">
    <div className="house-tools" style={{ padding: "0 0 10px", marginTop: 0 }}><input className="h-campo" style={{ maxWidth: 260 }} type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={es ? "Filtrar" : "Filter"} aria-label={es ? "Filtrar" : "Filter"} /><span className="h-crece" /><small className="help">{rows ? shown.length : ""}</small></div>
    {rows && !shown.length && <div className="h-vacio"><b>{query ? (es ? `Nada con «${query}»` : `Nothing with “${query}”`) : t("catalog_empty")}</b></div>}
    {kind === "palettes" && <div className="catalog-palettes">{shown.map((p) => <div key={p.id} data-look="data"><div className="catalog-strip">{p.colors?.map((c, i) => <i key={i} style={{ background: c.hex || c.value || c }} title={`${c.role || c.name || ""} ${c.hex || c.value || c}`} />)}</div><b>{p.name || p.product_type}</b>{p.name && p.product_type !== p.name && <small>{p.product_type}</small>}</div>)}</div>}
    {kind === "fonts" && <div className="catalog-fonts">{shown.map((f) => <div key={f.id} data-look="content"><span style={{ fontFamily: `"${f.heading}", Georgia, serif` }}>{f.heading || "Aa"}</span><p style={{ fontFamily: `"${f.body}", system-ui, sans-serif` }}>{f.body}{f.mono ? `, ${f.mono}` : ""}</p><small>{f.mood || f.category}</small></div>)}</div>}
    {kind === "styles" && <table className="h-tabla catalog-styles"><tbody>{shown.map((s) => <tr key={s.id}><td>{s.name}</td><td data-look="content">{s.description}</td><td><span className="catalog-strip is-small" data-look="data">{(s.colors || []).slice(0, 6).map((c, i) => <i key={i} style={{ background: c }} title={c} />)}</span></td></tr>)}</tbody></table>}
  </div>;
}

function BriefPanel({ t, lang }) {
  const es = lang === "es";
  const [subject, setSubject] = useState("");
  const [vibe, setVibe] = useState("");
  const [productType, setProductType] = useState("");
  const [platform, setPlatform] = useState("");
  const [mode, setMode] = useState("marketing");
  const [variance, setVariance] = useState(5);
  const [motion, setMotion] = useState(5);
  const [density, setDensity] = useState(5);
  useCopilotForm("design-brief-draft", {
    initial: { subject: "", vibe: "", product_type: "", platform: "", mode: "marketing", variance: 5, motion: 5, density: 5 },
    current: { subject, vibe, product_type: productType, platform, mode, variance, motion, density },
  });
  const [brief, setBrief] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const generate = async (e) => {
    e.preventDefault();
    if (!subject.trim()) return;
    setBusy(true); setErr(null);
    try {
      setBrief(await api.libraryBrief({ subject, vibe: vibe || undefined, product_type: productType || undefined, platform: platform || undefined, mode, knobs: { variance, motion, density } }));
    } catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  };
  const list = (title, rows) => !!rows?.length && <section><h3 className="section-title">{title}</h3><ul className="brief-list">{rows.map((r, i) => <li key={i}>{r}</li>)}</ul></section>;
  return <div className="columns is-fill has-side">
    <div className="column-main">
      {!brief && <div className="h-vacio"><b>{es ? "Sin encargo todavía" : "No brief yet"}</b><span>{t("brief_empty")}</span></div>}
      {brief && <div className="brief-view" data-look="content">
        {brief.direction && <section><h3 className="section-title">{t("brief_direction")}</h3><p>{brief.direction}</p></section>}
        {brief.palette && <section><h3 className="section-title">{t("brief_palette")}</h3><div className="catalog-strip is-tall" data-look="data">{brief.palette.colors?.map((c, i) => <i key={i} style={{ background: c.hex }} title={`${c.role} ${c.hex}`} />)}</div></section>}
        {brief.font_pairing && <section><h3 className="section-title">{t("brief_fonts")}</h3><p style={{ fontSize: 19, lineHeight: "26px", fontFamily: `"${brief.font_pairing.heading}", Georgia, serif` }}>{brief.font_pairing.heading}</p><p>{brief.font_pairing.body}{brief.font_pairing.mono ? `, ${brief.font_pairing.mono}` : ""}</p></section>}
        {!!brief.styles?.length && <section><h3 className="section-title">{t("brief_styles")}</h3>{brief.styles.map((s) => <p key={s.id}><b>{s.name}</b><br />{s.description}</p>)}</section>}
        {list(t("brief_rules"), brief.rules?.map((r) => `${r.title}: ${r.text}`))}
        {list(t("brief_anti_patterns"), brief.anti_patterns)}
        {list(t("brief_checklist"), brief.checklist)}
        {!!brief.cites?.length && <p className="help">{brief.cites.join(", ")}</p>}
      </div>}
    </div>
    <aside className="column-side" aria-label={t("brief_title")}>
      <form onSubmit={generate}>
        <h3 className="section-title">{t("brief_title")}</h3>
        <label className="h-dato"><span>{t("brief_subject")}</span><input id="brief-subject" className="h-campo" placeholder={t("brief_subject_ph")} value={subject} onChange={(e) => setSubject(e.target.value)} /></label>
        <label className="h-dato"><span>{t("brief_vibe")}</span><input className="h-campo" value={vibe} onChange={(e) => setVibe(e.target.value)} /></label>
        <label className="h-dato"><span>{t("brief_product_type")}</span><input className="h-campo" value={productType} onChange={(e) => setProductType(e.target.value)} /></label>
        <label className="h-dato"><span>{t("brief_platform")}</span><input className="h-campo" value={platform} onChange={(e) => setPlatform(e.target.value)} /></label>
        <label className="h-dato"><span>{t("brief_mode")}</span><select className="h-sel" value={mode} onChange={(e) => setMode(e.target.value)}><option value="marketing">{t("brief_mode_marketing")}</option><option value="product">{t("brief_mode_product")}</option></select></label>
        {[[t("brief_knob_variance"), variance, setVariance], [t("brief_knob_motion"), motion, setMotion], [t("brief_knob_density"), density, setDensity]].map(([label, val, setVal]) =>
          <label key={label} className="h-dato"><span>{label}</span><span className="flex items-center gap-3"><input type="range" className="flex-1" min="1" max="10" value={val} onChange={(e) => setVal(Number(e.target.value))} /><small className="help">{val}</small></span></label>)}
        <button type="submit" className="h-btn h-btn-1 mt-3" disabled={busy || !subject.trim()}>{t("brief_generate")}</button>
        {err && <div className="h-error mt-2">{err}</div>}
      </form>
    </aside>
  </div>;
}

export default function Library({ param }) {
  const { t, notify, lang } = useApp();
  const es = lang === "es";
  const [tab, setTab] = useState("search");
  const search = useSearch();
  const sources = useSources(notify, t);
  const shown = param === "item" ? "item" : tab;
  const tabs = [["search", es ? "Buscar" : "Search"], ["styles", t("catalog_styles")], ["palettes", t("catalog_palettes")], ["fonts", t("catalog_fonts")], ["brief", t("brief_title")], ["sources", t("sources_title")]];
  return <>
    <header className="page-bar">
      <h1>{t("nav_library")}</h1>
      <div className="h-seg library-tabs" role="group" aria-label={t("nav_library")}>{tabs.map(([id, label]) => <button key={id} type="button" aria-pressed={shown === id} onClick={() => { setTab(id); if (param) window.location.hash = "#/library"; }}>{label}</button>)}</div>
    </header>
    {param === "item" && <LibraryItem />}
    {shown === "search" && <SearchPanel t={t} lang={lang} s={search} sources={sources.sources} />}
    {["styles", "palettes", "fonts"].includes(shown) && <CatalogPanel key={shown} t={t} lang={lang} kind={shown} />}
    {shown === "brief" && <BriefPanel t={t} lang={lang} />}
    {shown === "sources" && <SourcesPanel t={t} notify={notify} lang={lang} s={sources} />}
  </>;
}
