import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { bestTextColor } from "../format.js";

// Preset catalogue (authored, hallmark themes, Hoard family palettes): three picks for a brief, each style drawn with its own colours, letters
// and corners in light and dark, and a partial apply (colours / radius / type / spacing / motion) to a design system. Each preset is also
// served as a shadcn registry-item.json.
const PARTS = [["colors", "Colores", "Colours"], ["radius", "Radios", "Radius"], ["type", "Tipografía", "Type"], ["spacing", "Espaciado", "Spacing"], ["motion", "Movimiento", "Motion"]];
const SOURCES = [["", "Todos", "All"], ["vitruvius", "Propios", "Authored"], ["flexoki", "Flexoki (tinta sobre papel)", "Flexoki (ink on paper)"], ["hoard", "Familia Hoard", "Hoard family"], ["hallmark", "Temas hallmark", "hallmark themes"]];

function Specimen({ p, L, mode }) {
  const [background, card, muted, primary, ink] = p.swatches[mode];
  return <span style={{ background, color: ink, fontFamily: `"${p.fonts.body}", system-ui, sans-serif` }}>
    <b style={{ fontFamily: `"${p.fonts.heading}", Georgia, serif` }}>Aa</b>
    <i style={{ background: card, boxShadow: `inset 0 0 0 1px ${muted}`, borderRadius: p.radius }}>{L("Papel", "Paper")}</i>
    <i style={{ background: primary, color: bestTextColor(primary), borderRadius: p.radius }}>{L("Guardar", "Save")}</i>
  </span>;
}

function PresetCard({ p, L, active, onSelect, recommended }) {
  return (
    <button type="button" className="thing preset-card" aria-pressed={active} onClick={() => onSelect(p.name)} data-testid="preset-card" title={p.why || p.character}>
      <span className="thumb preset-specimen" data-look="content"><Specimen p={p} L={L} mode="light" /><Specimen p={p} L={L} mode="dark" /></span>
      <b>{p.title}{recommended && <span className="h-ins h-ins-on ml-2">{L("Recomendado", "Recommended")}</span>}</b>
      <small>{p.fonts.heading === p.fonts.body ? p.fonts.body : `${p.fonts.heading}, ${p.fonts.body}`}</small>
    </button>
  );
}

export default function PresetPicker({ lang, notify, saved, currentId, onApplied }) {
  const L = (es, en) => (lang === "es" ? es : en);
  const [brief, setBrief] = useState("");
  const [picked, setPicked] = useState(null);
  const [busyPick, setBusyPick] = useState(false);
  const [source, setSource] = useState("");
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState([]);
  const [selected, setSelected] = useState("");
  const [target, setTarget] = useState("");
  const [parts, setParts] = useState(["colors", "radius", "type"]);
  const [busyApply, setBusyApply] = useState(false);
  const [applied, setApplied] = useState(null);

  useEffect(() => { if (currentId) setTarget(currentId); }, [currentId]);
  useEffect(() => {
    const id = setTimeout(() => api.presets({ source, q: query, limit: 200 }).then((r) => { setRows(r.presets || []); setSelected((now) => now || r.presets?.[0]?.name || ""); }).catch((e) => notify(e.message)), 200);
    return () => clearTimeout(id);
  }, [source, query]);

  const pick = async (event) => {
    event.preventDefault();
    setBusyPick(true);
    try {
      const res = await api.presetsPick({ brief, n: 3 });
      setPicked(res);
      setSelected(res.recommended || "");
    } catch (e) { notify(e.message); } finally { setBusyPick(false); }
  };
  const toggle = (part) => setParts((cur) => (cur.includes(part) ? cur.filter((x) => x !== part) : [...cur, part]));
  const apply = async () => {
    if (!selected) return;
    setBusyApply(true);
    try {
      const body = { preset: selected };
      if (target) { body.tokens_id = target; body.parts = parts; }
      const res = await api.presetApply(body);
      setApplied(res);
      notify(`${L("Aplicado", "Applied")}: ${res.preset.title}`);
      if (onApplied) onApplied(res.tokens_id);
    } catch (e) { notify(e.message); } finally { setBusyApply(false); }
  };
  const chosen = [...(picked?.candidates || []), ...rows].find((p) => p.name === selected);

  return <>
    <div className="column-main" data-testid="preset-picker">
      <div className="house-tools" style={{ padding: "0 0 10px" }}>
        <input className="h-campo" style={{ maxWidth: 240 }} type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={L("Buscar estilo", "Find a style")} aria-label={L("Buscar estilo", "Find a style")} />
        <select className="h-sel" style={{ width: 210 }} value={source} onChange={(e) => setSource(e.target.value)} aria-label={L("Origen", "Source")}>
          {SOURCES.map(([v, es, en]) => <option key={v} value={v}>{L(es, en)}</option>)}
        </select>
        <form className="flex gap-2" style={{ flex: "1 1 340px", maxWidth: 460 }} onSubmit={pick}>
          <input id="preset-brief" className="h-campo" value={brief} onChange={(e) => setBrief(e.target.value)} aria-label={L("¿Para qué es el diseño?", "What is the design for?")}
            placeholder={L("Para qué es: envíos para importadores", "What for: shipments for importers")} />
          <button className="h-btn" disabled={busyPick || brief.trim().length < 3} data-testid="preset-pick">{busyPick ? L("Eligiendo…", "Picking…") : L("Proponer tres", "Pick three")}</button>
        </form>
      </div>
      {picked && <section className="mt-3 mb-6">
        <h3 className="section-title">{L("Para", "For")} «{brief}» <small>{picked.source === "model" ? `${L("ordenado por", "ranked by")} ${picked.model || L("el modelo", "the model")}` : L("por palabras, sin modelo", "by keywords, no model")}</small></h3>
        <div className="preset-grid" data-testid="preset-picks">{picked.candidates.map((p) => <PresetCard key={p.name} p={p} L={L} active={selected === p.name} onSelect={setSelected} recommended={p.name === picked.recommended} />)}</div>
      </section>}
      {rows.length ? <div className="preset-grid">{rows.map((p) => <PresetCard key={p.name} p={p} L={L} active={selected === p.name} onSelect={setSelected} />)}</div>
        : <div className="h-vacio"><b>{L("Ningún estilo", "No style")}{query ? ` «${query}»` : ""}</b><button type="button" className="h-btn" onClick={() => { setQuery(""); setSource(""); }}>{L("Ver todos", "Show all")}</button></div>}
    </div>
    <aside className="column-side" aria-label={L("Estilo elegido", "Chosen style")}>
      {chosen && <>
        <h3 className="section-title">{chosen.title}</h3>
        <p className="help" lang={chosen.why ? undefined : "en"}>{chosen.why || chosen.character}</p>
        <div className="mt-3">
          <div className="h-dato"><span>{L("Titulares", "Headings")}</span><span>{chosen.fonts.heading}</span></div>
          <div className="h-dato"><span>{L("Cuerpo", "Body")}</span><span>{chosen.fonts.body}</span></div>
          <div className="h-dato"><span>{L("Radio", "Radius")}</span><span>{chosen.radius}</span></div>
          <div className="h-dato"><span>{L("Contraste", "Contrast")}</span><span>{chosen.contrast.light_text}, {chosen.contrast.dark_text}</span></div>
          {chosen.license && <div className="h-dato" data-testid="preset-license"><span>{L("Licencia", "Licence")}</span><a href={chosen.license.url} target="_blank" rel="noreferrer">{chosen.license.name}, {chosen.license.holder}</a></div>}
        </div>
        <label className="h-dato mt-4"><span>{L("Aplicar a", "Apply to")}</span>
          <select id="preset-target" className="h-sel" value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">{L("Sistema nuevo", "New system")}</option>
            {(saved || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select></label>
        {target && <div className="grid gap-1 mt-2" role="group" aria-label={L("Partes", "Parts")}>{PARTS.map(([v, es, en]) => <label key={v} className="h-fila"><input type="checkbox" className="h-cas" checked={parts.includes(v)} onChange={() => toggle(v)} /><span className="h-crece">{L(es, en)}</span></label>)}</div>}
        <div className="flex gap-2 mt-3">
          <button type="button" className="h-btn h-btn-1" onClick={apply} disabled={busyApply || (!!target && !parts.length)} data-testid="preset-apply">{busyApply ? L("Aplicando…", "Applying…") : target ? L("Aplicar", "Apply") : L("Crear sistema", "Create system")}</button>
          <a className="h-btn" href={api.registryItemUrl(selected)} target="_blank" rel="noreferrer">registry-item.json</a>
        </div>
      </>}
      {applied?.contrast_pairs && <details className="mt-4" data-testid="preset-contrast">
        <summary>{L("Pares que cumplen AA", "Pairs that meet AA")}: {applied.contrast_pairs.filter((c) => c.level !== "fail").length}/{applied.contrast_pairs.length}</summary>
        {applied.contrast_pairs.map((c, k) => <div key={k} className="h-dato"><span data-look="data"><i style={{ background: c.bg, color: c.fg, borderRadius: 3, padding: "1px 6px", fontStyle: "normal" }}>Aa</i></span><span className="flex justify-between gap-2"><span>{c.text} / {c.on}</span><small className="help">{c.ratio}</small></span></div>)}
      </details>}
    </aside>
  </>;
}
