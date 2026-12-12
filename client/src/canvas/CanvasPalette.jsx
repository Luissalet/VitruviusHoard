import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { frameRequest } from "../pages/projectLivePreview.js";
import "./palette.css";

const english = { Tinta: "Ink", Cuaderno: "Notebook", Calma: "Calm", Nocturno: "Nocturne",
  Taller: "Workshop", Huerto: "Orchard", Puerto: "Harbor", Cívico: "Civic" };

function useTrial(frameRef, data, choice) {
  const [result, setResult] = useState(null);
  useEffect(() => {
    setResult(null);
    if (!choice) return;
    const frame = frameRef.current;
    const controller = new AbortController();
    const { signal } = controller;
    const clear = () => frame?.contentWindow?.postMessage({
      hoardDock: 1, type: "canvas/palette", revision: data.revision, values: null,
    }, new URL(frame.src).origin);
    let request = 0;
    async function tryColors() {
      const current = ++request;
      setResult(null);
      const connected = frame && await frameRequest(frame, frame.src, "canvas/state", {}, signal, 2500);
      if (signal.aborted || current !== request) return;
      const response = connected && await frameRequest(frame, frame.src, "canvas/palette",
        {revision: data.revision, file: data.file, current: data.current.values, values: choice.values}, signal, 2500);
      if (signal.aborted || current !== request) return;
      const applied = response?.applied === true && frameRef.current === frame;
      if (!applied) clear();
      setResult({ choice, applied });
    }
    void tryColors();
    frame?.addEventListener("load", tryColors);
    return () => {
      controller.abort();
      frame?.removeEventListener("load", tryColors);
      clear();
    };
  }, [choice, data, frameRef]);
  return result?.choice === choice ? result.applied : null;
}

function Swatch({ colors }) {
  const [paper, ink, accent] = colors;
  return <span className="palette-sample" aria-hidden="true" style={{ backgroundColor: paper, color: ink }}>
    Aa<i style={{backgroundColor: accent}} />
  </span>;
}

function Options({ data, frameRef, es, save, close, saving }) {
  const current = data.current;
  const same = row => Object.keys(current.values).every(key => current.values[key] === row.values[key]);
  const saved = data.options.find(same);
  const [scheme, setScheme] = useState(saved?.scheme || current.values["color-scheme"] || "light");
  const strip = useRef(null);
  const [picked, setPicked] = useState(null);
  const [original, setOriginal] = useState(false);
  const options = data.options.filter(row => row.scheme === scheme);
  const choice = picked && !original ? picked : null;
  const applied = useTrial(frameRef, data, choice);
  const shown = choice || current;
  useEffect(() => {
    const list = strip.current;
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
  }, [choice, scheme]);
  const choose = row => {
    setPicked(same(row) ? null : row);
    setOriginal(false);
  };
  function changeScheme(mode) {
    if (mode === scheme) return;
    const next = data.options.filter(row => row.scheme === mode);
    const index = options.indexOf(picked || saved);
    setScheme(mode);
    choose(next[Math.max(0, index)]);
  }

  return <>
    <div className="palette-switch">
      {["light", "dark"].map(mode => <button key={mode} type="button" aria-pressed={scheme === mode}
        disabled={saving} onClick={() => changeScheme(mode)}>
        {mode === "light" ? (es ? "Clara" : "Light") : (es ? "Oscura" : "Dark")}
      </button>)}
    </div>
    <div className="palette-options" ref={strip} role="group" aria-label={es ? "Paletas de color" : "Colour palettes"}>
      {options.map(row => <button type="button" key={row.id} disabled={saving}
        aria-pressed={choice ? choice === row : same(row)} onClick={() => choose(row)}>
        <Swatch colors={row.swatches}/>{es ? row.name : english[row.name] || row.name}
      </button>)}
    </div>
    <div className="palette-actions">
      <button className="btn btn-sm" type="button" disabled={saving || !picked} aria-pressed={original}
        onClick={() => setOriginal(!original)}>{original ? (es ? "Ver propuesta" : "Show preview")
        : (es ? "Ver guardada" : "Show saved")}</button>
      <button className="btn btn-sm btn-primary" type="button" disabled={saving || !choice || !applied}
        onClick={() => save(choice.id)}>{es ? "Aplicar paleta" : "Apply palette"}</button>
      <button className="btn btn-sm" type="button" disabled={saving} onClick={close}>{es ? "Cancelar" : "Cancel"}</button>
    </div>
    <div className="palette-status" role="status">
      <Swatch colors={shown.swatches}/>
      {choice && applied === false ? <span role="alert">{es ?
        "Esta página no admite la prueba. Revisa las variables de color y las hojas de estilo." :
        "Cannot preview this page. Check its colour variables and stylesheets."}</span> :
        <><strong>{!choice ? (es ? "Guardada" : "Saved") : applied
          ? (es ? "Vista previa sin guardar" : "Unsaved preview") : (es ? "Probando…" : "Trying…")}</strong>
          <span>{es ? "Contraste con el fondo" : "Contrast on background"} · {es ? "Texto" : "Text"} {shown.ratios.text}∶1
            {" · "}{es ? "Acento" : "Accent"} {shown.ratios.accent}∶1</span></>}
      <span>{es ? "Se conservan las imágenes y los colores locales." : "Images and local colours stay as they are."}</span>
    </div>
  </>;
}

export default function CanvasPalette({ project, frameRef, es, notify, onSaved }) {
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const trigger = useRef(null);
  const { id, revision } = project;

  useEffect(() => {
    if (!open) return;
    let active = true;
    setError("");
    api.appPalette(id).then(result => {
      if (!active) return;
      if (result.revision !== revision) setError(es ? "La página cambió. Vuelve a abrir la paleta."
        : "The page changed. Reopen the palette.");
      else setData(result);
    }, reason => { if (active) setError(reason.message); });
    return () => { active = false; };
  }, [open, id, revision, es]);

  function close() {
    setOpen(false);
    setData(null);
    trigger.current?.focus();
  }

  async function save(choice) {
    if (saving) return;
    setSaving(true);
    setError("");
    try {
      await api.applyPalette(id, { choice, expected_revision: revision, lang: es ? "es" : "en" });
      close();
      notify(es ? "Paleta guardada. Puedes deshacer el cambio." : "Palette saved. You can undo this change.");
      onSaved();
    } catch (reason) { setError(reason.message); }
    finally { setSaving(false); }
  }

  return <>
    <button ref={trigger} className="btn btn-sm palette-toggle" type="button" disabled={saving}
      aria-expanded={open} aria-controls={open ? "canvas-palette" : undefined} onClick={() => open ? close() : setOpen(true)}>
      <i aria-hidden="true"/>{es ? "Paleta" : "Palette"}
    </button>
    {open && <section id="canvas-palette" className="canvas-palette" aria-label={es ? "Paleta del proyecto" : "Project palette"}
      onKeyDown={event => {
        if (event.key === "Escape" && !saving) { event.stopPropagation(); close(); }
      }}>
      {data && <Options {...{data, frameRef, es, save, close, saving}} />}
      {!data && !error && <span role="status">{es ? "Cargando colores…" : "Loading colours…"}</span>}
      {error && <span role="alert">{error}</span>}
    </section>}
  </>;
}
