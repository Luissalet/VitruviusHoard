import React, { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "../components/ui.jsx";
import { siteApi } from "./api.js";

const TYPES = [["text", "Texto", "Text"], ["long", "Texto largo", "Long text"], ["price", "Precio", "Price"], ["number", "Número", "Number"], ["date", "Fecha", "Date"],
  ["image", "Foto", "Picture"], ["link", "Enlace", "Link"], ["yesno", "Sí o no", "Yes or no"]];

/** Brings a table: a file, cells copied from a sheet, or a table of another app. */
function Bring({ id, es, notify, onTable, onCancel, busy }) {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [read, setRead] = useState(null);
  const [tables, setTables] = useState(null);
  const [over, setOver] = useState(false);
  const [asking, setAsking] = useState("");
  const tr = (spanish, english) => es ? spanish : english;
  const lang = es ? "es" : "en";
  const load = async (file, sheet) => {
    setAsking("file");
    try { const data = await siteApi.readTable(id, file, sheet, lang); setRead({ ...data, file }); setName((held) => held || data.name); }
    catch (error) { notify(error.message); }
    finally { setAsking(""); }
  };
  const family = async () => {
    setAsking("family");
    try { setTables((await siteApi.tables(id, { lang })).tables); } catch (error) { notify(error.message); setTables(null); }
    finally { setAsking(""); }
  };
  const paste = (value) => {
    setText(value);
    const rows = value.replace(/\s+$/, "").split("\n").map((row) => row.split(/\t|;/));
    if (rows.length > 1 && rows[0].length > 1) setRead({ columns: rows[0], rows: rows.slice(1), sheets: [], pasted: true });
    else setRead(null);
  };
  const quoted = (cell) => /["\t\n]/.test(String(cell ?? "")) ? `"${String(cell).replace(/"/g, '""')}"` : String(cell ?? "");
  const go = () => onTable({ name: name.trim() || undefined, text: read.pasted ? text : [read.columns, ...read.rows].map((row) => row.map(quoted).join("\t")).join("\n"), title: read.file?.name });
  return <div className="site-bring" data-over={over || undefined} onDragOver={(event) => { event.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
    onDrop={(event) => { event.preventDefault(); setOver(false); const file = event.dataTransfer.files[0]; if (file) void load(file); }}>
    <div className="site-sources">
      <label className="btn"><Icon size={15} d="M12 16V4M7 9l5-5 5 5M4 20h16"/>{asking === "file" ? tr("Leyendo…", "Reading…") : tr("Elegir un fichero", "Choose a file")}
        <input type="file" className="sr-only" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={(event) => { const file = event.target.files[0]; event.target.value = ""; if (file) void load(file); }}/></label>
      <button type="button" className="btn" onClick={family} disabled={asking === "family"}><Icon size={15} d="M4 5h16v14H4zM4 10h16M10 10v9"/>{asking === "family" ? tr("Buscando…", "Looking…") : tr("De otra app", "From another app")}</button>
    </div>
    {tables && <ul className="site-tables">{tables.length ? tables.map((table) => <li key={table.uri}><button type="button" disabled={busy} onClick={() => onTable({ uri: table.uri, title: table.title, name: name.trim() || undefined })}>
      <span>{table.title}</span><small>{table.app}</small></button></li>) : <li className="canvas-empty">{tr("Ninguna app tiene tablas ahora.", "No app has tables now.")}</li>}</ul>}
    {!read?.file && <textarea className="field site-text" rows={4} value={text} placeholder={tr("O pega aquí las celdas de una hoja", "Or paste the cells of a sheet here")} aria-label={tr("Celdas copiadas", "Copied cells")} onChange={(event) => paste(event.target.value)}/>}
    {read && <>
      {read.sheets?.length > 1 && <label className="site-row"><span>{tr("Hoja", "Sheet")}</span><select className="field" onChange={(event) => load(read.file, event.target.value)}>{read.sheets.map((sheet) => <option key={sheet}>{sheet}</option>)}</select></label>}
      <div className="site-peek"><table><thead><tr>{read.columns.slice(0, 7).map((column, index) => <th key={index}>{column}</th>)}</tr></thead>
        <tbody>{read.rows.slice(0, 4).map((row, index) => <tr key={index}>{read.columns.slice(0, 7).map((_, at) => <td key={at}>{String(row[at] ?? "").slice(0, 60)}</td>)}</tr>)}</tbody></table></div>
    </>}
    <div className="site-actions">
      {read && <input className="field" value={name} maxLength={60} placeholder={tr("Nombre: Productos, Entradas…", "Name: Products, Posts…")} aria-label={tr("Nombre", "Name")} onChange={(event) => setName(event.target.value)}/>}
      {read && <button type="button" className="btn btn-primary" disabled={busy} onClick={go}>{tr(`Traer ${read.rows.length} filas`, `Bring ${read.rows.length} rows`)}</button>}
      {onCancel && <button type="button" className="btn" onClick={onCancel}>{tr("Cancelar", "Cancel")}</button>}
    </div>
  </div>;
}

function Cell({ field, value, alt, id, es, save, notify }) {
  const [draft, setDraft] = useState(null);
  const input = useRef(null);
  const tr = (spanish, english) => es ? spanish : english;
  if (field.type === "image") {
    const put = async (file) => { try { await save((await siteApi.keepPicture(id, file, es ? "es" : "en")).src); } catch (error) { notify(error.message); } };
    return <label className="site-cell-picture" title={value ? tr("Cambiar la foto", "Change the picture") : tr("Poner una foto", "Add a picture")}
      onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); if (event.dataTransfer.files[0]) void put(event.dataTransfer.files[0]); }}>
      {value ? <img src={siteApi.picture(id, value)} alt={alt || ""}/> : <Icon size={14} d="M12 5v14M5 12h14"/>}
      <input type="file" accept="image/*" className="sr-only" aria-label={field.label} onChange={(event) => { const file = event.target.files[0]; event.target.value = ""; if (file) void put(file); }}/>
    </label>;
  }
  if (field.type === "yesno") return <input type="checkbox" aria-label={field.label} checked={[true, "true", "si", "sí", "yes", "1", "x"].includes(typeof value === "string" ? value.toLowerCase() : value)} onChange={(event) => save(event.target.checked)}/>;
  const shown = typeof value === "number" && es ? String(value).replace(".", ",") : String(value ?? "");
  const commit = () => { if (draft !== null && draft !== shown) void save(draft); setDraft(null); };
  const keys = (event) => {
    if (event.key === "Escape") { event.stopPropagation(); setDraft(null); input.current.blur(); }
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); const at = input.current.closest("td").cellIndex; const next = input.current.closest("tr").nextElementSibling?.cells[at]?.querySelector("input,textarea"); input.current.blur(); next?.focus(); }
  };
  const shared = { ref: input, value: draft ?? shown, "aria-label": field.label, onFocus: () => setDraft(shown), onChange: (event) => setDraft(event.target.value), onBlur: commit, onKeyDown: keys };
  return field.type === "long" ? <textarea rows={1} {...shared}/> : <input inputMode={["price", "number"].includes(field.type) ? "decimal" : undefined} {...shared}/>;
}

function Column({ field, es, save, remove, only }) {
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState(field.label);
  useEffect(() => setLabel(field.label), [field.label]);
  const tr = (spanish, english) => es ? spanish : english;
  const rename = () => { if (label.trim() && label !== field.label) void save({ ...field, label: label.trim() }); };
  return <th scope="col" data-type={field.type}><button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{field.label}<Icon size={12} d="m6 9 6 6 6-6"/></button>
    {open && <div className="site-menu site-column" onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); setOpen(false); } }}>
      <input className="field" autoFocus value={label} aria-label={tr("Nombre del campo", "Field name")} onChange={(event) => setLabel(event.target.value)} onBlur={rename} onKeyDown={(event) => { if (event.key === "Enter") { rename(); setOpen(false); } }}/>
      <select className="field" value={field.type || "text"} aria-label={tr("Tipo", "Type")} onChange={(event) => { setOpen(false); void save({ ...field, type: event.target.value }); }}>{TYPES.map(([type, spanish, english]) => <option key={type} value={type}>{es ? spanish : english}</option>)}</select>
      {!only && <button type="button" className="site-danger" onClick={() => { setOpen(false); void remove(); }}>{tr("Quitar el campo", "Remove the field")}</button>}
    </div>}</th>;
}

/** The collections of the site as sheets, and what is done with them: a list on a page, and a page for each record. */
export default function ContentBoard({ state, id, revision, es, notify, selection }) {
  const { site, change, open, busy, current } = state;
  const [key, setKey] = useState(site.collections[0]?.key || null);
  const [data, setData] = useState(null);
  const [bringing, setBringing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [find, setFind] = useState("");
  const tr = (spanish, english) => es ? spanish : english;
  const collection = site.collections.find((item) => item.key === key) || null;
  useEffect(() => { if (!collection) setKey(site.collections[0]?.key || null); }, [site]);
  useEffect(() => {
    if (!collection) { setData(null); return undefined; }
    let live = true;
    siteApi.records(id, collection.key, { limit: 2000, q: find, lang: es ? "es" : "en" }).then((found) => { if (live) setData(found); }, (error) => notify(error.message));
    return () => { live = false; };
  }, [id, key, revision, find, Boolean(collection)]);
  const run = (body) => change("content", { collection: key, ...body }, { stay: true });
  const put = (record, field, value) => {
    setData((held) => held && { ...held, records: held.records.map((row) => row.id === record.id ? { ...row, [field.name]: value } : row) });
    return run({ action: "rows", rows: [{ id: record.id, [field.name]: value }] });
  };
  const bring = async (table) => {
    const made = await change("content", { action: "import", ...(bringing === "again" ? { collection: key } : {}), ...table }, { stay: true });
    if (!made) return;
    setBringing(false);
    setKey(made.collection);
    if (bringing === "again") notify(tr(`${made.added} nuevas, ${made.changed} cambiadas, ${made.removed} quitadas`, `${made.added} new, ${made.changed} changed, ${made.removed} removed`));
  };
  const again = async () => {
    const made = await run({ action: "refresh" });
    if (made) notify(tr(`${made.added} nuevas, ${made.changed} cambiadas, ${made.removed} quitadas`, `${made.added} new, ${made.changed} changed, ${made.removed} removed`));
  };
  const card = useMemo(() => selection.find((item) => !item.expired && ["article", "li", "div", "a", "section", "figure"].includes(item.tag) && !item.linked?.record && item.html?.includes("<")), [selection]);
  const place = async (targets) => {
    const made = await change("content", { action: "place", collection: key, page: current?.path || "/", targets: targets || [] });
    if (made) open(made.page);
  };
  const rows = data?.key === key ? data.records : [];
  const fields = data?.key === key ? data.fields : [];
  if (!site.collections.length || bringing === "new") return <div className="site-board site-content" role="region" aria-label={tr("Contenido", "Content")}>
    <div className="site-first"><h2>{tr("Trae una tabla", "Bring a table")}</h2>
      <Bring id={id} es={es} notify={notify} busy={busy} onTable={bring} onCancel={site.collections.length ? () => setBringing(false) : null}/>
      {!site.collections.length && <button type="button" className="btn-link" disabled={busy} onClick={async () => { const made = await change("content", { action: "create", name: tr("Entradas", "Posts") }, { stay: true }); if (made) setKey(made.collection); }}>
        {tr("Empezar con una tabla vacía", "Start with an empty table")}</button>}</div></div>;
  return <div className="site-board site-content" role="region" aria-label={tr("Contenido", "Content")}>
    <div className="site-tabs" role="tablist" aria-label={tr("Colecciones", "Collections")}>
      {site.collections.map((item) => <button key={item.key} type="button" role="tab" aria-selected={item.key === key} onClick={() => { setKey(item.key); setBringing(false); setRemoving(false); }}>{item.name}<small>{item.records}</small></button>)}
      <button type="button" className="site-tab-new" onClick={() => setBringing("new")} aria-label={tr("Traer otra tabla", "Bring another table")}><Icon size={15} d="M12 5v14M5 12h14"/></button>
    </div>
    {collection && <>
      <div className="site-tools">
        <input type="search" className="field" value={find} placeholder={tr("Buscar", "Search")} aria-label={tr("Buscar en la tabla", "Search the table")} onChange={(event) => setFind(event.target.value)}/>
        <button type="button" className="btn btn-sm btn-primary" disabled={busy || !collection.records} onClick={() => place(card ? [card] : null)}
          title={card ? tr("Repite la tarjeta elegida, una por ficha", "Repeats the selected card, one per record") : tr("Una lista de tarjetas al final de la página abierta", "A list of cards at the end of the open page")}>
          {card ? tr("Llenar la tarjeta elegida", "Fill the selected card") : tr(`Poner en ${current?.title || tr("Inicio", "Home")}`, `Put on ${current?.title || "Home"}`)}</button>
        <label className="site-check"><input type="checkbox" checked={Boolean(collection.detail)} disabled={busy || !collection.records} onChange={(event) => run({ action: "detail", on: event.target.checked })}/>{tr("Una página por ficha", "A page for each record")}</label>
        {collection.detail && collection.records > 0 && <button type="button" className="btn btn-sm" onClick={() => open(`/${collection.detail.folder}/${(rows[0] || {}).id || ""}`)}>{tr("Ver la página", "See the page")}</button>}
        <span className="canvas-bar-gap"/>
        {collection.source && <button type="button" className="btn btn-sm" disabled={busy} onClick={again} title={collection.source.title}>{tr("Actualizar", "Refresh")}</button>}
        <button type="button" className="btn btn-sm" onClick={() => setBringing("again")}>{tr("Traer otra vez", "Bring again")}</button>
        {removing ? <><span className="site-ask-line">{tr("Se van la tabla y sus páginas.", "The table and its pages go away.")}</span>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => { setRemoving(false); void run({ action: "delete" }); }}>{tr("Borrar", "Delete")}</button>
          <button type="button" className="btn btn-sm" onClick={() => setRemoving(false)}>{tr("Cancelar", "Cancel")}</button></>
          : <button type="button" className="btn btn-sm" onClick={() => setRemoving(true)}>{tr("Borrar", "Delete")}</button>}
      </div>
      {bringing === "again" && <Bring id={id} es={es} notify={notify} busy={busy} onTable={bring} onCancel={() => setBringing(false)}/>}
      {collection.pages.length > 0 && <p className="site-where">{tr("Sale en", "Shown on")} {collection.pages.map((path, index) => <React.Fragment key={path}>{index > 0 && ", "}<button type="button" className="btn-link" onClick={() => open(path)}>{site.pages.find((page) => page.path === path)?.title || path}</button></React.Fragment>)}</p>}
      <div className="site-table"><table>
        <thead><tr><th className="site-index" aria-label={tr("Fila", "Row")}/>{fields.map((field, index) => <Column key={field.name} field={field} es={es} only={fields.length === 1}
          save={(next) => run({ action: "fields", fields: fields.map((item, at) => at === index ? next : item) })} remove={() => run({ action: "fields", fields: fields.filter((_, at) => at !== index) })}/>)}
          <th className="site-add-field"><button type="button" aria-label={tr("Añadir un campo", "Add a field")} title={tr("Añadir un campo", "Add a field")}
            onClick={() => run({ action: "fields", fields: [...fields, { label: tr(`Campo ${fields.length + 1}`, `Field ${fields.length + 1}`), type: "text" }] })}><Icon size={14} d="M12 5v14M5 12h14"/></button></th></tr></thead>
        <tbody>{rows.map((record, index) => <tr key={record.id}><td className="site-index"><span>{index + 1}</span>
          <button type="button" aria-label={`${tr("Quitar", "Remove")} ${record[data.title] || record.id}`} onClick={() => run({ action: "rows", remove: [record.id] })}><Icon size={13} d="M6 6l12 12M18 6L6 18"/></button></td>
          {fields.map((field) => <td key={field.name} data-type={field.type}><Cell field={field} value={record[field.name]} alt={record[field.name + "_alt"]} id={id} es={es} notify={notify} save={(value) => put(record, field, value)}/></td>)}<td/></tr>)}</tbody>
      </table>
      <button type="button" className="site-add-row" disabled={busy} onClick={() => run({ action: "rows", rows: [{ [data?.title || fields[0]?.name]: tr("Ficha nueva", "New record") }] })}><Icon size={14} d="M12 5v14M5 12h14"/>{tr("Añadir fila", "Add row")}</button></div>
    </>}
  </div>;
}
