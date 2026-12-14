import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { hex } from "./PaletteSource.jsx";
import "./template-comparison.css";

function Sample({ url, alt, choose, es, name }) {
  const [status, setStatus] = useState("loading");
  const [retry, setRetry] = useState(0);
  return <>
    <div className="template-sample">
      {status === "loading" && <span role="status">{es ? "Cargando…" : "Loading…"}</span>}
      {status === "error" ? <div role="alert">
        <p>{es ? "No se pudo cargar la vista." : "Preview unavailable."}</p>
        <button type="button" className="btn" onClick={() => {
          setRetry(n => n + 1);
          setStatus("loading");
        }}>{es ? "Reintentar" : "Retry"}</button>
      </div> : <img alt={alt} src={url + (retry ? "&retry=" + retry : "")} hidden={status !== "ready"}
        onLoad={() => setStatus("ready")} onError={() => setStatus("error")} />}
    </div>
    <button className="btn btn-primary" type="button" disabled={status !== "ready"} onClick={choose}>
      {(es ? "Usar " : "Use ") + name}
    </button>
  </>;
}

export function styleName(style, es) {
  if (es || !style.seed) return style.name;
  return (style.mode === "light" ? "Light" : "Dark") + " · " + style.seed;
}

function Pair({ es, chosen, page, mobile, side, setSide, pair, alternatives, setOther, choose }) {
  const path = mobile ? "thumbnail_mobile" : "thumbnail";
  const url = style => {
    if (page.path === "/" && style[path]) return style[path];
    const target = new URL(page[path], window.location.origin);
    target.searchParams.set("style", style.id);
    return target.pathname + target.search;
  };
  return <>
    <div className="template-compare-switch">
      {Object.entries(pair).map(([slot, style]) => <button type="button" className="btn" key={slot}
        aria-pressed={side === slot} onClick={() => setSide(slot)}>{slot} · {styleName(style, es)}</button>)}
    </div>
    <div className="template-pair" data-phone={mobile}>
      {Object.entries(pair).map(([slot, style]) => <section key={slot} data-active={side === slot}>
        {!alternatives ? <div className="template-accent-info">
            <strong>{slot} · {style.adjusted ? (es ? "Ajustado" : "Adjusted") : (es ? "Exacto" : "Exact")}</strong>
            <span title={es ? "Acento aplicado" : "Applied accent"} style={{ backgroundColor: style.colors.primary, color: style.colors["on-primary"] }}>
              {style.colors.primary}
            </span>
            <small>{es ? "Botón" : "Button"} {style.ratios.button}∶1</small>
          </div> : slot === "A" ? <strong>A · {styleName(style, es)}</strong> :
          <label>B
            <select className="field" aria-label={es ? "Estilo B" : "Style B"} value={style.id}
              onChange={event => setOther(event.target.value)}>
              {alternatives.map(item => <option key={item.id} value={item.id}>{styleName(item, es)}</option>)}
            </select>
          </label>}
        <Sample key={url(style)} url={url(style)} alt={chosen.name + " · " + styleName(style, es)}
          name={slot + " · " + styleName(style, es)} es={es} choose={() => choose(style)} />
      </section>)}
    </div>
  </>;
}

function BrandPair({ first, second, mode, choose, ...props }) {
  const { chosen, es } = props;
  const [styles, setStyles] = useState(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const detail = await api.templateDetail(chosen.id, first, second);
        if (!active) return;
        if (![first, second].every(seed => ["light", "dark"].every(m =>
          detail.styles.some(style => style.seed === seed && style.mode === m)))) {
          throw new Error(es ? "Faltan variantes para estos colores." : "Missing colour variants.");
        }
        setStyles(detail.styles);
      } catch (issue) {
        if (active) setError(issue.message);
      }
    }, 240);
    return () => { active = false; clearTimeout(timer); };
  }, [first, second, chosen.id, es, retry]);

  if (error) return <div role="alert">{error} <button type="button" className="btn"
    onClick={() => { setError(""); setRetry(n => n + 1); }}>{es ? "Reintentar" : "Retry"}</button></div>;
  if (!styles) return <p role="status">{es ? "Preparando los colores…" : "Preparing colours…"}</p>;
  const find = seed => styles.find(style => style.seed === seed && style.mode === mode);
  return <Pair {...props} pair={{ A: find(first), B: find(second) }}
    choose={style => choose(style, styles.filter(item => !item.seed || item.seed === style.seed))}/>;
}

function BrandComparison({ seeds, initialMode, ...props }) {
  const { es } = props;
  const [mode, setMode] = useState(initialMode);
  const [values, setValues] = useState(seeds);
  const [first, second] = values.map(hex);
  return <>
    <div className="template-compare-colours">
      {values.map((value, i) => <label key={i}>
        {i === 0 ? "A" : "B"}
        <i aria-hidden="true" style={{ backgroundColor: hex(value) }} />
        <input className="field" aria-label={(es ? "Color " : "Colour ") + (i ? "B" : "A")}
          spellCheck="false" placeholder="#RRGGBB" value={value} aria-invalid={!hex(value) && !!value}
          onFocus={event => event.target.select()} onChange={event => {
            const next = values.slice();
            next[i] = event.target.value;
            setValues(next);
          }} />
      </label>)}
      <div role="group" aria-label={es ? "Modo de color" : "Colour mode"}>
        <button type="button" className="btn" aria-pressed={mode === "light"} onClick={() => setMode("light")}>
          {es ? "Claro" : "Light"}
        </button>
        <button type="button" className="btn" aria-pressed={mode === "dark"} onClick={() => setMode("dark")}>
          {es ? "Oscuro" : "Dark"}
        </button>
      </div>
    </div>
    {!first || !second || first === second
      ? <p role="status">{es ? "Introduce dos colores HEX distintos de tres o seis cifras." : "Enter two different 3 or 6 digit hex colours."}</p>
      : <BrandPair key={first + second} {...props} {...{ first, second, mode }}/>}
  </>;
}

export default function TemplateComparison({ es, chosen, page, onChoose, seeds, disabled }) {
  const dialog = useRef(null);
  const [open, setOpen] = useState(false);
  const [other, setOther] = useState("");
  const [mobile, setMobile] = useState(false);
  const [side, setSide] = useState("A");
  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal();
  }, [open]);
  const styles = chosen.styles;
  const a = styles.find(style => style.id === chosen.style);
  const alternatives = styles.filter(style => style.id !== chosen.style);
  const b = alternatives.find(style => style.id === other) ||
    alternatives.find(style => style.seed && style.seed === a?.seed) ||
    alternatives.find(style => style.mode !== a?.mode) || alternatives[0];
  if (!a || !b || !page || chosen.provenance?.license_status !== "verified") return null;
  const title = seeds ? (es ? "Comparar colores" : "Compare colours") : es ? "Comparar estilos" : "Compare styles";
  const choose = (style, options = styles) => {
    onChoose({ ...chosen, styles: options, style: style.id });
    dialog.current.close();
  };
  const shared = { es, chosen, page, mobile, side, setSide, choose };
  return <>
    <button className="btn" type="button" aria-haspopup="dialog" disabled={disabled}
      onClick={() => { setSide("A"); setOpen(true); }}>{title}</button>
    <dialog className="template-compare" data-colours={!!seeds} ref={dialog} aria-label={title} onClose={() => setOpen(false)}>
      {open && <>
        <div className="template-compare-bar">
          <strong>{chosen.name}{page.path !== "/" && " · " + (page.title || page.path)}</strong>
          <div role="group" aria-label={es ? "Ancho de captura" : "Capture width"}>
            <button type="button" className="btn" aria-pressed={!mobile} onClick={() => setMobile(false)}>
              {es ? "Escritorio" : "Desktop"} · 1180
            </button>
            <button type="button" className="btn" aria-pressed={mobile} onClick={() => setMobile(true)}>
              {es ? "Móvil" : "Mobile"} · 390
            </button>
          </div>
          <button type="button" className="btn" onClick={() => dialog.current.close()}>{es ? "Cerrar" : "Close"}</button>
        </div>
        {seeds ? <BrandComparison {...shared} seeds={seeds} initialMode={a.mode}/> :
          <Pair {...shared} pair={{ A: a, B: b }} {...{ alternatives, setOther }}/>}
      </>}
    </dialog>
  </>;
}
