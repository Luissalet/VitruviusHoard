import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import Bench, { Earlier } from "../components/Bench.jsx";
import { clock } from "../format.js";
import { checkName, question, typeName, typeUse } from "../diagram-names.js";
import DiagramEditor from "../components/diagram-editor/DiagramEditor.jsx";

const SAMPLES = { en: `flowchart TD
  A([Start]) --> B[Review order]
  B --> C{Paid?}
  C -->|yes| D[Ship]
  C -->|no| E[Send reminder]
  E --> B`, es: `flowchart TD
  A([Inicio]) --> B[Revisar el pedido]
  B --> C{¿Pagado?}
  C -->|sí| D[Enviar]
  C -->|no| E[Recordar el pago]
  E --> B` };

function sourceBody(text) {
  const trimmed = text.trim();
  if (trimmed.startsWith("{") && !trimmed.includes('"elements"')) {
    return { diagram: JSON.parse(trimmed) };
  }
  return { source: trimmed };
}

function Gates({ gates, t, lang }) {
  return <ul className="bench-lines">{gates.map((g) => <li key={g.id}>
    <span className={`h-ins ${g.ok ? "h-ins-ok" : "h-ins-x"}`}>{g.ok ? t("dg_gate_ok") : t("dg_gate_fail")}</span>
    <span title={g.detail || g.id}>{checkName(g, lang)}{!g.ok && !g.items?.length && g.detail ? <small className="help">{g.detail}</small> : null}</span>
    {g.items && g.items.length > 0 && <p className="help">{g.items.join(", ")}</p>}
  </li>)}</ul>;
}

function BrandForm({ t, notify, onSaved }) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [accent, setAccent] = useState("#2f5bd3");
  const [busy, setBusy] = useState(false);
  const save = async (mode) => {
    if (!name.trim()) return notify(t("dg_brand_name_needed"));
    setBusy(true);
    try {
      const body = mode === "url" ? { name, url } : { name, colors: { accent } };
      const saved = await api.diagramBrandOnboard(body);
      notify(`${t("dg_brand_saved")}: ${saved.name}`);
      onSaved(saved.profile);
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };
  return <details className="diagram-brand">
    <summary>{t("dg_brand_title")}</summary>
    <label>{t("dg_brand_name")}<input id="dg-brand-name" className="field" value={name} onChange={(e) => setName(e.target.value)} /></label>
    <div className="diagram-pair"><label>{t("dg_brand_url")}<input id="dg-brand-url" className="field" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} /></label>
      <button type="button" className="btn" disabled={busy || !url} onClick={() => save("url")}>{t("dg_brand_from_url")}</button></div>
    <div className="diagram-pair"><label>{t("dg_brand_accent")}<input id="dg-brand-accent" type="color" value={accent} onChange={(e) => setAccent(e.target.value)} /></label>
      <button type="button" className="btn" disabled={busy} onClick={() => save("colors")}>{t("dg_brand_from_color")}</button></div>
  </details>;
}

export default function Diagrams() {
  const { t, notify, lang } = useApp();
  const [tab, setTab] = useState("editor");
  const [sample] = useState(SAMPLES[lang] || SAMPLES.en);
  const [text, setText] = useState(sample);
  const [intent, setIntent] = useState("");
  const [card, setCard] = useState(null);
  const [catalogue, setCatalogue] = useState({ types: {}, patterns: {} });
  const [kind, setKind] = useState("");
  const [profile, setProfile] = useState("");
  const [brands, setBrands] = useState([]);
  const [systems, setSystems] = useState([]);
  const [result, setResult] = useState(null);
  const [mode, setMode] = useState("light");
  const [busy, setBusy] = useState(false);
  const [recent, setRecent] = useState([]);

  const load = useCallback(async () => {
    try {
      const [b, s, r, c] = await Promise.all([api.diagramBrands(), api.tokensList(50), api.diagrams(20), api.diagramTypes({})]);
      setCatalogue({ types: c.types || {}, patterns: c.patterns || {} });
      setBrands(b.profiles || []);
      setSystems(s.design_systems || []);
      setRecent(r.diagrams || []);
    } catch (e) {
      notify(e.message);
    }
  }, [notify]);
  useEffect(() => { load(); }, [load]);
  useCopilotRefresh(load);
  useCopilotObjects(result?.id ? [{ kind: "diagram", id: result.id }] : []);
  useCopilotForm("diagram-draft", { initial: { source: sample, intent: "", profile: "" }, current: { source: text, intent, profile } });

  const suggest = async () => {
    try {
      setCard(await api.diagramTypes({ intent }));
    } catch (e) {
      notify(e.message);
    }
  };

  const chooseKind = async (value) => {
    setKind(value);
    if (!value) return;
    try {
      const got = await api.diagramTypes({ type: value });
      const pattern = catalogue.patterns[got.pattern];
      setCard({ type: value, question: pattern ? pattern.question : "", card: got });
    } catch (e) {
      notify(e.message);
    }
  };

  const draw = async () => {
    setBusy(true);
    try {
      const body = { ...sourceBody(text), profile, include_svg: false };
      const out = await api.diagramRender(body);
      setResult(out);
      load();
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const open = async (id) => {
    try {
      const got = await api.diagram(id);
      setResult({ ...got, files: Object.fromEntries((got.modes || []).map((m) => [m, api.diagramSvgUrl(id, m)])) });
    } catch (e) {
      notify(e.message);
    }
  };

  const files = result && result.files;
  const tabs = <div className="h-seg" role="tablist">{[["editor", t("dg_tab_editor")], ["text", t("dg_tab_text")]].map(([k, name]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{name}</button>)}</div>;
  if (tab === "editor") return <>
    <header className="page-bar"><h1>{t("nav_diagrams")}</h1>{tabs}</header>
    <DiagramEditor />
  </>;
  const side = <>
    <form onSubmit={(e) => { e.preventDefault(); draw(); }}>
      <div className="diagram-pair"><label className="label" htmlFor="dg-intent">{t("dg_intent")}
        <input id="dg-intent" className="field" value={intent} onChange={(e) => setIntent(e.target.value)} placeholder={t("dg_intent_ph")} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); suggest(); } }} /></label>
        <button type="button" className="btn" onClick={suggest}>{t("dg_suggest")}</button></div>
      <label className="label" htmlFor="dg-type">{t("dg_type")}
        <select id="dg-type" className="field" value={kind} onChange={(e) => chooseKind(e.target.value)}>
          <option value="">{t("dg_type_any")}</option>
          {Object.keys(catalogue.types).map((k) => <option key={k} value={k}>{typeName(k, lang)}</option>)}
        </select></label>
      {card && card.card && <div className="diagram-type"><b>{typeName(card.type, lang)}</b><p>{question(card.pattern || card.card.pattern, card.question, lang)}</p><p className="help">{typeUse(card.type, card.card.use, lang)}</p>
        <button type="button" className="btn btn-sm" onClick={() => setText(JSON.stringify(card.card.example, null, 2))}>{t("dg_use_example")}</button></div>}
      <label className="label" htmlFor="dg-source">{t("dg_source")}
        <textarea id="dg-source" className="field mono" rows={14} spellCheck="false" value={text} onChange={(e) => setText(e.target.value)} /></label>
      <label className="label" htmlFor="dg-profile">{t("dg_profile")}
        <select id="dg-profile" className="field" value={profile} onChange={(e) => setProfile(e.target.value)}>
          <option value="">{t("dg_profile_default")}</option>
          {brands.map((b) => <option key={b.profile} value={b.profile}>{b.name}</option>)}
          {systems.map((s) => <option key={s.id} value={s.id}>{t("nav_tokens")}: {s.name}</option>)}
        </select></label>
      <button type="submit" className="btn btn-primary" disabled={busy || !text.trim()}>{busy ? t("dg_drawing") : t("dg_draw")}</button>
    </form>
    <BrandForm t={t} notify={notify} onSaved={(p) => { setProfile(p); load(); }} />
    <Earlier title={t("dg_recent")} es={lang === "es"} current={result?.id} rows={recent.map((r) => ({ id: r.id, title: r.title || typeName(r.type, lang), detail: clock(r.created_ts) }))} onOpen={open}
      onDelete={async (id) => { await api.diagramDelete(id); if (result && result.id === id) setResult(null); load(); }} />
  </>;
  return <Bench request title={t("nav_diagrams")} tabs={tabs} side={side} actions={files && <>
    <div className="h-seg" role="group">{Object.keys(files).map((m) => <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}>{t(`dg_mode_${m}`)}</button>)}</div>
    {files[mode] && <a className="btn" href={files[mode]} download={`${result.id || "diagram"}-${mode}.svg`}>{t("dg_download")}</a>}</>}>
    {!result && <div className="h-vacio"><b>{t("dg_none")}</b></div>}
    {result && <>
      {files && files[mode] && <div className="diagram-sheet"><img src={files[mode]} alt={result.title || typeName(result.type, lang)} /></div>}
      <div className="bench-score"><b>{result.title || typeName(result.type, lang)}</b><span className={`h-ins ${result.ok ? "h-ins-ok" : "h-ins-av"}`}>{result.ok ? t("dg_all_gates") : `${(result.failed || []).length} ${t("dg_failed_gates")}`}</span></div>
      <Gates gates={result.gates || []} t={t} lang={lang} />
    </>}
  </Bench>;
}
