import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { fileRelPath } from "../format.js";

// Design galleries as references: what each one gives, when to use it, its areas and licence note, and a captured sample page
// (screenshot + fragments) that the brief and the critique cite as [vitruvius: gallery/<id>].
const AREAS = [
  ["", "Todas las áreas", "All areas"], ["layout", "Maquetación", "Layout"], ["motion", "Movimiento", "Motion"], ["color", "Color", "Colour"],
  ["typography", "Tipografía", "Typography"], ["components", "Componentes", "Components"], ["effects", "Efectos", "Effects"],
  ["imagery", "Imagen", "Imagery"], ["iconography", "Iconografía", "Iconography"], ["content", "Contenido", "Content"],
];

export default function DesignGalleries({ lang, notify, onOpen, onChanged }) {
  const es = lang === "es";
  const L = (a, b) => (es ? a : b);
  const [query, setQuery] = useState("");
  const [area, setArea] = useState("");
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState({});
  const [all, setAll] = useState(false);

  const load = (q = query, a = area) => api.galleries({ q: q || undefined, area: a || undefined, limit: 30 })
    .then((r) => setRows(r.galleries)).catch((e) => notify(e.message));
  useEffect(() => { load(); }, [area]);

  const capture = async (id) => {
    setBusy((b) => ({ ...b, [id]: true }));
    try {
      const res = await api.galleriesIngest({ ids: [id] });
      const r = res.results[0];
      if (!r.ok) notify(`${id}: ${r.error}`);
      await load();
      onChanged && onChanged();
    } catch (e) { notify(e.message); }
    finally { setBusy((b) => ({ ...b, [id]: false })); }
  };

  const captureAll = async () => {
    setAll(true);
    for (const g of (rows || []).filter((x) => x.curated && x.sample_url)) await capture(g.id);
    setAll(false);
  };

  return (
    <section data-testid="design-galleries">
      <form className="house-tools" style={{ padding: "0 0 10px" }} onSubmit={(e) => { e.preventDefault(); load(); }}>
        <input className="h-campo" style={{ maxWidth: 280 }} type="search" value={query} onChange={(e) => setQuery(e.target.value)} data-testid="gallery-query"
          placeholder={L("Pies de página, botones, scroll", "Footers, buttons, scroll")} aria-label={L("Buscar galería", "Search galleries")} />
        <select className="h-sel" style={{ width: 180 }} value={area} onChange={(e) => setArea(e.target.value)} aria-label={L("Área", "Area")}>
          {AREAS.map(([v, a, b]) => <option key={v} value={v}>{L(a, b)}</option>)}
        </select>
        <button type="submit" className="h-btn" data-testid="gallery-search">{L("Buscar", "Search")}</button>
        <span className="h-crece" />
        <button type="button" className="h-btn" disabled={all || !rows} onClick={captureAll} data-testid="gallery-capture-all">
          {all ? L("Capturando muestras…", "Capturing samples…") : L("Capturar todas las muestras", "Capture every sample")}
        </button>
      </form>
      {rows && rows.length === 0 && <div className="h-vacio"><b>{L("Ninguna galería encaja con esa búsqueda", "No gallery fits that search")}</b></div>}
      {!!rows?.length && <table className="h-tabla gallery-sources"><tbody>
        {rows.filter((g) => g.curated).map((g) => { const sample = g.samples?.[0], shot = sample?.files?.desktop; return <tr key={g.id} data-testid="design-gallery" data-gallery={g.id}>
          <td style={{ width: 108 }}><span className="thumb" data-look="content">{shot && <img loading="lazy" src={api.referenceFileUrl(sample.id, fileRelPath(shot, sample.id))} alt={sample.title || g.name} />}</span></td>
          <td style={{ width: 180 }}><a href={g.url} target="_blank" rel="noreferrer">{g.name}</a></td>
          <td data-look="content"><p>{es ? g.provides_es : g.provides}</p>{sample && <p className="help" data-testid="gallery-fragments">{[...sample.fragments.headings.slice(0, 3).map((h) => h.text), ...sample.fragments.ctas.slice(0, 3)].join(", ")} <span title={sample.cite}>{sample.cite}</span></p>}</td>
          <td className="help" style={{ width: 170 }} title={g.license}>{g.areas.map((a) => L(...(AREAS.find(([id]) => id === a)?.slice(1) || [a, a]))).join(", ")}</td>
          <td className="h-num" style={{ width: 230 }}>{sample && <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => onOpen(sample.id)}>{L("Ver muestra", "Open sample")}</button>}
            <button type="button" className="h-btn h-btn-s" disabled={!!busy[g.id]} onClick={() => capture(g.id)} data-testid="gallery-capture">{busy[g.id] ? L("Capturando…", "Capturing…") : sample ? L("Volver a capturar", "Capture again") : L("Capturar muestra", "Capture sample")}</button></td>
        </tr>; })}
      </tbody></table>}
      {!!rows?.some((g) => !g.curated) && <><h3 className="section-title mt-6">{L("También", "Also")}</h3>
        <div className="gallery-more">{rows.filter((g) => !g.curated).map((g) => <a key={g.id} href={g.url} target="_blank" rel="noreferrer">{g.name}</a>)}</div></>}
    </section>
  );
}
