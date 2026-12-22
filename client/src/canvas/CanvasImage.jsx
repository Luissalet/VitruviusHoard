import React, { useEffect, useRef, useState } from "react";
import "./canvas-image.css";

const fits = [
  ["cover", "Cubrir", "Cover"], ["contain", "Mostrar completa", "Contain"],
  ["fill", "Estirar", "Stretch"], ["scale-down", "Solo reducir", "Scale down"], ["none", "Tamaño original", "Actual size"],
];
const ratios = ["1/1", "4/3", "3/2", "16/9", "4/5", "9/16"];

function initialValues(item) {
  const match = /^(\d+(?:\.\d+)?)% (\d+(?:\.\d+)?)%$/.exec(item.computed.objectPosition);
  const position = index => match ? Math.min(100, Math.round(Number(match[index]))) : 50;
  return { alt: item.image.alt || "", decorative: item.image.alt === "", fit: item.computed.objectFit || "fill",
    x: position(1), y: position(2), positioned: false, ratio: "", upload: null };
}

export default function CanvasImage({ active, es, item, frameRef, send, operate }) {
  const tr = (spanish, english) => es ? spanish : english;
  const [original] = useState(() => initialValues(item));
  const [draft, setDraft] = useState(original);
  const [thumb, setThumb] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const file = useRef(null);
  const reader = useRef(null);
  const channel = useRef(send);
  channel.current = send;
  const change = patch => setDraft(value => ({ ...value, ...patch }));
  const { upload, alt, decorative, fit, ratio, x, y } = draft;
  const moved = draft.positioned && fit !== "fill";
  const editAlt = decorative !== original.decorative || alt !== original.alt || Boolean(upload);
  const fitChanged = fit !== original.fit;
  const changed = editAlt || moved || fitChanged || Boolean(ratio);

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return;
    const origin = new URL(frame.src).origin;
    const receive = ({ source, origin: from, data }) => {
      if (source !== frame.contentWindow || from !== origin || data?.hoardDock !== 1 || data.type !== "dock/image-thumbnail"
        || data.revision !== item.revision || data.selector !== item.selector) return;
      if (typeof data.url === "string" && data.url.startsWith("data:image/png;base64,")) setThumb(data.url);
    };
    window.addEventListener("message", receive);
    channel.current({ type: "inspect/image-thumbnail", selector: item.selector, revision: item.revision });
    return () => {
      window.removeEventListener("message", receive);
      reader.current?.abort();
      reader.current = null;
    };
  }, [frameRef, item.selector, item.revision]);

  useEffect(() => {
    if (!active) return;
    const styles = {};
    if (upload) styles.content = 'url("' + upload.url + '")';
    if (fitChanged) styles["object-fit"] = fit;
    if (moved) styles["object-position"] = x + "% " + y + "%";
    if (ratio) Object.assign(styles, { "aspect-ratio": ratio, height: "auto" });
    if (!Object.keys(styles).length) return;
    channel.current({ type: "inspect/style-preview", styles });
    return () => channel.current({ type: "inspect/style-preview", styles: {}, phase: "cancel" });
  }, [active, upload, fitChanged, fit, moved, x, y, ratio]);

  function choose(event) {
    const asset = event.target.files[0];
    if (!asset) return;
    event.target.value = "";
    setError("");
    if (!["image/png", "image/jpeg", "image/webp"].includes(asset.type) || asset.size > 2 * 1024 * 1024) {
      setError(tr("Usa PNG, JPEG o WebP de hasta 2 MiB.", "Use PNG, JPEG or WebP up to 2 MiB."));
      return;
    }
    const task = new FileReader();
    reader.current = task;
    setBusy(true);
    function fail() {
      if (reader.current !== task) return;
      setBusy(false);
      setError(tr("No se pudo leer la imagen.", "Could not read the image."));
    }
    task.onerror = fail;
    task.onload = async () => {
      const probe = new Image();
      probe.src = task.result;
      try { await probe.decode(); } catch { fail(); return; }
      if (reader.current !== task) return;
      setBusy(false);
      if (probe.naturalWidth * probe.naturalHeight > 24000000) {
        setError(tr("La imagen supera 24 megapíxeles.", "The image exceeds 24 megapixels."));
        return;
      }
      change({ upload: { url: task.result, width: probe.naturalWidth, height: probe.naturalHeight },
        fit: fit === "fill" ? "cover" : fit, alt: "", decorative: false });
    };
    task.readAsDataURL(asset);
  }

  async function save() {
    const image = {};
    if (upload) image.data_url = upload.url;
    if (editAlt) image.alt = decorative ? "" : alt;
    if (fitChanged) image.fit = fit;
    if (moved) Object.assign(image, { x, y });
    if (ratio) image.ratio = ratio;
    setBusy(true);
    const result = await operate([{ op: "image", image }], [item]);
    if (result) { setError(""); setDraft(original); }
    else setError(tr("No se guardó la imagen. Revisa el aviso.", "Image was not saved. Check the message."));
    setBusy(false);
  }

  const size = upload || item.image;
  const missing = editAlt && !decorative && !alt.trim();
  return <fieldset className="image-editor" aria-label={tr("Imagen y encuadre", "Image and framing")} disabled={busy}>
    {item.image.responsive
      ? <p>{tr("Para cambiar las fuentes de picture o srcset, edita el código.", "Edit the code to replace picture or srcset sources.")}</p>
      : <>
        <input hidden ref={file} type="file" accept="image/png,image/jpeg,image/webp" onChange={choose} />
        <button className="btn" type="button" onClick={() => file.current.click()}>
          {tr("Elegir imagen local", "Choose local image")}
        </button>
        <p className="help">{tr("PNG, JPEG o WebP sin animación · 2 MiB. El proyecto conserva los metadatos del archivo.",
          "Still PNG, JPEG or WebP · 2 MiB. The project keeps the file metadata.")}</p>
      </>}
    {error && <p role="alert">{error}</p>}
    <div className="image-frame-fields">
      <label>{tr("Ajuste", "Fit")}
        <select value={fit} onChange={e => change({ fit: e.target.value })}>
          {fits.map(row => <option key={row[0]} value={row[0]}>{row[es ? 1 : 2]}</option>)}
        </select>
      </label>
      <label>{tr("Proporción", "Aspect ratio")}
        <select value={ratio} onChange={e => change({ ratio: e.target.value })}>
          <option value="">{tr("Actual", "Current")}</option>
          {ratios.map(value => <option key={value} value={value}>{value.replace("/", " ∶ ")}</option>)}
        </select>
      </label>
    </div>
    {fit !== "fill" && <>
      <p>{tr("Posición", "Position")} · {size.width ? size.width + " × " + size.height : tr("Sin cargar", "Not loaded")}</p>
      <div className="image-position">
        <div onClick={event => {
          if (busy) return;
          const box = event.currentTarget.getBoundingClientRect();
          const percent = n => Math.min(100, Math.max(0, Math.round(n * 100)));
          change({ positioned: true, x: percent((event.clientX - box.left) / box.width), y: percent((event.clientY - box.top) / box.height) });
        }}>
          {(upload || thumb) && <img src={upload?.url || thumb} alt="" draggable="false"/>}
          <span style={{ left: x + "%", top: y + "%" }} />
        </div>
      </div>
      {["x", "y"].map(axis => <label key={axis} className="image-offset">
        {axis === "x" ? "Horizontal" : "Vertical"}
        <input type="range" aria-label={axis === "x" ? "Horizontal" : "Vertical"} min="0" max="100" value={draft[axis]} onChange={e => change({ positioned: true, [axis]: Number(e.target.value) })} />
        <output>{draft[axis]}%</output>
      </label>)}
      <button type="button" className="btn-link" onClick={() => change({ positioned: true, x: 50, y: 50 })}>
        {tr("Centrar", "Centre")}
      </button>
    </>}
    <label className="image-alt">{tr("Texto alternativo", "Alternative text")}
      <textarea className="field" rows="2" maxLength={2000} disabled={decorative} value={decorative ? "" : alt}
        onChange={e => change({ alt: e.target.value })}/>
    </label>
    <label><input type="checkbox" checked={decorative} onChange={e => change({ decorative: e.target.checked })}/>
      {" "}{tr("Imagen decorativa", "Decorative image")}</label>
    {missing && <p className="help">{tr("Describe la imagen o márcala como decorativa.", "Describe the image or mark it as decorative.")}</p>}
    <div className="image-actions">
      <button className="btn btn-primary" type="button" disabled={!changed || missing || Boolean(error)} onClick={save}>
        {tr("Aplicar imagen", "Apply image")}
      </button>
      <button className="btn" type="button" disabled={!changed && !error} onClick={() => { setDraft(original); setError(""); }}>
        {tr("Cancelar", "Cancel")}
      </button>
    </div>
  </fieldset>;
}
