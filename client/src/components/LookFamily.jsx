import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { clock } from "../format.js";
import { useCopilotRefresh } from "../copilot-hooks.js";
import "./look.css";

/** Every application of the family with its last look check, and the faults several of them share. */
export default function LookFamily({ lang, notify }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [state, setState] = useState(null);
  const [view, setView] = useState("list");
  const [scheme, setScheme] = useState("dark");
  const [sections, setSections] = useState(false);
  const [only, setOnly] = useState(null);
  const timer = useRef(0);

  const load = async () => {
    clearTimeout(timer.current);
    try {
      const next = await api.lookFamily({ lang });
      setState(next);
      if (next.running) timer.current = setTimeout(load, 1500);
    } catch (e) { notify(e.message); }
  };
  useEffect(() => { load(); return () => clearTimeout(timer.current); }, [lang]);
  useCopilotRefresh(load);

  const start = async (apps) => {
    try { setState(await api.lookFamilyStart({ apps, sections: sections ? 8 : 0, schemes: scheme === "both" ? ["dark", "light"] : [scheme], lang })); timer.current = setTimeout(load, 1500); }
    catch (e) { notify(e.message); }
  };
  const stop = async () => { try { setState(await api.lookFamilyStop({ lang })); timer.current = setTimeout(load, 800); } catch (e) { notify(e.message); } };

  const rows = (state?.apps || []).filter((a) => !only || only.apps.includes(a.id));
  const name = (id) => state.apps.find((a) => a.id === id)?.name || id;
  const change = (a) => (a.before && a.score !== a.before.score ? <small className="look-change" data-better={a.score < a.before.score || undefined}>{L("antes", "before")} {a.before.score}</small> : null);
  const worst = (a) => { const all = (a.looks || []).filter((r) => r.id && r.title); return all.length ? all.reduce((x, y) => (y.score > x.score ? y : x)) : null; };
  const open = (id) => { window.location.hash = `#/critique/look-${id}`; };

  return <div className="columns is-fill has-side">
    <div className="column-main look-main">
      <form className="house-tools" onSubmit={(e) => { e.preventDefault(); state?.running ? stop() : start(); }}>
        <div className="h-seg" role="group" aria-label={L("Vista", "View")}><button type="button" aria-pressed={view === "list"} onClick={() => setView("list")}>{L("Lista", "List")}</button><button type="button" aria-pressed={view === "wall"} onClick={() => setView("wall")}>{L("Pantallas", "Screens")}</button></div>
        <select className="h-sel" style={{ width: 118 }} aria-label={L("Tema", "Scheme")} value={scheme} onChange={(e) => setScheme(e.target.value)}><option value="dark">{L("Oscuro", "Dark")}</option><option value="light">{L("Claro", "Light")}</option><option value="both">{L("Los dos", "Both")}</option></select>
        <label className="flex items-center gap-2"><input type="checkbox" className="h-cas" checked={sections} onChange={(e) => setSections(e.target.checked)} />{L("Con sus secciones", "With their sections")}</label>
        <button className={state?.running ? "h-btn" : "h-btn h-btn-1"} disabled={!state || (!state.running && !state.apps.some((a) => a.open))}>{state?.running ? L("Parar", "Stop") : L("Revisar todas", "Check them all")}</button>
        {state?.running && <span className="help" role="status">{state.current}, {state.done} {L("de", "of")} {state.total}</span>}
        {only && <button type="button" className="h-btn h-btn-0" onClick={() => setOnly(null)}>{L("Ver todas", "Show all")}</button>}
      </form>
      {state && !state.hub && <div className="h-aviso" role="status"><span className="h-crece">{L("El Hub no contesta", "The Hub does not answer")}</span><button type="button" className="h-btn h-btn-0 h-btn-s" onClick={load}>{L("Reintentar", "Retry")}</button></div>}
      {state?.error && <p className="help">{state.error}</p>}
      {state?.hub && !state.apps.length && <div className="h-vacio"><b>{L("Ninguna aplicación en el Hub", "No applications in the Hub")}</b></div>}
      {view === "list" && rows.length > 0 && <table className="h-tabla look-family"><thead><tr><th>{L("Aplicación", "Application")}</th><th className="num">{L("Señales", "Signs")}</th><th className="num">{L("Fallos", "Faults")}</th><th>{L("Peor sección", "Worst section")}</th><th>{L("Revisada", "Checked")}</th><th /></tr></thead>
        <tbody>{rows.map((a) => { const first = a.looks?.find((r) => r.id), bad = worst(a); return <tr key={a.id}>
          <td><button type="button" className="look-app" disabled={!first} onClick={() => open(first.id)}>{a.shot ? <img src={a.shot} alt="" loading="lazy" /> : <i />}<span>{a.name}</span></button></td>
          <td className="num">{a.score ?? ""} {change(a)}</td><td className="num">{a.faults ?? ""}</td>
          <td>{bad?.score > 0 && <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => open(bad.id)}>{bad.title} {bad.score}</button>}</td>
          <td title={a.error || undefined}>{a.error ? L("No se pudo abrir", "Could not open") : a.created_ts ? clock(a.created_ts, lang) : ""}</td>
          <td className="num">{(a.open || state.hub) && <button type="button" className={a.open ? "h-btn h-btn-s" : "h-btn h-btn-0 h-btn-s"} disabled={state.running} onClick={() => start([a.id])}>{a.open ? L("Revisar", "Check") : L("Abrir y revisar", "Open and check")}</button>}</td></tr>; })}</tbody></table>}
      {view === "wall" && <div className="look-wall">{rows.filter((a) => a.shot).map((a) => <button key={a.id} type="button" onClick={() => open(a.looks.find((r) => r.id).id)}><img src={a.shot} alt="" loading="lazy" /><span><b>{a.name}</b><small>{a.score}</small></span></button>)}
        {!rows.some((a) => a.shot) && <div className="h-vacio"><b>{L("Ninguna pantalla revisada", "No screens checked yet")}</b></div>}</div>}
    </div>
    <aside className="column-side" aria-label={L("Se repiten", "Shared faults")}>
      <h2 className="section-title">{L("Se repiten", "Shared faults")}</h2>
      {state?.repeated.map((f) => { const on = only && only.rule === f.rule && only.sel === f.sel; return <section key={f.rule + f.sel} className="look-fault" data-level={f.level} aria-current={on || undefined}>
        <button type="button" aria-pressed={Boolean(on)} onClick={() => setOnly(on ? null : f)}><i>{f.apps.length}</i><b>{f.title}</b><small>{f.count}</small></button>
        <p><code>{f.sel}</code>{f.measured && <small> {f.measured}</small>}</p>
        {on && <p>{f.fix}<br /><small>{f.apps.map(name).join(", ")}</small></p>}</section>; })}
      {state && !state.repeated.length && <p className="help">{L("Ningún fallo en más de una aplicación", "No fault in more than one application")}</p>}
    </aside>
  </div>;
}
