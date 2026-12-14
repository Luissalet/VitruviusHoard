import React, { useEffect, useRef, useState } from "react";
import TemplateColour, { styleName } from "./TemplateColour.jsx";
import TemplateComparison from "./TemplateComparison.jsx";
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

export default function CanvasTemplateGallery({ mode, es, description, onDescriptionChange, chosen, onChoose }) {
  const [query, setQuery] = useState(""),
    [kind, setKind] = useState(""),
    [offset, setOffset] = useState(0);
  const [rows, setRows] = useState([]),
    [total, setTotal] = useState(0),
    [state, setState] = useState("idle");
  const [error, setError] = useState("");
  const [exclusions, setExclusions] = useState({ keys: [] });
  const [pagePath, setPagePath] = useState("/");
  const requestId = useRef(0),
    detailId = useRef(0);
  const tr = (spanish, english) => (es ? spanish : english);
  const suggestionsOnly = mode === "recommend" && rows.length > 0 && !preferredRecommendation(rows);
  const pages = chosen?.pages || [];
  const features = (es ? chosen?.features : chosen?.features_en) || [];
  const page = pages.find((item) => item.path === pagePath) || pages[0];
  const brand = chosen?.styles.find(style => style.seed);
  const swatches = chosen?.style === "original" ? originalSwatches(chosen.tokens) : [];
  const choose = async (row) => {
    const seq = ++detailId.current;
    setPagePath("/");
    const style = row.styles.some((option) => option.id === row.suggested_style)
      ? row.suggested_style
      : "original";
    onChoose({ ...row, style });
    try {
      const detail = await api.templateDetail(row.id);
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
    if (mode !== "gallery") {
      setState("idle");
      return;
    }
    setState("loading");
    const timer = setTimeout(async () => {
      try {
        const result = await api.templateSearch({ q: query, kind, offset, limit: 8 });
        if (seq !== requestId.current) return;
        setRows(result.templates);
        setTotal(result.total);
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
  }, [mode, query, kind, offset]);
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
    setRows([]);
    setTotal(0);
    setState("loading");
    setError("");
    try {
      const result = await api.templateRecommend(description.trim());
      if (seq !== requestId.current) return;
      setRows(result.recommendations);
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
  const filtered = (setter, value) => {
    setter(value);
    setOffset(0);
  };
  const excludedLabels = es ? exclusions.labels : exclusions.englishLabels;
  const excludedCount = exclusions.keys.length;
  return (
    <section className="template-gallery" aria-label={tr("Galería de plantillas", "Template gallery")}>
      {mode === "recommend" ? (
        <div className="template-brief">
          <label className="label">
            {tr("¿Qué quieres crear?", "What would you like to build?")}
            <textarea className="field" rows={3} value={description}
              aria-label={tr("Descripción", "Description")}
              placeholder={tr("Una bandeja con panel de lectura y filtro de mensajes pendientes, sin gráficos, tablas ni diálogos, en oscuro…", "An inbox with a reading pane and unread message filter, without charts, tables or dialogs, in dark mode…")}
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
          const style = active ? chosen.style : row.suggested_style || "original";
          return (
            <button
              type="button"
              className="template-choice"
              key={row.id}
              aria-pressed={active}
              onClick={() => choose(row)}
            >
              <picture>
                {row.thumbnail_mobile && (
                  <source media="(max-width:760px)" srcSet={thumbnail(row.thumbnail_mobile, style)} />
                )}
                <img loading="lazy" src={thumbnail(row.thumbnail, style)} alt="" />
              </picture>
              <strong>{row.name}</strong>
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
      {total > 8 && mode === "gallery" && (
        <div className="template-paging">
          <button type="button" className="btn" disabled={!offset} onClick={() => setOffset(offset - 8)}>
            {tr("Anterior", "Previous")}
          </button>
          <span>
            {offset + 1}–{Math.min(offset + 8, total)} / {total}
          </span>
          <button
            type="button"
            className="btn"
            disabled={offset + 8 >= total}
            onClick={() => setOffset(offset + 8)}
          >
            {tr("Siguiente", "Next")}
          </button>
        </div>
      )}
      {chosen && (
        <div className="template-style">
          <strong>{chosen.name}</strong>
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
            <TemplateColour key={chosen.id} {...{es, chosen, onChoose}} />}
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
    </section>
  );
}
