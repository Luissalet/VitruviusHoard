import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { CopyButton } from "./ui.jsx";

const KINDS = {
  texture: ["Texturas", "Textures"], hero: ["Portadas", "Heroes"], scene: ["Escenas 3D", "3D scenes"], "dashboard-rule": ["Reglas de panel", "Dashboard rules"],
  "model-site": ["Web desde un modelo 3D", "Site from a 3D model"], scroll: ["Desplazamiento", "Scroll"], "motion-rule": ["Reglas de movimiento", "Motion rules"],
  "ui-set": ["Estilos de controles", "Control styles"], "ui-control": ["Controles", "Controls"], threeui: ["Catálogo ThreeUI", "ThreeUI catalogue"],
};
const previewOf = (item, lang) => ({ texture: `/api/craft/texture/${item.id}/page?lang=${lang}`, scene: `${item.reference_url}?lang=${lang}`, "motion-rule": `/craft/motion/index.html#${item.id}` })[item.kind]
  || (item.reference_url?.startsWith("/") ? item.reference_url : "");

/** The library of recipes: search, look at one working, move its values and copy what is needed. */
export default function Recipes({ t, lang, notify }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [items, setItems] = useState(null);
  const [chosen, setChosen] = useState(null);
  const [detail, setDetail] = useState(null);
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => api.craft({ query: query.trim() || undefined, kind: kind || undefined, limit: 200, lang }).then((r) => live && setItems(r.items)).catch((e) => notify(e.message)), 160);
    return () => { live = false; clearTimeout(timer); };
  }, [query, kind, lang]);
  const open = (item) => { setChosen(item); setDetail(null); api.craftItem(item.kind, item.id).then(setDetail).catch((e) => notify(e.message)); };
  const own = (d, name) => d?.[`${name}_${lang}`] || d?.[name] || d?.[name + "_es"] || "";
  const text = (v) => (Array.isArray(v) ? v.join(" · ") : typeof v === "object" && v ? JSON.stringify(v) : v);
  const url = chosen && previewOf(chosen, lang);
  const d = detail && chosen && detail.id === chosen.id ? detail : null;
  const facts = d ? [[L("Cuándo", "When"), d.use_when], [L("Mejor no", "Better not"), d.avoid_when], ...Object.entries(d.decisions || {}), [L("Por qué", "Why"), d.why], [L("Comprobar", "Check"), d.check],
    [L("Accesibilidad", "Accessibility"), typeof d.accessibility === "string" && d.accessibility], [L("Se aplica a", "Applies to"), d.applies], [L("Valores", "Values"), d.value], [L("Licencia", "Licence"), d.license || d.origin?.license]].filter(([, v]) => v) : [];
  return <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]" data-testid="recipes">
    <div className="panel flex flex-col gap-3 min-w-0">
      <input type="search" className="field" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={L("Buscar recetas", "Search recipes")} aria-label={L("Buscar recetas", "Search recipes")} />
      <select className="field" value={kind} onChange={(e) => setKind(e.target.value)} aria-label={L("Tipo", "Kind")}><option value="">{L("Todos los tipos", "Every kind")}</option>
        {Object.entries(KINDS).map(([id, names]) => <option key={id} value={id}>{L(...names)}</option>)}</select>
      {items?.length === 0 && <p className="help">{t("library_no_results")}</p>}
      <div className="flex flex-col gap-1" style={{ maxHeight: 420, overflow: "auto" }}>{items?.map((item) => <button key={item.kind + item.id} type="button"
        className={`btn block shrink-0 whitespace-normal text-left ${chosen?.id === item.id && chosen.kind === item.kind ? "btn-active" : ""}`} aria-pressed={chosen?.id === item.id && chosen.kind === item.kind} onClick={() => open(item)}>
        {item.title} <span style={{ opacity: 0.75, fontWeight: 400 }}>· {KINDS[item.kind] ? L(...KINDS[item.kind]) : item.kind}</span></button>)}</div>
      <a className="btn btn-sm self-start" href="/craft/" target="_blank" rel="noopener">{L("Guías web y código antiguo", "Web guides and old code")}</a>
    </div>
    <div className="panel min-w-0">
      {!chosen ? <p className="help">{L("Elige una receta.", "Choose a recipe.")}</p> : <div className="flex flex-col gap-3 min-w-0">
        <div><h2 className="text-[16px] font-semibold break-words">{chosen.title}</h2><p className="text-[13px]">{d ? own(d, "summary") || d.description || (d.kind === "motion-rule" ? d[lang] : "") || chosen.summary : chosen.summary}</p></div>
        {d && <div className="flex gap-2 flex-wrap">
          {(url || d.reference_url) && <a className="btn btn-sm" href={url || d.reference_url} target="_blank" rel="noopener">{L("Abrir", "Open")}</a>}
          {d.css && <CopyButton t={t} value={d.css} label={L("Copiar CSS", "Copy CSS")} />}
          {d.usage && <CopyButton t={t} value={d.usage} label={L("Copiar código", "Copy code")} />}
          {d.cite && <CopyButton t={t} value={d.cite} label={L("Copiar cita", "Copy citation")} />}
        </div>}
        {url && <iframe key={url} id="recipe-preview" title={chosen.title} src={url} className="w-full rounded-md border" style={{ borderColor: "var(--line)", height: 360 }} />}
        {d?.kind === "texture" && url && d.controls?.map((c) => <label key={c.key} className="label">{(lang === "en" && c.label_en) || c.label}
          <input type="range" className="w-full" min={c.min} max={c.max} step={c.step} defaultValue={c.default}
            onChange={(e) => document.getElementById("recipe-preview")?.contentDocument?.querySelector(".stage")?.style.setProperty(c.key, e.target.value)} /></label>)}
        {facts.map(([name, value]) => <div key={name} className="text-[13px] break-words"><b>{name}:</b> {text(value)}</div>)}
        {d?.steps && <ol className="list-decimal pl-5 text-[13px]">{d.steps.map((s) => <li key={s}>{s}</li>)}</ol>}
        {d?.standard && <ul className="list-disc pl-5 text-[13px]">{d.standard.map((s) => <li key={s.id || s.es}>{(lang === "en" && s.en) || s.es}</li>)}</ul>}
        {(d?.css || d?.usage) && <pre className="mono" style={{ whiteSpace: "pre-wrap" }}>{d.css || d.usage}</pre>}
      </div>}
    </div>
  </div>;
}
