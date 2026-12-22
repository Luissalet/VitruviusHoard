import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Icon } from "../components/ui.jsx";
import PageSheet from "./PageSheet.jsx";
import { useDismiss } from "./PageSwitch.jsx";

const count = (n, one, many) => `${n} ${n === 1 ? one : many}`;

function NewPage({ es, pages, add, busy }) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [from, setFrom] = useState("");
  const [menu, setMenu] = useState(true);
  const tr = (spanish, english) => es ? spanish : english;
  if (!open) return <button type="button" className="site-new" onClick={() => setOpen(true)}><Icon size={20} d="M12 5v14M5 12h14"/>{tr("Añadir página", "Add page")}</button>;
  return <form className="site-new-form" onSubmit={async (event) => {
    event.preventDefault();
    const made = await add(from ? { action: "copy", page: from, title, in_menu: menu } : { action: "add", title, in_menu: menu });
    if (made) { setOpen(false); setTitle(""); }
  }} onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); setOpen(false); } }}>
    <label className="site-row"><span>{tr("Nombre", "Name")}</span>
      <input className="field" autoFocus value={title} maxLength={80} onChange={(event) => setTitle(event.target.value)}/></label>
    <label className="site-row"><span>{tr("Empieza", "Starts")}</span>
      <select className="field" value={from} onChange={(event) => setFrom(event.target.value)}>
        <option value="">{tr("Con cabecera y pie", "With header and footer")}</option>
        {pages.map((page) => <option key={page.path} value={page.path}>{tr("Como", "Like")} {page.title}</option>)}
      </select></label>
    <label className="site-check"><input type="checkbox" checked={menu} onChange={(event) => setMenu(event.target.checked)}/>{tr("Ponerla en el menú", "Put it in the menu")}</label>
    <div className="site-actions">
      <button type="submit" className="btn btn-sm btn-primary" disabled={!title.trim() || busy}>{tr("Añadir", "Add")}</button>
      <button type="button" className="btn btn-sm" onClick={() => setOpen(false)}>{tr("Cancelar", "Cancel")}</button>
    </div>
  </form>;
}

function PageMenu({ es, page, home, act, close }) {
  const box = useDismiss(true, close);
  const tr = (spanish, english) => es ? spanish : english;
  const item = (label, action, disabled) => <button type="button" role="menuitem" disabled={disabled} onClick={() => { close(); act(action); }}><span>{label}</span></button>;
  return <div className="site-menu site-page-menu" role="menu" ref={box} aria-label={page.title}>
    {item(tr("Abrir", "Open"), "open")}
    {item(tr("Nombre, dirección y descripción", "Name, address and description"), "edit")}
    {item(tr("Duplicar", "Duplicate"), "copy")}
    {item(page.in_menu ? tr("Quitar del menú", "Take out of the menu") : tr("Poner en el menú", "Put in the menu"), "menu")}
    <hr/>
    {item(tr("Quitar la página", "Remove the page"), "remove", home)}
  </div>;
}

function PageForm({ es, page, home, save, cancel }) {
  const [form, setForm] = useState({ title: page.title, path: page.path, description: page.description });
  const tr = (spanish, english) => es ? spanish : english;
  const field = (name) => ({ className: "field", value: form[name], onChange: (event) => setForm({ ...form, [name]: event.target.value }) });
  return <form className="site-page-form" onKeyDown={(event) => { event.stopPropagation(); if (event.key === "Escape") cancel(); }}
    onSubmit={(event) => { event.preventDefault(); save({ title: form.title, description: form.description, ...(home || form.path === page.path ? {} : { path: form.path }) }); }}>
    <label className="site-row"><span>{tr("Nombre", "Name")}</span><input autoFocus maxLength={80} {...field("title")}/></label>
    {!home && <label className="site-row"><span>{tr("Dirección", "Address")}</span><input maxLength={120} spellCheck="false" {...field("path")}/></label>}
    <label className="site-stack"><span>{tr("Descripción para buscadores", "Description for search engines")}</span><textarea rows={3} maxLength={400} {...field("description")} className="field site-text"/></label>
    <div className="site-actions"><button type="submit" className="btn btn-sm btn-primary" disabled={!form.title.trim()}>{tr("Guardar", "Save")}</button>
      <button type="button" className="btn btn-sm" onClick={cancel}>{tr("Cancelar", "Cancel")}</button></div>
  </form>;
}

/** All the pages at once: what each one is, what links where, and the order they have in the site. */
export default function PagesBoard({ state, es, url, visibleRevision }) {
  const { site, change, open, here, busy } = state;
  const [picked, setPicked] = useState(here);
  const [menu, setMenu] = useState(null);
  const [editing, setEditing] = useState(null);
  const [removing, setRemoving] = useState(null);
  const [broken, setBroken] = useState(null);
  const [drag, setDrag] = useState(null);
  const [lines, setLines] = useState([]);
  const board = useRef(null);
  const sheets = useRef(new Map());
  const press = useRef(null);
  const tr = (spanish, english) => es ? spanish : english;
  const own = site.pages.filter((page) => !page.collection);
  const groups = site.collections.filter((collection) => collection.detail).map((collection) => ({ collection, pages: site.pages.filter((page) => page.collection === collection.key) }))
    .filter((group) => group.pages.length);

  // Threads between the pages that link each other from their own content. The menu and the footer link everything.
  useLayoutEffect(() => {
    const draw = () => {
      const base = board.current?.getBoundingClientRect();
      if (!base) return;
      const place = (path) => {
        const group = groups.find((item) => item.pages.some((page) => page.path === path));
        const element = sheets.current.get(group ? group.pages[0].path : path);
        const rect = element?.querySelector(".site-sheet")?.getBoundingClientRect();
        return rect && { x: rect.left - base.left, y: rect.top - base.top + board.current.scrollTop, w: rect.width, h: rect.height };
      };
      const next = [];
      const seen = new Set();
      for (const page of site.pages) {
        for (const target of page.links) {
          const from = place(page.path), to = place(target);
          const key = from && to && [from.x, from.y, to.x, to.y].join();
          if (!key || from.x === to.x && from.y === to.y || seen.has(key)) continue;
          seen.add(key);
          const across = Math.abs(to.x - from.x) > from.w / 2;
          const right = to.x > from.x;
          const a = across ? { x: from.x + (right ? from.w : 0), y: from.y + from.h * .42 } : { x: from.x + from.w * .5, y: to.y > from.y ? from.y + from.h : from.y };
          const b = across ? { x: to.x + (right ? 0 : to.w), y: to.y + to.h * .3 } : { x: to.x + to.w * .5, y: to.y > from.y ? to.y : to.y + to.h };
          const bend = across ? Math.max(18, Math.abs(b.x - a.x) * .5) * (right ? 1 : -1) : 0;
          const drop = across ? 0 : (to.y > from.y ? 1 : -1) * 24;
          next.push({ key, from: page.path, to: target, d: `M${a.x} ${a.y}C${a.x + bend} ${a.y + drop} ${b.x - bend} ${b.y - drop} ${b.x} ${b.y}`, end: b });
        }
      }
      setLines(next);
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(board.current);
    return () => observer.disconnect();
  }, [site, editing, removing, broken]);

  useEffect(() => { if (!site.pages.some((page) => page.path === picked)) setPicked(here); }, [site]);

  const act = async (page, action) => {
    if (action === "open") open(page.path);
    if (action === "edit") setEditing(page.path);
    if (action === "copy") await change("pages", { action: "copy", page: page.path }, { stay: true });
    if (action === "menu") await change("pages", { action: "menu", page: page.path, in_menu: !page.in_menu }, { stay: true });
    if (action === "remove") setRemoving(page.path);
  };
  const move = (page, before) => change("pages", { action: "move", page: page.path, before }, { stay: true });

  // A page is dragged by its picture to another place in the order.
  const nearest = (x, y, held) => {
    let best = null;
    own.forEach((page, index) => {
      if (page.path === held.path) return;          // it moves with the pointer
      const rect = sheets.current.get(page.path)?.getBoundingClientRect();
      if (!rect) return;
      const distance = Math.hypot(x - rect.left - rect.width / 2, (y - rect.top - rect.height / 2) * 1.4);
      if (!best || distance < best.distance) best = { distance, index: x > rect.left + rect.width / 2 ? index + 1 : index };
    });
    return best?.index ?? null;
  };
  const dragging = {
    onPointerDown(event, page, index) {
      if (event.button !== 0 || !event.isPrimary) return;
      press.current = { page, index, x: event.clientX, y: event.clientY, id: event.pointerId, element: event.currentTarget };
    },
    onPointerMove(event) {
      const held = press.current;
      if (!held || held.id !== event.pointerId) return;
      if (!held.moving && Math.hypot(event.clientX - held.x, event.clientY - held.y) < 6) return;
      if (!held.moving) { held.moving = true; held.element.setPointerCapture(event.pointerId); }
      setDrag({ path: held.page.path, x: event.clientX - held.x, y: event.clientY - held.y, at: nearest(event.clientX, event.clientY, held.page) });
    },
    onPointerUp(event) {
      const held = press.current;
      press.current = null;
      setDrag(null);
      if (!held?.moving) return;
      const at = nearest(event.clientX, event.clientY, held.page);
      held.element.dataset.dragged = "1";
      setTimeout(() => delete held.element.dataset.dragged, 50);
      if (at !== null && at !== held.index && at !== held.index + 1) void move(held.page, own[at]?.path);
    },
    onPointerCancel() { press.current = null; setDrag(null); },
  };
  const keys = (event, page, index) => {
    if (event.key === "Enter") { event.preventDefault(); open(page.path); }
    if (event.key === "Delete" && page.path !== "/") { event.preventDefault(); setRemoving(page.path); }
    if (event.key === "F2") { event.preventDefault(); setEditing(page.path); }
    if (event.altKey && ["ArrowLeft", "ArrowRight"].includes(event.key)) {
      event.preventDefault();
      const to = event.key === "ArrowLeft" ? index - 1 : index + 2;
      if (to >= 0 && to <= own.length) void move(page, own[to]?.path);
      return;
    }
    if (["ArrowLeft", "ArrowRight"].includes(event.key)) {
      event.preventDefault();
      const next = own[index + (event.key === "ArrowLeft" ? -1 : 1)];
      if (next) { setPicked(next.path); sheets.current.get(next.path)?.querySelector(".site-page-open")?.focus(); }
    }
  };
  const linkedTo = new Set(site.pages.find((page) => page.path === picked)?.links || []);

  const tile = (page, index, group) => {
    const home = page.path === "/";
    const chosen = picked === page.path;
    return <li key={page.path} ref={(node) => { if (node) sheets.current.set(page.path, node); else sheets.current.delete(page.path); }}
      className="site-page" aria-current={!group && page.path === here ? "page" : undefined} data-picked={chosen || undefined} data-linked={linkedTo.has(page.path) || undefined}
      data-drop={drag && !group && (drag.at === index ? "before" : index === own.length - 1 && drag.at === own.length ? "after" : undefined) || undefined}
      style={drag?.path === page.path ? { transform: `translate(${drag.x}px, ${drag.y}px)`, zIndex: 5, pointerEvents: "none" } : undefined}>
      <button type="button" className="site-page-open" data-stack={group || undefined} aria-label={group ? group.collection.name : page.title} aria-keyshortcuts={group ? undefined : "Enter F2 Alt+ArrowLeft Alt+ArrowRight"}
        onClick={(event) => { if (!event.currentTarget.dataset.dragged) setPicked(page.path); }} onDoubleClick={() => open(page.path)}
        onFocus={() => setPicked(page.path)} onKeyDown={group ? (event) => { if (event.key === "Enter") open(page.path); } : (event) => keys(event, page, index)}
        {...(group ? {} : { ...dragging, onPointerDown: (event) => dragging.onPointerDown(event, page, index) })}>
        <PageSheet url={url} path={page.path} revision={visibleRevision} title={page.title}/>
      </button>
      {editing === page.path ? <PageForm es={es} page={page} home={home} cancel={() => setEditing(null)} save={async (body) => {
        if (await change("pages", { action: "rename", page: page.path, ...body }, { stay: true })) setEditing(null);
      }}/> : <div className="site-page-foot">
        <button type="button" className="site-page-title" onClick={() => open(page.path)} title={tr("Abrir", "Open")}>{group ? group.collection.name : page.title}</button>
        <small>{group ? count(group.pages.length, tr("ficha", "record"), tr("fichas", "records")) : page.path}</small>
        {!group && <button type="button" className="site-more" aria-label={`${tr("Más de", "More about")} ${page.title}`} aria-haspopup="menu" aria-expanded={menu === page.path}
          onClick={() => setMenu(menu === page.path ? null : page.path)}><Icon size={15} d="M5 12h.01M12 12h.01M19 12h.01"/></button>}
        {menu === page.path && <PageMenu es={es} page={page} home={home} close={() => setMenu(null)} act={(action) => act(page, action)}/>}
      </div>}
      {removing === page.path && <div className="site-ask" role="alertdialog" aria-label={tr("Quitar la página", "Remove the page")}>
        <span>{tr(`¿Quitar ${page.title}? Sale también del menú.`, `Remove ${page.title}? It leaves the menu too.`)}</span>
        <button type="button" className="btn btn-sm btn-danger" autoFocus onClick={async () => { setRemoving(null); await change("pages", { action: "remove", page: page.path }, { stay: true }); }}>{tr("Quitar", "Remove")}</button>
        <button type="button" className="btn btn-sm" onClick={() => setRemoving(null)}>{tr("Cancelar", "Cancel")}</button>
      </div>}
      {!group && !page.reached && <p className="site-note">{tr("Ninguna página enlaza aquí", "No page links here")}</p>}
      {!group && page.broken.length > 0 && <div className="site-note"><button type="button" className="btn-link" aria-expanded={broken === page.path} onClick={() => setBroken(broken === page.path ? null : page.path)}>
        {count(page.broken.length, tr("enlace sin destino", "link without a page"), tr("enlaces sin destino", "links without a page"))}</button>
        {broken === page.path && <ul>{page.broken.slice(0, 12).map((link, at) => <li key={at}>{link.text}{link.href !== "#" && <small> {link.href}</small>}</li>)}</ul>}</div>}
    </li>;
  };

  return <div className="site-board" ref={board} role="region" aria-label={tr("Páginas de la web", "Pages of the site")}>
    {site.waiting?.length > 0 && <div className="site-tip"><span>{tr("El menú nombra páginas que no existen:", "The menu names pages that do not exist:")} {site.waiting.join(", ")}</span>
      <button type="button" className="btn btn-sm" disabled={busy} onClick={() => change("pages", { action: "from_menu" }, { stay: true })}>
        {site.waiting.length === 1 ? tr("Crearla", "Create it") : tr(`Crear las ${site.waiting.length}`, `Create all ${site.waiting.length}`)}</button></div>}
    <svg className="site-threads" aria-hidden="true" style={{ height: board.current?.scrollHeight }}>
      {lines.map((line) => <g key={line.key} data-on={line.from === picked || undefined}><path d={line.d}/><circle cx={line.end.x} cy={line.end.y} r="3"/></g>)}
    </svg>
    <ul className="site-pages">
      {own.map((page, index) => tile(page, index))}
      {groups.map((group) => tile(group.pages[0], -1, group))}
      <li className="site-page site-page-new"><NewPage es={es} pages={own} busy={busy} add={(body) => change("pages", body, { stay: true })}/></li>
    </ul>
  </div>;
}
