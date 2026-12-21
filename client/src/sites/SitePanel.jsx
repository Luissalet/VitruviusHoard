import React, { useEffect, useRef, useState } from "react";

const own = (item, kind) => Boolean(item.linked?.own?.includes(kind));

/** Where the selected element leads: a page of the site, a section of this one, a web address, an email or nothing. */
export function LinkField({ state, item, es, focusKey }) {
  const { site, change } = state;
  const href = item.link?.href || "";
  const pages = site?.pages || [];
  const known = pages.find((page) => page.path === href);
  const [other, setOther] = useState(null);
  const select = useRef(null);
  const tr = (spanish, english) => es ? spanish : english;
  useEffect(() => setOther(null), [item.selector, item.vsrc]);
  useEffect(() => { if (focusKey) select.current?.focus(); }, [focusKey]);
  if (item.link?.bound) return <p className="site-line"><span>{tr("Enlace", "Link")}</span><b>{tr("La página de su ficha", "The page of its record")}</b></p>;
  const save = (to) => change("link", { to, targets: "selection" });
  const outside = href && !known && href !== "#";
  return <div className="site-link">
    <label className="site-row"><span>{tr("Enlace", "Link")}</span>
      <select ref={select} className="field" value={other !== null ? "other" : outside ? "current" : known?.path || ""}
        onChange={(event) => { if (event.target.value === "other") setOther(outside ? href : ""); else { setOther(null); void save(event.target.value || null); } }}>
        <option value="">{href === "#" ? tr("Sin destino", "Nowhere yet") : tr("Sin enlace", "No link")}</option>
        {pages.filter((page) => !page.collection).map((page) => <option key={page.path} value={page.path}>{page.title}</option>)}
        {site?.collections.filter((collection) => collection.detail).map((collection) => <optgroup key={collection.key} label={collection.name}>
          {pages.filter((page) => page.collection === collection.key).slice(0, 60).map((page) => <option key={page.path} value={page.path}>{page.title}</option>)}</optgroup>)}
        {outside && <option value="current">{href}</option>}
        <option value="other">{tr("Otra dirección…", "Another address…")}</option>
      </select></label>
    {other !== null && <form className="site-inline" onSubmit={async (event) => { event.preventDefault(); if (await save(other)) setOther(null); }}>
      <input className="field" autoFocus value={other} placeholder={tr("web, correo o #sección", "web, email or #section")} aria-label={tr("Dirección", "Address")}
        onChange={(event) => setOther(event.target.value)} onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); setOther(null); } }}/>
      <button type="submit" className="btn btn-sm" disabled={!other.trim()}>{tr("Enlazar", "Link")}</button>
    </form>}
  </div>;
}

function Scope({ label, value, onChange, es, disabled }) {
  const tr = (spanish, english) => es ? spanish : english;
  return <div className="site-row"><span>{label}</span>
    <div className="site-seg" role="group" aria-label={label}>
      <button type="button" aria-pressed={!value} disabled={disabled} onClick={() => value && onChange(false)}>{tr("En todas", "In all")}</button>
      <button type="button" aria-pressed={value} disabled={disabled} onClick={() => !value && onChange(true)}>{tr("Solo aquí", "Only here")}</button>
    </div></div>;
}

function Linked({ state, item, es, send }) {
  const { site, change, open, here } = state;
  const [naming, setNaming] = useState(null);
  const tr = (spanish, english) => es ? spanish : english;
  const piece = site?.pieces.find((row) => row.key === item.linked.piece);
  if (!piece) return null;
  const { root, record } = item.linked;
  const holder = { ...item.linked.holder, revision: item.revision };
  const places = [...new Map(piece.copies.map((copy) => [copy.page, copy])).values()];
  const scope = (kind) => (alone) => change("pieces", { action: alone ? "own" : "share", keeps: [kind], targets: "selection" });
  const words = item.tag === "img" ? tr("Foto", "Picture") : tr("Texto", "Text");
  return <section className="site-linked" aria-label={tr("Pieza enlazada", "Linked piece")}>
    <header>
      {naming === null ? <button type="button" className="site-name" title={tr("Cambiar el nombre", "Rename")} onClick={() => setNaming(piece.name)}>{piece.name}</button>
        : <form className="site-inline" onSubmit={async (event) => { event.preventDefault(); await change("pieces", { action: "rename", piece: piece.key, name: naming }, { stay: true }); setNaming(null); }}>
          <input className="field" autoFocus value={naming} maxLength={60} aria-label={tr("Nombre de la pieza", "Piece name")} onChange={(event) => setNaming(event.target.value)}
            onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); setNaming(null); } }}/>
          <button type="submit" className="btn btn-sm" disabled={!naming.trim()}>{tr("Guardar", "Save")}</button></form>}
      <small>{record ? tr(`${piece.records} ${piece.records === 1 ? "ficha" : "fichas"}`, `${piece.records} ${piece.records === 1 ? "record" : "records"}`)
        : tr(`${piece.copies.length} ${piece.copies.length === 1 ? "copia" : "copias"}`, `${piece.copies.length} ${piece.copies.length === 1 ? "copy" : "copies"}`)}</small>
    </header>
    {places.length > 1 && <ul className="site-places">{places.map((copy) => <li key={copy.page}>
      <button type="button" aria-current={copy.page === here ? "page" : undefined} onClick={() => open(copy.page)}>{copy.title || copy.page}</button>
      {copy.keeps?.length > 0 && <small>{tr("con algo suyo", "with something of its own")}</small>}</li>)}</ul>}
    {!root && !record && <>
      <Scope es={es} label={words} value={own(item, "content")} onChange={scope("content")}/>
      <Scope es={es} label={tr("Aspecto", "Look")} value={own(item, "style")} onChange={scope("style")}/>
    </>}
    {record && item.linked.slot && <p className="site-line"><span>{tr("Campo", "Field")}</span><b>{fieldName(site, record, item.linked.slot)}</b></p>}
    {root && !record && <label className="site-check"><input type="checkbox" checked={piece.each}
      onChange={(event) => change("pieces", { action: "each", piece: piece.key, on: event.target.checked })}/>{tr("Cada copia con su texto y su foto", "Every copy with its own text and picture")}</label>}
    <div className="site-actions">
      {!root && <button type="button" className="btn btn-sm" onClick={() => send({ type: "inspect/recall", revision: item.revision, selectors: [holder.selector] })}>
        {tr("Elegir la pieza entera", "Select the whole piece")}</button>}
      {!record && <button type="button" className="btn btn-sm" onClick={() => change("pieces", { action: "unlink", targets: [holder] })}>{tr("Desenlazar", "Unlink")}</button>}
    </div>
  </section>;
}

const fieldName = (site, record, slot) => site.collections.find((row) => row.key === record.split("/")[0])?.fields.find((field) => field.name === slot)?.label || slot;

function List({ state, item, es }) {
  const { site, change, setView } = state;
  const tr = (spanish, english) => es ? spanish : english;
  const collection = site?.collections.find((row) => row.key === item.list.collection);
  if (!collection) return null;
  const list = item.list;
  const holder = { ...list.holder, revision: item.revision };
  const save = (body) => change("content", { action: "list", targets: [holder], ...body });
  const [name, value] = list.only.includes(":") ? [list.only.slice(0, list.only.indexOf(":")), list.only.slice(list.only.indexOf(":") + 1)] : ["", ""];
  const sortable = collection.fields.filter((field) => !["image", "long", "link"].includes(field.type));
  return <section className="site-linked" aria-label={tr("Lista", "List")}>
    <header><button type="button" className="site-name" onClick={() => setView("content")}>{collection.name}</button><small>{tr(`${collection.records} fichas`, `${collection.records} records`)}</small></header>
    <label className="site-row"><span>{tr("Enseña", "Shows")}</span><select className="field" value={list.show} onChange={(event) => save({ show: Number(event.target.value) })}>
      <option value={0}>{tr("Todas", "All")}</option>{[...new Set([1, 2, 3, 4, 6, 8, 9, 12, list.show])].filter(Boolean).sort((a, b) => a - b).map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
    <label className="site-row"><span>{tr("Orden", "Order")}</span><select className="field" value={list.sort} onChange={(event) => save({ sort: event.target.value })}>
      <option value="">{tr("El de la tabla", "As in the table")}</option>
      {sortable.flatMap((field) => [<option key={field.name} value={field.name}>{field.label} ↑</option>, <option key={"-" + field.name} value={"-" + field.name}>{field.label} ↓</option>])}</select></label>
    <div className="site-row"><span>{tr("Solo", "Only")}</span><div className="site-pair">
      <select className="field" aria-label={tr("Campo del filtro", "Filter field")} value={name} onChange={(event) => save({ only: event.target.value ? `${event.target.value}:${value}` : "" })}>
        <option value="">{tr("Sin filtro", "No filter")}</option>{sortable.map((field) => <option key={field.name} value={field.name}>{field.label}</option>)}</select>
      {name && <input className="field" key={list.only} defaultValue={value} aria-label={tr("Valor del filtro", "Filter value")} placeholder={tr("es…", "is…")}
        onBlur={(event) => event.target.value !== value && save({ only: `${name}:${event.target.value}` })} onKeyDown={(event) => { if (event.key === "Enter") event.currentTarget.blur(); }}/>}</div></div>
    {list.skip.length > 0 && <div className="site-actions"><button type="button" className="btn btn-sm" onClick={() => save({ skip: [] })}>
      {tr(`Volver a enseñar ${list.skip.length === 1 ? "la quitada" : `las ${list.skip.length} quitadas`}`, `Show the ${list.skip.length} removed again`)}</button></div>}
  </section>;
}

/** What the selected element is in the site: its link, the piece it is a copy of and the list that holds it. */
export default function SitePanel({ state, selection, es, send, linkFocus }) {
  const { site, change } = state;
  const live = selection.filter((item) => !item.expired);
  const item = live.length === 1 ? live[0] : null;
  const tr = (spanish, english) => es ? spanish : english;
  if (!item || !site || item.vgen) return null;
  const page = item.tag === "main" || item.tag === "body" || item.selector === '[data-vid="canvas"]';
  if (page) return null;
  const was = item.loose && site.pieces.find((piece) => piece.key === item.loose.piece);
  return <div className="site-panel">
    <LinkField state={state} item={item} es={es} focusKey={linkFocus}/>
    {item.linked && <Linked state={state} item={item} es={es} send={send}/>}
    {item.list && <List key={item.list.holder.selector} state={state} item={item} es={es}/>}
    {!item.linked && <div className="site-actions">
      {was ? <button type="button" className="btn btn-sm" onClick={() => change("pieces", { action: "relink", targets: [{ ...item.loose.holder, revision: item.revision }] })}>
        {tr(`Volver a enlazar con ${was.name}`, `Link to ${was.name} again`)}</button>
        : item.children !== 0 && !["span", "strong", "em", "b", "i", "br"].includes(item.tag) && <button type="button" className="btn btn-sm" onClick={() => change("pieces", { action: "link", targets: "selection" })}
          title={tr("Se usa en varios sitios y se cambia una sola vez", "Used in several places and changed once")}>{tr("Hacer pieza enlazada", "Make a linked piece")}</button>}
    </div>}
  </div>;
}
