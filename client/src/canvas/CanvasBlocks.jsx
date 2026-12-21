import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { usePaletteDrag } from "./paletteDrag.js";
import "./blocks.css";

const PAGE = 36;
const TABS = [["basic", "Básicas", "Basic"], ["blocks", "Bloques", "Blocks"], ["mine", "Mis piezas", "My pieces"], ["linked", "Enlazadas", "Linked"]];

function remember(key, value) {
  try {
    if (value === undefined) return window.localStorage.getItem(key);
    window.localStorage.setItem(key, value);
  } catch { /* Preferences are a convenience. */ }
  return null;
}

/** A thumbnail that can be clicked (adds next to the selection) or dragged onto the canvas. */
function Tile({ entry, name, hint, thumbnail, drag, onInsert, children }) {
  const [failed, setFailed] = useState(false);
  return <div className="block-tile">
    <button type="button" className="block-choice" title={hint || name}
      onPointerDown={event => drag.onPointerDown(event, entry)} onPointerMove={drag.onPointerMove}
      onPointerUp={drag.onPointerUp} onPointerCancel={drag.cancel} onLostPointerCapture={drag.cancel}
      onClick={event => { if (drag.allowClick(event)) onInsert(entry); }}>
      {failed ? <span className="block-picture" aria-hidden="true">{name.slice(0, 1)}</span>
        : <img className="block-picture" src={thumbnail} alt="" loading="lazy" draggable="false" onError={() => setFailed(true)}/>}
      <span className="block-name">{name}</span>
      <span className="palette-touch-grip" aria-hidden="true">⠿</span>
    </button>
    {children}
  </div>;
}

function Library({ es, drag, onInsert, original }) {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [more, setMore] = useState(false);
  const request = useRef(0);
  const sentinel = useRef(null);
  useEffect(() => { const timer = setTimeout(() => setQuery(text.trim()), 220); return () => clearTimeout(timer); }, [text]);
  const load = async offset => {
    const turn = ++request.current;
    setError("");
    if (offset) setMore(true);
    try {
      const result = await api.canvasBlocks({ q: query, group, limit: PAGE, offset });
      if (turn !== request.current) return;
      setData(current => offset && current ? { ...result, blocks: [...current.blocks, ...result.blocks] } : result);
    } catch (reason) { if (turn === request.current) setError(reason.message); }
    finally { if (turn === request.current) setMore(false); }
  };
  useEffect(() => { void load(0); }, [query, group]);
  const shown = data?.blocks.length || 0;
  useEffect(() => {
    const end = sentinel.current;
    if (!end || !data || shown >= data.total) return undefined;
    const observer = new IntersectionObserver(entries => {
      if (entries[0].isIntersecting && !more) void load(shown);
    }, { rootMargin: "300px" });
    observer.observe(end);
    return () => observer.disconnect();
  }, [data, shown, more]);
  return <>
    <div className="block-find">
      <input type="search" className="field block-search" value={text} onChange={event => setText(event.target.value)}
        placeholder={es ? "Buscar: precios, pie, formulario…" : "Search: pricing, footer, form…"}
        aria-label={es ? "Buscar bloques" : "Search blocks"}/>
      <select className="field" value={group} aria-label={es ? "Tipo de bloque" : "Block type"} onChange={event => setGroup(event.target.value)}>
        <option value="">{es ? "Todos los tipos" : "All types"}</option>
        {(data?.groups || []).map(row => <option key={row.id} value={row.id}>{es ? row.name : row.name_en} ({row.count})</option>)}
      </select>
    </div>
    {error && <p role="alert" className="canvas-empty">{error} <button type="button" className="btn-link" onClick={() => load(0)}>{es ? "Reintentar" : "Retry"}</button></p>}
    {data && !data.total && <p className="canvas-empty" role="status">{es ? "Ningún bloque coincide. Prueba con otra palabra." : "No blocks match. Try another word."}</p>}
    <div className="block-grid">
      {data?.blocks.map(row => <Tile key={row.id} entry={"block:" + row.id + (original ? "|original" : "")} name={es ? row.name : row.name_en}
        hint={es ? row.description : undefined} thumbnail={row.thumbnail} drag={drag} onInsert={onInsert}/>)}
    </div>
    {data && shown < data.total && <button ref={sentinel} type="button" className="btn btn-sm block-more" disabled={more}
      onClick={() => load(shown)}>{more ? (es ? "Cargando…" : "Loading…") : (es ? "Ver más" : "Show more")}</button>}
  </>;
}

function Mine({ es, drag, onInsert, original, canKeep, keep, notify }) {
  const [pieces, setPieces] = useState(null);
  const [editing, setEditing] = useState(null);
  const [removing, setRemoving] = useState(null);
  const load = () => api.canvasPieces().then(result => setPieces(result.pieces), error => notify(error.message));
  useEffect(() => {
    void load();
    window.addEventListener("vitruvius:pieces", load);
    return () => window.removeEventListener("vitruvius:pieces", load);
  }, []);
  const rename = async event => {
    event.preventDefault();
    const name = editing.name.trim();
    if (name) await api.renameCanvasPiece(editing.id, name).catch(error => notify(error.message));
    setEditing(null);
    void load();
  };
  const remove = async id => {
    await api.deleteCanvasPiece(id).catch(error => notify(error.message));
    setRemoving(null);
    void load();
  };
  return <>
    <button type="button" className="btn btn-sm" disabled={!canKeep} onClick={() => keep()}>
      {es ? "Guardar la selección" : "Save the selection"}</button>
    {pieces && !pieces.length && <p className="canvas-empty">{es
      ? "Selecciona algo del lienzo y guárdalo aquí para usarlo en cualquier aplicación. También con clic derecho."
      : "Select something on the canvas and save it here to use it in any application. Right click works too."}</p>}
    <div className="block-grid">
      {(pieces || []).map(row => <Tile key={row.id} entry={"block:mine:" + row.id + (original ? "|original" : "")} name={row.name}
        hint={(es ? "De " : "From ") + row.project_name} thumbnail={row.thumbnail} drag={drag} onInsert={onInsert}>
        {editing?.id === row.id ? <form className="block-tools" onSubmit={rename}>
          <input className="field" autoFocus value={editing.name} aria-label={es ? "Nombre de la pieza" : "Piece name"}
            onChange={event => setEditing({ ...editing, name: event.target.value })}
            onKeyDown={event => { if (event.key === "Escape") { event.stopPropagation(); setEditing(null); } }}/>
          <button type="submit" className="btn-link">{es ? "Guardar" : "Save"}</button>
        </form> : removing === row.id ? <div className="block-tools" role="group" aria-label={es ? "Confirmar borrado" : "Confirm removal"}>
          <button type="button" className="btn-link" onClick={() => remove(row.id)}>{es ? "Borrar" : "Delete"}</button>
          <button type="button" className="btn-link" onClick={() => setRemoving(null)}>{es ? "Cancelar" : "Cancel"}</button>
        </div> : <div className="block-tools">
          <button type="button" className="btn-link" onClick={() => setEditing({ id: row.id, name: row.name })}>{es ? "Renombrar" : "Rename"}</button>
          <button type="button" className="btn-link" onClick={() => setRemoving(row.id)}>{es ? "Quitar" : "Remove"}</button>
        </div>}
      </Tile>)}
    </div>
  </>;
}

/**
 * The drawer of pieces: plain components (`basic`, supplied by the host), the block library and the person's own pieces.
 * Clicking adds next to the selection or at the end of the page; dragging chooses the place.
 */
export default function CanvasBlocks({ es, basic, linked, frameRef, send, insert, keep, canKeep, notify }) {
  const [tab, setTab] = useState(() => remember("vitruvius.canvas.drawer") || "blocks");
  const [original, setOriginal] = useState(false);
  const drag = usePaletteDrag(frameRef, send);
  const choose = next => { setTab(next); remember("vitruvius.canvas.drawer", next); };
  const shared = { es, drag, onInsert: insert, original };
  return <div className="canvas-blocks">
    <div className="block-tabs" role="group" aria-label={es ? "Piezas" : "Pieces"}>
      {TABS.map(([id, spanish, english]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => choose(id)}>
        {es ? spanish : english}</button>)}
    </div>
    {tab === "basic" ? basic : tab === "linked" ? linked : <>
      <label className="block-colours"><input type="checkbox" checked={!original} onChange={event => setOriginal(!event.target.checked)}/>
        {es ? "Con los colores del proyecto" : "In the project's colours"}</label>
      {tab === "blocks" ? <Library {...shared}/> : <Mine {...shared} {...{ canKeep, keep, notify }}/>}
    </>}
  </div>;
}
