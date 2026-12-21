import React from "react";
import { usePaletteDrag } from "../canvas/paletteDrag.js";

/** The linked pieces of the project, in the drawer: where each one is, and another copy with a press or a drag. */
export default function LinkedShelf({ state, es, frameRef, send, insert }) {
  const { site, change, open, here, showCopies, setShowCopies } = state;
  const drag = usePaletteDrag(frameRef, send);
  const [removing, setRemoving] = React.useState(null);
  const tr = (spanish, english) => es ? spanish : english;
  const pieces = (site?.pieces || []).filter((piece) => !piece.records);
  const pages = (site?.pages || []).filter((page) => !page.collection);
  if (!pieces.length) return <p className="canvas-empty">{tr("Elige una cabecera, un pie o una tarjeta y pulsa «Hacer pieza enlazada» en Diseño. Se cambia una vez y cambia en todas partes.",
    "Select a header, a footer or a card and press “Make a linked piece” in Design. Change it once and it changes everywhere.")}</p>;
  return <>
    <label className="block-colours"><input type="checkbox" checked={showCopies} onChange={(event) => setShowCopies(event.target.checked)}/>{tr("Marcar las copias en la página", "Outline the copies on the page")}</label>
    <ul className="site-shelf">{pieces.map((piece) => {
      const at = [...new Map(piece.copies.map((copy) => [copy.page, copy])).values()];
      const missing = pages.filter((page) => !at.some((copy) => copy.page === page.path));
      const bar = ["header", "footer", "nav"].includes(piece.tag);
      return <li key={piece.key}>
        <button type="button" className="site-shelf-piece" title={tr("Añadir otra copia", "Add another copy")}
          onPointerDown={(event) => drag.onPointerDown(event, "block:linked:" + piece.key)} onPointerMove={drag.onPointerMove} onPointerUp={drag.onPointerUp}
          onPointerCancel={drag.cancel} onLostPointerCapture={drag.cancel} onClick={(event) => { if (drag.allowClick(event)) insert("block:linked:" + piece.key); }}>
          <strong>{piece.name}</strong><small>{tr(`${piece.copies.length} ${piece.copies.length === 1 ? "copia" : "copias"}`, `${piece.copies.length} ${piece.copies.length === 1 ? "copy" : "copies"}`)}</small></button>
        {at.length > 0 && <p>{at.map((copy, index) => <React.Fragment key={copy.page}>{index > 0 && ", "}<button type="button" className="btn-link" aria-current={copy.page === here ? "page" : undefined}
          onClick={() => open(copy.page)}>{copy.title}</button></React.Fragment>)}</p>}
        <div className="site-actions">
          {bar && missing.length > 0 && <button type="button" className="btn-link" onClick={() => change("pieces", { action: "insert", piece: piece.key,
            pages: missing.map((page) => page.path), placement: piece.tag === "footer" ? "end" : "start" }, { stay: true })}>
            {missing.length === 1 ? tr(`Ponerla en ${missing[0].title}`, `Add it to ${missing[0].title}`) : tr(`Ponerla en las otras ${missing.length} páginas`, `Add it to the other ${missing.length} pages`)}</button>}
          {removing === piece.key ? <><span>{tr("Las copias se quedan sueltas.", "The copies stay on their own.")}</span>
            <button type="button" className="btn-link" onClick={() => { setRemoving(null); void change("pieces", { action: "delete", piece: piece.key }, { stay: true }); }}>{tr("Desenlazar todas", "Unlink all")}</button>
            <button type="button" className="btn-link" onClick={() => setRemoving(null)}>{tr("Cancelar", "Cancel")}</button></>
            : <button type="button" className="btn-link" onClick={() => setRemoving(piece.key)}>{tr("Dejar de enlazar", "Stop linking")}</button>}
        </div>
      </li>;
    })}</ul>
  </>;
}
