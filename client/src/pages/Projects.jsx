import React, { useEffect, useRef, useState } from "react";
import CanvasTemplateGallery from "../canvas/CanvasTemplateGallery.jsx";
import "../canvas/builder.css";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import { Empty } from "../components/ui.jsx";
import { ProjectExport } from "../components/ProjectExport.jsx";
import PreviewSelection from "../components/PreviewSelection.jsx";
import CaptureWarning from "../components/CaptureWarning.jsx";
import FamilyRelated, { relatedEndpoint } from "../components/FamilyRelated.jsx";
import { markFamilyArrival } from "../familyArrival.js";
import { useHashQuery } from "./OpenItem.jsx";
import LinkedText from "../components/LinkedText.jsx";
import { ModeChoice, ProposalList, useProposals, useWaiting } from "../components/Proposals.jsx";
import SitePanel from "../components/SitePanel.jsx";

/** The brief written when the project was created (the `description` of its project.json), shown with family links. */
export function projectDescription(project) {
  try {
    const spec = JSON.parse(project?.files?.["project.json"] || "{}");
    return spec && typeof spec.description === "string" ? spec.description.trim() : "";
  } catch {
    return "";
  }
}
import { prepareProjectCreation, projectCreationError } from "./projectCreation.js";
import { PreviewFrames, previewAllow, useProjectPreviewCanvas } from "../canvas/projectPreview.jsx";
import { rememberProject } from "../canvas/recentProject.js";
import { createCanvasProject, openCreatedCanvas } from "../canvas/createCanvasProject.js";

const blankBookingOption = (key) => ({ key, title: "", category: "", description: "" });

export default function Projects({ param }) {
  const { lang, notify, t } = useApp();
  const query = useHashQuery();
  const arrived = query.get("from") === "hoard";
  const heading = useRef(null);
  const es = lang === "es";
  const [startMode,setStartMode]=useState(query.has("new") ? "gallery" : "classic");
  const [catalogChoice,setCatalogChoice]=useState(null);
  const catalogue=startMode==="gallery" || startMode==="recommend";
  const catalogueReady = catalogChoice?.provenance?.license_status === "verified" && !catalogChoice.pendingColor;
  const [templates, setTemplates] = useState([]);
  const [{ active: projects, archived }, setProjects] = useState({ active: [], archived: [] });
  const [showArchived, setShowArchived] = useState(false);
  const [archivePending, setArchivePending] = useState(null);
  const [deletePending, setDeletePending] = useState(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [template, setTemplate] = useState("work-board");
  const [createLanguageOverride, setCreateLanguageOverride] = useState(null);
  const createLanguage = createLanguageOverride ?? lang;
  const [bookingOptions, setBookingOptions] = useState(() => [blankBookingOption(0)]);
  const nextBookingKey = useRef(1);
  const [createError, setCreateError] = useState("");
  const [templatesUnavailable, setTemplatesUnavailable] = useState(false);
  const selectedTemplate = templates.find((item) => item.id === template);
  const itemLimits = selectedTemplate?.creation?.items;
  const [project, setProject] = useState(null);
  const [missingProject, setMissingProject] = useState(null);
  const projectName = project?.id === param ? project?.name : null;
  useEffect(() => {
    if (arrived && projectName) return markFamilyArrival(heading.current, projectName, lang);
  }, [arrived, param, projectName, lang]);
  const [chosenFile, setFile] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [newFile, setNewFile] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState("");
  const [render, setRender] = useState(null);
  const waiting = useWaiting();
  const proposals = useProposals({ projectId: project?.id === param ? param : null, revision: project?.revision, lang, notify, onRevision: () => syncRevision() });
  const loadSequence = useRef(0);
  const listSequence = useRef(0);
  const currentId = useRef(param);
  currentId.current = param;
  const createDraft = useRef();
  createDraft.current = { name, description, template, bookingOptions, lang };
  const draftPrefix = project ? `${project.id}:${project.selected_revision}:` : "";
  const draftPaths = project ? Object.keys(drafts).filter((key) => key.startsWith(draftPrefix)).map((key) => key.slice(draftPrefix.length)) : [];
  const filePaths = [...new Set([...Object.keys(project?.files ?? {}), ...draftPaths])].sort();
  const homeFile = project?.template === "booking" ? "public/index.html" : "pages/index.html";
  const file = [chosenFile, homeFile, "pages/index.html"].find((path) => filePaths.includes(path)) ?? filePaths[0] ?? "";
  const draftKey = draftPrefix + file;
  const source = project ? drafts[draftKey] ?? project.files[file] ?? "" : "";
  const activeView = useRef({ revision: null, file });
  activeView.current = { revision: project?.selected_revision, file, dirty: !!draftPaths.length };
  useCopilotForm("app-create-draft", {
    initial: { name: "", description: "", template: "work-board", lang },
    current: { name, description, template, lang: createLanguage },
  });
  useCopilotForm("app-source-draft", { objectId: project?.id, initial: { file, source: project?.files[file] ?? "" }, current: { file, source, revision: project?.selected_revision } });
  useCopilotObjects(project ? [{ kind: "app_project", id: project.id }] : []);
  const loadList = async () => {
    const sequence = ++listSequence.current;
    try {
      const [active, archivedList] = await Promise.all([api.appProjects(), api.appProjects(true)]);
      if (sequence === listSequence.current) setProjects({ active: active.projects, archived: archivedList.projects });
    } catch (error) { if (sequence === listSequence.current) notify(error.message); }
  };
  const loadProject = async (id, revision) => {
    const sequence = ++loadSequence.current;
    try {
      const data = await api.appProject(id, revision);
      if (sequence !== loadSequence.current || currentId.current !== id) return;
      setMissingProject(null);
      setProject(data);
      setPreview((current) => current?.state === "running" && data.preview.state === "running" ? current : data.preview);
    } catch (error) {
      if (sequence !== loadSequence.current || currentId.current !== id) return;
      if (error.status === 404) {
        setProject(null);
        setPreview(null);
        setArchivePending(null);
        setMissingProject(id);
        return;
      }
      notify(error.message);
    }
  };
  const syncRevision = async () => {
    const id = project.id;
    const sequence = loadSequence.current;
    try {
      const data = await api.appProject(id);
      if (sequence !== loadSequence.current || currentId.current !== id) return;
      setProject((current) => {
        if (!current || current.id !== id) return current;
        if (current.selected_revision === current.revision && !activeView.current.dirty) return data;
        return { ...data, selected_revision: current.selected_revision, files: current.files, source_sha256: current.source_sha256 };
      });
      loadList();
    } catch (error) { if (sequence === loadSequence.current && currentId.current === id) notify(error.message); }
  };
  const { frameRef: previewFrame, attachFrame, frames: previewFrames, visible: visiblePreview } = useProjectPreviewCanvas({
    projectId: project?.id === param ? param : null, preview, baseline: project?.revision, lang, onRevision: syncRevision,
    onError: () => notify(es ? "No se pudo actualizar la vista previa. Se mantiene la página anterior." : "The preview could not update. The previous page is still visible."),
  });
  useEffect(() => {
    loadList();
    api.appTemplates().then((data) => setTemplates(data.templates)).catch(() => setTemplatesUnavailable(true));
  }, []);
  useEffect(() => {
    loadSequence.current++;
    setProject(null); setPreview(null); setRender(null); setFile(null);
    setArchivePending(null);
    setDeletePending(null);
    if (param) loadProject(param, new URLSearchParams(window.location.search).get("source_revision") || undefined);
    return () => { loadSequence.current++; };
  }, [param]);
  useCopilotRefresh(() => { loadList(); if (param) loadProject(param); });
  const loadedProjectId = project?.id;
  useEffect(() => {
    if (loadedProjectId && loadedProjectId === param) rememberProject(loadedProjectId);
  }, [loadedProjectId, param]);

  const changeBookingOptions = (update) => {
    setBookingOptions(update);
    setCreateError("");
  };
  const editBookingOption = (key, field, value) => {
    changeBookingOptions((options) => options.map((option) => option.key === key ? { ...option, [field]: value } : option));
  };
  const create = async (event) => {
    event.preventDefault();
    if (busy || !(catalogue ? catalogueReady : selectedTemplate) || !name.trim()) return;
    const input = catalogue ? {body:{name:name.trim(),description,style:catalogChoice.style}} : prepareProjectCreation({ name, description, template, lang: createLanguage }, itemLimits, bookingOptions, es);
    if (input.error) {
      setCreateError(input.error);
      if (input.field) event.currentTarget.elements.namedItem(input.field)?.focus();
      return;
    }
    setBusy("create");
    setCreateError("");
    const submittedRoute = window.location.hash;
    try {
      const data = startMode === "classic" ? await api.appProjectCreate(input.body, lang)
        : await createCanvasProject({ choice: catalogue ? catalogChoice : null, name: name.trim(), description, lang: createLanguage, uiLang: lang });
      rememberProject(data.id);
      if (createDraft.current.name === name) setName("");
      if (createDraft.current.description === description) setDescription("");
      setCreateLanguageOverride((current) => current === createLanguageOverride ? null : current);
      if (itemLimits && createDraft.current.bookingOptions === bookingOptions) {
        setBookingOptions([blankBookingOption(nextBookingKey.current++)]);
      }
      await loadList();
      if (window.location.hash === submittedRoute) {
        setShowArchived(false);
        if(startMode==="classic") window.location.hash = "#/projects/" + data.id;
        else await openCreatedCanvas(data.id, submittedRoute, notify);
      }
    } catch (error) {
      if (createDraft.current.template === template && createDraft.current.lang === lang) {
        setCreateError(projectCreationError(error, es));
      }
    } finally { setBusy(""); }
  };
  const save = async () => {
    const captured = { id: project.id, file, source, revision: project.selected_revision, key: draftKey };
    loadSequence.current++; setBusy("save");
    try {
      const data = await api.appProjectUpdate(captured.id, { files: { [captured.file]: captured.source }, expected_revision: captured.revision }, lang);
      if (currentId.current !== captured.id) return;
      loadSequence.current++;
      if (activeView.current.revision === captured.revision) setProject(data);
      else loadProject(captured.id, activeView.current.revision);
      setDrafts((current) => {
        const next = { ...current };
        const prefix = `${captured.id}:${captured.revision}:`;
        for (const [key, value] of Object.entries(current)) {
          if (!key.startsWith(prefix)) continue;
          const path = key.slice(prefix.length);
          if (key === captured.key && value === captured.source) delete next[key];
          else {
            const newKey = `${captured.id}:${data.selected_revision}:${path}`;
            if (next[newKey] === undefined) next[newKey] = value;
          }
        }
        return next;
      });
      notify(es ? "Versión guardada" : "Revision saved"); loadList();
    } catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };
  const run = async (operation) => {
    const id = project.id; loadSequence.current++; setBusy(operation);
    try {
      const result = await api.appProjectPreview(id, { operation, revision: project.selected_revision });
      if (currentId.current === id) { loadSequence.current++; setPreview(result); }
    } catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };
  const capture = async () => {
    const id = project.id; setBusy("render");
    try { const result = await api.appProjectRender(id, { revision: project.selected_revision, widths: [390, 1440] }); if (currentId.current === id) setRender(result); }
    catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };
  const changeArchive = async (item, operation) => {
    setBusy(operation);
    const archiving = operation === "archive";
    try {
      await api.appProjectArchive(item.id, {
        operation, confirm: true, lang, expected_revision: item.revision, expected_updated_ts: item.updated_ts,
      });
      if (archiving && currentId.current === item.id) {
        loadSequence.current++;
        setProject(null);
        setPreview(null);
        setArchivePending(null);
        setShowArchived(true);
        window.location.hash = "#/projects";
      } else if (!archiving) {
        setShowArchived(false);
        if (currentId.current === item.id) loadProject(item.id);
        else if (!currentId.current) window.location.hash = "#/projects/" + item.id;
      }
      notify(archiving ? (es ? "Proyecto archivado" : "Project archived") : (es ? "Proyecto restaurado" : "Project restored"));
      await loadList();
    } catch (error) {
      notify(error.message);
      if (error.status === 409 || error.status === 404) {
        setArchivePending(null);
        loadList();
        if (archiving && currentId.current === item.id) loadProject(item.id);
      }
    } finally { setBusy(""); }
  };

  const deleteProject = async (item) => {
    setBusy("delete");
    let archivedHere = false;
    try {
      if (!item.archived) {
        const receipt = await api.appProjectArchive(item.id, {
          operation: "archive", confirm: true, lang, expected_revision: item.revision, expected_updated_ts: item.updated_ts,
        });
        item = { ...item, ...receipt };
        archivedHere = true;
      }
      const result = await api.appProjectDelete(item.id, {
        confirm: true, lang, expected_revision: item.revision, expected_updated_ts: item.updated_ts,
      });
      setProjects((current) => ({
        active: current.active.filter(({ id }) => id !== item.id), archived: current.archived.filter(({ id }) => id !== item.id),
      }));
      notify(result.warning || (es ? "Proyecto borrado definitivamente" : "Project permanently deleted"));
    } catch (error) {
      notify(error.message);
      if (archivedHere) setShowArchived(true);
      else if (currentId.current === item.id && error.status === 409) loadProject(item.id);
    } finally {
      setDeletePending(null);
      if (archivedHere && currentId.current === item.id) {
        loadSequence.current++;
        setProject(null);
        setPreview(null);
        window.location.hash = "#/projects";
      }
      await loadList();
      setBusy("");
    }
  };

  const confirmDeletion = deletePending && (<div className="flex flex-col gap-2 mt-2" role="group" aria-labelledby="project-delete-question">
              <p id="project-delete-question" className="font-semibold break-words">
                {es ? `¿Borrar definitivamente «${deletePending.name}»?` : `Permanently delete “${deletePending.name}”?`}
              </p>
              <p className="help">{es
                ? "Se borrarán sus datos, versiones y exportaciones guardadas. No se puede deshacer."
                : "Its data, revisions and saved exports will be deleted. This cannot be undone."}</p>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="btn" disabled={!!busy} onClick={() => setDeletePending(null)}>{es ? "Cancelar" : "Cancel"}</button>
                <button type="button" className="btn btn-danger" disabled={!!busy} onClick={() => deleteProject(deletePending)}>{busy === "delete"
                  ? (es ? "Borrando…" : "Deleting…")
                  : (es ? "Confirmar borrado" : "Confirm deletion")}</button>
              </div>
            </div>);

  return <div className="flex flex-col gap-6">
    <h1 className="text-[20px] font-semibold">{es ? "Aplicaciones" : "Applications"}</h1>
    <details className="panel" open={query.has("new") || (!showArchived && !projects.length && !project)}><summary className="cursor-pointer font-semibold">{es ? "Crear aplicación" : "Create application"}</summary>
    <form className="flex flex-col gap-3 mt-3" onSubmit={create} noValidate>
      <div className="grid md:grid-cols-2 gap-3">
        <label className="label">{es ? "Nombre" : "Name"}<input className="field mt-1" value={name} onChange={(event) => { setName(event.target.value); setCreateError(""); }} required /></label>
        <label className="label">{es?"Cómo empezar":"Start with"}<select className="field mt-1" value={startMode} onChange={e=>{
          const mode=e.target.value;setStartMode(mode);setCatalogChoice(null);setCreateError("");
          if(mode==="blank")setTemplate("static-page");if(mode==="classic")setTemplate("work-board");
        }}>{[["classic","Iniciadores clásicos","Classic starters"],["gallery","Elegir una plantilla","Choose a template"],["recommend","Describir lo que quiero","Describe what I want"],["blank","En blanco","Blank"]].map(r=><option key={r[0]} value={r[0]}>{r[es?1:2]}</option>)}</select></label>
        {startMode==="classic"&&(<label className="label">{es ? "Punto de partida" : "Starting point"}<select aria-label={es ? "Punto de partida" : "Starting point"} className="field mt-1" value={template} onChange={(event) => { setTemplate(event.target.value); setCreateError(""); }}>{templates.map((item) => <option key={item.id} value={item.id}>{es ? item.name_es : item.name}</option>)}</select></label>)}
        <label className="label">{es ? "Idioma de la aplicación" : "Application language"}
          <select aria-label={es ? "Idioma de la aplicación" : "Application language"} className="field mt-1" value={createLanguage} onChange={(event) => setCreateLanguageOverride(event.target.value)}>
            <option value="es" lang="es">Español</option>
            <option value="en" lang="en">English</option>
          </select>
        </label>
      </div>
      {!catalogue && <label className="label">{es ? "Descripción" : "Description"}<input className="field mt-1" value={description} onChange={(event) => setDescription(event.target.value)} /></label>}
      {startMode !== "recommend" && <button type="button" className="btn self-start" onClick={()=>{
        setStartMode("recommend"); setCatalogChoice(null); setCreateError("");
      }}>{es ? "Elegir plantilla con el agente" : "Choose a template with the assistant"}</button>}
      {catalogue && <CanvasTemplateGallery key={startMode} mode={startMode} es={es} description={description} onDescriptionChange={setDescription} chosen={catalogChoice} onChoose={setCatalogChoice}/>}
      {startMode === "gallery" && <details>
        <summary>{es ? "Descripción del proyecto (opcional)" : "Project description (optional)"}</summary>
        <label className="label">{es ? "Descripción" : "Description"}
          <input className="field mt-1" value={description} onChange={(event) => setDescription(event.target.value)} />
        </label>
      </details>}
      {!catalogue && itemLimits && <fieldset className="min-w-0 flex flex-col gap-3" aria-describedby="booking-creation-help">
        <legend className="font-semibold mb-1">{es ? "Opciones de reserva" : "Booking options"}</legend>
        <p id="booking-creation-help" className="help">{es
          ? `Añade entre ${itemLimits.min} y ${itemLimits.max} opciones. El nombre y la categoría son obligatorios.`
          : `Add between ${itemLimits.min} and ${itemLimits.max} options. Each needs a name and category.`}</p>
        {bookingOptions.map((option, index) => <fieldset key={option.key} className="min-w-0 border-t pt-2" style={{ borderColor: "var(--line)" }}>
          <legend className="label pr-2">{es ? "Opción" : "Option"} {index + 1}</legend>
          <div className="grid md:grid-cols-2 gap-3">
            <label className="label">{es ? "Nombre de la opción" : "Option name"}
              <input name={`booking-${option.key}-title`} className="field mt-1" value={option.title} required
                onChange={(event) => editBookingOption(option.key, "title", event.target.value)} />
            </label>
            <label className="label">{es ? "Categoría de la opción" : "Option category"}
              <input name={`booking-${option.key}-category`} className="field mt-1" value={option.category} required
                onChange={(event) => editBookingOption(option.key, "category", event.target.value)} />
            </label>
          </div>
          <label className="label mt-3">{es ? "Descripción de la opción (opcional)" : "Option description (optional)"}
            <input className="field mt-1" value={option.description} onChange={(event) => editBookingOption(option.key, "description", event.target.value)} />
          </label>
          {bookingOptions.length > itemLimits.min && <button className="btn mt-2" type="button"
            onClick={() => changeBookingOptions((current) => current.filter((item) => item.key !== option.key))}>
            {es ? "Quitar opción" : "Remove option"} {index + 1}
          </button>}
        </fieldset>)}
        <button className="btn self-start" type="button" disabled={bookingOptions.length >= itemLimits.max}
          onClick={() => {
            const option = blankBookingOption(nextBookingKey.current++);
            changeBookingOptions((current) => [...current, option]);
          }}>{es ? "Añadir opción" : "Add option"}</button>
      </fieldset>}
      <p className="help">{es ? "Incluye páginas, datos persistentes y servidor propio. El código se puede editar y exportar para usarlo por separado." : "Includes pages, persistent data and its own server. Edit and export the code to run it independently."}</p>
      {(createError || templatesUnavailable) && <p role="alert" className="rounded-md border p-3 text-[13px] break-words"
        style={{ background: "var(--danger-bg)", borderColor: "#e5534b66" }}>
        {templatesUnavailable ? (es ? "No se pudieron cargar las plantillas. Vuelve a cargar la página."
          : "Could not load the templates. Reload the page.") : createError}
      </p>}
      <button className="btn btn-primary self-start" disabled={!!busy || !(catalogue ? catalogueReady : selectedTemplate) || !name.trim()}>{busy === "create" ? (es ? "Creando…" : "Creating…") : startMode==="classic"?(es ? "Crear" : "Create"):(es?"Crear y abrir en el lienzo":"Create and open canvas")}</button>
    </form></details>
    <div className="grid grid-cols-1 lg:grid-cols-[240px_minmax(0,1fr)] gap-5">
      <aside className="panel">
        <h2 className="font-semibold mb-3">{es ? "Proyectos" : "Projects"}</h2>
        <div className="flex gap-2 flex-wrap mb-3" role="group" aria-label={es ? "Estado de los proyectos" : "Project status"}>
          <button type="button" className={showArchived ? "btn" : "btn btn-active"} aria-pressed={!showArchived} onClick={() => { setShowArchived(false); setDeletePending(null); }}>{es ? "Activos" : "Active"}</button>
          <button type="button" className={showArchived ? "btn btn-active" : "btn"} aria-pressed={showArchived} onClick={() => { setShowArchived(true); loadList(); }}>{es ? "Archivados" : "Archived"}</button>
        </div>
        {showArchived ? (archived.length ? <ul className="flex flex-col gap-3">
          {archived.map((item) => <li key={item.id} data-hoard-thing={`hoard://vitruvius/project/${item.id}`} data-hoard-type="design" data-hoard-title={item.name} className="flex flex-col gap-1 border-t pt-3" style={{ borderColor: "var(--line)" }}>
            <strong className="break-words line-clamp-6">{item.name}</strong>
            <span className="help">{es ? "Versiones guardadas" : "Saved revisions"} · {item.revisions.length}</span>
            <div className="flex flex-wrap gap-2 mt-1">
              <button type="button" className="btn" disabled={!!busy || !!deletePending} aria-label={(es ? "Restaurar " : "Restore ") + item.name}
                onClick={() => changeArchive(item, "restore")}>{es ? "Restaurar" : "Restore"}</button>
              <button type="button" className="btn btn-danger" disabled={!!busy || !!deletePending}
                aria-expanded={deletePending?.id === item.id}
                onClick={() => setDeletePending({ ...item, archived: true })}>{es ? "Borrar definitivamente…" : "Delete permanently…"}</button>
            </div>
            {deletePending?.id === item.id && confirmDeletion}
          </li>)}
        </ul> : <p className="help">{es ? "No hay proyectos archivados." : "There are no archived projects."}</p>) : <>
          {!projects.length && <p className="help">{es ? "Crea una aplicación para empezar." : "Create an application to begin."}</p>}
          <div className="flex flex-col gap-2">{projects.map((item) => <a key={item.id} data-hoard-thing={`hoard://vitruvius/project/${item.id}`} data-hoard-type="design" data-hoard-title={item.name} className={`btn block whitespace-normal text-left break-words ${item.id === param ? "btn-active" : ""}`} href={`#/projects/${item.id}`} aria-current={item.id === param ? "page" : undefined} title={item.name.length > 160 ? item.name : undefined}>{item.name.length > 160 ? `${item.name.slice(0, 160)}…` : item.name}{waiting[item.id] ? <span className="chip ml-2" style={{ background: "var(--surface)" }} title={es ? "Cambios por decidir" : "Changes to decide"}>{waiting[item.id]}</span> : null}</a>)}</div>
        </>}
      </aside>
      {!project && param && missingProject === param ? (
        <div className="panel" role="alert">
          <p>{t("open_not_found")}</p>
          <a className="btn btn-sm inline-block mt-3" href="#/projects">{t("open_to_projects")}</a>
        </div>
      ) : !project ? <Empty>{showArchived
        ? (es ? "Restaura un proyecto para volver a editarlo." : "Restore a project to edit it again.")
        : (es ? "Selecciona un proyecto para editarlo y probarlo." : "Select a project to edit and test it.")}</Empty> : <div className="min-w-0 flex flex-col gap-4">
        <div className="panel">
          <h2 ref={heading} data-hoard-thing={`hoard://vitruvius/project/${project.id}`} data-hoard-type="design" data-hoard-title={project.name} data-hoard-drag="off" className="text-[16px] font-semibold break-words line-clamp-6" title={project.name}>{project.name}</h2>
          <LinkedText as="p" className="help mt-1 whitespace-pre-wrap break-words" data-testid="project-description" text={projectDescription(project)} lang={lang} />
          <div className="flex gap-2 items-center flex-wrap mt-3">
            <label className="label">{es ? "Versión" : "Revision"}<select aria-label={es ? "Versión" : "Revision"} className="field" value={project.selected_revision} onChange={(event) => loadProject(project.id, event.target.value)}>{project.revisions.map((revision, index) => <option key={revision} value={revision}>{index + 1}{revision === project.revision ? (es ? " · actual" : " · current") : ""}</option>)}</select></label>
            <a className="btn" href={`#/canvas/${project.id}`}>{es ? "Abrir en el Lienzo" : "Open in Canvas"}</a>
            <button className="btn" disabled={!!busy} onClick={() => run("start")}>{busy === "start" ? (es ? "Abriendo…" : "Opening…") : (es ? "Abrir vista previa" : "Open preview")}</button>
            {preview?.state === "running" && <a className="btn" href={`/design${preview.open_path}?lang=${lang}`} target="_blank" rel="noopener noreferrer">{es ? "Abrir en pestaña" : "Open in tab"}</a>}
            {preview?.state === "running" && <button className="btn" disabled={!!busy} onClick={() => run("stop")}>{es ? "Detener vista previa" : "Stop preview"}</button>}
            <button className="btn" disabled={!!busy} onClick={capture}>{busy === "render" ? (es ? "Capturando…" : "Capturing…") : (es ? "Capturar para revisión" : "Capture for review")}</button>
            <button type="button" className="btn" disabled={!!busy || !!archivePending || !!deletePending} aria-expanded={!!archivePending}
              onClick={() => setArchivePending({ id: project.id, revision: project.revision, updated_ts: project.updated_ts, name: project.name })}>
              {es ? "Archivar proyecto…" : "Archive project…"}
            </button>
            <button type="button" className="btn btn-danger" disabled={!!busy || !!archivePending || !!deletePending}
              aria-expanded={deletePending?.id === project.id}
              onClick={() => setDeletePending({ id: project.id, revision: project.revision, updated_ts: project.updated_ts, name: project.name, archived: false })}>
              {es ? "Borrar proyecto…" : "Delete project…"}
            </button>
          </div>
          {deletePending?.id === project.id && confirmDeletion}
          {archivePending && <div className="border-t mt-3 pt-3" style={{ borderColor: "var(--line)" }} role="group" aria-labelledby="project-archive-question">
            <p id="project-archive-question" className="font-semibold break-words">{es ? "¿Archivar " + archivePending.name + "?" : "Archive " + archivePending.name + "?"}</p>
            <p className="help mt-1">{es
              ? "Se cerrará la vista previa. Se conservarán el historial guardado y los datos. Podrás restaurar el proyecto desde Archivados."
              : "The preview will close. Saved history and data will be kept. Restore the project from Archived."}</p>
            {!!draftPaths.length && <p className="help mt-1">{es ? "Hay cambios sin guardar en esta sesión." : "This session has unsaved changes."}</p>}
            <div className="flex gap-2 flex-wrap mt-3">
              <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => changeArchive(archivePending, "archive")}>{es ? "Confirmar archivo" : "Confirm archive"}</button>
              <button type="button" className="btn" disabled={!!busy} onClick={() => setArchivePending(null)}>{es ? "Cancelar" : "Cancel"}</button>
            </div>
          </div>}
          {preview?.state === "running" && visiblePreview && <p className="help mt-3">{visiblePreview.revision === project.selected_revision ? (es ? "Vista previa de esta versión" : "Preview of this revision") : (es ? "La vista previa muestra otra versión" : "Preview shows another revision")}</p>}
        </div>
        <div className="panel">
          <h3 className="font-semibold mb-2">{es ? "Cambios del asistente" : "Assistant changes"}</h3>
          <div className="flex flex-col gap-3"><ModeChoice state={proposals} es={es} /><ProposalList state={proposals} es={es} /></div>
        </div>
        <SitePanel key={project.id} projectId={project.id} revision={project.revision} es={es} notify={notify}
          onRevision={syncRevision} />
        {preview?.state === "running" && <PreviewFrames frames={previewFrames} frameRef={attachFrame} allow={previewAllow(project)} title={es ? "Vista previa de aplicación" : "Application preview"} />}
        <PreviewSelection project={project} preview={preview} frameRef={previewFrame} frameKey={previewFrames[0]?.key} es={es} notify={notify} />
        <div className="panel">
          <h3 className="font-semibold">{es ? "Archivos de la aplicación" : "Application files"}</h3>
            <label className="label mt-3">{es ? "Archivo" : "File"}<select aria-label={es ? "Archivo" : "File"} className="field" value={file} onChange={(event) => setFile(event.target.value)}>{filePaths.map((path) => <option key={path} value={path}>{path}{drafts[draftPrefix + path] !== undefined ? " *" : ""}</option>)}</select></label>
          <label className="label mt-3">{es ? "Fuente editable" : "Editable source"}<textarea aria-label={es ? "Fuente editable" : "Editable source"} className="field mt-1" rows={12} value={source} onChange={(event) => setDrafts((current) => ({ ...current, [draftKey]: event.target.value }))} /></label>
          <div className="flex gap-2 items-center flex-wrap mt-3"><button className="btn btn-primary" disabled={!!busy || drafts[draftKey] === undefined} onClick={save}>{busy === "save" ? (es ? "Guardando…" : "Saving…") : (es ? "Guardar archivo" : "Save file")}</button><span className="help">{es ? "Guardar conserva las versiones anteriores y los datos." : "Saving retains earlier revisions and data."}</span></div>
          <details className="mt-3"><summary className="cursor-pointer help">{es ? "Añadir archivo" : "Add file"}</summary><div className="flex gap-2 flex-wrap mt-2"><input className="field flex-1 min-w-0" aria-label={es ? "Ruta del archivo nuevo" : "New file path"} placeholder="pages/about.html" value={newFile} onChange={(event) => setNewFile(event.target.value)} /><button className="btn" type="button" disabled={!newFile.trim()} onClick={() => { if (!Object.hasOwn(project.files, newFile)) setDrafts((current) => ({ ...current, [draftPrefix + newFile]: current[draftPrefix + newFile] ?? "" })); setFile(newFile); setNewFile(""); }}>{es ? "Añadir" : "Add"}</button></div></details>
        </div>
        <div className="panel">
          <ProjectExport key={draftPrefix} project={project} revision={project.selected_revision} es={es}
            notify={notify} dirty={!!draftPaths.length} disabled={!!busy} />
        </div>
        {render && (
          <div className="panel">
            <p className="help">{es ? "Captura guardada en el historial de Crítica." : "Capture saved in Critique history."}</p>
            <CaptureWarning captures={render.capture_truncation} lang={lang} />
            <a href="#/critique" className="btn mt-2">{es ? "Revisar captura" : "Review capture"}</a>
          </div>
        )}
        {project.id === param && <FamilyRelated uri={"hoard://vitruvius/project/" + project.id} title={project.name}
          endpoint={relatedEndpoint(project.id)} revision={project.revision} inactive={!!draftPaths.length} lang={lang} />}
      </div>}
    </div>
  </div>;
}
