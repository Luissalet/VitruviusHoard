import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import "./cover.css";

function CoverFrame({ es, html, children }) {
  const box = useRef(null);
  const [available, setAvailable] = useState(0);
  const [phone, setPhone] = useState(false);
  const width = phone ? 390 : 1280;
  const height = phone ? 844 : 820;
  const scale = Math.min(available / width, phone ? .65 : 1);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setAvailable(entry.contentRect.width));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);
  return <div className="cover-frame" ref={box}>
    <div className="cover-sizes">
      <button type="button" className="btn" aria-pressed={!phone} onClick={() => setPhone(false)}>
        {es ? "Escritorio" : "Desktop"}
      </button>
      <button type="button" className="btn" aria-pressed={phone} onClick={() => setPhone(true)}>
        {es ? "Móvil" : "Mobile"}
      </button>
      {children}
    </div>
    <div className="cover-stage">
      <div style={{ width: width * scale, height: height * scale }}>
        {html && <iframe title={es ? "Vista previa de portada" : "Cover preview"} sandbox="" srcDoc={html}
          style={{ width, height, transform: "scale(" + scale + ")" }} />}
      </div>
    </div>
  </div>;
}

const nextSeed = seed => String(Number(seed) % 9999 + 1);

export function useCoverDrafts(lang) {
  const [active, select] = useState("A");
  const [drafts, setDrafts] = useState({ A: { scene: "coast", seed: "1", locale: lang, name: "", description: "" } });
  const draft = drafts[active];
  function update(patch) {
    setDrafts(current => ({ ...current, [active]: { ...current[active], ...patch } }));
  }
  function compare() {
    setDrafts({ A: draft, B: { ...draft, seed: nextSeed(draft.seed) } });
    select("B");
  }
  return { active, select, draft, drafts, update, compare };
}

export default function CanvasCover({ es, state, onCreate }) {
  const { active, select, draft, drafts, update, compare } = state;
  const { scene, seed, locale, name, description } = draft;
  const [previews, setPreviews] = useState({});
  const [retry, setRetry] = useState(0);
  const valid = /^\d{1,4}$/.test(seed) && Number(seed) > 0;
  const key = JSON.stringify({ cover: { scene, seed: Number(seed) }, lang: locale, name, description, include_html: true });
  const preview = previews[active];
  const ready = valid && preview?.key === key && preview?.retry === retry;
  useEffect(() => {
    if (!valid || ready) return;
    let current = true;
    const timer = setTimeout(async () => {
      let result;
      try {
        result = { data: await api.appCoverPreview(JSON.parse(key)) };
      } catch (issue) {
        result = { error: issue.message };
      }
      if (current) setPreviews(old => ({ ...old, [active]: { ...result, key, retry } }));
    }, 170);
    return () => { current = false; clearTimeout(timer); };
  }, [key, active, valid, ready, retry]);

  return <form className="cover-form" onSubmit={event => {
    event.preventDefault();
    if (ready && preview.data) onCreate(preview.data.create);
  }}>
    <div className="cover-fields">
      <label className="label">{es ? "Paisaje" : "Landscape"}
        <select className="field" value={scene} onChange={event => update({ scene: event.target.value })}>
          <option value="coast">{es ? "Costa" : "Coast"}</option>
          <option value="peaks">{es ? "Cumbres" : "Peaks"}</option>
        </select>
      </label>
      <div className="cover-seed">
        <label className="label">{es ? "Variación" : "Variation"}
          <input className="field" type="number" min={1} max={9999} required value={seed} aria-invalid={!valid}
            onChange={event => update({ seed: event.target.value })} />
        </label>
        <button type="button" className="btn" onClick={() => update({ seed: valid ? nextSeed(seed) : "1" })}>
          {es ? "Otra ilustración" : "Next illustration"}
        </button>
      </div>
      {!valid && <span role="alert">{es ? "Escribe un número del 1 al 9999." : "Enter a number from 1 to 9999."}</span>}
      <label className="label">{es ? "Idioma de la portada" : "Cover language"}
        <select className="field" value={locale} onChange={event => update({ locale: event.target.value })}>
          <option value="es" lang="es">Español</option><option value="en" lang="en">English</option>
        </select>
      </label>
      <label className="label">{es ? "Título" : "Title"}
        <input className="field" value={name} maxLength={160} placeholder={preview?.data?.create.name}
          onChange={event => update({ name: event.target.value })} />
      </label>
      <label className="label">{es ? "Introducción" : "Introduction"}
        <textarea className="field" value={description} maxLength={2000} rows={4} placeholder={preview?.data?.create.description}
          onChange={event => update({ description: event.target.value })} />
      </label>
      {(!name.trim() || !description.trim()) && <button className="btn" type="button" disabled={!ready || !preview.data}
        onClick={() => update({ name: name.trim() || preview.data.create.name, description: description.trim() || preview.data.create.description })}>
        {es ? "Rellenar con el ejemplo" : "Fill empty fields from example"}
      </button>}
      <p className="help">{es ? "Para recuperar una ilustración, elige el mismo paisaje y número. Deja los textos vacíos para usar los ejemplos."
        : "Use the same landscape and number to recreate an illustration. Leave text blank to use the examples."}</p>
      {ready && preview.error && <div role="alert">{preview.error} <button type="button" className="btn"
        onClick={() => setRetry(n => n + 1)}>{es ? "Reintentar" : "Retry"}</button></div>}
      <button className="btn btn-primary" type="submit" disabled={!ready || !preview.data}>
        {valid && !ready ? (es ? "Actualizando…" : "Updating…") : drafts.B
          ? (es ? "Crear opción " : "Create option ") + active
          : (es ? "Crear y abrir en el lienzo" : "Create and open canvas")}
      </button>
    </div>
    <CoverFrame es={es} html={preview?.data?.html}>
      {drafts.B ? <div role="group" aria-label={es ? "Comparar portadas" : "Compare covers"}>
        {Object.keys(drafts).map(slot => <button key={slot} type="button" className="btn" aria-pressed={active === slot}
          onClick={() => select(slot)}>{es ? "Opción" : "Option"} {slot}</button>)}
      </div> : <button type="button" className="btn" disabled={!ready || !preview.data} onClick={compare}>
        {es ? "Comparar otra versión" : "Compare another version"}
      </button>}
    </CoverFrame>
  </form>;
}
