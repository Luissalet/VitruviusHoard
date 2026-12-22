import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { frameRequest } from "../pages/projectLivePreview.js";
import { savedPair, TypefaceLabel, TypefaceMixer, TypefaceSamples, TypefaceStatus } from "./CanvasTypefaces.jsx";
import PaletteSource from "./PaletteSource.jsx";
import "./palette.css";

const english = { Tinta: "Ink", Cuaderno: "Notebook", Calma: "Calm", Nocturno: "Nocturne",
  Taller: "Workshop", Huerto: "Orchard", Puerto: "Harbor", Cívico: "Civic" };

function useTrial(frameRef, data, choice, attemptId) {
  const [result, setResult] = useState(null);
  useEffect(() => {
    setResult(null);
    if (!choice) return;
    const frame = frameRef.current;
    const controller = new AbortController();
    const { signal } = controller;
    const clear = () => frame?.contentDocument?.URL !== "about:blank" && frame?.contentWindow?.postMessage({
      hoardDock: 1, type: "canvas/palette", revision: data.revision, values: null,
    }, new URL(frame.src).origin);
    let request = 0;
    async function tryStyle() {
      const current = ++request;
      setResult(null);
      const fonts = choice.families && Object.fromEntries(choice.families.map(name => [name, data.fonts[name]]));
      const stale = () => signal.aborted || current !== request || frameRef.current !== frame;
      let response;
      // Font loading or a busy frame can outlast an acknowledgement. Replaying a
      // trial restores the previous sheet first. Never retry a rejected change.
      for (let attempt = 0; attempt < (fonts ? 2 : 1); ++attempt) {
        if (attempt) setResult({ choice, retrying: true });
        const connected = frame && await frameRequest(frame, frame.src, "canvas/state", {}, signal, 2500);
        if (stale()) return;
        response = connected && await frameRequest(frame, frame.src, "canvas/palette",
          {revision: data.revision, file: data.file, current: data.current.values || data.current,
            values: choice.values, fonts}, signal, fonts ? 6000 : 2500);
        if (stale()) return;
        if (response != null) break;
      }
      const applied = response?.applied === true;
      if (!applied) clear();
      setResult({ choice, applied, response });
    }
    const observer = data.fonts && frame ? new ResizeObserver(tryStyle) : null;
    if (observer) observer.observe(frame);
    else void tryStyle();
    frame?.addEventListener("load", tryStyle);
    return () => {
      controller.abort();
      observer?.disconnect();
      frame?.removeEventListener("load", tryStyle);
      clear();
    };
  }, [choice, data, frameRef, attemptId]);
  return result?.choice === choice ? result : null;
}

function Swatch({ colors }) {
  const [paper, ink, accent] = colors;
  return <span className="palette-sample" aria-hidden="true" style={{ backgroundColor: paper, color: ink }}>
    Aa<i style={{backgroundColor: accent}} />
  </span>;
}

function Options({ id, data, frameRef, es, save, close, saving }) {
  const type = Boolean(data.fonts);
  const current = type ? {values: data.current} : data.current;
  const same = row => Object.keys(current.values).every(key => current.values[key] === row.values[key]);
  const saved = data.options.find(same) || (type && savedPair(data));
  const initialScheme = saved?.scheme || current.values["color-scheme"] || "light";
  const [scheme, setScheme] = useState(initialScheme);
  const strip = useRef(null);
  const [preset, setPreset] = useState(null);
  const [custom, setCustom] = useState(false);
  const [sample, setSample] = useState(null);
  const proposed = custom ? sample?.find(row => row.scheme === scheme) : preset;
  const picked = proposed && !same(proposed) ? proposed : null;
  const [original, setOriginal] = useState(false);
  const options = type ? data.options : data.options.filter(row => row.scheme === scheme);
  const choice = picked && !original ? picked : null;
  const [mixing, setMixing] = useState(false);
  const [attemptId, setAttemptId] = useState(0);
  const trial = useTrial(frameRef, data, choice, attemptId);
  const applied = trial?.applied;
  const shown = choice || current;
  useEffect(() => {
    const list = strip.current;
    if (!list) return;
    const reveal = () => {
      const selected = list.querySelector('[aria-pressed="true"]');
      if (!selected) return;
      const box = selected.getBoundingClientRect();
      list.scrollLeft += box.left + box.width / 2 - list.getBoundingClientRect().left - list.clientWidth / 2;
    };
    const observer = new ResizeObserver(reveal);
    observer.observe(list);
    reveal();
    return () => observer.disconnect();
  }, [choice, scheme, custom, mixing]);
  const choose = row => {
    const named = type && data.options.find(pair => Object.keys(pair.values).every(k => pair.values[k] === row.values[k]));
    setPreset(same(row) ? null : named || row);
    setOriginal(false);
  };
  function changeScheme(mode) {
    if (mode === scheme) return;
    setOriginal(false);
    setScheme(mode);
    if (custom) return;
    const next = data.options.filter(row => row.scheme === mode);
    const index = options.indexOf(picked || saved);
    choose(next[Math.max(0, index)]);
  }

  const presets = <div className="palette-options" ref={strip} role="group"
      aria-label={type ? (es ? "Combinaciones de fuentes" : "Font pairs") : es ? "Paletas de color" : "Colour palettes"}>
      {options.map(row => <button type="button" key={row.id} disabled={saving}
        aria-pressed={choice ? choice === row : same(row)} onClick={() => choose(row)}>
        {type ? <TypefaceLabel {...{row, es}}/> : <><Swatch colors={row.swatches}/>{es ? row.name : english[row.name] || row.name}</>}
      </button>)}
    </div>;

  return <>
    {type ? <TypefaceSamples fonts={data.fonts}/> : <div className="palette-switch">
      {["light", "dark"].map(mode => <button key={mode} type="button" aria-pressed={scheme === mode}
        disabled={saving} onClick={() => changeScheme(mode)}>
        {mode === "light" ? (es ? "Clara" : "Light") : (es ? "Oscura" : "Dark")}
      </button>)}
      <button type="button" disabled={saving} aria-pressed={custom} onClick={() => {
        setOriginal(false);
        setSample(null);
        if (custom) setScheme(preset?.scheme || initialScheme);
        setCustom(!custom);
      }}>{es ? "Mi color" : "Custom"}</button>
    </div>}
    {custom ? <PaletteSource {...{id, data, es, saving}}
      onSample={pair => { setOriginal(false); setSample(pair); }} /> :
      type && data.faces ? <div className="typeface-choices" data-mixing={mixing || undefined}>
        {mixing ? <TypefaceMixer {...{data, es, saving, choose}} values={picked?.values || data.current}/> : presets}
        <button className="btn btn-sm" type="button" disabled={saving} onClick={() => setMixing(!mixing)}>
          {mixing ? (es ? "Ver parejas" : "Show pairs") : (es ? "Combinar" : "Mix fonts")}
        </button>
      </div> : presets}
    <div className="palette-actions">
      {type && applied === false && !trial.response && <button className="btn btn-sm" type="button"
        disabled={saving} onClick={() => setAttemptId(n => n + 1)}>{es ? "Reintentar" : "Retry preview"}</button>}
      <button className="btn btn-sm" type="button" disabled={saving || !picked} aria-pressed={original}
        onClick={() => setOriginal(!original)}>{original ? (es ? "Ver propuesta" : "Show preview")
        : (es ? "Ver guardada" : "Show saved")}</button>
      <button className="btn btn-sm btn-primary" type="button" disabled={saving || !choice || !applied}
        onClick={() => save(choice.id)}>{type ? (es ? "Aplicar fuentes" : "Apply fonts") : es ? "Aplicar paleta" : "Apply palette"}</button>
      <button className="btn btn-sm" type="button" disabled={saving} onClick={close}>{es ? "Cancelar" : "Cancel"}</button>
    </div>
    {type ? <TypefaceStatus {...{choice, saved, trial, es}}/> : <div className="palette-status" role="status">
      <Swatch colors={shown.swatches}/>
      {choice && applied === false ? <span role="alert">{es ?
        "Esta página no admite la prueba. Revisa las variables de color y las hojas de estilo." :
        "Cannot preview this page. Check its colour variables and stylesheets."}</span> :
        <><strong>{!choice ? (es ? "Guardada" : "Saved") : applied
          ? (es ? "Vista previa sin guardar" : "Unsaved preview") : (es ? "Probando…" : "Trying…")}</strong>
          <span>{es ? "Contraste con el fondo" : "Contrast on background"}, {es ? "Texto" : "Text"} {shown.ratios.text}∶1
            {", "}{es ? "Acento" : "Accent"} {shown.ratios.accent}∶1</span></>}
      {choice?.seed && <span className="palette-result">
        {choice.adjusted ? (es ? "Acento ajustado por contraste" : "Accent adjusted for contrast") :
          (es ? "Acento original" : "Original accent")} <b>{choice.swatches[2]}</b>
      </span>}
      <span>{es ? "Se conservan las imágenes y los colores locales." : "Images and local colours stay as they are."}</span>
    </div>}
  </>;
}

export default function CanvasPalette({ project, frameRef, es, notify, onSaved }) {
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const trigger = useRef(null);
  const typeTrigger = useRef(null);
  const type = open === "type";
  const { id, revision } = project;

  useEffect(() => {
    if (!open) return;
    let active = true;
    setError("");
    (type ? api.appTypefaces(id) : api.appPalette(id)).then(result => {
      if (!active) return;
      if (result.revision !== revision) setError(es ? "La página cambió. Vuelve a abrir el panel."
        : "The page changed. Reopen the panel.");
      else setData(result);
    }, reason => { if (active) setError(reason.message); });
    return () => { active = false; };
  }, [open, id, revision, es]);

  function close() {
    setOpen(false);
    setData(null);
    (type ? typeTrigger : trigger).current?.focus();
  }

  function toggle(panel) {
    if (open === panel) return close();
    setData(null);
    setError("");
    setOpen(panel);
  }

  async function save(choice) {
    if (saving) return;
    setSaving(true);
    setError("");
    try {
      const apply = type ? api.applyTypefaces : api.applyPalette;
      await apply(id, { choice, expected_revision: revision, lang: es ? "es" : "en" });
      close();
      notify(type ? (es ? "Tipografía guardada. Puedes deshacer el cambio." : "Fonts saved. You can undo this change.") :
        es ? "Paleta guardada. Puedes deshacer el cambio." : "Palette saved. You can undo this change.");
      onSaved();
    } catch (reason) { setError(reason.message); }
    finally { setSaving(false); }
  }

  return <>
    <button ref={trigger} className="btn btn-sm palette-toggle" type="button" disabled={saving}
      aria-expanded={open === "color"} aria-controls={open === "color" ? "canvas-palette" : undefined} onClick={() => toggle("color")}>
      <i aria-hidden="true"/>{es ? "Paleta" : "Palette"}
    </button>
    {project.typeface_file && <button ref={typeTrigger} className="btn btn-sm palette-toggle" type="button" disabled={saving}
      aria-expanded={type} aria-controls={type ? "canvas-typefaces" : undefined} onClick={() => toggle("type")}>
      <span className="typeface-mark" data-look="content" aria-hidden="true">Aa</span>{es ? "Tipografía" : "Typefaces"}
    </button>}
    {open && <section id={type ? "canvas-typefaces" : "canvas-palette"} className="canvas-palette"
      aria-label={type ? (es ? "Tipografía del proyecto" : "Project typefaces") : es ? "Paleta del proyecto" : "Project palette"}
      onKeyDown={event => {
        if (event.key === "Escape" && !saving) { event.stopPropagation(); close(); }
      }}>
      {data && data.revision === revision && <Options key={id + revision} {...{id, data, frameRef, es, save, close, saving}} />}
      {!data && !error && <span role="status">{es ? "Cargando…" : "Loading…"}</span>}
      {error && <span role="alert">{error}</span>}
    </section>}
  </>;
}
