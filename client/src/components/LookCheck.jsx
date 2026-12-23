import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { clock } from "../format.js";

const KINDS = [["project", "Aplicación", "Application"], ["url", "Dirección", "Address"], ["html", "HTML", "HTML"]];
const css = (fix) => [...(fix.media || [])].reverse().reduce((text, media) => `${media} { ${text} }`, `${fix.selector || fix.sel} { ${Object.entries(fix.set || {}).map(([k, v]) => `${k}: ${v}`).join("; ")} }`);

/** The look of a page measured: a score, the faults with their places on the capture and the fixes. */
export function LookCheck({ lang, notify, lookId }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [kind, setKind] = useState("project");
  const [project, setProject] = useState("");
  const [url, setUrl] = useState("");
  const [html, setHtml] = useState("");
  const [page, setPage] = useState("/");
  const [scheme, setScheme] = useState("dark");
  const [profile, setProfile] = useState("");
  const [press, setPress] = useState(false);
  const [projects, setProjects] = useState([]);
  const [rows, setRows] = useState([]);
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState("");
  const [screen, setScreen] = useState(0);
  const [rule, setRule] = useState("");
  const target = { project: project && { project_id: project, page }, url: url.trim() && { url: url.trim() }, html: html.trim() && { html } }[kind];
  const loadRows = () => api.looks({ limit: 40 }).then((r) => setRows(r.looks)).catch((e) => notify(e.message));
  useEffect(() => { loadRows(); api.appProjects().then((r) => setProjects(r.projects)).catch(() => {}); }, []);
  const shownId = useRef("");
  useEffect(() => {
    if (!lookId) return;
    shownId.current = lookId;
    api.lookGet(lookId, lang).then((found) => { if (shownId.current === lookId) { setReport(found); setScreen(0); setRule(""); } }).catch((e) => notify(e.message));
  }, [lookId, lang]);

  const check = async (body) => {
    setBusy("run");
    try {
      const made = await api.look({ ...body, lang });
      await loadRows();
      setReport(made); setScreen(0); setRule("");
      window.location.hash = `#/critique/look-${made.id}`;
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const owner = report && projects.find((p) => p.name === report.title);
  const again = report && (owner ? { project_id: owner.id } : /^https?:/.test(report.source || "") ? { url: report.source } : null);
  const mend = async () => {
    setBusy("mend");
    try {
      const made = await api.lookFix({ id: owner.id, look_id: report.id, lang });
      if (made.proposal) window.location.hash = `#/projects/${owner.id}`;
      else notify(L("Nada que se arregle con una regla", "Nothing a rule can fix"));
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(report.fixes.filter((f) => f.set && Object.keys(f.set).length).map(css).join("\n")); notify(L("CSS copiado", "CSS copied")); }
    catch { notify(L("No se pudo copiar", "Could not copy")); }
  };
  const shown = report?.screens?.[screen];
  const fixes = report?.fixes || [];

  return <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]" data-testid="look-check">
    <div className="flex flex-col gap-3 min-w-0">
      <form className="panel flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); if (target) void check({ ...target, schemes: scheme === "both" ? ["dark", "light"] : [scheme], press, profile: profile || undefined }); }}>
        <div className="flex gap-1 flex-wrap" role="group" aria-label={L("Qué se revisa", "What to check")}>{KINDS.map(([id, a, b]) =>
          <button key={id} type="button" className={`btn btn-sm ${kind === id ? "btn-active" : ""}`} aria-pressed={kind === id} onClick={() => setKind(id)}>{L(a, b)}</button>)}</div>
        {kind === "project" && <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_120px]">
          <select className="field" aria-label={L("Aplicación", "Application")} value={project} onChange={(e) => setProject(e.target.value)}><option value="">{L("Elegir aplicación", "Choose an application")}</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <input className="field" value={page} aria-label={L("Página", "Page")} onChange={(e) => setPage(e.target.value)} /></div>}
        {kind === "url" && <input className="field" type="url" placeholder="http://127.0.0.1:5191/design/" aria-label={L("Dirección", "Address")} value={url} onChange={(e) => setUrl(e.target.value)} />}
        {kind === "html" && <textarea className="field" rows={6} spellCheck="false" aria-label="HTML" value={html} onChange={(e) => setHtml(e.target.value)} />}
        <div className="flex gap-2 flex-wrap items-center">
          <select className="field" style={{ width: "auto" }} aria-label={L("Tema", "Scheme")} value={scheme} onChange={(e) => setScheme(e.target.value)}><option value="dark">{L("Oscuro", "Dark")}</option><option value="light">{L("Claro", "Light")}</option><option value="both">{L("Los dos", "Both")}</option></select>
          <select className="field" style={{ width: "auto" }} aria-label={L("Medida", "Yardstick")} value={profile} onChange={(e) => setProfile(e.target.value)}><option value="">{L("Medida automática", "Automatic")}</option><option value="hoard">{L("Tema Hoard", "Hoard theme")}</option><option value="app">{L("Aplicación", "Application")}</option><option value="page">{L("Página web", "Web page")}</option></select>
          <label className="help flex items-center gap-1"><input type="checkbox" checked={press} onChange={(e) => setPress(e.target.checked)} />{L("Pulsar botones", "Press buttons")}</label>
          <button type="submit" className="btn btn-primary" disabled={!target || !!busy}>{busy === "run" ? L("Midiendo…", "Measuring…") : L("Revisar aspecto", "Check the look")}</button>
        </div>
      </form>
      {report && report.screens?.length > 1 && <div className="flex gap-1 flex-wrap" role="group" aria-label={L("Pantalla", "Screen")}>{report.screens.map((s, i) =>
        <button key={i} type="button" className={`btn btn-sm ${i === screen ? "btn-active" : ""}`} aria-pressed={i === screen} onClick={() => setScreen(i)}>{s.width}{s.scheme ? ` ${es ? { dark: "oscuro", light: "claro" }[s.scheme] : s.scheme}` : ""}</button>)}</div>}
      {shown?.files?.shot && <Marked key={report.id + screen} screen={shown} findings={report.findings} current={rule} onPick={setRule} es={es} />}
      {rows.filter((r) => !r.family).length > 0 && <div className="panel">
        <h3 className="font-semibold mb-2">{L("Revisiones anteriores", "Earlier checks")}</h3>
        <div className="flex flex-col gap-1">{rows.filter((r) => !r.family).map((r) => <a key={r.id} className={`btn block whitespace-normal text-left break-all ${r.id === report?.id ? "btn-active" : ""}`} href={`#/critique/look-${r.id}`} title={r.source}>
          {(r.title || r.source || "").replace(/^https?:\/\//, "")} · {r.score} · {clock(r.created_ts, lang)}</a>)}</div>
      </div>}
    </div>
    <div className="flex flex-col gap-3 min-w-0">
      {!report ? <p className="help">{L("Elige qué revisar.", "Choose what to check.")}</p> : <>
        <div className="panel flex items-center gap-3 flex-wrap">
          <b style={{ fontSize: 28 }} data-testid="look-score">{report.score}</b>
          <div className="min-w-0 flex-1"><div>{report.verdict_text}</div><span className="help">{L(`Fallos: ${report.faults} · por revisar: ${report.checks}`, `Faults: ${report.faults} · to check: ${report.checks}`)}</span></div>
          {again && <button type="button" className="btn btn-sm" disabled={!!busy} onClick={() => check(again)}>{L("Volver a medir", "Measure again")}</button>}
        </div>
        {report.findings.map((f, i) => <div key={f.rule} className="card min-w-0">
          <button type="button" className="btn-link text-left break-words" aria-expanded={rule === f.rule} onClick={() => setRule(rule === f.rule ? "" : f.rule)}>{i + 1}. {f.title}{f.count > 1 ? ` (${f.count})` : ""}</button>
          <span className={`chip ml-2 ${f.level === "fail" || f.level === "error" ? "chip-danger" : "chip-amber"}`}>{f.level === "fail" || f.level === "error" ? L("fallo", "fail") : L("por revisar", "to check")}</span>
          {(rule === f.rule || i < 3) && <p className="help break-words">{f.fix}</p>}
          {rule === f.rule && <ul className="mono break-words">{f.sites.slice(0, 12).map((s, k) => <li key={k}>{s.sel} {s.text} {s.measured}</li>)}</ul>}
        </div>)}
        {!report.findings.length && <p className="help">{L("Ningún fallo.", "No faults.")}</p>}
        {fixes.length > 0 && <div className="panel min-w-0">
          <h3 className="font-semibold mb-2">{L("Arreglos", "Fixes")} · {fixes.length}</h3>
          <div className="flex gap-2 flex-wrap mb-2">
            {owner && <button type="button" className="btn btn-primary" disabled={!!busy} onClick={mend}>{busy === "mend" ? L("Preparando…", "Preparing…") : L("Proponer en el proyecto", "Propose on the project")}</button>}
            <button type="button" className="btn" onClick={copy}>{L("Copiar CSS", "Copy CSS")}</button>
          </div>
          {fixes.map((f) => <div key={f.n} className="border-t pt-2 mt-2 text-[12px] break-words" style={{ borderColor: "var(--line)" }}>
            <span className="help">{f.why?.map((w) => w.title).join(", ")}</span>
            <div className="mono">{f.kind === "text" ? <><del>{f.text}</del> → {f.new}</> : f.kind === "remove" ? <del>{f.text}</del> : <>{[...(f.media || []), f.selector || f.sel].join(" ")} {"{ "}{Object.entries(f.set || {}).map(([k, v]) => `${k}: ${v}`).join("; ")}{" }"}</>}</div>
          </div>)}
        </div>}
      </>}
    </div>
  </div>;
}

/** The capture, with a frame on every place of the fault being read. */
function Marked({ screen, findings, current, onPick, es }) {
  const [size, setSize] = useState([screen.width, screen.height]);
  const order = (rule) => findings.findIndex((f) => f.rule === rule) + 1;
  const chosen = findings.find((f) => f.rule === current);
  const places = (chosen ? [chosen] : findings).flatMap((f) => f.sites.filter((s) => s.box && s.screen.includes(String(screen.width)) && (!screen.scheme || s.screen.includes(es ? { dark: "oscuro", light: "claro" }[screen.scheme] : screen.scheme)))
    .slice(0, chosen ? 40 : 3).map((s, i) => ({ ...s, rule: f.rule, key: f.rule + i })));
  return <div className="panel" style={{ padding: 8 }}>
    <div style={{ position: "relative", maxWidth: screen.width < 600 ? 390 : "100%", maxHeight: 640, overflow: "auto" }}>
      <div style={{ position: "relative" }}>
        <img src={screen.files.shot.url} alt="" style={{ width: "100%", display: "block" }} onLoad={(e) => setSize([e.target.naturalWidth, e.target.naturalHeight])} />
        {places.map((s) => <button key={s.key} type="button" aria-label={`${order(s.rule)} ${s.text || s.sel}`} title={s.measured} onClick={() => onPick(s.rule)}
          style={{ position: "absolute", left: `${s.box[0] / size[0] * 100}%`, top: `${s.box[1] / size[1] * 100}%`, width: `${s.box[2] / size[0] * 100}%`, height: `${s.box[3] / size[1] * 100}%`, border: "2px solid var(--danger)", background: "transparent", cursor: "pointer" }}>
          <span className="chip chip-danger" style={{ position: "absolute", top: 0, left: 0 }}>{order(s.rule)}</span></button>)}
      </div>
    </div>
  </div>;
}

/** Every app of the family with its last look check, and the faults several of them share. */
export function LookFamily({ lang, notify }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [state, setState] = useState(null);
  const [scheme, setScheme] = useState("dark");
  const [sections, setSections] = useState(false);
  const timer = useRef(0);
  const load = async () => {
    clearTimeout(timer.current);
    try { const next = await api.lookFamily({ lang }); setState(next); if (next.running) timer.current = setTimeout(load, 1500); }
    catch (e) { notify(e.message); }
  };
  useEffect(() => { load(); return () => clearTimeout(timer.current); }, [lang]);
  const start = async (apps) => {
    try { setState(await api.lookFamilyStart({ apps, sections: sections ? 8 : 0, schemes: scheme === "both" ? ["dark", "light"] : [scheme], lang })); timer.current = setTimeout(load, 1500); }
    catch (e) { notify(e.message); }
  };
  const stop = async () => { try { setState(await api.lookFamilyStop({ lang })); timer.current = setTimeout(load, 800); } catch (e) { notify(e.message); } };
  if (!state) return <p className="help">{L("Cargando…", "Loading…")}</p>;
  const worst = (a) => (a.looks || []).filter((r) => r.id && r.title).reduce((x, y) => (!x || y.score > x.score ? y : x), null);
  return <div className="flex flex-col gap-3 min-w-0" data-testid="look-family">
    <div className="flex gap-2 flex-wrap items-center">
      <select className="field" style={{ width: "auto" }} aria-label={L("Tema", "Scheme")} value={scheme} onChange={(e) => setScheme(e.target.value)}><option value="dark">{L("Oscuro", "Dark")}</option><option value="light">{L("Claro", "Light")}</option><option value="both">{L("Los dos", "Both")}</option></select>
      <label className="help flex items-center gap-1"><input type="checkbox" checked={sections} onChange={(e) => setSections(e.target.checked)} />{L("Con sus secciones", "With their sections")}</label>
      <button type="button" className={`btn ${state.running ? "" : "btn-primary"}`} disabled={!state.running && !state.apps.some((a) => a.open)} onClick={() => (state.running ? stop() : start())}>{state.running ? L("Parar", "Stop") : L("Revisar todas", "Check them all")}</button>
      {state.running && <span className="help" role="status">{state.current}, {state.done}/{state.total}</span>}
    </div>
    {!state.hub && <p className="help" role="status">{L("El Hub no contesta.", "The Hub does not answer.")} <button type="button" className="btn-link" onClick={load}>{L("Reintentar", "Retry")}</button></p>}
    {state.error && <p className="help">{state.error}</p>}
    {state.hub && !state.apps.length && <p className="help">{L("Ninguna aplicación en el Hub.", "No applications in the Hub.")}</p>}
    {state.apps.map((a) => { const first = a.looks?.find((r) => r.id), bad = worst(a); return <div key={a.id} className="card flex justify-between gap-2 flex-wrap items-center min-w-0">
      <div className="min-w-0"><b>{a.name}</b> {a.score !== undefined && a.score !== null && <span className="chip">{a.score}</span>}
        <span className="help block">{a.error ? L("No se pudo abrir", "Could not open") : a.created_ts ? `${clock(a.created_ts, lang)} · ${L("fallos", "faults")}: ${a.faults}` : L("Sin revisar", "Not checked")}{a.before && a.score !== a.before.score ? ` · ${L("antes", "before")} ${a.before.score}` : ""}</span></div>
      <div className="flex gap-1 flex-wrap">
        {first && <a className="btn btn-sm" href={`#/critique/look-${first.id}`}>{L("Ver", "View")}</a>}
        {bad?.score > 0 && <a className="btn btn-sm" href={`#/critique/look-${bad.id}`}>{L("Peor sección", "Worst section")}: {bad.title}</a>}
        {(a.open || state.hub) && <button type="button" className="btn btn-sm" disabled={state.running} onClick={() => start([a.id])}>{a.open ? L("Revisar", "Check") : L("Abrir y revisar", "Open and check")}</button>}
      </div>
    </div>; })}
    {state.repeated?.length > 0 && <div className="panel">
      <h3 className="font-semibold mb-2">{L("Se repiten", "Shared faults")}</h3>
      {state.repeated.map((f) => <details key={f.rule + f.sel} className="mt-2"><summary className="cursor-pointer break-words">{f.title} · {f.apps.length}</summary>
        <p className="help break-words">{f.fix}<br />{f.apps.map((id) => state.apps.find((a) => a.id === id)?.name || id).join(", ")}</p><p className="mono break-words">{f.sel} {f.measured}</p></details>)}
    </div>}
  </div>;
}
