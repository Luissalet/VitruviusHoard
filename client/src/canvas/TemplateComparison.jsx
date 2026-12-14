import React, { useEffect, useRef, useState } from "react";
import { styleName } from "./TemplateColour.jsx";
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

export default function TemplateComparison({ es, chosen, page, onChoose }) {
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
  const title = es ? "Comparar estilos" : "Compare styles";
  const pair = { A: a, B: b };
  const path = mobile ? "thumbnail_mobile" : "thumbnail";
  const url = style => {
    if (page.path === "/" && style[path]) return style[path];
    const target = new URL(page[path], window.location.origin);
    target.searchParams.set("style", style.id);
    return target.pathname + target.search;
  };
  return <>
    <button className="btn" type="button" aria-haspopup="dialog" onClick={() => {
      setSide("A");
      setOpen(true);
    }}>{title}</button>
    <dialog className="template-compare" ref={dialog} aria-label={title} onClose={() => setOpen(false)}>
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
        <div className="template-compare-switch">
          {Object.entries(pair).map(([slot, style]) => <button type="button" className="btn" key={slot}
            aria-pressed={side === slot} onClick={() => setSide(slot)}>{slot} · {styleName(style, es)}</button>)}
        </div>
        <div className="template-pair" data-phone={mobile}>
          {Object.entries(pair).map(([slot, style]) => <section key={slot} data-active={side === slot}>
            {slot === "A" ? <strong>A · {styleName(style, es)}</strong> :
              <label>B
                <select className="field" aria-label={es ? "Estilo B" : "Style B"} value={style.id}
                  onChange={event => setOther(event.target.value)}>
                  {alternatives.map(item => <option key={item.id} value={item.id}>{styleName(item, es)}</option>)}
                </select>
              </label>}
            <Sample key={url(style)} url={url(style)} alt={chosen.name + " · " + styleName(style, es)}
              name={slot + " · " + styleName(style, es)} es={es} choose={() => {
                onChoose({ ...chosen, style: style.id });
                dialog.current.close();
              }} />
          </section>)}
        </div>
      </>}
    </dialog>
  </>;
}
