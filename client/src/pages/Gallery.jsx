import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import { ConfirmButton } from "../components/ui.jsx";
import "./library.css";
import "../components/house.css";
import DesignGalleries from "../components/DesignGalleries.jsx";
import { fileRelPath } from "../format.js";

function metadataText(value) {
  // A structured licence or revision ({"spdx": "MIT"}) is read by its values, not as JSON.
  if (value == null) return "";
  return typeof value === "object" ? Object.values(value).map(metadataText).filter(Boolean).join(", ") : String(value);
}

function ReferenceCard({ ref, onOpen, es, active }) {
  const [hover, setHover] = useState(false);
  const poster = ref.files?.poster || ref.files?.desktop;
  const video = ref.files?.video;
  let origin = "";
  try { origin = new URL(ref.url).hostname; } catch { origin = es ? "Archivo local" : "Local file"; }
  return <button type="button" className="thing" aria-pressed={active} onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} onClick={() => onOpen(ref.id)}
    data-hoard-thing={"hoard://vitruvius/reference/" + ref.id} data-hoard-type="image" data-hoard-title={ref.title || ref.url}>
    <span className="thumb" data-look="content" style={{ overflow: "hidden", minHeight: poster ? undefined : 120 }}>
      {hover && video ? <video src={api.referenceFileUrl(ref.id, fileRelPath(video, ref.id))} poster={poster ? api.referenceFileUrl(ref.id, fileRelPath(poster, ref.id)) : undefined} muted loop autoPlay playsInline />
        : poster ? <img loading="lazy" src={api.referenceFileUrl(ref.id, fileRelPath(poster, ref.id))} alt={ref.title || ref.url} /> : null}
    </span>
    <b>{ref.title || ref.url}</b><small>{ref.analysis?.collection?.name || origin}</small>
  </button>;
}

function GalleryFragments({ gallery, fragments, es, refId }) {
  const L = (a, b) => (es ? a : b);
  const signals = Object.entries(fragments.signals || {}).filter(([, n]) => n > 0);
  return <div className="grid gap-2" data-testid="reference-fragments">
    <h3>{L("Muestra de", "Sample of")} {gallery.name}</h3>
    <p className="help">[vitruvius: gallery/{gallery.id} § {refId}]</p>
    {fragments.hero?.headline && <p>{fragments.hero.headline}{fragments.hero.lede ? `. ${fragments.hero.lede}` : ""}</p>}
    {!!fragments.headings?.length && <ul className="brief-list">{fragments.headings.slice(0, 10).map((h, i) => <li key={i}>{h.text}</li>)}</ul>}
    {!!fragments.ctas?.length && <p>{L("Botones", "Buttons")}: {fragments.ctas.join(", ")}</p>}
    {!!fragments.nav_links?.length && <p>{L("Navegación", "Navigation")}: {fragments.nav_links.join(", ")}</p>}
    {!!fragments.footer?.links?.length && <p>{L("Pie de página", "Footer")}: {fragments.footer.links.join(", ")}</p>}
    {fragments.footer?.html && <details><summary>{L("HTML del pie", "Footer HTML")}</summary><pre className="mono whitespace-pre-wrap" style={{ maxHeight: 200, overflow: "auto" }}>{fragments.footer.html}</pre></details>}
    {!!signals.length && <p>{L("Señales CSS", "CSS signals")}: {signals.map(([k, n]) => `${k} ${n}`).join(", ")}</p>}
    {gallery.license && <p className="help">{gallery.license}</p>}
  </div>;
}

function Detail({ id, t, onClose, onDeleted, es }) {
  const [ref, setRef] = useState(null);
  useEffect(() => { let on = true; api.reference(id).then((r) => on && setRef(r)).catch(() => on && setRef(null)); return () => { on = false; }; }, [id]);
  if (!ref) return null;
  const collection = ref.analysis?.collection;
  return <div className="gallery-detail" role="region" aria-label={ref.title || ref.url} data-hoard-thing={"hoard://vitruvius/reference/" + ref.id} data-hoard-type="image" data-hoard-title={ref.title || ref.url}>
    <div className="flex items-start gap-2"><h2 className="h-crece section-title">{ref.title || ref.url}</h2><button type="button" className="h-btn h-btn-0 h-btn-s" onClick={onClose}>{t("close")}</button></div>
    <a href={ref.url} target="_blank" rel="noreferrer" className="help break-all">{ref.url}</a>
    <div className="flex gap-3 items-start" data-look="content">
      {ref.files?.desktop && <img src={api.referenceFileUrl(ref.id, fileRelPath(ref.files.desktop, ref.id))} alt={t("gallery_detail_desktop")} className="thumb" style={{ flex: "1 1 68%", minWidth: 0 }} />}
      {ref.files?.mobile && <img src={api.referenceFileUrl(ref.id, fileRelPath(ref.files.mobile, ref.id))} alt={t("gallery_detail_mobile")} className="thumb" style={{ flex: "0 1 26%", minWidth: 0 }} />}
    </div>
    {ref.description && <p>{ref.description}</p>}
    {!!ref.palette?.length && <div><h3>{t("gallery_detail_palette")}</h3><div className="catalog-strip" style={{ height: 34 }} data-look="data">{ref.palette.map((hex, i) => <i key={i} style={{ background: hex }} title={hex} />)}</div></div>}
    {!!ref.fonts?.length && <p>{t("gallery_detail_fonts")}: {ref.fonts.join(", ")}</p>}
    {!!ref.libs?.length && <p>{t("gallery_detail_libs")}: {ref.libs.join(", ")}</p>}
    {!!ref.tags?.length && <p className="help">{ref.tags.join(", ")}</p>}
    {(ref.motion?.animations || ref.motion?.transitions) ? <p>{t("gallery_detail_motion")}: {ref.motion.animations ?? 0} {t("gallery_motion_animations")}, {ref.motion.transitions ?? 0} {t("gallery_motion_transitions")}{ref.motion.scroll_driven ? `, ${t("gallery_motion_scroll")}` : ""}{ref.motion.reduced_motion_respected ? `, ${t("gallery_motion_reduced")}` : ""}</p> : null}
    {(ref.vibe || ref.analysis?.raw) && <div><h3>{t("gallery_detail_analysis")}</h3><p>{ref.vibe}</p>{ref.analysis?.raw && <p>{ref.analysis.raw}</p>}</div>}
    {collection && <div className="help"><p>{collection.name}, {collection.key}</p>{collection.source_revision && <p className="break-all">{metadataText(collection.source_revision)}</p>}{collection.license && <p>{es ? "Licencia" : "Licence"}: {metadataText(collection.license)}</p>}
      {collection.related_patterns != null && <p>{es ? "Patrones" : "Patterns"}: {[collection.related_patterns].flat().map(metadataText).join(", ")}</p>}</div>}
    {ref.analysis?.gallery && <GalleryFragments gallery={ref.analysis.gallery} fragments={ref.analysis.fragments || {}} es={es} refId={ref.id} />}
    {ref.note && <p>{ref.note}</p>}
    <div><ConfirmButton t={t} onConfirm={() => onDeleted(ref.id)} className="h-btn h-btn-x" /></div>
  </div>;
}

export default function Gallery({ param }) {
  const { t, notify, lang } = useApp();
  const es = lang === "es";
  const [collections, setCollections] = useState([]);
  const [collection, setCollection] = useState("");
  const [manifestPath, setManifestPath] = useState("");
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState(null);
  const [nextBefore, setNextBefore] = useState(null);
  const [loading, setLoading] = useState(false);
  const requestId = useRef(0);
  const appliedFilters = useRef({});
  useCopilotForm("collection-draft", { initial: { path: "", collection: "" }, current: { path: manifestPath, collection } });
  const [items, setItems] = useState(null);
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState("");
  const [vibe, setVibe] = useState("");
  const [lib, setLib] = useState("");
  const [addUrl, setAddUrl] = useState("");
  const [addTags, setAddTags] = useState("");
  const [addNote, setAddNote] = useState("");
  const [video, setVideo] = useState(true);
  const [analyze, setAnalyze] = useState(true);
  useCopilotForm("reference-draft", {
    initial: { url: "", tags: "", note: "", video: true, analyze: true },
    current: { url: addUrl, tags: addTags, note: addNote, video, analyze },
  });
  const [busy, setBusy] = useState(false);
  const [openId, setOpenId] = useState(param);
  const [tab, setTab] = useState("refs");
  const [side, setSide] = useState("");
  const [more, setMore] = useState(false);
  useEffect(() => { if (param) setOpenId(param); }, [param]);
  const show = (id) => { setOpenId(id); setSide(""); window.history.replaceState(null, "", "#/gallery" + (id ? "/" + id : "")); };

  const load = async (more = false) => {
    const revision = ++requestId.current;
    setLoading(true);
    const filters = more ? appliedFilters.current : { query: query || undefined, tags: tag || undefined, vibe: vibe || undefined, lib: lib || undefined, collection: collection || undefined };
    if (!more) appliedFilters.current = filters;
    try {
      const res = await api.references({ ...filters, before: more ? nextBefore : undefined, limit: 60 });
      if (revision !== requestId.current) return;
      setItems((old) => more ? [...(old || []), ...res.references.filter((item) => !(old || []).some((previous) => previous.id === item.id))] : res.references);
      setNextBefore(res.next_before);
    } catch (error) { if (revision === requestId.current) notify(error.message); }
    finally { if (revision === requestId.current) setLoading(false); }
  };
  const loadCollections = () => api.referenceCollections().then((res) => setCollections(res.collections)).catch((error) => notify(error.message));
  useEffect(() => { load(); loadCollections(); return () => { requestId.current++; }; }, []);
  const importCollection = async (event) => {
    event.preventDefault();
    setImporting(true);
    try { setImportResult(await api.referenceImportCollection({ path: manifestPath })); loadCollections(); load(); }
    catch (error) { notify(error.message); }
    finally { setImporting(false); }
  };
  useCopilotRefresh(load);
  useCopilotObjects(openId ? [{ kind: "reference", id: openId }] : []);

  const runFilter = (e) => {
    e.preventDefault();
    load();
  };

  const addReference = async (e) => {
    e.preventDefault();
    if (!addUrl.trim()) return;
    setBusy(true);
    try {
      await api.referenceAdd({
        url: addUrl,
        tags: addTags ? addTags.split(",").map((s) => s.trim()).filter(Boolean) : undefined,
        note: addNote,
        video,
        analyze,
      });
      setAddUrl("");
      setAddTags("");
      setAddNote("");
      notify(t("saved"));
      load();
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const deleteReference = async (id) => {
    try {
      await api.referenceDelete(id);
      show(null);
      load();
    } catch (e) {
      notify(e.message);
    }
  };

  const filtered = query || tag || vibe || lib || collection;
  return <>
    <header className="page-bar">
      <h1>{t("nav_gallery")}</h1>
      <div className="h-seg" role="group" aria-label={t("nav_gallery")}>
        <button type="button" aria-pressed={tab === "refs"} onClick={() => setTab("refs")}>{es ? "Referencias" : "References"}</button>
        <button type="button" aria-pressed={tab === "sources"} onClick={() => setTab("sources")}>{es ? "Dónde mirar" : "Where to look"}</button>
      </div>
      <span className="h-crece" />
      <button type="button" className="btn btn-primary" aria-expanded={side === "add"} onClick={() => { setTab("refs"); show(null); setSide(side === "add" ? "" : "add"); }}>{t("gallery_add")}</button>
    </header>
    {tab === "sources" && <div className="page"><DesignGalleries lang={lang} notify={notify} onOpen={(id) => { setTab("refs"); show(id); }} onChanged={() => load()} /></div>}
    {tab === "refs" && <div className={`columns is-fill ${openId || side ? "has-side" : ""}`}>
      <div className="column-main">
        <form onSubmit={runFilter} className="house-tools" style={{ padding: "0 0 10px", marginBottom: 14 }}>
          <input className="h-campo" style={{ maxWidth: 260 }} type="search" placeholder={t("gallery_filter_query")} value={query} onChange={(e) => setQuery(e.target.value)} aria-label={t("gallery_filter_query")} />
          <select className="h-sel" style={{ width: 210 }} aria-label={es ? "Colección" : "Collection"} value={collection} onChange={(event) => setCollection(event.target.value)}>
            <option value="">{es ? "Todas las colecciones" : "All collections"}</option>
            {collections.map((item) => <option key={item.id} value={item.id}>{item.name} ({item.count})</option>)}
          </select>
          {more && [[tag, setTag, t("gallery_filter_tag")], [vibe, setVibe, t("gallery_filter_vibe")], [lib, setLib, t("gallery_filter_lib")]].map(([value, set, label]) =>
            <input key={label} className="h-campo" style={{ width: 130 }} placeholder={label} aria-label={label} value={value} onChange={(e) => set(e.target.value)} />)}
          <button type="submit" className="h-btn">{es ? "Buscar" : "Search"}</button>
          <button type="button" className="h-btn h-btn-0" aria-pressed={more} onClick={() => setMore(!more)}>{es ? "Más filtros" : "More filters"}</button>
        </form>
        {items?.length === 0 && <div className="h-vacio"><b>{filtered ? t("gallery_no_results") : (es ? "Ninguna referencia" : "No references")}</b>{filtered ? <button type="button" className="h-btn" onClick={() => { setQuery(""); setTag(""); setVibe(""); setLib(""); setCollection(""); setTimeout(() => load(), 0); }}>{es ? "Quitar filtros" : "Clear filters"}</button> : null}</div>}
        {!!items?.length && <div className="gallery-wall">{items.map((ref) => <ReferenceCard key={ref.id} ref={ref} es={es} active={openId === ref.id} onOpen={show} />)}</div>}
        {nextBefore && <button className="btn" disabled={loading} onClick={() => load(true)}>{loading ? (es ? "Cargando…" : "Loading…") : (es ? "Ver más referencias" : "Load more references")}</button>}
      </div>
      {(openId || side) && <aside className="column-side" aria-label={es ? "Detalle" : "Details"}>
        {openId && <Detail key={openId} id={openId} t={t} es={es} onClose={() => show(null)} onDeleted={deleteReference} />}
        {side === "add" && !openId && <>
          <form onSubmit={addReference}>
            <h3 className="section-title">{es ? "Capturar una web" : "Capture a website"}</h3>
            <label className="h-dato"><span>{es ? "Dirección" : "Address"}</span><input className="h-campo" type="url" autoFocus value={addUrl} onChange={(e) => setAddUrl(e.target.value)} aria-label={t("gallery_add_url")} /></label>
            <label className="h-dato"><span>{es ? "Etiquetas" : "Tags"}</span><input className="h-campo" value={addTags} onChange={(e) => setAddTags(e.target.value)} aria-label={t("gallery_add_tags")} /></label>
            <label className="h-dato"><span>{es ? "Nota" : "Note"}</span><input className="h-campo" value={addNote} onChange={(e) => setAddNote(e.target.value)} aria-label={t("gallery_add_note")} /></label>
            <label className="h-dato"><span>{t("gallery_add_video")}</span><input type="checkbox" className="h-int" checked={video} onChange={(e) => setVideo(e.target.checked)} /></label>
            <label className="h-dato"><span>{t("gallery_add_analyze")}</span><input type="checkbox" className="h-int" checked={analyze} onChange={(e) => setAnalyze(e.target.checked)} /></label>
            <button type="submit" className="h-btn h-btn-1 mt-2" disabled={busy || !addUrl.trim()}>{busy ? t("gallery_capturing") : t("gallery_add")}</button>
          </form>
          <form onSubmit={importCollection} className="mt-8">
            <h3 className="section-title">{es ? "Importar una colección del disco" : "Import a collection from disk"}</h3>
            <label className="h-dato"><span>{es ? "Manifiesto" : "Manifest"}</span><input id="collection-path" className="h-campo" value={manifestPath} onChange={(event) => setManifestPath(event.target.value)} placeholder="C:/references/collection.json" /></label>
            <button className="h-btn mt-2" disabled={importing || !manifestPath.trim()}>{importing ? (es ? "Importando…" : "Importing…") : (es ? "Importar" : "Import")}</button>
            {importResult && <div className="help mt-3" role="status">{importResult.collection.name}: {importResult.imported} {es ? "nuevas" : "new"}, {importResult.reused} {es ? "ya estaban" : "already here"}, {importResult.errors.length} {es ? "errores" : "errors"}.
              {importResult.errors.map((error) => <p key={error.index}>{error.key || error.index}: {error.error}</p>)}</div>}
          </form>
        </>}
      </aside>}
    </div>}
  </>;
}
