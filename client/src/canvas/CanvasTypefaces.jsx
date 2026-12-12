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

export function TypefaceStatus({ choice, saved, trial, es }) {
  const pair = choice || saved;
  const before = trial?.response?.before;
  const after = trial?.response?.after;
  const embedded = pair && [pair.heading, pair.body].every(name => pair.families.includes("VT " + name));
  return <div className="palette-status typeface-status" role="status">
    {choice && trial?.applied === false ? <span role="alert">{es ?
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
      embedded ? (es ? "Fuentes incluidas en el ZIP." : "Fonts included in the ZIP.") :
      (es ? "Usa fuentes del sistema." : "Uses system fonts.")}</span>
  </div>;
}
