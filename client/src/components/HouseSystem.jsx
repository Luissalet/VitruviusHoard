import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import "./house.css";

const VIEWS = [["list", "Lista", "List"], ["editor", "Editor", "Editor"], ["board", "Tablero", "Board"], ["viewer", "Visor", "Viewer"], ["pieces", "Piezas", "Pieces"], ["values", "Valores", "Values"]];

function Swatches({ rows }) {
  return <div className="house-swatches">{rows.map((row) => <div key={row.name}>
    <span data-look="data" style={{ background: `linear-gradient(90deg, ${row.dark} 50%, ${row.light} 50%)` }} />
    <b>{row.use}</b><code>{row.name}</code><small>{row.dark}</small><small>{row.light}</small>
  </div>)}</div>;
}

/** The screen at the size it is made for, drawn smaller when the column is narrower. On a phone it is the phone's own layout. */
function Sample({ title, src }) {
  const box = useRef(null);
  const [fit, setFit] = useState({ scale: 1, height: 600 });
  useEffect(() => {
    const read = () => { const { width, height } = box.current.getBoundingClientRect(); setFit({ scale: width < 600 ? 1 : Math.min(1, width / 1180), height }); };
    const watch = new ResizeObserver(read); watch.observe(box.current); return () => watch.disconnect();
  }, []);
  return <div ref={box} className="house-sample"><iframe title={title} src={src} style={{ width: `${100 / fit.scale}%`, height: fit.height / fit.scale, transform: fit.scale === 1 ? "none" : `scale(${fit.scale})` }} /></div>;
}

/** The family's own look: seen working in whole screens, piece by piece and value by value; put on a new application or an existing one. */
export default function HouseSystem({ lang, notify }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [system, setSystem] = useState(null);
  const [view, setView] = useState("list");
  const [scheme, setScheme] = useState("dark");
  const [app, setApp] = useState("");
  const [name, setName] = useState("");
  const [projects, setProjects] = useState([]);
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState("");
  useEffect(() => { api.house(lang).then(setSystem).catch((e) => notify(e.message)); }, [lang]);
  useEffect(() => { api.appProjects().then((r) => setProjects(r.projects)).catch(() => {}); }, []);
  const tones = useMemo(() => Object.keys(system?.tones || {}).sort(), [system]);
  const isScreen = ["list", "editor", "board", "viewer"].includes(view);

  const create = async (event) => {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy("create");
    try {
      const made = await api.houseCreate({ name: name.trim(), screen: isScreen ? view : "list", lang, scheme, app });
      window.location.hash = "#/canvas/" + made.id;
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const wear = async () => {
    setBusy("wear");
    try {
      const done = await api.houseApply({ project_id: target, app, scheme, lang, mode: "propose" });
      if (done.proposal) window.location.hash = "#/canvas/" + target;
      else notify(L("Esa aplicación ya lo lleva", "That application already wears it"));
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const copy = async (piece) => {
    try { await navigator.clipboard.writeText(piece.html); notify(L(`Copiado: ${piece.name}`, `Copied: ${piece.name}`)); }
    catch { notify(L("No se pudo copiar", "Could not copy")); }
  };
  if (!system) return null;

  return <>
    <div className="column-main house-main">
      <div className="house-tools">
        <div className="h-seg" role="group" aria-label={L("Qué se ve", "What is shown")}>
          {VIEWS.map(([id, a, b]) => <button key={id} type="button" aria-pressed={view === id} onClick={() => setView(id)}>{L(a, b)}</button>)}
        </div>
        <span className="h-crece" />
        {isScreen && <div className="h-seg" role="group" aria-label={L("Tema", "Theme")}>
          <button type="button" aria-pressed={scheme === "dark"} onClick={() => setScheme("dark")}>{L("Oscuro", "Dark")}</button>
          <button type="button" aria-pressed={scheme === "light"} onClick={() => setScheme("light")}>{L("Claro", "Light")}</button>
        </div>}
      </div>
      {isScreen && <Sample key={view} title={L("Muestra", "Sample")} src={api.houseSheetUrl(view, lang, scheme, app)} />}
      {view === "pieces" && <div className="house-pieces">{system.pieces.map((piece) => <section key={piece.id}>
        <header><h3>{piece.name}</h3><button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => copy(piece)}>{L("Copiar HTML", "Copy HTML")}</button></header>
        <div data-look="content" dangerouslySetInnerHTML={{ __html: piece.html }} />
      </section>)}</div>}
      {view === "values" && <div className="house-values">
        <h3>{L("Superficies, en oscuro y en claro", "Surfaces, dark and light")}</h3><Swatches rows={system.surfaces} />
        <h3>{L("Tinta", "Ink")}</h3><Swatches rows={system.ink} />
        <h3>{L("Señales", "Signals")}</h3><Swatches rows={system.signals} />
        <h3>{L("Letra", "Type")}</h3>
        <div className="house-type" data-look="content">{system.type.scale.map((row) => <div key={row.name}><code>{row.name}</code><span style={{ fontSize: row.size }}>{row.use}</span><small>{row.size}</small></div>)}
          <div><code>--hoard-serif</code><span style={{ font: "400 15.5px/26px var(--hoard-serif)" }}>{L("Literata, solo para leer textos", "Literata, only for reading texts")}</span><small>15.5/26</small></div></div>
        <h3>{L("Radios", "Radii")}</h3>
        <div className="house-radii">{system.radius.map((row) => <div key={row.name}><i style={{ borderRadius: row.size }} /><b>{row.size}</b><small>{row.use}</small></div>)}</div>
        <h3>{L("Tono de cada app, solo en su marca", "Each app's tone, only on its mark")}</h3>
        <div className="house-tones" data-look="data">{tones.map((id) => <button key={id} type="button" className="h-fila" aria-pressed={app === id} onClick={() => setApp(app === id ? "" : id)}><i className="h-canal" style={{ "--hoard-tono": system.tones[id] }} /><span className="h-crece">{id}</span></button>)}</div>
      </div>}
    </div>
    <aside className="column-side" aria-label={L("Usar el sistema", "Use the system")}>
      <form className="grid gap-2" onSubmit={create}>
        <h3 className="section-title">{L("Aplicación nueva", "New application")}</h3>
        <label className="h-dato"><span>{L("Nombre", "Name")}</span><input className="h-campo" value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="h-dato"><span>{L("Pantalla", "Screen")}</span><select className="h-sel" value={isScreen ? view : "list"} onChange={(e) => setView(e.target.value)}>{system.screens.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label className="h-dato"><span>{L("Tono", "Tone")}</span><select className="h-sel" value={app} onChange={(e) => setApp(e.target.value)}><option value="">{L("Ninguno", "None")}</option>{tones.map((id) => <option key={id} value={id}>{id}</option>)}</select></label>
        <button className="h-btn h-btn-1 justify-self-start mt-1" disabled={!name.trim() || !!busy}>{busy === "create" ? L("Creando…", "Creating…") : L("Crear y abrir en el lienzo", "Create and open in the canvas")}</button>
      </form>
      {projects.length > 0 && <div className="grid gap-2 mt-6">
        <h3 className="section-title">{L("Aplicación que ya existe", "Existing application")}</h3>
        <div className="flex gap-2"><select className="h-sel" aria-label={L("Aplicación", "Application")} value={target} onChange={(e) => setTarget(e.target.value)}><option value="">{L("Elegir", "Choose")}</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <button type="button" className="h-btn" disabled={!target || !!busy} onClick={wear}>{busy === "wear" ? L("Vistiendo…", "Dressing…") : L("Proponer en el lienzo", "Propose on the canvas")}</button></div>
      </div>}
      <h3 className="section-title mt-6">{L("Reglas", "Rules")}</h3>
      <ol className="house-rules">{system.rules.map((rule) => <li key={rule}>{rule}</li>)}</ol>
      <div className="flex gap-2 mt-4"><a className="h-btn" href="/design/api/house/theme.css?inside=1">{L("Descargar CSS", "Download CSS")}</a><a className="h-btn" href="#/critique">{L("Revisar una pantalla", "Check a screen")}</a></div>
    </aside>
  </>;
}
