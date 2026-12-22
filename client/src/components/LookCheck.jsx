import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { clock } from "../format.js";
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import "./look.css";

const KINDS = [["project", "Aplicación", "Application"], ["url", "Dirección", "Address"], ["html", "HTML", "HTML"]];
const order = (rule, findings) => findings.findIndex((f) => f.rule === rule) + 1;

/** The capture at the width of the column, with a frame on every place of the fault that is being read. */
function Marked({ screen, findings, current, onPick, es }) {
  const [size, setSize] = useState([screen.width, screen.height]);
  const chosen = findings.find((f) => f.rule === current);
  const sites = (chosen ? [chosen] : findings).flatMap((f) => f.sites.filter((s) => s.box && s.screen.includes(String(screen.width)) && (!screen.scheme || s.screen.includes(es ? { dark: "oscuro", light: "claro" }[screen.scheme] : screen.scheme)))
    .slice(0, chosen ? 40 : 3).map((s, i) => ({ ...s, rule: f.rule, level: f.level, key: f.rule + i })));
  const list = useRef(null);
  useEffect(() => { if (chosen) list.current?.querySelector("button")?.scrollIntoView({ block: "center", behavior: "smooth" }); }, [current]);
  return <div className="look-shot" ref={list} data-look="content" style={{ maxWidth: screen.width < 600 ? 390 : undefined }}>
    <img src={screen.files.shot.url} alt="" onLoad={(e) => setSize([e.target.naturalWidth, e.target.naturalHeight])} />
    {sites.map((s) => <button key={s.key} type="button" className="look-mark" data-level={s.level} aria-label={`${order(s.rule, findings)} ${s.text || s.sel}`} title={s.measured} onClick={() => onPick(s.rule)}
      style={{ left: `${s.box[0] / size[0] * 100}%`, top: `${s.box[1] / size[1] * 100}%`, width: `${s.box[2] / size[0] * 100}%`, height: `${s.box[3] / size[1] * 100}%` }}><i>{order(s.rule, findings)}</i></button>)}
  </div>;
}

function css(fix) {
  const inside = `${fix.selector || fix.sel} { ${Object.entries(fix.set || {}).map(([k, v]) => `${k}: ${v}`).join("; ")} }`;
  return [...(fix.media || [])].reverse().reduce((text, media) => `${media} { ${text} }`, inside);
}

export default function LookCheck({ lang, notify, param, project: asked }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [kind, setKind] = useState("project");
  const [project, setProject] = useState(asked || "");
  const [url, setUrl] = useState("");
  const [html, setHtml] = useState("");
  const [page, setPage] = useState("/");
  const [scheme, setScheme] = useState("dark");
  const [profile, setProfile] = useState("");
  const [press, setPress] = useState(false);
  const [projects, setProjects] = useState([]);
  const [rows, setRows] = useState(null);
  const [report, setReport] = useState(null);
  const [before, setBefore] = useState(null);
  const [busy, setBusy] = useState("");
  const [screen, setScreen] = useState(0);
  const [rule, setRule] = useState("");
  const [side, setSide] = useState("faults");
  const target = { project: project && { project_id: project, page }, url: url.trim() && { url: url.trim() }, html: html.trim() && { html } }[kind];

  const loadRows = () => api.looks({ limit: 60 }).then((r) => setRows(r.looks)).catch((e) => notify(e.message));
  useEffect(() => { loadRows(); api.appProjects().then((r) => setProjects(r.projects)).catch(() => {}); }, []);
  useCopilotRefresh(loadRows);
  useCopilotObjects(report ? [{ kind: "look", id: report.id }] : []);
  useCopilotForm("look-check", { initial: { kind: "project", project: "", url: "", html: "" }, current: { kind, project, url, html } });

  const open = async (id) => {
    try {
      const found = await api.lookGet(id, lang);
      setReport(found); setScreen(0); setRule(""); setBefore(null);
      const earlier = (rows || []).find((r) => r.id !== id && r.source === found.source && r.created_ts < found.created_ts);
      if (earlier) setBefore(earlier);
    } catch (e) { notify(e.message); }
  };
  useEffect(() => { const id = /^look-([0-9a-f]{12})$/.exec(param || "")?.[1]; if (id && id !== report?.id) open(id); }, [param, rows === null]);
  useEffect(() => { const own = rows?.find((r) => !r.family); if (!param && !asked && own && !report) window.location.replace(`#/critique/look-${own.id}`); }, [rows]);

  const run = async (event) => {
    event?.preventDefault();
    if (!target) return;
    setBusy("run");
    try {
      const made = await api.look({ ...target, schemes: scheme === "both" ? ["dark", "light"] : [scheme], press, profile: profile || undefined, lang });
      await loadRows();
      window.location.hash = `#/critique/look-${made.id}`;
      setReport(made); setScreen(0); setRule("");
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  useEffect(() => { if (asked && projects.length && !param) run(); }, [projects.length > 0]);

  const owner = useMemo(() => report && projects.find((p) => p.name === report.title), [report, projects]);
  const mend = async () => {
    setBusy("mend");
    try {
      const made = await api.lookFix({ id: owner.id, look_id: report.id, lang });
      if (made.proposal) window.location.hash = `#/canvas/${owner.id}`;
      else notify(L("Nada que se arregle con una regla", "Nothing a rule can fix"));
    } catch (e) { notify(e.message); } finally { setBusy(""); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(report.fixes.filter((f) => f.set && Object.keys(f.set).length).map(css).join("\n")); notify(L("CSS copiado", "CSS copied")); }
    catch { notify(L("No se pudo copiar", "Could not copy")); }
  };
  const shown = report?.screens[screen];
  const fixes = report?.fixes || [];

  return <div className="columns is-fill has-list has-side">
    <nav className="column-list" aria-label={L("Revisiones", "Checks")}>
      {rows?.filter((r) => !r.family || r.id === report?.id).map((r) => <button key={r.id} type="button" className="h-fila" aria-current={r.id === report?.id ? "true" : undefined} onClick={() => { window.location.hash = `#/critique/look-${r.id}`; }} title={r.source}>
        <span className="h-crece">{(r.title || r.source || "").replace(/^https?:\/\//, "")}</span><small>{r.score}</small><small>{clock(r.created_ts, lang)}</small></button>)}
      {rows && !rows.some((r) => !r.family) && !report && <p className="help px-2">{L("Ninguna revisión", "No checks yet")}</p>}
    </nav>
    <div className="column-main look-main">
      <form className="house-tools" onSubmit={run}>
        <div className="h-seg" role="group" aria-label={L("Qué se revisa", "What to check")}>{KINDS.map(([id, a, b]) => <button key={id} type="button" aria-pressed={kind === id} onClick={() => setKind(id)}>{L(a, b)}</button>)}</div>
        {kind === "project" && <><select className="h-sel" style={{ width: 200 }} aria-label={L("Aplicación", "Application")} value={project} onChange={(e) => setProject(e.target.value)}><option value="">{L("Elegir", "Choose")}</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <input className="h-campo" style={{ width: 110 }} value={page} aria-label={L("Página", "Page")} onChange={(e) => setPage(e.target.value)} /></>}
        {kind === "url" && <input className="h-campo" style={{ flex: "1 1 240px", width: "auto" }} type="url" placeholder="http://127.0.0.1:5191/" aria-label={L("Dirección", "Address")} value={url} onChange={(e) => setUrl(e.target.value)} />}
        <select className="h-sel" style={{ width: 118 }} aria-label={L("Tema", "Scheme")} value={scheme} onChange={(e) => setScheme(e.target.value)}><option value="dark">{L("Oscuro", "Dark")}</option><option value="light">{L("Claro", "Light")}</option><option value="both">{L("Los dos", "Both")}</option></select>
        <select className="h-sel" style={{ width: 150 }} aria-label={L("Medida", "Yardstick")} value={profile} onChange={(e) => setProfile(e.target.value)}><option value="">{L("Medida automática", "Automatic")}</option><option value="hoard">{L("Tema Hoard", "Hoard theme")}</option><option value="app">{L("Aplicación", "Application")}</option><option value="page">{L("Página web", "Web page")}</option></select>
        <label className="flex items-center gap-2"><input type="checkbox" className="h-cas" checked={press} onChange={(e) => setPress(e.target.checked)} />{L("Pulsar botones", "Press buttons")}</label>
        <button className="h-btn h-btn-1" disabled={!target || !!busy}>{busy === "run" ? L("Midiendo…", "Measuring…") : L("Revisar", "Check")}</button>
        {kind === "html" && <textarea className="h-campo" rows={6} spellCheck="false" style={{ flexBasis: "100%" }} aria-label="HTML" value={html} onChange={(e) => setHtml(e.target.value)} />}
      </form>
      {report && <>
        {report.screens.length > 1 && <div className="h-seg look-screens" role="group" aria-label={L("Pantalla", "Screen")}>{report.screens.map((s, i) => <button key={i} type="button" aria-pressed={i === screen} onClick={() => setScreen(i)}>{s.width}{s.scheme ? ` ${es ? { dark: "oscuro", light: "claro" }[s.scheme] : s.scheme}` : ""}</button>)}</div>}
        {shown?.files?.shot && <Marked key={report.id + screen} screen={shown} findings={report.findings} current={rule} onPick={setRule} es={es} />}
      </>}
    </div>
    <aside className="column-side" aria-label={L("Fallos", "Faults")}>
      {report && <>
        <div className="look-score"><b>{report.score}</b><div><span>{report.verdict_text}</span><small className="help">{before ? L(`antes ${before.score}`, `before ${before.score}`) : `${report.faults} ${L("fallos", "faults")}, ${report.checks} ${L("por revisar", "to check")}`}</small></div>
          <button type="button" className="h-btn h-btn-s" disabled={!!busy} onClick={async () => { setBusy("run"); try { const made = await api.look({ ...(owner ? { project_id: owner.id } : /^https?:/.test(report.source) ? { url: report.source } : {}), lang }); await loadRows(); window.location.hash = `#/critique/look-${made.id}`; } catch (e) { notify(e.message); } finally { setBusy(""); } }}
            hidden={!owner && !/^https?:/.test(report.source)}>{L("Volver a medir", "Measure again")}</button></div>
        <div className="h-tabs look-tabs" role="tablist"><button type="button" role="tab" aria-selected={side === "faults"} onClick={() => setSide("faults")}>{L("Fallos", "Faults")} {report.findings.length}</button><button type="button" role="tab" aria-selected={side === "fixes"} onClick={() => setSide("fixes")}>{L("Arreglos", "Fixes")} {fixes.length}</button></div>
        {side === "faults" && report.findings.map((f, i) => <section key={f.rule} className="look-fault" data-level={f.level} aria-current={rule === f.rule || undefined}>
          <button type="button" onClick={() => setRule(rule === f.rule ? "" : f.rule)}><i>{i + 1}</i><b>{f.title}</b><small>{f.count > 1 ? f.count : ""}</small></button>
          {(rule === f.rule || i < 3) && <p>{f.fix}</p>}
          {rule === f.rule && <ul>{f.sites.slice(0, 12).map((s, k) => <li key={k}><code>{s.sel}</code>{s.text && <span>{s.text}</span>}<small>{s.measured}</small></li>)}</ul>}
        </section>)}
        {side === "faults" && !report.findings.length && <div className="h-vacio"><b>{L("Ningún fallo", "No faults")}</b></div>}
        {side === "fixes" && <>
          <div className="flex gap-2 flex-wrap mb-3">{owner && fixes.length > 0 && <button type="button" className="h-btn h-btn-1" disabled={!!busy} onClick={mend}>{busy === "mend" ? L("Preparando…", "Preparing…") : L("Proponer en el lienzo", "Propose on the canvas")}</button>}
            {fixes.length > 0 && <button type="button" className="h-btn" onClick={copy}>{L("Copiar CSS", "Copy CSS")}</button>}</div>
          {fixes.map((f) => <section key={f.n} className="look-fix">
            <small>{f.why.map((w) => w.title).join(", ")}</small>
            {f.kind === "text" ? <><del>{f.text}</del><ins>{f.new}</ins></> : f.kind === "remove" ? <del>{f.text}</del> : <>
              <code>{[...(f.media || []), f.selector || f.sel].join(" ")}</code>
              {Object.entries(f.set).map(([k, v]) => <div key={k}><span>{k}</span><ins>{v}</ins></div>)}
              {f.file && <small>{f.file}</small>}</>}
          </section>)}
          {!fixes.length && <div className="h-vacio"><b>{L("Nada que se arregle con una regla", "Nothing a rule can fix")}</b></div>}
        </>}
      </>}
    </aside>
  </div>;
}
