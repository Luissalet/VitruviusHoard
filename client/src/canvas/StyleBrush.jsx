import React, { useEffect, useRef, useState } from "react";
import groups from "../../../vitruvius_hoard/style_groups.json";
import { Icon } from "../components/ui.jsx";
import "./style-brush.css";

function measured(item, prop) {
  return item.computed?.[prop.replace(/-([a-z])/g, (_, c) => c.toUpperCase())];
}

function capture(item) {
  const values = {};
  for (const [group, properties] of Object.entries(groups)) {
    for (const prop of properties) {
      const value = measured(item, prop);
      // The inspector caps values. Skip potentially truncated declarations.
      if (typeof value !== "string" || value.length >= (prop === "box-shadow" ? 2048 : 120) ||
          /[;{}!\\]|url\(|\/\*/i.test(value) || !CSS.supports(prop, value)) continue;
      (values[group] ??= {})[prop] = value;
    }
  }
  return { values, label: item.label || item.text || item.tag, selector: item.selector };
}

// A trial never touches the project or the undo stack. Release also on a tab
// switch, lost pointer, or a selection/revision change while the key is held.
function Compare({ styles, send, es }) {
  const held = useRef(false);
  const [pressed, setPressed] = useState(false);
  function show() {
    if (held.current) return;
    held.current = true;
    setPressed(true);
    send({ type: "inspect/style-preview", styles, phase: "brush" });
  }
  function restore() {
    if (!held.current) return;
    held.current = false;
    setPressed(false);
    send({ type: "inspect/style-preview", phase: "cancel" });
  }
  useEffect(() => {
    window.addEventListener("blur", restore);
    return () => {
      window.removeEventListener("blur", restore);
      restore();
    };
  }, []);
  return <button type="button" className="piece-button brush-compare" aria-pressed={pressed}
    onPointerDown={event => {
      if (!event.isPrimary || event.button !== 0) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      show();
    }}
    onPointerUp={restore} onPointerCancel={restore} onLostPointerCapture={restore} onBlur={restore}
    onKeyDown={event => {
      if (event.key === "Escape") restore();
      if (event.key === " " || event.key === "Enter") { event.preventDefault(); show(); }
    }}
    onKeyUp={restore} onContextMenu={event => event.preventDefault()}>
    {es ? "Mantén para probar" : "Hold to preview"}
  </button>;
}

const defaults = { colors: true, edges: true };

export default function StyleBrush({ active, revision, es, selection, operate, send }) {
  const [sample, setSample] = useState(null);
  const [chosen, setChosen] = useState(defaults);
  const tr = (a, b) => es ? a : b;
  if (!revision) return null;
  const current = selection.length && selection.every(n => !n.expired && n.revision === revision);
  if (!sample) {
    if (!active || !current || selection.length !== 1) return null;
    const source = capture(selection[0]);
    if (!Object.keys(source.values).length) return null;
    return <button type="button" className="brush-copy btn-link" onClick={() => setSample(source)}>
      <Icon size={15} d="M4 3h16v7H4z M17 10v4h-5v7" />
      {tr("Copiar estilo", "Copy style")}
    </button>;
  }

  const names = { colors: tr("Colores", "Colors"), edges: tr("Borde y sombra", "Border & shadow"),
    type: tr("Tipografía", "Type"), padding: tr("Relleno", "Padding") };
  const enabled = Object.keys(sample.values).filter(name => chosen[name]);
  const styles = Object.assign({}, ...enabled.map(name => sample.values[name]));
  const sourceSelected = selection.some(n => n.selector === sample.selector);
  const editable = current && selection.every(n => n.own_vsrc && !n.vgen && n.same_vsrc_count === 1);
  const locks = new Set(selection.flatMap(n => n.style_locks || ["unknown"]));
  const protectedNames = enabled.filter(key => locks.has("all") || locks.has(key)).map(key => names[key]);
  const hint = !current || sourceSelected
    ? tr("Selecciona otra pieza o varias para pegar el estilo.", "Select another piece or several to paste the style.")
    : !editable ? tr("Elige piezas editables que no se repitan.", "Choose editable pieces with a unique source.")
    : !enabled.length ? tr("Elige qué copiar.", "Choose what to copy.")
    : locks.has("unknown") ? tr("No se pudo comprobar la prioridad del CSS. Reabre la vista previa.",
      "Could not check CSS priority. Reopen the preview.")
    : protectedNames.length ? tr("Hay reglas !important. Desmarca ", "Protected by !important. Uncheck ") +
      protectedNames.join(", ") + tr(" o cambia la selección.", " or change the selection.") : "";
  const paint = sample.values.colors || {};
  const matches = selection.filter(item => Object.entries(styles).every(([prop, value]) =>
    measured(item, prop) === value)).length;
  return <div className="style-brush" role="group" aria-label={tr("Pincel de estilo", "Style brush")}>
    <div className="brush-source">
      <span aria-hidden="true" style={{ backgroundColor: paint["background-color"], color: paint.color }}>Aa</span>
      <strong title={sample.label}>{sample.label}</strong>
      <button className="btn-link" type="button" onClick={() => { setSample(null); setChosen(defaults); }}>
        {tr("Descartar", "Discard")}
      </button>
    </div>
    <div className="brush-choices">
      {Object.keys(sample.values).map(name => <label key={name}>
        <input type="checkbox" checked={!!chosen[name]}
          onChange={event => setChosen({ ...chosen, [name]: event.target.checked })} />
        {names[name]}
      </label>)}
    </div>
    {(styles["font-size"] || styles.padding) && <small>
      {tr("Medidas al copiar", "Measured at copy time")} · {[styles["font-size"], styles.padding].filter(Boolean).join(" / ")}
    </small>}
    {hint ? <small role="status">{hint}</small> : <>
      <small role="status">
        {tr("Coinciden con la muestra", "Matching the sample")} · {matches}/{selection.length}
      </small>
      <div className="piece-options">
        {active && <Compare key={JSON.stringify([revision, selection.map(n => n.selector), enabled])}
          {...{ styles, send, es }} />}
        <button type="button" className="piece-button brush-paste"
          onClick={() => operate([{ op: "style", styles }], selection, null, revision)}>
          {tr("Pegar estilo", "Paste style")}{selection.length > 1 && " × " + selection.length}
        </button>
      </div>
    </>}
  </div>;
}
