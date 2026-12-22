import React from "react";

export function findingCount(row) {
  return (row.issues?.length || 0) + (row.contrast?.count || 0);
}

function Swatch({ color, background }) {
  return <span aria-hidden="true" className="contrast-swatch" style={{ color, backgroundColor: background }}>Aa</span>;
}

export function ContrastFindings({ report, es, stale, locate }) {
  if (!report) return null;
  const { count, measured, skipped, limited, findings } = report;
  return <section className="contrast-findings">
    <strong>{es ? "Contraste del texto" : "Text contrast"}</strong>
    <p className="canvas-empty">
      {es ? "Fondo plano · " + measured + " medidos · " + skipped + " sin evaluar"
        : "Solid background · " + measured + " measured · " + skipped + " not evaluated"}
      {limited && (es ? " · Muestra parcial" : " · Partial sample")}
    </p>
    {findings.map((item, index) => <div key={index} className="contrast-finding">
      <div>
        <Swatch color={item.foreground} background={item.background} />
        <span>{item.ratio}∶1 · {es ? "mínimo" : "minimum"} {item.required}∶1</span>
      </div>
      <p>{item.text}</p>
      <code>{item.foreground} / {item.background}</code>
      {item.target && <button className="btn btn-sm" type="button" disabled={stale} onClick={() => locate(item.target)}>
        {es ? "Localizar" : "Locate"} {item.element}
      </button>}
      {!item.suggestion && <p className="canvas-empty">{es ? "Revisión manual" : "Manual review"}</p>}
    </div>)}
    {count > findings.length && <p>{es ? "Se muestran los ocho casos de menor contraste relativo."
      : "Showing the eight lowest ratios relative to their targets."}</p>}
  </section>;
}

export function ContrastChoice({ item, es, trial, setTrial, saving, apply }) {
  const suggested = item.suggestion;
  return <section className="contrast-choice">
    <strong>{es ? "Mejorar contraste" : "Improve contrast"}</strong>
    <div>
      <Swatch color={item.foreground} background={item.background}/>{item.ratio}∶1
      <span aria-hidden="true">→</span>
      <Swatch color={suggested.color} background={item.background}/>{suggested.ratio}∶1
    </div>
    <p>{es ? "Color para los cuatro anchos" : "Colour for all four widths"} · <code>{suggested.color}</code></p>
    {trial && <p role="status">{es ? "Vista previa sin guardar" : "Unsaved preview"}</p>}
    {trial ? <div className="size-presets">
      <button className="btn btn-sm" type="button" disabled={saving} onClick={apply}>
        {es ? "Aplicar color" : "Apply colour"}
      </button>
      <button className="btn btn-sm" type="button" disabled={saving} onClick={() => setTrial("")}>
        {es ? "Cancelar" : "Cancel"}
      </button>
    </div> : <button className="btn btn-sm" type="button" disabled={saving} onClick={() => setTrial("contrast")}>
      {es ? "Probar color" : "Preview colour"}
    </button>}
  </section>;
}
