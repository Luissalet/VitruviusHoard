import React, { useCallback, useEffect, useState } from "react";
import { api, request } from "../api.js";
import { Tabs } from "./ui.jsx";

// The site of a project: its pages, the tables that fill it (with their pictures) and the pieces that change everywhere
// at once. Works on the saved project, so it needs no open preview. In the canvas it also acts on the selected element.
const at = (id, path = "") => `/design/api/app-projects/${encodeURIComponent(id)}/site${path}`;

async function upload(url, fields) {
  const body = new FormData();
  for (const [name, value] of Object.entries(fields)) if (value !== undefined && value !== null) body.append(name, value);
  const response = await fetch(url, { method: "POST", body });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || (typeof data.detail === "string" ? data.detail : "") || `Error ${response.status}`);
  return data;
}

const picture = (id, src) => (src?.startsWith("/assets/media/") ? at(id, "/media/" + encodeURIComponent(src.slice(14))) : src);
const ref = ({ selector, vsrc, tag, revision, box, vgen, expired, computed, label }) => ({ selector, vsrc, tag, revision, box, vgen, expired, computed, label });
const TYPES = [["text", "Texto", "Text"], ["long", "Texto largo", "Long text"], ["price", "Precio", "Price"], ["number", "Número", "Number"], ["date", "Fecha", "Date"],
  ["image", "Foto", "Picture"], ["link", "Enlace", "Link"], ["yesno", "Sí o no", "Yes or no"]];

/** `go` opens a page of the site in the canvas, `add` puts another copy of a linked piece on the page and `send` talks to the page. */
export default function SitePanel({ projectId, revision, es, notify, onRevision, selection = [], inCanvas = false, go, add, send, copies }) {
  const tr = (spanish, english) => (es ? spanish : english);
  const [site, setSite] = useState(null);
  const [view, setView] = useState("pages");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => request("GET", at(projectId)).then(setSite).catch((e) => notify(e.message)), [projectId]);
  useEffect(() => { void load(); }, [load, revision]);

  /** kind: pages, link, pieces or content. `targets: "selection"` sends the selected elements. Resolves to null on failure. */
  const change = async (kind, body) => {
    const targets = body.targets === "selection" ? selection.filter((item) => !item.expired).map(ref) : (body.targets || []);
    setBusy(true);
    try {
      const result = await request("POST", at(projectId, "/" + kind), { body: { ...body, targets, lang: es ? "es" : "en" } });
      await load();
      onRevision?.();
      return result;
    } catch (error) { notify(error.message); return null; } finally { setBusy(false); }
  };

  const tabs = [{ key: "pages", label: tr("Páginas", "Pages") }, { key: "content", label: tr("Contenido", "Content") }, { key: "pieces", label: tr("Piezas enlazadas", "Linked pieces") }];
  const shared = { projectId, site, es, tr, notify, change, busy, selection, go, add, send, copies };
  return <div className={inCanvas ? "p-3 min-w-0" : "panel min-w-0"} data-testid="site-panel">
    {!inCanvas && <h3 className="font-semibold mb-2">{tr("Sitio", "Site")}</h3>}
    {!site ? <p className="help">{tr("Cargando…", "Loading…")}</p> : <div className="flex flex-col gap-3 min-w-0">
      {inCanvas && <Element {...shared} />}
      {inCanvas
        ? <div className="flex gap-1 flex-wrap">{tabs.map((tab) => <button key={tab.key} type="button" className={`btn btn-sm ${view === tab.key ? "btn-active" : ""}`} aria-pressed={view === tab.key} onClick={() => setView(tab.key)}>{tab.label}</button>)}</div>
        : <Tabs active={view} onChange={setView} tabs={tabs} />}
      {view === "pages" && <Pages {...shared} />}
      {view === "content" && <Content {...shared} revision={revision} />}
      {view === "pieces" && <Pieces {...shared} />}
    </div>}
  </div>;
}

function Pages({ site, es, tr, change, busy, go }) {
  const [title, setTitle] = useState("");
  const [from, setFrom] = useState("");
  const [menu, setMenu] = useState(true);
  const [editing, setEditing] = useState(null);
  const [removing, setRemoving] = useState("");
  const own = site.pages.filter((p) => !p.collection);
  const add = async (event) => {
    event.preventDefault();
    if (await change("pages", from ? { action: "copy", page: from, title, in_menu: menu } : { action: "add", title, in_menu: menu })) setTitle("");
  };
  const save = async (event) => {
    event.preventDefault();
    const { page, form } = editing;
    if (await change("pages", { action: "rename", page: page.path, title: form.title, description: form.description, ...(page.path === "/" || form.path === page.path ? {} : { path: form.path }) })) setEditing(null);
  };
  const field = (name) => ({ className: "field", value: editing.form[name], onChange: (e) => setEditing({ ...editing, form: { ...editing.form, [name]: e.target.value } }) });
  return <div className="flex flex-col gap-2 min-w-0">
    {own.map((page, index) => <div key={page.path} className="card min-w-0" data-testid="site-page">
      <div className="flex justify-between gap-2 flex-wrap items-center">
        <div className="min-w-0"><b className="break-words">{page.title}</b> <span className="help mono">{page.path}</span>
          {page.in_menu && <span className="chip ml-2">{tr("En el menú", "In menu")}</span>}
          {page.reached === false && <span className="chip ml-2">{tr("Ninguna página enlaza aquí", "No page links here")}</span>}
          {page.broken?.length > 0 && <details className="mt-1"><summary className="chip chip-amber">{tr(`Enlaces rotos: ${page.broken.length}`, `Broken links: ${page.broken.length}`)}</summary>
            <ul className="help">{page.broken.slice(0, 12).map((link, index) => <li key={index}>{link.text} <span className="mono">{link.href}</span></li>)}</ul></details>}</div>
        <div className="flex gap-1 flex-wrap">
          {go && <button type="button" className="btn btn-sm" onClick={() => go(page.path)}>{tr("Abrir", "Open")}</button>}
          <button type="button" className="btn btn-sm" onClick={() => setEditing(editing?.page.path === page.path ? null : { page, form: { title: page.title, path: page.path, description: page.description || "" } })}>{tr("Editar", "Edit")}</button>
          <button type="button" className="btn btn-sm" disabled={busy} onClick={() => change("pages", { action: "menu", page: page.path, in_menu: !page.in_menu })}>{page.in_menu ? tr("Quitar del menú", "Out of menu") : tr("Al menú", "To menu")}</button>
          <button type="button" className="btn btn-sm" disabled={busy} onClick={() => change("pages", { action: "copy", page: page.path, title: `${page.title} 2`, in_menu: false })}>{tr("Duplicar", "Duplicate")}</button>
          {index > 1 && <button type="button" className="btn btn-sm" disabled={busy} aria-label={tr("Subir", "Move up")} onClick={() => change("pages", { action: "move", page: page.path, before: own[index - 1].path })}>↑</button>}
          {page.path !== "/" && (removing === page.path
            ? <><button type="button" className="btn btn-sm btn-danger" disabled={busy} onClick={() => { setRemoving(""); void change("pages", { action: "remove", page: page.path }); }}>{tr("Borrar", "Delete")}</button>
              <button type="button" className="btn btn-sm" onClick={() => setRemoving("")}>{tr("Cancelar", "Cancel")}</button></>
            : <button type="button" className="btn btn-sm btn-danger" onClick={() => setRemoving(page.path)}>{tr("Quitar", "Remove")}</button>)}
        </div>
      </div>
      {editing?.page.path === page.path && <form className="flex flex-col gap-2 mt-2" onSubmit={save}>
        <label className="label">{tr("Nombre", "Name")}<input maxLength={80} {...field("title")} /></label>
        {page.path !== "/" && <label className="label">{tr("Dirección", "Address")}<input maxLength={120} {...field("path")} /></label>}
        <label className="label">{tr("Descripción para buscadores", "Search description")}<input maxLength={400} {...field("description")} /></label>
        <div className="flex gap-2"><button type="submit" className="btn btn-sm btn-primary" disabled={busy || !editing.form.title.trim()}>{tr("Guardar", "Save")}</button></div>
      </form>}
    </div>)}
    {site.collections.filter((c) => c.detail).map((c) => <p key={c.key} className="help">{tr(`Una página por ficha de ${c.name}: ${c.records}`, `A page for each record of ${c.name}: ${c.records}`)}</p>)}
    {site.waiting?.length > 0 && <button type="button" className="btn btn-sm self-start" disabled={busy} onClick={() => change("pages", { action: "from_menu" })}>{tr("Crear las páginas que nombra el menú", "Create the pages the menu names")}</button>}
    <form className="flex gap-2 flex-wrap items-end" onSubmit={add}>
      <label className="label flex-1" style={{ minWidth: 160 }}>{tr("Página nueva", "New page")}<input className="field" value={title} maxLength={80} onChange={(e) => setTitle(e.target.value)} placeholder={tr("Nombre", "Name")} /></label>
      <select className="field" style={{ width: "auto", maxWidth: "100%" }} aria-label={tr("Empieza", "Starts")} value={from} onChange={(e) => setFrom(e.target.value)}>
        <option value="">{tr("Con cabecera y pie", "With header and footer")}</option>
        {own.map((p) => <option key={p.path} value={p.path}>{tr("Como", "Like")} {p.title}</option>)}
      </select>
      <label className="help flex items-center gap-1"><input type="checkbox" checked={menu} onChange={(e) => setMenu(e.target.checked)} />{tr("En el menú", "In menu")}</label>
      <button type="submit" className="btn btn-primary" disabled={busy || !title.trim()}>{tr("Añadir", "Add")}</button>
    </form>
  </div>;
}

/** Brings a table: a file, cells copied from a sheet, or a table of another app. */
function Bring({ projectId, es, tr, notify, onTable, busy }) {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [read, setRead] = useState(null);
  const [tables, setTables] = useState(null);
  const file = async (chosen, sheet) => {
    try { const data = await upload(at(projectId, "/table"), { file: chosen, sheet, lang: es ? "es" : "en" }); setRead({ ...data, file: chosen }); setName((held) => held || data.name); }
    catch (error) { notify(error.message); }
  };
  const family = () => request("GET", at(projectId, "/tables"), { params: { lang: es ? "es" : "en" } }).then((found) => setTables(found.tables)).catch((e) => notify(e.message));
  const paste = (value) => {
    setText(value);
    const rows = value.replace(/\s+$/, "").split("\n").map((row) => row.split(/\t|;/));
    setRead(rows.length > 1 && rows[0].length > 1 ? { columns: rows[0], rows: rows.slice(1), pasted: true } : null);
  };
  const quoted = (cell) => (/["\t\n]/.test(String(cell ?? "")) ? `"${String(cell).replace(/"/g, '""')}"` : String(cell ?? ""));
  const go = () => onTable({ name: name.trim() || undefined, title: read.file?.name,
    text: read.pasted ? text : [read.columns, ...read.rows].map((row) => row.map(quoted).join("\t")).join("\n") });
  return <div className="flex flex-col gap-2 min-w-0">
    <label className="label">{tr("Fichero CSV, TSV, JSON o XLSX", "CSV, TSV, JSON or XLSX file")}
      <input type="file" className="field" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={(e) => { const chosen = e.target.files[0]; e.target.value = ""; if (chosen) void file(chosen); }} /></label>
    {!read?.file && <textarea className="field" rows={4} value={text} aria-label={tr("Celdas copiadas", "Copied cells")} placeholder={tr("O pega aquí las celdas de una hoja", "Or paste the cells of a sheet here")} onChange={(e) => paste(e.target.value)} />}
    <button type="button" className="btn btn-sm self-start" onClick={family}>{tr("Traer de otra app", "Bring from another app")}</button>
    {tables && (tables.length ? <div className="flex gap-2 flex-wrap">{tables.map((t) => <button key={t.uri} type="button" className="btn btn-sm" disabled={busy} onClick={() => onTable({ uri: t.uri, title: t.title })}>{t.title} · {t.app}</button>)}</div>
      : <p className="help">{tr("Ninguna app tiene tablas ahora.", "No app has tables now.")}</p>)}
    {read?.sheets?.length > 1 && <select className="field" aria-label={tr("Hoja", "Sheet")} onChange={(e) => file(read.file, e.target.value)}>{read.sheets.map((s) => <option key={s}>{s}</option>)}</select>}
    {read && <div className="flex gap-2 flex-wrap items-center">
      <input className="field flex-1 min-w-0" value={name} maxLength={60} aria-label={tr("Nombre de la tabla", "Table name")} placeholder={tr("Nombre de la tabla", "Table name")} onChange={(e) => setName(e.target.value)} />
      <button type="button" className="btn btn-primary" disabled={busy} onClick={go}>{tr(`Traer ${read.rows.length} filas`, `Bring ${read.rows.length} rows`)}</button>
    </div>}
  </div>;
}

function Cell({ field, value, projectId, tr, es, save, notify }) {
  const [draft, setDraft] = useState(null);
  if (field.type === "image") return <label className="flex items-center gap-2">
    {value ? <img src={picture(projectId, value)} alt="" className="rounded-md" style={{ width: 40, height: 40, objectFit: "cover" }} /> : null}
    <span className="btn btn-sm">{value ? tr("Cambiar", "Change") : tr("Poner foto", "Add picture")}</span>
    <input type="file" accept="image/*" className="sr-only" aria-label={field.label} onChange={async (e) => {
      const chosen = e.target.files[0]; e.target.value = ""; if (!chosen) return;
      try { await save((await upload(at(projectId, "/media"), { file: chosen, lang: es ? "es" : "en" })).src); } catch (error) { notify(error.message); }
    }} /></label>;
  if (field.type === "yesno") return <input type="checkbox" aria-label={field.label} checked={[true, "true", "si", "sí", "yes", "1", "x"].includes(typeof value === "string" ? value.toLowerCase() : value)} onChange={(e) => save(e.target.checked)} />;
  const shown = typeof value === "number" && es ? String(value).replace(".", ",") : String(value ?? "");
  return <input className="field" style={{ minWidth: field.type === "long" ? 200 : 110 }} aria-label={field.label} value={draft ?? shown}
    onFocus={() => setDraft(shown)} onChange={(e) => setDraft(e.target.value)}
    onBlur={() => { if (draft !== null && draft !== shown) void save(draft); setDraft(null); }}
    onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />;
}

function Content({ projectId, revision, site, es, tr, notify, change, busy, selection }) {
  const [chosen, setKey] = useState(null);
  const key = site.collections.some((c) => c.key === chosen) ? chosen : site.collections[0]?.key || null;
  const collection = site.collections.find((c) => c.key === key);
  const [data, setData] = useState(null);
  const [bringing, setBringing] = useState("");
  const [find, setFind] = useState("");
  const [columns, setColumns] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [page, setPage] = useState("/");
  const load = () => (key ? request("GET", at(projectId, "/content/" + encodeURIComponent(key)), { params: { limit: 2000, q: find, lang: es ? "es" : "en" } }).then(setData).catch((e) => notify(e.message)) : setData(null));
  useEffect(() => { void load(); }, [projectId, key, revision, find]);
  const run = async (body) => { const out = await change("content", { collection: key, ...body }); if (out && body.action !== "delete") await load(); return out; };
  const counted = (made) => notify(tr(`${made.added} nuevas, ${made.changed} cambiadas, ${made.removed} quitadas`, `${made.added} new, ${made.changed} changed, ${made.removed} removed`));
  const bring = async (table) => {
    const made = await change("content", { action: "import", ...(bringing === "again" ? { collection: key } : {}), ...table });
    if (!made) return;
    if (bringing === "again") { counted(made); await load(); }
    setBringing(""); setKey(made.collection);
  };
  const empty = async () => { const made = await change("content", { action: "create", name: tr("Entradas", "Posts") }); if (made) { setKey(made.collection); setBringing(""); } };
  const card = selection.find((item) => !item.expired && ["article", "li", "div", "a", "section", "figure"].includes(item.tag) && !item.linked?.record);
  const fields = data?.key === key ? data.fields : [];
  const rows = data?.key === key ? data.records : [];
  return <div className="flex flex-col gap-3 min-w-0">
    <div className="flex gap-1 flex-wrap">
      {site.collections.map((c) => <button key={c.key} type="button" className={`btn btn-sm ${c.key === key && bringing !== "new" ? "btn-active" : ""}`} onClick={() => { setKey(c.key); setBringing(""); setRemoving(false); }}>{c.name} · {c.records}</button>)}
      <button type="button" className="btn btn-sm" onClick={() => setBringing("new")}>{tr("Traer una tabla", "Bring a table")}</button>
      <button type="button" className="btn btn-sm" disabled={busy} onClick={empty}>{tr("Tabla vacía", "Empty table")}</button>
    </div>
    {!collection && !bringing && <p className="help">{tr("Sin tablas todavía.", "No tables yet.")}</p>}
    {bringing && <Bring projectId={projectId} es={es} tr={tr} notify={notify} busy={busy} onTable={bring} />}
    {collection && bringing !== "new" && <>
      <div className="flex gap-2 flex-wrap items-center">
        <input type="search" className="field" style={{ width: 180 }} value={find} aria-label={tr("Buscar en la tabla", "Search the table")} placeholder={tr("Buscar", "Search")} onChange={(e) => setFind(e.target.value)} />
        <select className="field" style={{ width: "auto", maxWidth: "100%" }} aria-label={tr("Página de la lista", "Page of the list")} value={page} onChange={(e) => setPage(e.target.value)}>
          {site.pages.filter((p) => !p.collection).map((p) => <option key={p.path} value={p.path}>{p.title}</option>)}</select>
        <button type="button" className="btn btn-sm btn-primary" disabled={busy || !collection.records} onClick={() => run({ action: "place", page, targets: card ? [ref(card)] : [] })}>
          {card ? tr("Llenar la tarjeta elegida", "Fill the selected card") : tr("Poner lista en la página", "Put a list on the page")}</button>
        <label className="help flex items-center gap-1"><input type="checkbox" checked={Boolean(collection.detail)} disabled={busy || !collection.records} onChange={(e) => run({ action: "detail", on: e.target.checked })} />{tr("Una página por ficha", "A page for each record")}</label>
        {collection.source && <button type="button" className="btn btn-sm" disabled={busy} onClick={async () => { const made = await run({ action: "refresh" }); if (made) counted(made); }}>{tr("Actualizar", "Refresh")}</button>}
        <button type="button" className="btn btn-sm" onClick={() => setBringing(bringing ? "" : "again")}>{tr("Traer otra vez", "Bring again")}</button>
        <button type="button" className="btn btn-sm" aria-pressed={columns} onClick={() => setColumns(!columns)}>{tr("Campos", "Fields")}</button>
        {removing ? <><span className="help">{tr("Se van la tabla y sus páginas.", "The table and its pages go.")}</span>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => { setRemoving(false); void run({ action: "delete" }); }}>{tr("Borrar", "Delete")}</button>
          <button type="button" className="btn btn-sm" onClick={() => setRemoving(false)}>{tr("Cancelar", "Cancel")}</button></>
          : <button type="button" className="btn btn-sm btn-danger" onClick={() => setRemoving(true)}>{tr("Borrar tabla", "Delete table")}</button>}
      </div>
      {collection.pages.length > 0 && <p className="help">{tr("Sale en", "Shown on")} {collection.pages.join(", ")}</p>}
      {columns && <div className="flex flex-col gap-2">
        {fields.map((field, index) => <div key={field.name} className="flex gap-2 flex-wrap">
          <input className="field flex-1 min-w-0" defaultValue={field.label} aria-label={tr("Nombre del campo", "Field name")}
            onBlur={(e) => { const label = e.target.value.trim(); if (label && label !== field.label) void run({ action: "fields", fields: fields.map((f, i) => (i === index ? { ...f, label } : f)) }); }} />
          <select className="field" style={{ width: 130 }} aria-label={tr("Tipo", "Type")} value={field.type || "text"} onChange={(e) => run({ action: "fields", fields: fields.map((f, i) => (i === index ? { ...f, type: e.target.value } : f)) })}>
            {TYPES.map(([type, spanish, english]) => <option key={type} value={type}>{tr(spanish, english)}</option>)}</select>
          {fields.length > 1 && <button type="button" className="btn btn-sm btn-danger" onClick={() => run({ action: "fields", fields: fields.filter((_, i) => i !== index) })}>{tr("Quitar", "Remove")}</button>}
        </div>)}
        <button type="button" className="btn btn-sm self-start" onClick={() => run({ action: "fields", fields: [...fields, { label: tr(`Campo ${fields.length + 1}`, `Field ${fields.length + 1}`), type: "text" }] })}>{tr("Añadir campo", "Add field")}</button>
      </div>}
      <div className="overflow-x-auto min-w-0">
        <table className="text-[13px]" data-testid="site-table"><thead><tr>{fields.map((f) => <th key={f.name} className="text-left help pr-2">{f.label}</th>)}<th /></tr></thead>
          <tbody>{rows.map((record) => <tr key={record.id}>
            {fields.map((field) => <td key={field.name} className="pr-2 py-1"><Cell field={field} value={record[field.name]} projectId={projectId} es={es} tr={tr} notify={notify}
              save={(value) => run({ action: "rows", rows: [{ id: record.id, [field.name]: value }] })} /></td>)}
            <td><button type="button" className="btn btn-sm btn-danger" aria-label={`${tr("Quitar fila", "Remove row")} ${record[data.title] || record.id}`} disabled={busy} onClick={() => run({ action: "rows", remove: [record.id] })}>✕</button></td>
          </tr>)}</tbody></table>
      </div>
      <button type="button" className="btn btn-sm self-start" disabled={busy} onClick={() => run({ action: "rows", rows: [{ [data?.title || fields[0]?.name]: tr("Ficha nueva", "New record") }] })}>{tr("Añadir fila", "Add row")}</button>
    </>}
  </div>;
}

function Pieces({ site, tr, change, busy, go, add, copies }) {
  const [naming, setNaming] = useState(null);
  const [removing, setRemoving] = useState("");
  const pieces = site.pieces.filter((p) => !p.records);
  const pages = site.pages.filter((p) => !p.collection);
  if (!pieces.length) return <p className="help">{tr("Ninguna pieza enlazada. Se crean al elegir un elemento en el Lienzo.", "No linked pieces. Make one by choosing an element in the Canvas.")}</p>;
  return <div className="flex flex-col gap-2 min-w-0">
    {copies && <label className="help flex items-center gap-1"><input type="checkbox" checked={copies.shown} onChange={(e) => copies.show(e.target.checked)} />{tr("Marcar las copias en la página", "Outline the copies on the page")}</label>}
    {pieces.map((piece) => {
    const places = [...new Map(piece.copies.map((c) => [c.page, c])).values()];
    const missing = pages.filter((p) => !places.some((c) => c.page === p.path));
    return <div key={piece.key} className="card min-w-0">
      {naming?.key === piece.key
        ? <form className="flex gap-2" onSubmit={async (e) => { e.preventDefault(); if (await change("pieces", { action: "rename", piece: piece.key, name: naming.name })) setNaming(null); }}>
          <input className="field flex-1 min-w-0" autoFocus maxLength={60} value={naming.name} aria-label={tr("Nombre de la pieza", "Piece name")} onChange={(e) => setNaming({ key: piece.key, name: e.target.value })} />
          <button type="submit" className="btn btn-sm btn-primary" disabled={!naming.name.trim()}>{tr("Guardar", "Save")}</button></form>
        : <b>{piece.name}</b>}
      <p className="help">{tr(`Copias: ${piece.copies.length}`, `Copies: ${piece.copies.length}`)}{places.length > 0 && <> · {places.map((c, index) => <React.Fragment key={c.page}>{index > 0 && ", "}{go
        ? <button type="button" className="btn-link" onClick={() => go(c.page)}>{c.title || c.page}</button> : c.title || c.page}</React.Fragment>)}</>}</p>
      <div className="flex gap-2 flex-wrap mt-2">
        {add && <button type="button" className="btn btn-sm" disabled={busy} onClick={() => add(piece.key)}>{tr("Otra copia aquí", "Another copy here")}</button>}
        <button type="button" className="btn btn-sm" onClick={() => setNaming({ key: piece.key, name: piece.name })}>{tr("Cambiar nombre", "Rename")}</button>
        {["header", "footer", "nav"].includes(piece.tag) && missing.length > 0 && <button type="button" className="btn btn-sm" disabled={busy}
          onClick={() => change("pieces", { action: "insert", piece: piece.key, pages: missing.map((p) => p.path), placement: piece.tag === "footer" ? "end" : "start" })}>{tr(`Ponerla en las otras páginas (${missing.length})`, `Add to the other pages (${missing.length})`)}</button>}
        {removing === piece.key
          ? <><span className="help">{tr("Las copias se quedan sueltas.", "The copies stay on their own.")}</span>
            <button type="button" className="btn btn-sm btn-danger" onClick={() => { setRemoving(""); void change("pieces", { action: "delete", piece: piece.key }); }}>{tr("Desenlazar todas", "Unlink all")}</button>
            <button type="button" className="btn btn-sm" onClick={() => setRemoving("")}>{tr("Cancelar", "Cancel")}</button></>
          : <button type="button" className="btn btn-sm" onClick={() => setRemoving(piece.key)}>{tr("Dejar de enlazar", "Stop linking")}</button>}
      </div>
    </div>;
  })}</div>;
}

/** What the element selected in the canvas is in the site: its link, the piece it copies and the list that holds it. */
function Element({ site, es, tr, change, busy, selection, send }) {
  const live = selection.filter((item) => !item.expired);
  const item = live.length === 1 ? live[0] : null;
  const [other, setOther] = useState(null);
  useEffect(() => setOther(null), [item?.selector, item?.vsrc]);
  if (!item || item.vgen || item.tag === "main" || item.tag === "body") return <p className="help">{tr("Elige un elemento en la página para enlazarlo.", "Choose an element on the page to link it.")}</p>;
  const href = item.link?.href || "";
  const known = site.pages.find((p) => p.path === href);
  const outside = href && !known && href !== "#";
  const link = (to) => change("link", { to, targets: "selection" });
  const piece = item.linked && site.pieces.find((p) => p.key === item.linked.piece);
  const was = item.loose && site.pieces.find((p) => p.key === item.loose.piece);
  const own = (kind) => Boolean(item.linked?.own?.includes(kind));
  const list = item.list;
  const collection = list && site.collections.find((c) => c.key === list.collection);
  const holder = list && { ...list.holder, revision: item.revision };
  const saveList = (body) => change("content", { action: "list", collection: collection.key, targets: [holder], ...body });
  return <div className="card flex flex-col gap-2 min-w-0" data-testid="site-element">
    <b className="break-words">{item.label || item.text || item.tag}</b>
    {item.link?.bound ? <p className="help">{tr("Enlaza a la página de su ficha.", "Links to the page of its record.")}</p> : <>
      <label className="label">{tr("Enlace", "Link")}<select className="field" value={other !== null ? "other" : outside ? "current" : known?.path || ""}
        onChange={(e) => { if (e.target.value === "other") setOther(outside ? href : ""); else { setOther(null); void link(e.target.value || null); } }}>
        <option value="">{tr("Sin enlace", "No link")}</option>
        {site.pages.filter((p) => !p.collection).map((p) => <option key={p.path} value={p.path}>{p.title}</option>)}
        {site.collections.filter((c) => c.detail).map((c) => <optgroup key={c.key} label={c.name}>
          {site.pages.filter((p) => p.collection === c.key).slice(0, 60).map((p) => <option key={p.path} value={p.path}>{p.title}</option>)}</optgroup>)}
        {outside && <option value="current">{href}</option>}
        <option value="other">{tr("Otra dirección…", "Another address…")}</option>
      </select></label>
      {other !== null && <form className="flex gap-2" onSubmit={async (e) => { e.preventDefault(); if (await link(other)) setOther(null); }}>
        <input className="field flex-1 min-w-0" autoFocus value={other} aria-label={tr("Dirección", "Address")} placeholder={tr("web, correo o #sección", "web, email or #section")} onChange={(e) => setOther(e.target.value)} />
        <button type="submit" className="btn btn-sm" disabled={!other.trim()}>{tr("Enlazar", "Link")}</button></form>}
    </>}
    {piece && <>
      <p className="help">{tr("Pieza enlazada", "Linked piece")}: {piece.name}</p>
      {!item.linked.root && !item.linked.record && [["content", item.tag === "img" ? tr("Foto", "Picture") : tr("Texto", "Text")], ["style", tr("Aspecto", "Look")]].map(([kind, label]) =>
        <label key={kind} className="help flex items-center gap-1"><input type="checkbox" checked={own(kind)} disabled={busy}
          onChange={(e) => change("pieces", { action: e.target.checked ? "own" : "share", keeps: [kind], targets: "selection" })} />{label}: {tr("solo aquí", "only here")}</label>)}
      {item.linked.root && !item.linked.record && <label className="help flex items-center gap-1"><input type="checkbox" checked={Boolean(piece.each)} disabled={busy}
        onChange={(e) => change("pieces", { action: "each", piece: piece.key, on: e.target.checked })} />{tr("Cada copia con su texto y su foto", "Every copy with its own text and picture")}</label>}
      {send && !item.linked.root && <button type="button" className="btn btn-sm self-start" onClick={() => send({ type: "inspect/recall", revision: item.revision, selectors: [item.linked.holder.selector] })}>
        {tr("Elegir la pieza entera", "Select the whole piece")}</button>}
      {!item.linked.record && <button type="button" className="btn btn-sm self-start" disabled={busy} onClick={() => change("pieces", { action: "unlink", targets: [{ ...item.linked.holder, revision: item.revision }] })}>{tr("Desenlazar", "Unlink")}</button>}
    </>}
    {!item.linked && (was
      ? <button type="button" className="btn btn-sm self-start" disabled={busy} onClick={() => change("pieces", { action: "relink", targets: [{ ...item.loose.holder, revision: item.revision }] })}>{tr(`Volver a enlazar con ${was.name}`, `Link to ${was.name} again`)}</button>
      : item.children !== 0 && <button type="button" className="btn btn-sm self-start" disabled={busy} onClick={() => change("pieces", { action: "link", targets: "selection" })}>{tr("Hacer pieza enlazada", "Make a linked piece")}</button>)}
    {collection && <>
      <p className="help">{tr("Lista de", "List of")} {collection.name}</p>
      <label className="label">{tr("Enseña", "Shows")}<select className="field" value={list.show} onChange={(e) => saveList({ show: Number(e.target.value) })}>
        <option value={0}>{tr("Todas", "All")}</option>{[...new Set([1, 2, 3, 4, 6, 8, 9, 12, list.show])].filter(Boolean).sort((a, b) => a - b).map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
      <label className="label">{tr("Orden", "Order")}<select className="field" value={list.sort} onChange={(e) => saveList({ sort: e.target.value })}>
        <option value="">{tr("El de la tabla", "As in the table")}</option>
        {collection.fields.filter((f) => !["image", "long", "link"].includes(f.type)).flatMap((f) => [<option key={f.name} value={f.name}>{f.label} ↑</option>, <option key={"-" + f.name} value={"-" + f.name}>{f.label} ↓</option>])}</select></label>
      <label className="label">{tr("Solo (campo:valor)", "Only (field:value)")}<input className="field" key={list.only} defaultValue={list.only} onBlur={(e) => e.target.value !== list.only && saveList({ only: e.target.value })} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} /></label>
      {list.skip?.length > 0 && <button type="button" className="btn btn-sm self-start" onClick={() => saveList({ skip: [] })}>{tr(`Volver a enseñar las quitadas (${list.skip.length})`, `Show the removed again (${list.skip.length})`)}</button>}
    </>}
  </div>;
}
