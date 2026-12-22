import React, { useCallback, useEffect, useState } from "react";
import { useApp } from "../../App.jsx";
import { api } from "../../api.js";
import { CopyButton } from "../ui.jsx";
import { enhanceFamilyLinks } from "../../familyLinks.js";

export default function DiagramShare({ row, node, dirty, pending }) {
  const { lang, t } = useApp();
  const es = lang === "es";
  const [projects, setProjects] = useState(null);
  const [project, setProject] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [linked, setLinked] = useState("");
  const [shape, setShape] = useState(false);
  const [fallback, setFallback] = useState("");
  const attachLinks = useCallback(element => enhanceFamilyLinks(element, lang), [lang]);
  const target = { id: row.id, revision: row.revision };
  const nodeUri = node && row.uri + "#node:" + encodeURIComponent(node.id);
  const unavailable = es ? "Atlas no está disponible. Vuelve a intentarlo." : "Atlas is unavailable. Try again.";

  useEffect(() => {
    setFallback("");
    setMessage("");
    setError("");
    setLinked("");
    setShape(false);
  }, [node?.id, dirty, row.revision]);

  async function run(action) {
    setError("");
    setMessage("");
    if (action !== "publish") setLinked("");
    setBusy(true);
    try {
      if (action === "projects") {
        const result = await api.diagramAtlasProjects();
        if (!result.ok) throw new Error();
        setProjects(result.projects);
        setProject("");
      } else if (action === "link") {
        const result = await api.diagramLink({ ...target, project_id: project, node_id: shape && node ? node.id : null });
        if (!result.ok) throw new Error();
        setLinked(result.project_uri);
        setMessage(es ? "Referencia guardada." : "Reference saved.");
      } else {
        const result = await api.diagramPublish(target);
        if (result.queued) setMessage(es ? "Ficha en cola para publicar." : "Card queued for publication.");
        else if (result.ok) setMessage(es ? "Ficha publicada." : "Card published.");
        else throw new Error();
      }
    } catch (e) {
      if (e.status === 409) setError(es ? "Hay una revisión más reciente. Vuelve a abrir el documento." : "A newer revision exists. Reopen the document.");
      else if (e.status === 404) setError(es ? "El documento o la forma ya no existe." : "The document or shape no longer exists.");
      else setError(action === "publish" ? (es ? "No se pudo publicar la ficha." : "Could not publish the card.") : unavailable);
    } finally { setBusy(false); }
  }

  return <details className="de-share">
    <summary>{es ? "Compartir diagrama" : "Share diagram"}</summary>
    {dirty && <p className="help">{es ? "Guarda los cambios para compartirlos. Los enlaces abren la última versión guardada." : "Save changes to share them. Links open the latest saved revision."}</p>}
    <div className="de-actions">
      <CopyButton t={t} value={row.uri} label={es ? "Copiar enlace al diagrama" : "Copy diagram link"} onError={() => setFallback(row.uri)} />
      {node && !dirty && <CopyButton key={nodeUri} t={t} value={nodeUri} label={es ? "Copiar enlace a la forma" : "Copy shape link"} onError={() => setFallback(nodeUri)} />}
    </div>
    {fallback && <input autoFocus className="field" aria-label={es ? "Enlace para copiar" : "Link to copy"} readOnly value={fallback} onFocus={e => e.target.select()} />}
    <div className="de-actions">
      <button className="btn btn-sm" disabled={busy} onClick={() => run("projects")}>
        {projects ? (es ? "Actualizar proyectos" : "Refresh projects") : (es ? "Elegir proyecto de Atlas" : "Choose Atlas project")}
      </button>
      {projects?.length === 0 && <span className="help">{es ? "No hay proyectos activos compartidos con Vitruvius." : "No active projects shared with Vitruvius."}</span>}
      {projects?.length > 0 && <>
        <select className="field" aria-label={es ? "Proyecto de Atlas" : "Atlas project"} disabled={busy} value={project} onChange={e => { setProject(e.target.value); setLinked(""); setMessage(""); }}>
          <option value="">{es ? "Selecciona un proyecto…" : "Select project…"}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.name} · {p.id}</option>)}
        </select>
        {node && !dirty && <label><input type="checkbox" checked={shape} disabled={busy} onChange={e => setShape(e.target.checked)} /> {es ? "Enlazar la forma seleccionada" : "Link selected shape"}</label>}
        <button className="btn btn-primary btn-sm" disabled={!project || pending || dirty || busy} onClick={() => run("link")}>{es ? "Enlazar en Atlas" : "Link in Atlas"}</button>
      </>}
    </div>
    <div className="de-actions">
      <button className="btn btn-sm" disabled={pending || dirty || busy} onClick={() => run("publish")}>{es ? "Publicar ficha en memoria" : "Publish card to memory"}</button>
      <span className="help">{es ? "Incluye el título, el tipo y los textos de las formas." : "Includes the title, type and shape labels."}</span>
    </div>
    {error && <p role="alert">{error}</p>}
    <div className="de-actions" role="status">{busy ? (es ? "Conectando…" : "Connecting…") : message}
      {linked && <span key={linked} ref={attachLinks}><a className="btn btn-sm" href={linked}>{es ? "Abrir proyecto en Atlas" : "Open project in Atlas"}</a></span>}
    </div>
  </details>;
}
