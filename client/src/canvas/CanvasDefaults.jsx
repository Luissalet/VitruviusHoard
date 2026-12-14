import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import "./defaults.css";

function Pattern({ value, es }) {
  const { rows, bpm, swing, mute } = value;
  const muted = [...mute].filter(bit => bit === "1").length;
  const hits = rows.reduce((total, row, i) => total + (mute[i] === "1" ? 0 : row.replaceAll("0", "").length), 0);
  const trackNames = es ? ["Bombo", "Caja", "Charles", "Clave"] : ["Kick", "Snare", "Hi-hat", "Clave"];
  const description = rows.map((row, i) => {
    const beats = [...row].map((level, step) => level === "0" ? "" :
      (step + 1) + (level === "2" ? (es ? " acento" : " accent") : "")).filter(Boolean);
    const quiet = mute[i] === "1" ? (es ? " (silenciada)" : " (muted)") : "";
    return trackNames[i] + quiet + " · " + (beats.join(", ") || (es ? "vacía" : "empty"));
  });
  return <>
    <svg viewBox="0 0 320 106" role="img" aria-label={description.join(". ")}>
      {rows.map((row, i) => <g key={i} transform={`translate(0 ${i * 25 + 6})`}>
        {[...row].map((level, step) => <rect key={step} x={step * 20 + 1} width="16" height="19" rx="3"
          fill={level === "0" ? "#293643" : level === "2" ? "#fff4db" : "#ff865d"} opacity={mute[i] === "1" ? .55 : 1}/>)}
        {mute[i] === "1" && <path d="M1 9.5H317" stroke="white" strokeWidth="2"/>}
      </g>)}
    </svg>
    <p>{bpm} BPM · Swing {swing} %</p>
    <p>{es ? `Golpes audibles · ${hits}` : `Audible hits · ${hits}`}</p>
    <p>{es ? `Pistas silenciadas · ${muted}` : `Muted tracks · ${muted}`}</p>
  </>;
}

function Floor({ value, footprints, es }) {
  const { room, plan, grid } = value;
  const { w, d, items, rug } = room;
  const finish = ["#cf6945", "#7c906e", "#eadbc0", "#367578", "#925631", "#364043"];
  const pieces = es ? ["Sofá", "Butaca", "Mesa", "Aparador", "Planta", "Lámpara"]
    : ["Sofa", "Armchair", "Table", "Sideboard", "Plant", "Lamp"];
  const description = items.map(({ kind, x, y, r, finish: colour }) =>
    `${pieces[kind]} · X ${x} cm, Y ${y} cm, ${r * 90}°, ${es ? "acabado" : "finish"} ${colour + 1}`);
  return <>
    <svg viewBox={`-5 -5 ${w + 10} ${d + 10}`} role="img"
      aria-label={description.join(". ") || (es ? "Sala vacía" : "Empty room")}>
      <rect width={w} height={d} fill="#f3eadc" stroke="#fff" strokeWidth="5"/>
      {rug && <rect x={w / 2 - 130} y={d / 2 - 100} width="260" height="200" rx="8" fill="#d9b794"/>}
      {items.map(({ x, y, kind, r, finish: colour }, index) => {
        const [a, b] = footprints[kind];
        const width = r % 2 ? b : a, height = r % 2 ? a : b;
        return <g key={index} transform={`translate(${x + width / 2} ${y + height / 2}) rotate(${r * 90})`}>
          <rect x={-a / 2} y={-b / 2} width={a} height={b} rx="7" stroke="#352e26" strokeWidth="3" fill={finish[colour]}/>
          <rect x={-a / 4} y={8 - b / 2} width={a / 2} height="8" rx="3" fill="white"/>
        </g>;
      })}
    </svg>
    <p>{w} × {d} cm · {es ? `Muebles · ${items.length}` : `Pieces · ${items.length}`}</p>
    <p>{plan ? (es ? "Planta" : "Plan") : (es ? "Volumen" : "Volume")}
      {grid && (es ? " · Cuadrícula" : " · Grid")}</p>
    <p>{rug ? (es ? "Con alfombra" : "Rug on") : (es ? "Sin alfombra" : "Rug off")}</p>
  </>;
}

export default function CanvasDefaults({ project, es, notify, onSaved }) {
  const dialog = useRef(null);
  const request = useRef(0);
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  useEffect(() => () => { request.current++; }, []);
  const title = es ? "Inicio de la app" : "Starting state";
  const { id, revision, template, files } = project;
  if (!["pulso", "estancia"].includes(template) || !files?.[`assets/${template}.js`]?.includes(".vitruviusStart")) return null;

  async function compare() {
    const current = ++request.current;
    setSnapshot(null);
    setError("");
    if (!dialog.current.open) dialog.current.showModal();
    try {
      const result = await api.appStartSettings(id);
      if (current !== request.current) return;
      if (result.revision !== revision || result.template !== template) {
        setError(es ? "La vista previa cambió. Vuelve a abrir el inicio." : "The preview changed. Reopen Starting state.");
      } else setSnapshot(result);
    } catch (reason) {
      if (current === request.current) setError(reason.message);
    }
  }

  async function save(settings) {
    setSaving(true);
    try {
      await api.saveStartSettings(id, {expected_revision: revision, start_settings: settings});
      dialog.current?.close();
      notify(es ? "Inicio guardado. Puedes deshacerlo desde el lienzo." : "Starting state saved. Use Canvas undo to revert.");
      onSaved();
    } catch (reason) {
      setError(reason.message);
      setSnapshot(null);
    } finally { setSaving(false); }
  }

  return <>
    <button className="btn btn-sm" type="button" aria-haspopup="dialog" onClick={compare}>{title}</button>
    <dialog className="canvas-defaults" aria-labelledby="canvas-default-title" ref={dialog}
      onCancel={event => { if (saving) event.preventDefault(); }} onClose={() => { request.current++; }}>
      <h2 id="canvas-default-title">{title}</h2>
      <p>{es ? "Elige cómo se abrirán el proyecto y su ZIP. Guardar recarga la vista previa y reinicia el historial de la sesión."
        : "Choose how the project and its ZIP open. Saving reloads the preview and resets the session history."}</p>
      {error ? <p role="alert">{error}</p> : !snapshot ? <p role="status">{es ? "Leyendo la sesión…" : "Reading session…"}</p> : <>
        <div className="defaults-pair">
          {["saved_settings", "start_settings"].map((key, index) => <section key={key}>
            <h3>{index ? (es ? "Sesión actual" : "Current session") : (es ? "Inicio guardado" : "Saved start")}</h3>
            {template === "pulso" ? <Pattern value={snapshot[key]} es={es}/>
              : <Floor value={snapshot[key]} footprints={snapshot.footprints} es={es}/>}
          </section>)}
        </div>
        {!snapshot.changed && <p role="status">{es ? "La sesión coincide con el inicio." : "The session matches the saved start."}</p>}
      </>}
      <div className="defaults-actions">
        <button className="btn" type="button" disabled={saving} onClick={() => dialog.current.close()}>{es ? "Cancelar" : "Cancel"}</button>
        {error && <button className="btn" type="button" onClick={compare}>{es ? "Reintentar" : "Retry"}</button>}
        {snapshot && !snapshot.uses_example && <button className="btn" type="button" disabled={saving}
          onClick={() => save({})}>{es ? "Restaurar ejemplo" : "Restore example"}</button>}
        {snapshot && <button className="btn btn-primary" type="button" disabled={saving || !snapshot.changed}
          onClick={() => save(snapshot.start_settings)}>{es ? "Usar sesión actual" : "Use current session"}</button>}
      </div>
    </dialog>
  </>;
}
