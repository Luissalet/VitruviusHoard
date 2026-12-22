import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import "./programme.css";

const bands = ["A–C", "D–F", "G–H"];
const rows = Array.from("ABCDEFGH", row => Array.from({ length: 10 }, (_, i) => row + (i + 1)));
const all = rows.flat();
const audience = show => new Set(show?.taken.split(/\s+/).filter(Boolean));
const same = (a, b) => JSON.stringify(a, ["prices", "performances", "label", "taken"]) ===
  JSON.stringify(b, ["prices", "performances", "label", "taken"]);

function Seating({ show, onChange, es }) {
  const [cursor, setCursor] = useState("A1");
  const occupied = audience(show);
  function toggle(seats) {
    const remove = seats.every(seat => occupied.has(seat));
    const next = new Set(occupied);
    seats.forEach(seat => remove ? next.delete(seat) : next.add(seat));
    onChange({ taken: all.filter(seat => next.has(seat)).join(" ") });
  }

  function move(event, seat) {
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowUp: -10, ArrowDown: 10 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = all[all.indexOf(seat) + step];
    if (next && (Math.abs(step) > 1 || seat[0] === next[0])) {
      event.currentTarget.closest(".programme-map").querySelector('[data-seat="' + next + '"]').focus();
    }
  }

  return <section className="programme-hall" aria-labelledby="programme-occupied">
    <div className="programme-bar">
      <strong id="programme-occupied" aria-live="polite">
        {es ? `${occupied.size} de 80 ocupadas` : `${occupied.size} of 80 occupied`}
      </strong>
      <button type="button" className="btn btn-sm" onClick={() => toggle(all)}>
        {occupied.size === 80 ? (es ? "Liberar todas" : "Free all") : (es ? "Completar sala" : "Fill hall")}
      </button>
    </div>
    <div className="programme-stage">{es ? "Escenario" : "Stage"}</div>
    <div className="programme-map">
      {rows.map(seats => {
        const letter = seats[0][0];
        const full = seats.every(seat => occupied.has(seat));
        const action = full ? (es ? "Liberar fila " : "Free row ") : (es ? "Ocupar fila " : "Fill row ");
        return <div key={letter} className="programme-row">
          <button type="button" className="programme-letter" title={action + letter}
            aria-label={action + letter} onClick={() => toggle(seats)}>{letter}</button>
          {seats.map(seat => <button key={seat} type="button" data-seat={seat} aria-label={seat}
            tabIndex={cursor === seat ? 0 : -1} aria-pressed={occupied.has(seat)} onFocus={() => setCursor(seat)}
            onKeyDown={event => move(event, seat)} onClick={() => toggle([seat])}>
            {seat.slice(1)}
          </button>)}
        </div>;
      })}
    </div>
    <div className="programme-key">
      <span>{es ? "Libre" : "Free"}</span><span>{es ? "Ocupada" : "Occupied"}</span>
    </div>
    <p>{es ? "Pulsa una butaca o la letra de una fila para cambiar su estado. Usa las flechas y la barra espaciadora."
      : "Toggle a seat or a whole row by its letter. Use the arrow keys and Space to select seats."}</p>
  </section>;
}

function Changes({ draft, saved, es }) {
  const prior = saved.performances;
  const tr = (spanish, english) => es ? spanish : english;
  return <details className="programme-changes">
    <summary>{tr("Comparar con lo guardado", "Compare with saved programme")}</summary>
    {draft.prices.map((price, i) => Number(price) !== saved.prices[i] &&
      <p key={bands[i]}>{bands[i]} · {saved.prices[i]} € → {price} €</p>)}
    {draft.performances.map((show, i) => {
      const previous = prior[show.from];
      if (i === show.from && same(previous, show)) return null;
      const old = audience(previous), now = audience(show);
      const added = all.filter(s => now.has(s) && !old.has(s));
      const freed = all.filter(s => old.has(s) && !now.has(s));
      const move = !previous ? tr("Nueva", "New") : show.from !== i ? (show.from + 1) + " →" : "";
      return <p key={i}>
        {move} {i + 1} · {previous && previous.label !== show.label && previous.label + " → "}{show.label}
        {added.length > 0 && <span>{tr("Ocupadas", "Occupied")} · {added.join(" ")}</span>}
        {freed.length > 0 && <span>{tr("Liberadas", "Freed")} · {freed.join(" ")}</span>}
      </p>;
    })}
    {prior.map((show, i) => !draft.performances.some(entry => entry.from === i) &&
      <p key={i}>{tr("Eliminada", "Removed")} {i + 1} · {show.label}</p>)}
  </details>;
}

function ProgrammeForm({ snapshot, es, saving, save, conflict }) {
  const saved = snapshot.start_settings;
  // Track the original slot through moves and renames. Only the two public fields go into the ZIP.
  const withOrigin = data => ({ ...data, performances: data.performances.map(show => ({
    ...show, from: saved.performances.findIndex(item => item.label === show.label),
  })) });
  const [history, setHistory] = useState([]);
  const [draft, setDraft] = useState(() => withOrigin(saved));
  const [index, setIndex] = useState(0);
  const { prices, performances } = draft;
  const show = performances[index];
  const tr = (spanish, english) => es ? spanish : english;
  const labels = performances.map(entry => entry.label.trim());
  const badShow = labels.findIndex((label, i) => !label || labels.indexOf(label) !== i);
  const badPrice = value => !/^\d{1,4}$/.test(String(value));
  const priceError = prices.some(badPrice);
  const updated = { prices: prices.map(Number), performances: performances.map(({ label, taken }) => ({ label, taken })) };
  const changed = !same(updated, saved);
  const invalid = badShow !== -1 || priceError;

  function edit(value, next = index) {
    setHistory(items => [...items.slice(-99), { draft, index }]);
    setDraft(value);
    setIndex(next);
  }
  function changeShow(patch) {
    edit({ ...draft, performances: performances.map((item, i) => i === index ? { ...item, ...patch } : item) });
  }
  function add() {
    const prefix = tr("Función ", "Show ");
    let number = performances.length + 1;
    while (labels.includes(prefix + number)) number++;
    edit({ ...draft, performances: [...performances, { label: prefix + number, taken: "" }] }, performances.length);
  }
  function undo() {
    const step = history.at(-1);
    setHistory(history.slice(0, -1));
    setDraft(step.draft);
    setIndex(step.index);
  }

  return <>
    <fieldset className="programme-fields" disabled={saving}>
      <section className="programme-data">
        <h3>{tr("Precios por fila (€)", "Prices by row (€)")}</h3>
        <div className="programme-prices">
          {prices.map((price, i) => <label key={bands[i]}>{bands[i]}
            <input className="field" inputMode="numeric" value={price} aria-invalid={badPrice(price)}
              onChange={event => edit({ ...draft, prices: prices.map((p, j) => i === j ? event.target.value : p) })}/>
          </label>)}
        </div>
        {priceError && <p role="alert">{tr("Usa euros enteros entre 0 y 9999.", "Enter whole euros from 0 to 9999.")}</p>}
        <div className="programme-bar">
          <h3>{tr("Funciones", "Shows")} · {performances.length}/8</h3>
          <button className="btn btn-sm" type="button" disabled={performances.length === 8} onClick={add}>
            {tr("Añadir función", "Add show")}
          </button>
        </div>
        <select className="field" aria-label={tr("Función", "Show")} value={index} onChange={event => setIndex(Number(event.target.value))}>
          {performances.map((item, i) => <option key={i} value={i}>
            {i + 1} · {item.label || tr("Sin nombre", "Unnamed")}
          </option>)}
        </select>
        <label>{tr("Nombre y horario", "Name and time")}
          <input className="field" maxLength={48} value={show.label} aria-invalid={badShow === index}
            onChange={event => changeShow({ label: event.target.value })}/>
        </label>
        {badShow !== -1 && <p role="alert">{tr(`La función ${badShow + 1} necesita un nombre único.`,
          `Show ${badShow + 1} needs a unique name.`)}</p>}
        <div className="programme-bar">
          <button type="button" className="btn btn-sm" disabled={!index}
            onClick={() => edit({ ...draft, performances: [show, ...performances.filter((_, i) => i !== index)] }, 0)}>
            {tr("Poner primera", "Move to first")}
          </button>
          <button type="button" className="btn btn-sm" disabled={performances.length === 1}
            onClick={() => edit({ ...draft, performances: performances.filter((_, i) => i !== index) },
              Math.min(index, performances.length - 2))}>{tr("Quitar función", "Remove show")}</button>
        </div>
        <p>{tr("La primera función se abre al iniciar. El plano solo cambia la disponibilidad de la función elegida.",
          "The first show opens on launch. The map only affects availability for the selected show.")}</p>
      </section>
      <Seating show={show} es={es} onChange={changeShow}/>
    </fieldset>
    {changed && !invalid && <Changes {...{ draft, saved, es }}/>}
    <div className="programme-footer">
      <button type="button" className="btn" disabled={saving || !history.length} onClick={undo}>
        {tr("Deshacer cambio", "Undo edit")}
      </button>
      <button type="button" className="btn" disabled={saving || (!invalid && same(updated, snapshot.example_settings))}
        onClick={() => edit(withOrigin(snapshot.example_settings), 0)}>
        {tr("Cargar ejemplo", "Load example")}
      </button>
      <button type="button" className="btn btn-primary" disabled={saving || conflict || invalid || !changed}
        onClick={() => save(updated)}>
        {saving ? tr("Guardando…", "Saving…") : tr("Guardar programación", "Save programme")}
      </button>
    </div>
  </>;
}

export default function CanvasProgramme({ id, es, notify, onSaved, disabled }) {
  const dialog = useRef(null);
  const request = useRef(0);
  const alert = useRef(null);
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);
  const [saving, setSaving] = useState(false);
  const title = es ? "Funciones y precios" : "Shows and prices";
  useEffect(() => () => { request.current++; }, []);
  useEffect(() => {
    if (error) alert.current?.scrollIntoView({ block: "center" });
  }, [error]);

  async function load() {
    const seq = ++request.current;
    setError("");
    setConflict(false);
    setSnapshot(null);
    if (!dialog.current.open) dialog.current.showModal();
    dialog.current.scrollTop = 0;
    try {
      const result = await api.appStartSettings(id);
      if (request.current === seq) setSnapshot(result);
    } catch (reason) {
      if (request.current === seq) setError(reason.message);
    }
  }

  async function save(settings) {
    setSaving(true);
    setError("");
    try {
      await api.saveStartSettings(id, { expected_revision: snapshot.revision, start_settings: settings });
      dialog.current?.close();
      notify(es ? "Programación guardada. Puedes deshacerla desde el lienzo." : "Programme saved. Use Canvas undo to revert.");
      onSaved();
    } catch (reason) {
      const stale = reason.status === 409;
      setConflict(stale);
      setError(stale ? (es
        ? "El proyecto cambió. Tu borrador sigue aquí, sin guardar. Recarga para ver la última versión."
        : "The project changed. Your draft is still here, unsaved. Reload to see the latest version.") : reason.message);
    } finally { setSaving(false); }
  }

  return <>
    <button className="btn btn-sm" type="button" disabled={disabled} aria-haspopup="dialog" onClick={load}>{title}</button>
    <dialog ref={dialog} className="canvas-defaults canvas-programme" aria-labelledby="programme-title"
      onClose={() => { request.current++; }} onCancel={event => { if (saving) event.preventDefault(); }}>
      <div className="programme-bar">
        <h2 id="programme-title">{title}</h2>
        <button className="btn" type="button" disabled={saving} onClick={() => dialog.current.close()}>{es ? "Cancelar" : "Cancel"}</button>
      </div>
      <p>{es ? "Guardar actualiza la aplicación y su ZIP. La vista previa se recarga y pierde la selección de la sesión."
        : "Saving updates the app and its ZIP. The preview reloads and clears this session’s selection."}</p>
      {!snapshot && !error && <p role="status">{es ? "Leyendo programación…" : "Loading programme…"}</p>}
      {snapshot && <ProgrammeForm key={snapshot.revision} {...{ snapshot, es, saving, save, conflict }}/>}
      {error && <p ref={alert} role="alert">{error}</p>}
      {(!snapshot && error || conflict) && <button className="btn" type="button" onClick={load}>
        {conflict ? (es ? "Descartar borrador y recargar" : "Discard draft and reload") : (es ? "Reintentar" : "Retry")}
      </button>}
    </dialog>
  </>;
}
