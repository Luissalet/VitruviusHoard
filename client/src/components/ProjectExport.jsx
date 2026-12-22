import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { canvasRevisionLabel } from "../canvas/canvasPanel.js";
import "./projectExport.css";

function CheckFile({ bundle, es }) {
  const [message, setMessage] = useState("");
  const request = useRef(0);
  const check = async event => {
    const file = event.target.files?.[0];
    const seq = ++request.current;
    event.target.value = "";
    if (!file) return;
    if (file.size !== bundle.size_bytes) {
      setMessage(es ? "El tamaño del archivo es distinto." : "The file size differs.");
      return;
    }
    setMessage(es ? "Comprobando…" : "Checking…");
    try {
      const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
      const hex = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
      if (seq === request.current) setMessage(hex === bundle.sha256
        ? (es ? "El archivo coincide byte a byte." : "The file matches byte for byte.")
        : (es ? "La huella del archivo es distinta." : "The file digest differs."));
    } catch {
      if (seq === request.current) setMessage(es ? "No se pudo leer o comprobar este archivo." : "Could not read or check this file.");
    }
  };
  return <div className="export-check">
    <label className="btn">
      {es ? "Verificar un ZIP local" : "Check a local ZIP"}
      <input type="file" accept=".zip,application/zip" className="sr-only" onChange={check} />
    </label>
    <p className="help" role="status">{message || (es ? "Se comprueba en el navegador, sin subir el archivo." :
      "Checked in the browser without uploading the file.")}</p>
  </div>;
}

function Receipt({ bundle, es, notify, label }) {
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(bundle.sha256);
      notify(es ? "Huella copiada" : "Digest copied");
    } catch {
      notify(es ? "Selecciona la huella y cópiala manualmente." : "Select and copy the digest manually.");
    }
  };
  const formatted = new Intl.NumberFormat(es ? "es" : "en").format(bundle.size_bytes);
  return <div className="export-receipt">
    <div role="status">
      <strong>{es ? "ZIP verificado" : "Verified ZIP"}</strong>
      <p>{bundle.file_count} {es ? "archivos y manifiesto" : "files and manifest"} · {formatted} bytes</p>
      <p>{bundle.includes_data ? (es ? "Incluye la base de datos." : "Includes the database.") :
        bundle.requestedData ? (es ? "Todavía no hay una base de datos que incluir." : "There is no database to include yet.") :
        (es ? "Sin copia de los datos." : "No data copy.")}</p>
      {bundle.matches_sha256 !== undefined && <p>{bundle.matches_sha256 ?
        (es ? "Idéntico al ZIP anterior." : "Identical to the previous ZIP.") :
        (es ? "El ZIP cambió. Comprueba los datos incluidos." : "The ZIP changed. Check the included data.")}</p>}
    </div>
    <a className="btn btn-primary" href={bundle.download_url} download>
      {es ? "Descargar ZIP" : "Download ZIP"} · {label}
    </a>
    <div className="export-hash">
      <code>SHA-256<br />{bundle.sha256}</code>
      <button className="btn btn-sm" type="button" onClick={copy}>{es ? "Copiar" : "Copy"}</button>
    </div>
    <CheckFile bundle={bundle} es={es} />
  </div>;
}

export function ProjectExport({ project, revision, es, notify, dirty = false, disabled = false }) {
  const [includeData, setIncludeData] = useState(false);
  const [busy, setBusy] = useState(false);
  const [bundle, setBundle] = useState(null);
  const [error, setError] = useState("");
  const label = canvasRevisionLabel(project.revisions, revision, es) || revision;
  const prepare = async () => {
    setBusy(true);
    setError("");
    try {
      const result = await api.appProjectExport(project.id, { revision, include_data: includeData,
        ...(bundle ? {compare_sha256: bundle.sha256} : {}) });
      if (result.id !== project.id || result.revision !== revision || !result.verified ||
          (!includeData && result.includes_data) || !result.download_url) {
        throw new Error(es ? "No se pudo verificar esta versión." : "Could not verify this revision.");
      }
      setBundle({...result, requestedData: includeData});
    } catch (reason) { setError(reason.message); setBundle(null); }
    finally { setBusy(false); }
  };
  return <section className="project-export" aria-label={es ? "Paquete de la aplicación" : "Application package"}>
    <h3 className="font-semibold">{project.name} · {label}</h3>
    {revision !== project.revision && <p className="help">{es ? "Vas a exportar una versión anterior." : "You are exporting an earlier revision."}</p>}
    {dirty && <p role="status">{es ? "Los cambios sin guardar quedan fuera del ZIP." : "Unsaved edits are excluded from the ZIP."}</p>}
    <div className="export-options">
      <label><input type="checkbox" checked={includeData} disabled={busy} onChange={event => {
        setIncludeData(event.target.checked); setBundle(null); setError("");
      }} />{es ? "Incluir copia de los datos" : "Include a data copy"}</label>
      <button className="btn" type="button" disabled={disabled || busy || !revision} onClick={prepare}>
        {busy ? (es ? "Verificando…" : "Verifying…") : bundle ? (es ? "Volver a exportar" : "Export again") :
          (es ? "Exportar aplicación" : "Export application")}
      </button>
    </div>
    {includeData && <p className="help">{es ? "Se incluyen los datos actuales, aunque el código sea de una versión anterior." :
      "Includes current records, even with an older source revision."}</p>}
    {error && <p role="alert">{error}</p>}
    {bundle && !busy && <Receipt key={bundle.download_url} {...{bundle, es, notify, label}} />}
  </section>;
}

export function CanvasExport({ project, revision, es, notify, disabled }) {
  const dialog = useRef(null);
  return <>
    <button className="btn" type="button" disabled={disabled} aria-haspopup="dialog" onClick={() => dialog.current.showModal()}>
      {es ? "Exportar" : "Export"}
    </button>
    <dialog ref={dialog} className="export-dialog" aria-label={es ? "Exportar aplicación" : "Export application"}>
      <div className="export-heading">
        <h2>{es ? "Exportar aplicación" : "Export application"}</h2>
        <button type="button" className="btn btn-sm" onClick={() => dialog.current.close()}>{es ? "Cerrar" : "Close"}</button>
      </div>
      <ProjectExport key={revision} {...{project, revision, es, notify, disabled}} />
    </dialog>
  </>;
}
