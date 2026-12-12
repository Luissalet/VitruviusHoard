import React, { useEffect, useRef, useState } from "react";
import { fluidSize, pixelsAt, savedSize } from "./fluidType.js";

function lines(n, es) {
  if (n === 1) return es ? "1 línea" : "1 line";
  return n + (es ? " líneas" : " lines");
}

export function headingChange(previous, latest, es) {
  if (previous.page !== latest.page) return null;
  for (const item of latest.headings || []) {
    if (!item.target) continue;
    const old = previous.headings?.find(h => h.target?.vsrc === item.target.vsrc &&
      h.target.tag === item.target.tag && h.text === item.text);
    if (!old || (old.lines === item.lines && old.font_px === item.font_px)) continue;
    return item.target.tag.toUpperCase() + " · " + lines(old.lines, es) + " → " + lines(item.lines, es) +
      " · " + old.font_px + " → " + item.font_px + " px";
  }
  return null;
}

export function HeadingList({ headings, es, stale, locate }) {
  if (!headings?.length) return null;
  return <section className="size-headings">
    <strong>{es ? "Títulos" : "Headings"}</strong>
    {headings.map((item, index) => <div key={index}>
      <span>{item.font_px} px · {lines(item.lines, es)}</span>
      {item.target ? <button className="btn btn-sm" type="button" disabled={stale}
        onClick={() => locate(item.target)}>{es ? "Ajustar título" : "Adjust heading"} · {item.text}</button>
        : <p>{item.text}</p>}
      {item.fit && <small>{es ? "Propuesta para una línea" : "Single-line suggestion"}</small>}
    </div>)}
  </section>;
}

const bounded = size => Math.min(320, Math.max(12, Math.round(size || 32)));

let trialId = 0;

// Only preview and save a size the running document says it can apply normally.
function useTypeTrial(item, frameRef, send, size, width) {
  const [check, setCheck] = useState(null);
  const channel = useRef(send);
  channel.current = send;
  useEffect(() => {
    setCheck(null);
    if (!size) return;
    const frame = frameRef.current;
    const request = ++trialId;
    const timer = setTimeout(() => {
      window.removeEventListener("message", receive);
      channel.current({type: "inspect/style-preview", styles: {}, phase: "cancel"});
      setCheck({size, width, status: "unavailable"});
    }, 5000);
    function receive(event) {
      if (!frame || frameRef.current !== frame || event.source !== frame.contentWindow ||
          event.origin !== new URL(frame.src).origin || event.data?.hoardDock !== 1 ||
          event.data.type !== "dock/type-check" || event.data.request !== request) return;
      clearTimeout(timer);
      window.removeEventListener("message", receive);
      setCheck({size, width, status: event.data.allowed === true ? "ready" : "blocked"});
    }
    window.addEventListener("message", receive);
    channel.current({type: "inspect/style-preview", styles: {"font-size": size},
      phase: {kind: "type", request, revision: item.revision, vsrc: item.vsrc, tag: item.tag}});
    return () => {
      clearTimeout(timer);
      window.removeEventListener("message", receive);
      channel.current({type: "inspect/style-preview", styles: {}, phase: "cancel"});
    };
  }, [frameRef, item.revision, item.vsrc, item.tag, size, width]);
  return check?.size === size && check?.width === width ? check?.status : "checking";
}

export function TypeEditor({ es, item, frameRef, samples, width, setWidth, send, operate, saving, setSaving, cancel }) {
  const first = samples.find(x => x.width === 320);
  const last = samples.find(x => x.width === 1440);
  const fit = first?.fit;
  const initial = fit ?? savedSize(item.html);
  const measured = parseFloat(item.computed?.fontSize);
  const [start, setStart] = useState(() => String(initial?.from_px ?? bounded(first?.font_px ?? measured)));
  const [end, setEnd] = useState(() => String(initial?.to_px ?? bounded(last?.font_px ?? measured)));
  const [original, setOriginal] = useState(false);
  const suggested = fit && Number(start) === fit.from_px && Number(end) === fit.to_px;
  const size = suggested ? fit.styles["font-size"] : fluidSize(start, end);

  const status = useTypeTrial(item, frameRef, send, original ? null : size, width);
  const ready = !!size && !original && status === "ready";
  const blocked = status === "blocked" || status === "unavailable";

  async function save() {
    if (!ready || saving) return;
    setSaving(true);
    try {
      const result = await operate([{op: "style", styles: {"font-size": size}}], [item], null, item.revision);
      if (result) cancel();
    } finally { setSaving(false); }
  }

  const field = (w, value, setValue) => <label>{(es ? "A " : "At ") + w + " px"}
    <input type="number" className="field" min="12" max="320" step="1" value={value}
      disabled={saving} aria-invalid={!size} onChange={event => {
        setOriginal(false);
        setValue(event.target.value);
      }}/>
  </label>;

  return <section className="type-editor">
    <strong>{es ? "Tipografía fluida" : "Fluid type"}</strong>
    <p>{es ? "Tamaño de letra en píxeles" : "Font size in pixels"}</p>
    <div className="type-endpoints">{field(320, start, setStart)}{field(1440, end, setEnd)}</div>
    {!size && <p role="alert">{es ? "Usa enteros de 12 a 320. El segundo debe ser igual o mayor."
      : "Use whole numbers from 12 to 320. The second must be at least as large."}</p>}
    {fit && !suggested && <button className="btn btn-sm" type="button" disabled={saving} onClick={() => {
      setOriginal(false); setStart(String(fit.from_px)); setEnd(String(fit.to_px));
    }}>{es ? "Recuperar propuesta" : "Reset to suggestion"}</button>}
    {suggested && <p>{es ? "Estimación para una línea. Vuelve a medir al guardar." :
      "Estimated to fit one line. Check again after saving."}</p>}
    <div className="size-widths" role="group" aria-label={es ? "Probar tamaños de letra" : "Preview type sizes"}>
      {[320, 390, 768, 1440].map(w => {
        const sample = samples.find(x => x.width === w);
        return <button type="button" key={w} aria-pressed={width === w} onClick={() => setWidth(w)}>
          {w}
          <span>{original || !size ? sample?.font_px ?? "–" : pixelsAt(start, end, w)}</span>
        </button>;
      })}
    </div>
    {blocked ? <p role="alert">{status === "blocked"
      ? (es ? "No se puede confirmar el tamaño. Revisa la selección y las reglas CSS con !important."
        : "Cannot confirm the size. Check the selection and CSS rules with !important.")
      : (es ? "No se pudo verificar el tamaño. Vuelve a abrir la vista previa."
        : "Could not verify the size. Reopen the preview.")}</p> :
      <p className="canvas-empty" role="status">{original || !size ? (es ? "Tamaño original" : "Original size") :
        ready ? (es ? "Vista previa sin guardar" : "Unsaved preview") :
          (es ? "Comprobando tamaño…" : "Checking size…")}</p>}
    <div className="size-presets">
      <button type="button" className="btn btn-sm" aria-pressed={original} disabled={saving || !size || blocked}
        onClick={() => setOriginal(!original)}>{original ? (es ? "Ver propuesta" : "Show preview")
        : (es ? "Ver original" : "Show original")}</button>
      <button type="button" className="btn btn-sm" disabled={saving || !ready} onClick={save}>
        {es ? "Aplicar tamaño" : "Apply size"}
      </button>
      <button type="button" className="btn btn-sm" disabled={saving} onClick={cancel}>
        {es ? "Cancelar" : "Cancel"}
      </button>
    </div>
  </section>;
}
