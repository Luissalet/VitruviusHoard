import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { GalleryColors, hex } from "./PaletteSource.jsx";
import TemplateComparison, { styleName } from "./TemplateComparison.jsx";
import "./palette.css";
import "./template-colour.css";

function Sample({ es, style, selected, choose }) {
  const { colors, ratios, adjusted } = style;
  const tr = (a, b) => es ? a : b;
  return <button type="button" className="template-colour-sample" aria-pressed={selected}
    onClick={choose} style={{ backgroundColor: colors.bg, color: colors.fg }}>
    <span>
      <strong>{styleName(style, es)}</strong>
      {selected && <span>{tr("En uso", "In use")}</span>}
    </span>
    <span className="template-colour-strip" aria-hidden="true">
      {["fg", "muted", "line", "soft", "panel"].map(key =>
        <i key={key} style={{ backgroundColor: colors[key] }} />)}
      <b style={{ backgroundColor: colors.primary, color: colors["on-primary"] }}>{colors.primary}</b>
    </span>
    <small>{adjusted ? tr("Acento ajustado", "Adjusted accent") : tr("Color exacto", "Exact colour")}</small>
    <small>{tr("Texto", "Text")} {ratios.text}∶1 · {tr("Botón", "Button")} {ratios.button}∶1</small>
  </button>;
}

export default function TemplateColour({ es, chosen, page, onChoose, briefColors = [] }) {
  const tr = (a, b) => es ? a : b;
  const pair = chosen.styles.filter(style => style.seed);
  const original = chosen.tokens["--vt-primary"];
  const [color, setColor] = useState(pair[0]?.seed || original);
  const pending = Boolean(chosen.pendingColor);
  const [error, setError] = useState("");
  const [gallery, setGallery] = useState(false);
  const [source, setSource] = useState(null);
  const field = useRef(null);
  const seed = hex(color);
  const applied = pair.find(item => item.id === chosen.style)?.seed;
  const first = applied || briefColors[0] || hex(original);
  const second = seed && seed !== first && (applied || seed !== hex(original)) ? seed
    : briefColors.find(value => value !== first) || "";
  function edit(value) {
    setColor(value);
    setError("");
  }
  async function apply(value = seed) {
    if (!value || pending) return;
    setError("");
    const request = { ...chosen, pendingColor: Symbol() };
    onChoose(request);
    try {
      const { styles } = await api.templateDetail(chosen.id, value);
      const mode = chosen.styles.find(item => item.id === chosen.style).mode;
      const selection = styles.find(item => item.seed === value && item.mode === mode);
      if (!selection) throw new Error(tr("No hay variantes para este color.", "No variants for this colour."));
      // A newer template or style selection takes precedence over a delayed result.
      onChoose(current => current === request ? { ...chosen, styles, style: selection.id } : current);
    } catch (issue) {
      setError(issue.message);
    } finally {
      // A manual style can supersede this request while the same tile is still selected.
      onChoose(current => current?.pendingColor === request.pendingColor ? { ...current, pendingColor: null } : current);
    }
  }

  return <div className="template-colour">
    {briefColors.length > 0 && <div className="template-brief-colors" role="group"
      aria-label={tr("Colores de la descripción", "Colours from the description")}>
      <span>{briefColors.length === 1 ? tr("Color de la descripción", "Colour from the description")
        : tr("Elige un color de la descripción", "Choose a colour from the description")}</span>
      {briefColors.map(value => <button key={value} type="button" className="btn btn-sm" disabled={pending}
        aria-pressed={pair.some(item => item.id === chosen.style && item.seed === value)}
        onClick={() => {
          edit(value);
          if (pair[0]?.seed === value) {
            const mode = chosen.styles.find(item => item.id === chosen.style).mode;
            onChoose({ ...chosen, style: pair.find(item => item.mode === mode).id });
          } else void apply(value);
        }}>
        <i aria-hidden="true" style={{ backgroundColor: value }}/>{value}
      </button>)}
    </div>}
    <div className="template-colour-inputs">
      <div>
        <strong>{tr("Color de marca", "Brand colour")}</strong>
        <input type="color" aria-label={tr("Elegir color de marca", "Choose brand colour")}
          value={seed || original} onChange={event => edit(event.target.value)} disabled={pending} />
        <input className="field" ref={field} type="text" aria-label={tr("Color HEX", "Hex colour")}
          spellCheck="false" disabled={pending} value={color} aria-invalid={!seed}
          onChange={event => edit(event.target.value)} onFocus={event => event.target.select()}
          onKeyDown={event => {
            if (event.key === "Enter") { event.preventDefault(); void apply(); }
          }} />
      </div>
      <button className="btn" type="button" disabled={pending} aria-expanded={gallery}
        onClick={() => setGallery(!gallery)}>{tr("Referencias", "References")}</button>
      <button className="btn" type="button" disabled={!seed || pending}
        onClick={() => apply()}>{tr("Usar color", "Use colour")}</button>
      <TemplateComparison {...{ es, chosen, page }} seeds={[first, second]} disabled={pending}
        onChoose={next => {
          edit(next.styles.find(item => item.id === next.style).seed);
          onChoose(next);
        }} />
    </div>
    {gallery ? <GalleryColors es={es} saving={pending} choose={row => {
      setSource(row);
      edit(row.seeds[0]);
      setGallery(false);
      field.current.focus();
    }} /> : source && <div className="palette-picks" role="group" aria-label={source.title}>
      <span>{source.title}</span>
      {source.seeds.map(value => <button key={value} type="button" disabled={pending}
        aria-label={value} title={value} aria-pressed={value === seed} style={{ backgroundColor: value }}
        onClick={() => { edit(value); field.current.focus(); }} />)}
    </div>}
    {pending && <span role="status">{tr("Preparando los colores…", "Preparing colours…")}</span>}
    {!seed && <span role="status">{tr("Usa 3 o 6 cifras HEX.", "Use 3 or 6 hex digits.")}</span>}
    {error && <span role="alert">{error}</span>}
    {seed && !!pair.length && seed !== pair[0].seed && !pending && <span role="status">
      {tr("Pulsa «Usar color» para actualizar las dos variantes.", "Select “Use colour” to update both variants.")}
    </span>}
    {!!pair.length && <div className="template-colour-pair" role="group"
      aria-label={tr("Variantes de marca", "Brand variants")}>
      {pair.map(style => <Sample key={style.id} es={es} style={style} selected={chosen.style === style.id}
        choose={() => onChoose({ ...chosen, style: style.id })} />)}
    </div>}
  </div>;
}
