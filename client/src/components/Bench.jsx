import React from "react";
import "./bench.css";

/** A tool screen: what came out in the middle, what to ask for and what was asked before on the right. */
export default function Bench({ title, tabs, actions, side, children, request = false }) {
  return <>
    <header className="page-bar"><h1>{title}</h1>{tabs}<span className="h-crece" />{actions}</header>
    <div className={`columns is-fill has-side bench ${request ? "is-request" : ""}`}>
      <div className="column-main">{children}</div>
      <aside className="column-side">{side}</aside>
    </div>
  </>;
}

/** Earlier results: a row opens one, the cross takes it away. */
export function Earlier({ title, rows, current, onOpen, onDelete, es, testid, item, disabled, thing }) {
  if (!rows.length) return null;
  return <section className="bench-earlier" data-testid={testid}>
    <h3 className="section-title">{title}</h3>
    {rows.map((r) => <div key={r.id} className="bench-row" data-testid={item}>
      <button type="button" className="h-fila" disabled={disabled}
        {...(thing ? { "data-hoard-thing": `hoard://vitruvius/${thing[0]}/${r.id}`, "data-hoard-type": thing[1], "data-hoard-title": r.title } : {})} aria-current={current === r.id ? "true" : undefined} title={r.title} onClick={() => onOpen(r.id)}>
        {r.picture && <img src={r.picture} alt="" />}<span className="h-crece">{r.title}</span>{r.mark && <span className={`h-ins ${r.good ? "h-ins-ok" : r.good === false ? "h-ins-x" : ""}`}>{r.mark}</span>}<small>{r.detail}</small></button>
      {onDelete && <button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={`${es ? "Borrar" : "Delete"} ${r.title}`} onClick={() => onDelete(r.id)}><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg></button>}
    </div>)}
  </section>;
}

export const when = (seconds, es) => new Date(seconds * 1000).toLocaleDateString(es ? "es-ES" : "en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
