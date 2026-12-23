import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { Tabs } from "./ui.jsx";

const VIEWS = [["list", "Lista", "List"], ["editor", "Editor", "Editor"], ["board", "Tablero", "Board"], ["viewer", "Visor", "Viewer"], ["pieces", "Piezas", "Pieces"], ["values", "Valores", "Values"]];

/** The family's own look: seen in whole screens, piece by piece and value by value; put on a new or an existing application. */
export default function HouseStyle({ lang, notify }) {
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
  const isScreen = ["list", "editor", "board", "viewer"].includes(view);
  if (!system) return <p className="help">{L("Cargando…", "Loading…")}</p>;
  const tones = Object.keys(system.tones || {}).sort();
  const create = async (event) => {
    event.preventDefault();
    setBusy("create");
    try {
      const made = await api.houseCreate({ name: name.trim(), screen: isScreen ? view : "list", lang, scheme, app });
      window.location.hash = "#/projects/" + made.id;
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const wear = async (mode) => {
    setBusy(mode);
    try {
      const done = await api.houseApply({ project_id: target, app, scheme, lang, mode });
      if (done.proposal || done.changed) window.location.hash = "#/projects/" + target;
      else notify(L("Esa aplicación ya lo lleva.", "That application already wears it."));
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const copy = async (piece) => {
    try { await navigator.clipboard.writeText(piece.html); notify(L(`Copiado: ${piece.name}`, `Copied: ${piece.name}`)); }
    catch { notify(L("No se pudo copiar", "Could not copy")); }
  };
  return <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]" data-testid="house-style">
    <div className="flex flex-col gap-3 min-w-0">
      <div className="overflow-x-auto min-w-0"><Tabs active={view} onChange={setView} tabs={VIEWS.map(([key, a, b]) => ({ key, label: L(a, b) }))} /></div>
      {isScreen && <>
        <div className="flex gap-1">{[["dark", "Oscuro", "Dark"], ["light", "Claro", "Light"]].map(([id, a, b]) =>
          <button key={id} type="button" className={`btn btn-sm ${scheme === id ? "btn-active" : ""}`} aria-pressed={scheme === id} onClick={() => setScheme(id)}>{L(a, b)}</button>)}</div>
        <iframe key={view + scheme + app} title={L("Muestra", "Sample")} src={api.houseSheetUrl(view, lang, scheme, app)} className="w-full rounded-md border" style={{ borderColor: "var(--line)", height: 560 }} />
      </>}
      {view === "pieces" && system.pieces.map((piece) => <div key={piece.id} className="card min-w-0">
        <div className="flex justify-between gap-2"><b>{piece.name}</b><button type="button" className="btn btn-sm" onClick={() => copy(piece)}>{L("Copiar HTML", "Copy HTML")}</button></div>
        <img src={`/design/api/house/pieces/${piece.id}.svg?scheme=${scheme}`} alt="" className="mt-2" style={{ maxWidth: "100%" }} />
      </div>)}
      {view === "values" && <div className="panel min-w-0 flex flex-col gap-3">
        {[[L("Superficies", "Surfaces"), system.surfaces], [L("Tinta", "Ink"), system.ink], [L("Señales", "Signals"), system.signals]].map(([title, rows]) => <div key={title}>
          <h3 className="font-semibold mb-2">{title}</h3>
          {rows.map((row) => <div key={row.name} className="flex gap-2 items-center flex-wrap mb-1">
            <span className="swatch" style={{ width: 40, height: 22, background: `linear-gradient(90deg, ${row.dark} 50%, ${row.light} 50%)` }} />
            <span>{row.use}</span><span className="mono help">{row.name} {row.dark} {row.light}</span></div>)}
        </div>)}
        <div><h3 className="font-semibold mb-2">{L("Letra", "Type")}</h3>{system.type.scale.map((row) => <div key={row.name} className="help"><span className="mono">{row.name}</span> · {row.use} · {row.size}</div>)}</div>
        <div><h3 className="font-semibold mb-2">{L("Radios", "Radii")}</h3>{system.radius.map((row) => <div key={row.name} className="help"><span className="mono">{row.name}</span> · {row.use} · {row.size}</div>)}</div>
      </div>}
    </div>
    <div className="flex flex-col gap-6 min-w-0">
      <form className="panel flex flex-col gap-2" onSubmit={create}>
        <h2 className="text-[14px] font-semibold">{L("Aplicación nueva", "New application")}</h2>
        <label className="label">{L("Nombre", "Name")}<input className="field" value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="label">{L("Pantalla", "Screen")}<select className="field" value={isScreen ? view : "list"} onChange={(e) => setView(e.target.value)}>{system.screens.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label className="label">{L("Tono", "Tone")}<select className="field" value={app} onChange={(e) => setApp(e.target.value)}><option value="">{L("Ninguno", "None")}</option>{tones.map((id) => <option key={id} value={id}>{id}</option>)}</select></label>
        <button type="submit" className="btn btn-primary self-start" disabled={!name.trim() || !!busy}>{busy === "create" ? L("Creando…", "Creating…") : L("Crear", "Create")}</button>
      </form>
      <div className="panel flex flex-col gap-2">
        <h2 className="text-[14px] font-semibold">{L("Aplicar a un proyecto", "Apply to a project")}</h2>
        <select className="field" aria-label={L("Proyecto", "Project")} value={target} onChange={(e) => setTarget(e.target.value)}><option value="">{L("Elegir proyecto", "Choose a project")}</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
        <div className="flex gap-2 flex-wrap">
          <button type="button" className="btn btn-primary" disabled={!target || !!busy} onClick={() => wear("propose")}>{L("Proponer (espera tu sí)", "Propose (waits for your yes)")}</button>
          <button type="button" className="btn" disabled={!target || !!busy} onClick={() => wear("apply")}>{L("Aplicar ya", "Apply now")}</button>
        </div>
      </div>
      <div className="panel">
        <h2 className="text-[14px] font-semibold mb-2">{L("Reglas", "Rules")}</h2>
        <ol className="list-decimal pl-5 text-[13px] flex flex-col gap-1">{system.rules.map((rule) => <li key={rule}>{rule}</li>)}</ol>
        <a className="btn mt-3" href="/design/api/house/theme.css?inside=1">{L("Descargar CSS", "Download CSS")}</a>
      </div>
    </div>
  </div>;
}
