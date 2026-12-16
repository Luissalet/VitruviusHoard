import React, { useCallback, useEffect, useRef, useState } from "react";
import "./gallery.css";
import { acquireThumbSlot } from "./thumbQueue.js";
import TemplateColour from "./TemplateColour.jsx";
import TemplateComparison, { styleName } from "./TemplateComparison.jsx";
import { api } from "../api.js";
import { preferredRecommendation } from "./templateRecommendations.js";
import { originalSwatches } from "./projectColors.js";

const formatNames = {
  application: ["Aplicación", "Application"],
  page: ["Página", "Page"],
  block: ["Bloque", "Block"],
};

function thumbnail(path, style) {
  const url = new URL(path, window.location.origin);
  url.searchParams.set("style", style);
  return url.pathname + url.search;
}

const PAGE = 24;

// A card's picture: something presentable while the render is being made, and another try if it fails.
function Thumb({ path, mobile, style, label, className }) {
  const [state, setState] = useState("loading"),
    [tries, setTries] = useState(0),
    [near, setNear] = useState(typeof IntersectionObserver === "undefined"),
    [granted, setGranted] = useState(false);
  const box = useRef(null),
    release = useRef(null);
  const finish = () => {
    release.current?.();
    release.current = null;
  };
  useEffect(() => {
    if (near || !box.current) return undefined;
    const watcher = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) setNear(true);
    }, { rootMargin: "500px" });
    watcher.observe(box.current);
    return () => watcher.disconnect();
  }, [near]);
  useEffect(() => {
    if (!near) return undefined;
    setGranted(false);
    const withdraw = acquireThumbSlot(give => {
      release.current = give;
      setGranted(true);
    });
    return () => {
      withdraw();
      finish();
    };
  }, [near, tries]);
  useEffect(() => {
    if (state !== "error" || tries >= 5) return undefined;
    const timer = setTimeout(() => setTries(count => count + 1), 1500 * (tries + 1));
    return () => clearTimeout(timer);
  }, [state, tries]);
  const retry = tries ? "&retry=" + tries : "";
  return (
    <picture ref={box} className={"template-thumb " + (className || "")} data-state={state} data-label={label}>
      {granted && mobile && <source media="(max-width:760px)" srcSet={thumbnail(mobile, style) + retry} />}
      <img src={granted ? thumbnail(path, style) + retry : undefined} alt=""
        onLoad={() => { setState("ready"); finish(); }} onError={() => { setState("error"); finish(); }} />
    </picture>
  );
}

export default function CanvasTemplateGallery({ mode, es, description, onDescriptionChange, chosen, onChoose, onOpen, footer, children }) {
  const [query, setQuery] = useState(""),
    [kind, setKind] = useState(""),
    [group, setGroup] = useState("");
  const [rows, setRows] = useState([]),
    [total, setTotal] = useState(0),
    [groups, setGroups] = useState([]),
    [more, setMore] = useState(false),
    [state, setState] = useState("idle");
  const sentinel = useRef(null),
    loading = useRef(false),
    loaded = useRef(0);
  const [error, setError] = useState("");
  const [exclusions, setExclusions] = useState({ keys: [] });
  const [pagePath, setPagePath] = useState("/");
  const [briefColors, setBriefColors] = useState([]);
  const [variants, setVariants] = useState(() => new Map());
  const requestId = useRef(0),
    detailId = useRef(0);
  const tr = (spanish, english) => (es ? spanish : english);
  const suggestionsOnly = mode === "recommend" && rows.length > 0 && !preferredRecommendation(rows);
  const pages = chosen?.pages || [];
  const features = (es ? chosen?.features : chosen?.features_en) || [];
  const page = pages.find((item) => item.path === pagePath) || pages[0];
  const brand = chosen?.styles.find(style => style.seed);
  const swatches = chosen?.style === "original" ? originalSwatches(chosen.tokens) : [];
  const choose = async (row, previous, open) => {
    if (previous?.id === row.id && previous.pages) {
      if (open) onOpen?.(previous);
      return;
    }
    if (previous && previous.id !== row.id) {
      // Searches replace the rows. Remember applied styles, never pending colour requests.
      const { id, style, styles } = previous;
      setVariants(current => new Map(current).set(id, { style, styles }));
    }
    const seq = ++detailId.current;
    setPagePath("/");
    const saved = previous?.id === row.id ? previous : row;
    const style = saved.style || saved.styles.find(option => option.id === row.suggested_style)?.id || "original";
    const seed = saved.styles.find(option => option.seed)?.seed;
    onChoose({ ...saved, style });
    if (open) onOpen?.({ ...saved, style });
    try {
      const detail = await api.templateDetail(row.id, seed);
      if (seq === detailId.current) {
        onChoose((current) => current?.id === row.id ? { ...current, ...detail, style: current.style } : current);
      }
    } catch (e) {
      if (seq === detailId.current) setError(e.message);
    }
  };
  useEffect(() => {
    const seq = ++requestId.current;
    setError("");
    setRows([]);
    setTotal(0);
    loaded.current = 0;
    loading.current = false;
    if (mode !== "gallery") {
      setState("idle");
      return;
    }
    setState("loading");
    const timer = setTimeout(async () => {
      try {
        const result = await api.templateSearch({ q: query, kind, group, offset: 0, limit: PAGE });
        if (seq !== requestId.current) return;
        loaded.current = result.templates.length;
        setRows(result.templates);
        setTotal(result.total);
        setGroups(result.groups || []);
        setState("ready");
      } catch (e) {
        if (seq === requestId.current) {
          setState("error");
          setError(e.message);
        }
      }
    }, 150);
    return () => {
      clearTimeout(timer);
      requestId.current++;
    };
  }, [mode, query, kind, group]);
  useEffect(() => {
    if (mode === "gallery") api.templateWarm?.().catch(() => {});
  }, [mode]);
  const loadMore = useCallback(async () => {
    if (loading.current || mode !== "gallery" || loaded.current >= total) return;
    loading.current = true;
    setMore(true);
    const seq = requestId.current;
    try {
      const result = await api.templateSearch({ q: query, kind, group, offset: loaded.current, limit: PAGE });
      if (seq !== requestId.current) return;
      setRows(current => {
        const seen = new Set(current.map(row => row.id)),
          next = [...current, ...result.templates.filter(row => !seen.has(row.id))];
        loaded.current = next.length;
        return next;
      });
      setTotal(result.total);
    } catch (e) {
      if (seq === requestId.current) setError(e.message);
    } finally {
      loading.current = false;
      setMore(false);
    }
  }, [mode, query, kind, group, total]);
  useEffect(() => {
    const node = sentinel.current;
    if (!node || state !== "ready" || rows.length >= total || typeof IntersectionObserver === "undefined") return undefined;
    const watcher = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) void loadMore();
    }, { rootMargin: "0px 0px 700px 0px" });
    watcher.observe(node);
    return () => watcher.disconnect();
  }, [state, rows.length, total, loadMore]);
  useEffect(
    () => () => {
      detailId.current++;
      requestId.current++;
    },
    [],
  );
  const recommend = async () => {
    const seq = ++requestId.current;
    detailId.current++;
    onChoose(null);
    setVariants(new Map());
    setRows([]);
    setTotal(0);
    setState("loading");
    setError("");
    try {
      const result = await api.templateRecommend(description.trim());
      if (seq !== requestId.current) return;
      setRows(result.recommendations);
      setBriefColors(result.brand_colors || []);
      setExclusions({ keys: result.excluded_features || [],
        labels: result.excluded_labels, englishLabels: result.excluded_labels_en });
      setTotal(result.recommendations.length);
      setState("ready");
      const preferred = preferredRecommendation(result.recommendations);
      if (preferred) await choose(preferred);
    } catch (e) {
      if (seq === requestId.current) {
        setError(e.message);
        setState("error");
      }
    }
  };
  const filtered = (setter, value) => setter(value);
  const excludedLabels = es ? exclusions.labels : exclusions.englishLabels;
  const excludedCount = exclusions.keys.length;
  return (
    <section className="template-gallery" aria-label={tr("Galería de plantillas", "Template gallery")}>
      <div className="template-main">
      {mode === "recommend" ? (
        <div className="template-brief">
          <label className="label">
            {tr("¿Qué quieres crear?", "What would you like to build?")}
            <textarea className="field" rows={3} value={description}
              aria-label={tr("Descripción", "Description")}
              placeholder={tr("Una caja de ritmos en modo claro, con color de marca #843adc, sin tablas…", "A drum machine in light mode with brand colour #843adc, without tables…")}
              onChange={(event) => {
                onDescriptionChange(event.target.value);
                requestId.current++;
                detailId.current++;
                onChoose(null);
                setRows([]);
                setState("idle");
                setError("");
              }} />
          </label>
          <button
          type="button"
          className="btn btn-primary"
          disabled={!description.trim() || state === "loading"}
          onClick={recommend}
        >
          {tr("Elegir según la descripción", "Choose from the description")}
          </button>
        </div>
      ) : (
        <div className="template-filters">
          <label className="label">
            {tr("Buscar plantillas", "Find templates")}
            <input
              type="search"
              className="field"
              value={query}
              onChange={(e) => filtered(setQuery, e.target.value)}
            />
          </label>
          <label className="label">
            {tr("Tipo", "Type")}
            <select className="field" value={kind} onChange={(e) => filtered(setKind, e.target.value)}>
              {[
                ["", "Todos", "All"],
                ["application", "Aplicaciones", "Applications"],
                ["page", "Páginas", "Pages"],
                ["block", "Bloques", "Blocks"],
              ].map((r) => (
                <option key={r[0]} value={r[0]}>
                  {r[es ? 1 : 2]}
                </option>
              ))}
            </select>
          </label>
          {groups.length > 0 && (
            <div className="template-groups" role="group" aria-label={tr("Categorías", "Categories")}>
              {[{ id: "", name: "Todas", name_en: "All", count: groups.reduce((sum, item) => sum + item.count, 0) }, ...groups]
                .map(item => (
                  <button type="button" key={item.id} className="template-group" aria-pressed={group === item.id}
                    onClick={() => filtered(setGroup, item.id)}>
                    {es ? item.name : item.name_en}<small>{item.count}</small>
                  </button>
                ))}
            </div>
          )}
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {mode === "recommend" && state === "ready" && excludedCount > 0 && (
        <div className="template-exclusions help" role="status">
          {excludedLabels?.length === excludedCount ? <>
            <strong>{tr("Controles excluidos", "Excluded controls")}</strong>
            <ul>{exclusions.keys.map((key, index) => <li key={key}>{excludedLabels[index]}</li>)}</ul>
          </> : excludedCount === 1 ? tr("Se ha excluido un tipo de control.", "One control type was excluded.")
            : tr(`Se han excluido ${excludedCount} tipos de control.`, `${excludedCount} control types were excluded.`)}
        </div>
      )}
      {state === "loading" && (
        <p className="help" role="status">
          {tr("Buscando plantillas…", "Finding templates…")}
        </p>
      )}
      {state === "ready" && suggestionsOnly && (
        <p className="help template-alternative" role="status">
          {tr("Ninguna de estas plantillas incluye los controles que has pedido. Puedes cambiar la descripción o elegir una plantilla para adaptarla.",
              "None of these templates includes the controls you asked for. You can change the description or choose a template to adapt.")}
        </p>
      )}
      {state === "ready" && !rows.length && (
        <p className="help">
          {tr("No hay plantillas para esta búsqueda.", "No templates match this search.")}
        </p>
      )}
      <div className={mode === "recommend" ? "template-choices template-recommendations" : "template-choices"}>
        {rows.map((row) => {
          const active = chosen?.id === row.id;
          const choice = active ? chosen : { ...row, ...variants.get(row.id) };
          const style = choice.style || row.suggested_style || "original";
          const accent = choice.styles.find(option => option.id === style && option.seed);
          return (
            <button
              type="button"
              className="template-choice"
              key={row.id}
              aria-pressed={active}
              onClick={() => choose(choice, chosen)}
              onDoubleClick={() => choose(choice, chosen, true)}
            >
              <Thumb path={row.thumbnail} mobile={row.thumbnail_mobile} style={style} key={row.id + style}
                label={formatNames[row.kind]?.[es ? 0 : 1]} />
              <strong>{row.name}</strong>
              {mode === "recommend" && accent && <span className="template-brief-accent">
                <i aria-hidden="true" style={{ backgroundColor: accent.seed }} />
                {styleName(accent, es)}
                {accent.adjusted && <span>
                  <span className="sr-only">{tr("Acento ajustado", "Adjusted accent")}</span>
                  <span aria-hidden="true">→</span>
                  <i aria-hidden="true" style={{ backgroundColor: accent.colors.primary }} />
                  {accent.colors.primary}
                </span>}
              </span>}
              {mode === "recommend" && formatNames[row.kind] && <span>{formatNames[row.kind][es ? 0 : 1]}</span>}
              {(row.feature_coverage?.requested > 1 || suggestionsOnly) && <span className="template-coverage">
                <meter min={0} max={row.feature_coverage.requested} value={row.feature_coverage.matched}
                  aria-label={tr("Controles solicitados que incluye", "Requested controls included")}
                  aria-valuetext={es ? `${row.feature_coverage.matched} de ${row.feature_coverage.requested}` :
                    `${row.feature_coverage.matched} of ${row.feature_coverage.requested}`} />
                <small aria-hidden="true">{row.feature_coverage.matched}/{row.feature_coverage.requested} {tr("controles", "controls")}</small>
              </span>}
              {row.page_count > 1 && <span>{row.page_count} {tr("páginas", "pages")}</span>}
              <span className="template-reason">{(es ? row.reason : row.reason_en) || row.description}</span>
            </button>
          );
        })}
      </div>
      {mode === "gallery" && state === "ready" && total > 0 && (
        <div className="template-more">
          <p className="help" role="status">
            {tr(`${rows.length} de ${total} plantillas`, `${rows.length} of ${total} templates`)}
          </p>
          {rows.length < total && (
            <>
              <div ref={sentinel} className="template-sentinel" aria-hidden="true" />
              <button type="button" className="btn" disabled={more} onClick={() => void loadMore()}>
                {more ? tr("Cargando…", "Loading…") : tr("Ver más", "Show more")}
              </button>
            </>
          )}
        </div>
      )}
      </div>
      <div className="template-side">
        <aside className="template-detail" aria-label={tr("Plantilla elegida", "Chosen template")}>
          {!chosen && <p className="template-detail-empty help">
            {tr("Elige una plantilla para ver aquí su vista previa.", "Choose a template to preview it here.")}
          </p>}
      {chosen && (
        <figure className="template-detail-preview" role="img"
          aria-label={tr(`Vista previa de ${chosen.name}`, `Preview of ${chosen.name}`)}>
          <Thumb key={"wide" + chosen.id + chosen.style + (page?.path || "")} path={page?.thumbnail || chosen.thumbnail}
            style={chosen.style} label={chosen.name} className="is-desktop" />
          <Thumb key={"phone" + chosen.id + chosen.style + (page?.path || "")}
            path={page?.thumbnail_mobile || chosen.thumbnail_mobile} style={chosen.style} label="" className="is-phone" />
        </figure>
      )}
      {chosen && (
        <div className="template-style">
          <strong>{chosen.name}</strong>
          {chosen.origin !== "original" && briefColors.length > 0 && <p className="help" role="status">
            {tr("El color de la descripción solo se aplica a plantillas originales.",
                "Only original templates support the colour from the description.")}
          </p>}
          {!!features.length && <p className="template-features">
            <strong>{tr("Incluye", "Includes")}</strong>{" "}
            {new Intl.ListFormat(es ? "es" : "en", { type: "conjunction" })
              .format(features)}
          </p>}
          {swatches.length > 0 && <ul className="template-swatches" aria-label={tr("Colores de la plantilla", "Template colours")}>
            {swatches.map((color) => <li key={color} title={color} style={{backgroundColor: color}}>
              <span className="sr-only">{color}</span>
            </li>)}
          </ul>}
          <label className="label">
            {tr("Estilo de la plantilla", "Template style")}
            <select
              className="field"
              value={chosen.style}
              onChange={(e) => onChoose({ ...chosen, style: e.target.value })}
            >
              {chosen.styles.map((s) => (
                <option key={s.id} value={s.id}>
                  {styleName(s, es)}
                </option>
              ))}
            </select>
          </label>
          {pages.length > 1 && (
            <label className="label">
              {tr("Página de vista previa", "Preview page")}
              <select className="field" value={page.path} onChange={(e) => setPagePath(e.target.value)}>
                {pages.map((item) => (
                  <option key={item.path} value={item.path}>{item.title || item.path}</option>
                ))}
              </select>
            </label>
          )}
          <TemplateComparison key={"compare-" + chosen.id + (brand?.seed || "")} {...{es, chosen, page, onChoose}} />
          {chosen.origin === "original" && chosen.tokens?.["--vt-primary"] && chosen.provenance?.license_status === "verified" &&
            <TemplateColour key={chosen.id} {...{es, chosen, page, onChoose, briefColors}} />}
          {chosen.provenance?.license_status !== "verified" && (
            <p className="help">{tr("Licencia pendiente de revisión.", "Licence under review.")}</p>
          )}
        </div>
      )}
      {pages.length > 1 && page && (
        <picture className="template-page-preview">
          {page.thumbnail_mobile && (
            <source media="(max-width:760px)" srcSet={thumbnail(page.thumbnail_mobile, chosen.style)} />
          )}
          <img src={thumbnail(page.thumbnail, chosen.style)} alt={`${chosen.name} · ${page.title || page.path}`} />
        </picture>
      )}
        </aside>
        {children}
      </div>
      {footer}
    </section>
  );
}
