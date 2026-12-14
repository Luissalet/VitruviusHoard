import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

export function hex(value) {
  const match = /^#?([a-f\d]{3}|[a-f\d]{6})$/i.exec(value.trim());
  if (!match) return "";
  const digits = match[1].toLowerCase();
  return "#" + (digits.length === 3 ? digits.replace(/./g, "$&$&") : digits);
}

export function GalleryColors({ es, saving, choose }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const label = es ? "Buscar referencias" : "Find references";
  useEffect(() => {
    let active = true;
    setResults(null);
    setError("");
    const timer = setTimeout(async () => {
      try {
        const response = await api.references({ query, limit: 50 });
        if (!active) return;
        const matches = response.references.map(row => ({
          title: row.title || row.url || row.id, id: row.id,
          seeds: [...new Set((row.palette || []).map(hex).filter(Boolean))],
        }));
        setResults(matches.filter(row => row.seeds.length));
      } catch (reason) { if (active) setError(reason.message); }
    }, 180);
    return () => { active = false; clearTimeout(timer); };
  }, [query]);

  return <div className="palette-gallery">
    <input type="search" aria-label={label} placeholder={label} maxLength={200} disabled={saving}
      value={query} onChange={event => setQuery(event.target.value)} />
    {results?.length ? <div className="palette-options">
      {results.map(row => <button key={row.id} type="button" disabled={saving} title={row.title}
        onClick={() => choose(row)}>
        <span aria-hidden="true">{row.seeds.map(color => <i key={color} style={{ backgroundColor: color }} />)}</span>
        <span>{row.title}</span>
      </button>)}
    </div> : <span role="status">{error || (results ? (es ? "Sin referencias con colores" : "No references with colours")
      : (es ? "Buscando…" : "Searching…"))}</span>}
  </div>;
}

export default function PaletteSource({ id, data, es, saving, onSample }) {
  const tr = (a, b) => es ? a : b;
  const [color, setColor] = useState(data.current.swatches[2]);
  const [request, setRequest] = useState({ color });
  const [image, setImage] = useState(null);
  const [notice, setNotice] = useState("");
  const input = useRef(null);
  const galleryButton = useRef(null);
  const [gallery, setGallery] = useState(false);

  useEffect(() => {
    if (!request) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const payload = { lang: es ? "es" : "en" };
        if (request.file) {
          payload.data_url = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => reject(new Error(tr("No se pudo leer la imagen.", "Cannot read this image.")));
            reader.readAsDataURL(request.file);
          });
          if (!active) return;
        } else payload.color = request.color;

        const result = await api.samplePalette(id, payload);
        if (!active) return;
        if (result.revision !== data.revision) {
          throw new Error(tr("La página cambió. Vuelve a abrir la paleta.", "The page changed. Reopen the palette."));
        }
        const seed = result.seeds[0];
        if (request.file) {
          setImage({ ...result, url: payload.data_url });
          setColor(seed);
        }
        onSample(result.options.filter(row => row.seed === seed));
        setNotice("");
      } catch (reason) {
        if (active) setNotice(reason.message);
      }
    }, request.file ? 0 : 140);
    return () => { active = false; clearTimeout(timer); };
  }, [request, id, data, es]);

  function pick(value, source = image) {
    setColor(value);
    const seed = hex(value);
    const pair = source?.options?.filter(row => row.seed === seed);
    onSample(pair?.length ? pair : null);
    setRequest(seed && !pair?.length ? { color: seed } : null);
    setNotice(seed ? "" : tr("Usa 3 o 6 cifras HEX.", "Use 3 or 6 hex digits."));
  }

  function upload(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    setGallery(false);
    onSample(null);
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 2 * 1024 * 1024) {
      setRequest(null);
      setNotice(tr("Elige un PNG, JPEG o WebP de hasta 2 MiB.", "Choose a PNG, JPEG or WebP up to 2 MiB."));
      return;
    }
    setNotice(tr("Extrayendo colores…", "Sampling colours…"));
    setRequest({ file });
  }

  return <div className="palette-source">
    <div className="palette-inputs">
      <input type="color" aria-label={tr("Elegir color", "Choose colour")} disabled={saving}
        value={hex(color) || data.current.swatches[2]} onChange={event => pick(event.target.value)} />
      <input type="text" aria-label={tr("Color HEX", "Hex colour")} spellCheck="false" disabled={saving}
        value={color} onChange={event => pick(event.target.value)} onFocus={event => event.target.select()} />
      <input hidden ref={input} type="file" accept="image/png,image/jpeg,image/webp" onChange={upload} />
      <button className="btn btn-sm" type="button" disabled={saving} onClick={() => input.current.click()}>
        {image?.url && <img alt="" src={image.url}/>}
        {tr("De imagen", "From image")}
      </button>
      <button ref={galleryButton} className="btn btn-sm" type="button" disabled={saving}
        aria-expanded={gallery} onClick={() => setGallery(!gallery)}>{tr("Galería", "Gallery")}</button>
    </div>
    {gallery ? <GalleryColors {...{es, saving}} choose={row => {
      setImage(row);
      pick(row.seeds[0], row);
      setGallery(false);
      galleryButton.current.focus();
    }} /> : image && <div className="palette-picks" role="group"
      aria-label={image.title || tr("Colores de la imagen", "Image colours")}>
      {image.seeds.map(seed => <button key={seed} type="button" disabled={saving}
        aria-label={seed} title={seed} aria-pressed={hex(color) === seed} style={{backgroundColor: seed}}
        onClick={() => pick(seed)} />)}
    </div>}
    {notice && <span role="status">{notice}</span>}
  </div>;
}
