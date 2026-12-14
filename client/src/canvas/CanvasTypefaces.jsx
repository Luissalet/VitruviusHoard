import React, { useEffect } from "react";

export function TypefaceSamples({ fonts }) {
  useEffect(() => {
    const faces = Object.entries(fonts).map(([name, src]) => new FontFace(name,
      'url("' + src + '")', name === "VT Instrument Serif" ? {weight: "100 900"} : {}));
    for (const face of faces) document.fonts.add(face);
    return () => { for (const face of faces) document.fonts.delete(face); };
  }, [fonts]);
  return null;
}

export function TypefaceLabel({ row, es }) {
  return <>
    <span className="typeface-sample" aria-hidden="true">
      <b style={{fontFamily: row.values["--vt-heading"]}}>Aa</b>
      <span style={{fontFamily: row.values["--vt-body"]}}>Ag</span>
    </span>
    {es ? row.es : row.en}
  </>;
}

function faceKeys(data, values) {
  return ["--vt-heading", "--vt-body"].map(token =>
    Object.keys(data.faces).find(key => data.faces[key].value === values[token]));
}

function mixedPair(data, heading, body) {
  const title = data.faces[heading], text = data.faces[body];
  const values = {"--vt-heading": title.value, "--vt-body": text.value};
  const families = Object.keys(data.fonts).filter(name =>
    Object.values(values).some(value => value.startsWith(`"${name}",`)));
  return {id: `mix:${heading}:${body}`, heading: title.name, body: text.name, values, families};
}

export function savedPair(data) {
  return data.faces && mixedPair(data, ...faceKeys(data, data.current));
}

export function TypefaceMixer({ data, values, es, saving, choose }) {
  const [heading, body] = faceKeys(data, values);
  const names = Object.keys(data.faces);
  const options = names.filter(key =>
    names.find(k => data.faces[k].value === data.faces[key].value) === key);
  function optionLabel(key) {
    const name = data.faces[key].name;
    if (!options.some(k => k !== key && data.faces[k].name === name)) return name;
    if (key === "heading") return name + (es ? " · Títulos guardados" : " · Saved headings");
    if (key === "body") return name + (es ? " · Texto guardado" : " · Saved body");
    return name;
  }
  function field(key, label, change) {
    return <label>
      <span aria-hidden="true" style={{fontFamily: data.faces[key].value}}>Aa</span>
      {label}
      <select className="field" disabled={saving} value={key} onChange={event => change(event.target.value)}>
        {options.map(k => <option key={k} value={k}>{optionLabel(k)}</option>)}
      </select>
    </label>;
  }
  return <div className="typeface-mixer">
    {field(heading, es ? "Títulos" : "Headings", key => choose(mixedPair(data, key, body)))}
    <button className="btn btn-sm" type="button" disabled={saving || heading === body}
      aria-label={es ? "Intercambiar fuentes" : "Swap fonts"} title={es ? "Intercambiar fuentes" : "Swap fonts"}
      onClick={() => choose(mixedPair(data, body, heading))}>
      <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor"
        strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3 6h14l-4-4M17 14H3l4 4"/>
      </svg>
    </button>
    {field(body, es ? "Texto" : "Body", key => choose(mixedPair(data, heading, key)))}
  </div>;
}

export function TypefaceStatus({ choice, saved, trial, es }) {
  const pair = choice || saved;
  const before = trial?.response?.before;
  const after = trial?.response?.after;
  const embedded = pair?.families.map(name => name.replace(/^VT /, "")).join(" + ");
  return <div className="palette-status typeface-status" role="status">
    {trial?.retrying ? <strong>{es ? "Volviendo a probar…" : "Retrying preview…"}</strong> :
      choice && trial?.applied === false && !trial.response ? <span role="alert">{es ?
        "La vista previa no responde. Vuelve a intentarlo." : "Preview timed out. Try again."}</span> :
      choice && trial?.applied === false ? <span role="alert">{es ?
      "No se pudo probar la combinación. Revisa las variables de fuente y las hojas de estilo." :
      "Cannot preview this pair. Check font variables and stylesheets."}</span> :
      <strong>{!choice ? (es ? "Guardada" : "Saved") : trial?.applied
        ? (es ? "Vista previa sin guardar" : "Unsaved preview") : (es ? "Probando…" : "Trying…")}</strong>}
    {pair && <span>{pair.heading} / {pair.body}</span>}
    {after && before && <>
      {before.lines > 0 && after.lines > 0 && <span>{es ? "Líneas del título" : "Heading lines"} · {before.lines} → {after.lines} · {after.width} px</span>}
      {after.overflow > 2 && <strong>{es ? "Sobresale" : "Overflow"} · {after.overflow} px</strong>}
    </>}
    <span>{!pair ? (es ? "Se mantienen los estilos locales." : "Local styles are preserved.") :
      embedded ? embedded + (es ? " en el ZIP" : " in the ZIP") :
      (es ? "Usa fuentes locales." : "Uses local fonts.")}</span>
  </div>;
}
