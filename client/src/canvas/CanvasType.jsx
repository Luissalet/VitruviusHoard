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
    if (!old) continue;
    if (old.lines === item.lines && old.font_px === item.font_px) {
      if (old.ratio_pct != null && item.ratio_pct != null && old.ratio_pct !== item.ratio_pct) {
        return item.target.tag.toUpperCase() + (es ? " · Equilibrio " : " · Balance ") +
          old.ratio_pct + " → " + item.ratio_pct + "%";
      }
      continue;
    }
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
        onClick={() => locate(item.target)}>{es ? "Ajustar título" : "Adjust heading"} · {item.text.slice(0, 80)}</button>
        : <p>{item.text}</p>}
      {item.balance && <small>{es ? "Equilibrar líneas" : "Balance lines"}
        {item.balance.ratio_pct > item.ratio_pct && " · " + item.ratio_pct + " → " + item.balance.ratio_pct + "%"}
      </small>}
      {item.fit && <small>{es ? "Propuesta para una línea" : "Single-line suggestion"}</small>}
    </div>)}
  </section>;
}

const bounded = size => Math.min(320, Math.max(12, Math.round(size || 32)));

let trialId = 0;

// Only save a change the running document says it can apply normally.
function useTypeTrial(item, frameRef, send, size, width, heading) {
  const original = heading?.line_px, proposed = heading?.balance?.line_px, text = heading?.text;
  const [check, setCheck] = useState(null);
  const channel = useRef(send);
  const retry = useRef(null);
  channel.current = send;
  useEffect(() => {
    setCheck(null);
    if (!size) return;
    const frame = frameRef.current;
    let abort;
    const cancel = () => channel.current({type: "inspect/style-preview", styles: {}, phase: "cancel"});
    // A script can change the live heading even after a successful trial.
    // Recheck on Apply and drop late replies when the selection or width changes.
    retry.current = () => new Promise(resolve => {
      abort?.();
      const request = ++trialId;
      const timer = setTimeout(() => { cancel(); finish("unavailable"); }, 5000);
      function finish(status) {
        clearTimeout(timer);
        window.removeEventListener("message", receive);
        abort = null;
        if (status) setCheck({size, width, status});
        resolve(status === "ready");
      }
      function receive(event) {
        if (!frame || frameRef.current !== frame || event.source !== frame.contentWindow ||
            event.origin !== new URL(frame.src).origin || event.data?.hoardDock !== 1 ||
            event.data.type !== "dock/type-check" || event.data.request !== request) return;
        finish(event.data.allowed === true ? "ready" : "blocked");
      }
      abort = () => finish(null);
      window.addEventListener("message", receive);
      channel.current({type: "inspect/style-preview", styles: proposed ? {"text-wrap-style": "balance"} : {"font-size": size},
        phase: {kind: proposed ? "balance" : "type", request, revision: item.revision, vsrc: item.vsrc, tag: item.tag,
          ...(proposed ? {width, text, original, proposed} : {})}});
    });
    retry.current();
    return () => {
      abort?.();
      retry.current = null;
      cancel();
    };
  }, [frameRef, item.revision, item.vsrc, item.tag, size, width, original, proposed, text]);
  const status = check?.size === size && check?.width === width ? check.status : "checking";
  return {status, verify: () => retry.current?.()};
}

function LineShape({ title, sample, longest }) {
  return <div>
    <span>{title} · {sample.ratio_pct}%</span>
    <div aria-hidden="true">
      {sample.line_px.map((px, i) => <i key={i} style={{width: 100 * px / longest + "%"}}/>)}
    </div>
  </div>;
}

export function BalanceEditor({ es, item, frameRef, samples, width, setWidth, send, operate, saving, setSaving, cancel }) {
  const [original, setOriginal] = useState(false);
  const sample = samples.find(x => x.width === width);
  const suggestion = sample?.balance;
  const {status, verify} = useTypeTrial(item, frameRef, send, original || !suggestion ? null : "balance", width, sample);
  const ready = !!suggestion && !original && status === "ready";
  const blocked = status === "blocked" || status === "unavailable";
  const longest = suggestion && Math.max(...sample.line_px, ...suggestion.line_px);
  async function save() {
    if (!ready || saving) return;
    setSaving(true);
    try {
      if (!await verify()) return;
      const result = await operate([{op: "style", styles: suggestion.styles}], [item], null, item.revision);
      if (result) cancel();
    } finally { setSaving(false); }
  }
  return <section className="type-editor">
    <strong>{es ? "Equilibrar líneas" : "Balance lines"}</strong>
    <div className="size-widths" role="group" aria-label={es ? "Probar saltos de línea" : "Preview line breaks"}>
      {samples.map(x => <button type="button" key={x.width} disabled={saving}
        aria-pressed={width === x.width} onClick={() => setWidth(x.width)}>
        {x.width}<span>{x.lines === 1 ? lines(1, es) : (original ? x.ratio_pct : x.balance.ratio_pct) + "%"}</span>
      </button>)}
    </div>
    {suggestion && <>
      <p>{lines(sample.lines, es)} · {sample.font_px} px</p>
      {sample.lines > 1 && <>
        <div className="type-lines">
          <LineShape title="Original" sample={sample} longest={longest}/>
          <LineShape title={es ? "Propuesta" : "Preview"} sample={suggestion} longest={longest}/>
        </div>
        <p>{es ? "Línea más corta / más larga" : "Shortest line / longest line"}</p>
      </>}
    </>}
    {blocked ? <p role="alert">{es ? "El lienzo no coincide con la medición. Revisa el título y vuelve a medir."
      : "Canvas differs from the measurement. Check the heading and measure again."}</p> :
      <p className="canvas-empty" role="status">{!suggestion ? (es ? "Elige un ancho medido." : "Choose a measured width.") :
        original ? "Original" :
        ready ? (es ? "Vista previa sin guardar" : "Unsaved preview") :
          (es ? "Comprobando líneas…" : "Checking lines…")}</p>}
    <div className="size-presets">
      <button type="button" className="btn btn-sm" aria-pressed={original} disabled={saving || !suggestion || blocked}
        onClick={() => setOriginal(!original)}>{original ? (es ? "Ver propuesta" : "Show preview")
        : (es ? "Ver original" : "Show original")}</button>
      <button type="button" className="btn btn-sm" disabled={saving || !ready} onClick={save}>
        {es ? "Aplicar equilibrio" : "Apply balance"}
      </button>
      <button type="button" className="btn btn-sm" disabled={saving} onClick={cancel}>
        {es ? "Cancelar" : "Cancel"}
      </button>
    </div>
  </section>;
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

  const {status} = useTypeTrial(item, frameRef, send, original ? null : size, width);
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
