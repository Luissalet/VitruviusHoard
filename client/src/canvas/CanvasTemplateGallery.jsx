import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { originalSwatches } from "./projectColors.js";

const englishFeatures = {
  "formulario": "form", "tabla": "table", "gráfica": "chart", "navegación": "navigation",
  "contenido desplegable": "expandable content", "reproductor de audio": "audio player", "vídeo": "video",
  "ejemplo de código": "code example", "datos de contacto": "contact details", "progreso": "progress",
  "diálogo": "dialog", "medidor": "meter", "tabla ordenable": "sortable table", "tabla con filtros": "filterable table",
  "código de un solo uso": "one-time code", "medidor de contraseña": "password strength meter",
  "selector de intervalo": "range picker", "progreso de lecciones": "lesson progress", "aviso temporal": "notification",
  "lista de validación": "validation checklist", "indicador de pasos": "step indicator", "lista filtrable": "filterable list",
  "copia de código": "copy code", "pestañas": "tabs", "panel lateral": "side panel", "selector de fecha": "date picker",
  "menú desplegable": "drop-down menu", "selector con búsqueda": "searchable selector",
  "diálogo desplazable": "scrollable dialog", "procedimiento ordenado": "ordered steps",
  "recuadro de requisitos": "requirements summary", "importe con unidad": "amount with unit",
  "validación del campo": "field validation", "interruptor de ajustes": "settings switch", "nota lateral": "side note",
  "respuestas editables": "editable answers", "paginación": "pagination", "filtro segmentado": "segmented filter",
  "aviso descartable": "dismissible notice", "migas de pan": "breadcrumbs", "contador de caracteres": "character count",
  "fecha por partes": "day, month and year fields", "resumen de errores": "error summary", "estado por tarea": "task status",
  "control deslizante": "slider", "varios archivos": "multiple file upload", "carga de archivo": "file upload",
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
  const [pagePath, setPagePath] = useState("/");
  const requestId = useRef(0),
    detailId = useRef(0);
  const tr = (spanish, english) => (es ? spanish : english);
  const pages = chosen?.pages || [];
  const page = pages.find((item) => item.path === pagePath) || pages[0];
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
      setTotal(result.recommendations.length);
      setState("ready");
      if (result.recommendations.length) await choose(result.recommendations[0]);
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
  return (
    <section className="template-gallery" aria-label={tr("Galería de plantillas", "Template gallery")}>
      {mode === "recommend" ? (
        <div className="template-brief">
          <label className="label">
            {tr("¿Qué quieres crear?", "What would you like to build?")}
            <textarea className="field" rows={3} value={description}
              aria-label={tr("Descripción", "Description")}
              placeholder={tr("Un tablero de biblioteca con columnas para las tareas pendientes, en curso y terminadas…", "A library board with columns for planned, active and completed tasks…")}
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
      {state === "loading" && (
        <p className="help" role="status">
          {tr("Buscando plantillas…", "Finding templates…")}
        </p>
      )}
      {state === "ready" && !rows.length && (
        <p className="help">
          {tr("No hay plantillas para esta búsqueda.", "No templates match this search.")}
        </p>
      )}
      <div className="template-choices">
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
              {row.page_count > 1 && <span>{row.page_count} {tr("páginas", "pages")}</span>}
              <span>{row.reason || row.description}</span>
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
          {!!chosen.features?.length && <p className="template-features">
            <strong>{tr("Incluye", "Includes")}</strong>{" "}
            {new Intl.ListFormat(es ? "es" : "en", { type: "conjunction" })
              .format(chosen.features.map(feature => es ? feature : englishFeatures[feature] || feature))}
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
                  {s.name}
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
