import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import Bench, { Earlier, when } from "../components/Bench.jsx";
import { useCopilotRefresh } from "../copilot-hooks.js";

const STATUS_CLASS = { fail: "chip chip-danger", warn: "chip chip-amber", note: "chip", pass: "chip chip-ok" };
const STATUS = { es: { fail: "Falla", warn: "Aviso", note: "Nota", pass: "Bien" }, en: { fail: "Fail", warn: "Warning", note: "Note", pass: "Pass" } };
const VERDICT = { es: { lista: "Lista", revisar: "Revisar", rehacer: "Rehacer" }, en: { lista: "Ready", revisar: "Review", rehacer: "Redo" } };

const pic = (url, stamp) => `/design${url}?v=${stamp || 0}`;

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

const parseGrounds = (text) => text.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);

export default function Marks() {
  const { notify, lang } = useApp();
  const es = lang !== "en";
  const L = es ? "es" : "en";
  const [file, setFile] = useState(null);
  const [path, setPath] = useState("");
  const [grounds, setGrounds] = useState("");
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState(null);
  const [stamp, setStamp] = useState(0);
  const [history, setHistory] = useState([]);

  const loadHistory = useCallback(() => api.marks().then((r) => { setHistory(r.reports || []); return r.reports || []; }).catch(() => setHistory([])), []);
  useEffect(() => { loadHistory().then((rows) => rows?.length && open(rows[0].id)); }, [loadHistory]);
  useCopilotRefresh(loadHistory);

  const run = async (event) => {
    event.preventDefault();
    if (!file && !path.trim()) { notify(es ? "Elige una imagen o escribe una ruta." : "Pick an image or type a path."); return; }
    setBusy(true);
    try {
      const body = { backgrounds: parseGrounds(grounds) };
      if (file) { body.data = await readFile(file); body.name = file.name; } else body.path = path.trim();
      const out = await api.markAudit(body);
      setReport(out); setStamp(Date.now()); loadHistory();
    } catch (e) { notify(e.message); } finally { setBusy(false); }
  };

  const redraw = async () => {
    if (!report) return;
    setBusy(true);
    try {
      const out = await api.markSheet({ id: report.id, backgrounds: parseGrounds(grounds) });
      setReport({ ...report, backgrounds: out.backgrounds }); setStamp(Date.now());
    } catch (e) { notify(e.message); } finally { setBusy(false); }
  };

  const open = async (id) => {
    try { const r = await api.mark(id); setReport(r); setGrounds((r.backgrounds || []).join(", ")); setStamp(Date.now()); } catch (e) { notify(e.message); }
  };

  return <Bench request title={es ? "Logotipos" : "Logos"} side={<>
      <form className="panel flex flex-col gap-3" onSubmit={run} aria-busy={busy}>
        <div className="flex gap-4 flex-wrap items-end">
          <div>
            <label className="label" htmlFor="mark-file">{es ? "Imagen (PNG, JPG, WebP, SVG)" : "Image (PNG, JPG, WebP, SVG)"}</label>
            <input id="mark-file" data-testid="mark-file" type="file" accept="image/*,.svg" className="field"
              onChange={(e) => { setFile(e.target.files?.[0] || null); if (e.target.files?.[0]) setPath(""); }} />
          </div>
          <div className="flex-1" style={{ minWidth: 260 }}>
            <label className="label" htmlFor="mark-path">{es ? "o su ruta en este PC" : "or its path on this PC"}</label>
            <input id="mark-path" data-testid="mark-path" className="field" value={path} disabled={!!file}
              onChange={(e) => setPath(e.target.value)} placeholder={"C:\\marca\\logo.png"} />
          </div>
        </div>
        <div className="flex gap-4 flex-wrap items-end">
          <div className="flex-1" style={{ minWidth: 260 }}>
            <label className="label" htmlFor="mark-grounds">{es ? "Fondos de la hoja, hasta 6" : "Grounds of the sheet, up to 6"}</label>
            <input id="mark-grounds" data-testid="mark-grounds" className="field" value={grounds} onChange={(e) => setGrounds(e.target.value)} placeholder="#0a2540, #ff5a1f" />
          </div>
          <button type="submit" className="btn btn-primary" data-testid="mark-run" disabled={busy}>{busy ? (es ? "Midiendo…" : "Measuring…") : (es ? "Auditar logotipo" : "Audit logo")}</button>
          {report && <button type="button" className="btn" data-testid="mark-redraw" disabled={busy} onClick={redraw}>{es ? "Redibujar hoja con estos fondos" : "Redraw sheet with these grounds"}</button>}
        </div>
      </form>
      <Earlier title={es ? "Historial" : "History"} testid="mark-history" es={es} current={report?.id} onOpen={open}
        rows={history.map((h) => ({ id: h.id, title: h.name, picture: pic(h.mark_url), mark: String(h.score), good: h.score >= 85 ? true : h.score >= 60 ? undefined : false, detail: when(h.created_at, es) }))} />
    </>}>
    {report ? <div className="grid gap-4" data-testid="mark-report">
      <div className="bench-score"><img src={pic(report.mark_url, stamp)} alt="" style={{ width: 40, height: 40, objectFit: "contain", background: "#fff", borderRadius: 2 }} />
        <b data-testid="mark-score">{report.score}</b><span>{VERDICT[L][report.verdict] || report.verdict}</span><span className="h-crece">{report.name}</span>
        <span className="flex gap-1" data-look="data">{(report.metrics?.palette || []).map((p) => <i key={p.hex} title={`${p.hex}, ${Math.round(p.share * 100)} %`} style={{ width: 18, height: 18, borderRadius: 2, background: p.hex }} />)}</span></div>
      <img src={pic(report.sheet_url, stamp)} alt={es ? "Hoja de prueba del logotipo" : "Logo test sheet"} data-testid="mark-sheet" data-look="content" style={{ maxWidth: "100%", borderRadius: 2 }} />
      <div><a className="btn" href={pic(report.sheet_url, stamp)} download={`hoja-${report.id}.png`}>{es ? "Descargar la hoja" : "Download the sheet"}</a></div>
      <ul className="bench-lines">{report.checks.map((c) => <li key={c.id} data-testid="mark-check" data-check={c.id} data-status={c.status}><span className={STATUS_CLASS[c.status]}>{STATUS[L][c.status]}</span><b>{c.title}</b><p>{c.detail}</p></li>)}</ul>
      <p className="help">{(report.limits || []).join(" ")}</p>
    </div> : !busy && <div className="h-vacio"><b>{es ? "Ningún logotipo medido" : "No logo measured"}</b></div>}
  </Bench>;
}
