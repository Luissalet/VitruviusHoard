import React, { useEffect, useRef, useState } from "react";
import { Icon } from "../components/ui.jsx";

/** Closes a floating panel with a press outside, Escape, or a press inside the preview (which only this window's blur tells). */
export function useDismiss(open, close) {
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = (event) => { if (event.type === "blur" ? document.activeElement?.tagName === "IFRAME" : !box.current?.contains(event.target)) close(); };
    const key = (event) => { if (event.key === "Escape") { event.stopPropagation(); close(); box.current?.querySelector("button")?.focus(); } };
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("blur", away);
    window.addEventListener("keydown", key, true);
    return () => {
      window.removeEventListener("pointerdown", away, true);
      window.removeEventListener("blur", away);
      window.removeEventListener("keydown", key, true);
    };
  }, [open]);
  return box;
}

/** The page on screen and the others, one press away. */
export default function PageSwitch({ state, es, disabled }) {
  const { site, current, here, view, setView, open, change } = state;
  const [shown, setShown] = useState(false);
  const [name, setName] = useState(null);
  const close = () => { setShown(false); setName(null); };
  const box = useDismiss(shown, close);
  const tr = (spanish, english) => es ? spanish : english;
  const pages = site?.pages || [];
  const made = new Map();
  for (const page of pages) if (page.collection) made.set(page.collection, [...(made.get(page.collection) || []), page]);
  const pick = (path) => { close(); open(path); };
  const add = async (event) => {
    event.preventDefault();
    if (!name?.trim()) return;
    close();
    setView("page");
    await change("pages", { action: "add", title: name });
  };
  const arrows = (event) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const items = [...event.currentTarget.querySelectorAll("[role=menuitemradio], [role=menuitem]")];
    const at = items.indexOf(document.activeElement);
    const next = { ArrowDown: (at + 1) % items.length, ArrowUp: (at - 1 + items.length) % items.length, Home: 0, End: items.length - 1 }[event.key];
    event.preventDefault();
    items[next]?.focus();
  };
  return <div className="site-switch" ref={box}>
    <button type="button" className="btn btn-sm site-page-button" disabled={disabled || !site} aria-haspopup="menu" aria-expanded={shown}
      title={tr("Página abierta", "Open page")} onClick={() => setShown(!shown)}>
      <Icon size={15} d="M6 3h8l4 4v14H6zM13.5 3v4.5H18"/>
      <span className="site-page-name">{current?.title || (here === "/" ? tr("Inicio", "Home") : here)}</span><Icon size={13} d="m6 9 6 6 6-6"/>
    </button>
    <div className="site-views" role="group" aria-label={tr("Vista de la web", "Site view")}>
      <button type="button" aria-pressed={view === "pages"} disabled={!site} onClick={() => setView(view === "pages" ? "page" : "pages")}
        title={tr("Ver todas las páginas a la vez", "See all the pages at once")}>
        <Icon size={15} d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/><span className="canvas-label">{tr("Páginas", "Pages")}{pages.length > 1 && <small>{pages.length}</small>}</span></button>
      <button type="button" aria-pressed={view === "content"} disabled={!site} onClick={() => setView(view === "content" ? "page" : "content")}
        title={tr("Productos, entradas y otras listas que llenan la web", "Products, posts and other lists that fill the site")}>
        <Icon size={15} d="M4 5h16v14H4zM4 10h16M10 10v9"/><span className="canvas-label">{tr("Contenido", "Content")}</span></button>
    </div>
    {shown && <div className="site-menu" role="menu" aria-label={tr("Páginas", "Pages")} onKeyDown={arrows}>
      {pages.filter((page) => !page.collection).map((page) => <button key={page.file} type="button" role="menuitemradio" aria-checked={page.path === here}
        autoFocus={page.path === here} onClick={() => pick(page.path)}><span>{page.title}</span><small>{page.path}</small></button>)}
      {[...made].map(([key, rows]) => {
        const collection = site.collections.find((item) => item.key === key);
        return <button key={key} type="button" role="menuitemradio" aria-checked={rows.some((page) => page.path === here)} onClick={() => pick(rows[0].path)}>
          <span>{collection?.name || key}</span><small>{rows.length} {rows.length === 1 ? tr("ficha", "record") : tr("fichas", "records")}</small></button>;
      })}
      <hr/>
      {name === null
        ? <button type="button" role="menuitem" onClick={() => setName("")}><span>{tr("Añadir página", "Add page")}</span></button>
        : <form onSubmit={add} className="site-menu-form">
            <input className="field" autoFocus value={name} maxLength={80} aria-label={tr("Nombre de la página", "Page name")} placeholder={tr("Nombre de la página", "Page name")}
              onChange={(event) => setName(event.target.value)}/>
            <button type="submit" className="btn btn-sm btn-primary" disabled={!name.trim()}>{tr("Añadir", "Add")}</button>
          </form>}
      <button type="button" role="menuitem" onClick={() => { close(); setView("pages"); }}><span>{tr("Ver todas", "See all")}</span></button>
    </div>}
  </div>;
}
