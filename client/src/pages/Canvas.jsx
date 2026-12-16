import React, { useEffect, useRef, useState } from "react";
import CanvasPalette from "../canvas/CanvasPalette.jsx";
import { CanvasDesigner } from "../canvas/CanvasDesigner.jsx";
import { CanvasResponsive, CanvasWidth } from "../canvas/CanvasResponsive.jsx";
import CanvasDefaults from "../canvas/CanvasDefaults.jsx";
import CanvasProgramme from "../canvas/CanvasProgramme.jsx";
import CanvasStart from "../canvas/CanvasStart.jsx";
import { MaterialAppearanceStatus, PieceMenu, useCanvasOperations, useCanvasViewport } from "../canvas/canvasOperations.jsx";
import "../canvas/builder.css";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import { Empty } from "../components/ui.jsx";
import { CanvasExport } from "../components/ProjectExport.jsx";
import PreviewSelection from "../components/PreviewSelection.jsx";
import { CanvasElements, CanvasHistory } from "../canvas/CanvasInspector.jsx";
import { CanvasConversation, CanvasTimeline } from "../canvas/CanvasActivity.jsx";
import { conversationEntry, recordCanvasActivity } from "../canvas/canvasConversation.js";
import ProjectCritiqueLoop from "../components/ProjectCritiqueLoop.jsx";
import { PreviewFrames, previewAllow, useProjectPreviewCanvas } from "../canvas/projectPreview.jsx";
import { recentProjectId, rememberProject } from "../canvas/recentProject.js";
import CanvasSelectionArea, { AreaSelectionButton } from "../canvas/CanvasSelectionArea.jsx";
import { canvasContext, canvasRevisionLabel, isCanvasMessage, modeFromPage, modeMessages, previewPick, supportedModes } from "../canvas/canvasPanel.js";

const RAIL_TABS = ["activity", "design", "elements", "responsive"];
const MODE_TEXT = {
  navigate: ["Navegar", "Navigate", "Usa la aplicación como siempre.", "Use the application as usual."],
  select: ["Seleccionar", "Select", "Haz clic o elige un elemento en el panel. Mayús+clic añade o quita. Arrastra un tirador o pulsa Alt+Intro. Doble clic edita texto. Esc sale.", "Click or choose an element in the panel. Shift+click adds or removes. Drag a handle or press Alt+Enter. Double-click edits text. Esc leaves."],
  comment: ["Comentar", "Comment", "Haz clic en un elemento y escribe la nota en el panel. Esc sale.", "Click an element and write the note in the panel. Esc leaves."],
  handles: ["Tiradores", "Handles", "Arrastra los tiradores para cambiar tamaño, margen o relleno. Esc sale.", "Drag the handles to change size, margin or padding. Esc leaves."],
};
const CONNECTING_MODES = ["navigate", "select", "comment"];
const HELLO_INTERVAL = 500;
const CONNECT_WINDOW = 12000;
const MODE_RETRY = 900;
const MODE_TIMEOUT = 3500;

/**
 * Canvas: one application preview across the screen, the mode toolbar and a side panel with the person's selection.
 * The preview, its live refresh and the agent bridge come from `useProjectPreviewCanvas`, and the selection from
 * `PreviewSelection`, both shared with Applications. This screen only adds the toolbar (modes the inspector announces)
 * and tells the Dock host what is selected through `HoardApp.setContext`, so Faustus sees it in the turn. While it is
 * open, the copilot opens on the left so the preview keeps the right.
 */
export default function Canvas({ param }) {
  const { lang, notify } = useApp();
  const es = lang === "es";
  const [projects, setProjects] = useState([]);
  const [projectsState, setProjectsState] = useState("loading");
  const [project, setProject] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState("");
  const [modes, setModes] = useState(null);
  const capabilities = useRef(null);
  const [mode, setMode] = useState("navigate");
  const [areaActive, setAreaActive] = useState(false);
  const [requestedMode, setRequestedMode] = useState(null);
  const [selection, setSelection] = useState([]);
  const [elements, setElements] = useState(null);
  const [projectError, setProjectError] = useState(false);
  const [comments, setComments] = useState([]);
  const [rail, setRail] = useState("activity");
  const [canvasWidth, setCanvasWidth] = useState(0);
  useEffect(() => setCanvasWidth(0), [param]);
  const [section,setSection] = useState("surface");
  const [mobileTools,setMobileTools] = useState(false);
  const firstMobileSelection = useRef(true);
  const showTools=(tab,part)=>{
    setAreaActive(false);
    setPanelOpen(true); setMobileTools(true); setRail(tab);
    if(part)setSection(part);
  };
  const [panelOpen, setPanelOpen] = useState(true);
  const [projectActions, setProjectActions] = useState(false);
  useEffect(() => setProjectActions(false), [param]);
  const [focusMode, setFocusMode] = useState(false);
  const [liveSteps, setLiveSteps] = useState([]);
  const elementsTimer = useRef(null);
  const projectRequest = useRef(0);
  const currentId = useRef(param);
  currentId.current = param;
  const held = useRef(mode);
  const setConfirmedMode = (next) => { held.current = next; setMode(next); if (next !== "select") setAreaActive(false); };
  const modeChange = useRef(null);
  const modeRequest = useRef(0);
  const lastPreview = useRef(null);

  const loadProject = async (id) => {
    const request = ++projectRequest.current;
    try {
      const data = await api.appProject(id);
      if (currentId.current !== id || request !== projectRequest.current) return;
      setProjectError(false);
      setProject(data);
      setPreview((current) => current?.state === "running" && data.preview.state === "running" ? current : data.preview);
    } catch (error) {
      if (currentId.current !== id || request !== projectRequest.current) return;
      setProjectError(true);
      notify(error.message);
    }
  };
  const syncRevision = async () => { if (currentId.current) loadProject(currentId.current); };
  const reportActivity = (step) => {
    if (step && step.projectId === currentId.current) setLiveSteps((steps) => recordCanvasActivity(steps, step));
  };
  const { frameRef, attachFrame, frames, visible } = useProjectPreviewCanvas({
    projectId: project?.id === param ? param : null, preview, baseline: project?.revision, lang, onRevision: syncRevision,
    onActivity: reportActivity,
    onError: () => notify(es ? "No se pudo actualizar la vista previa. Se mantiene la página anterior." : "The preview could not update. The previous page is still visible."),
  });
  const running = preview?.state === "running" && Boolean(visible);
  const visibleRevision = running ? visible.revision : undefined;
  const previewRevisionLabel = canvasRevisionLabel(project?.revisions || [], visibleRevision, es);
  const frameKey = frames[0]?.key;
  const hasFrame = running && frameKey !== undefined;
  useCanvasViewport(frameRef, hasFrame, frameKey, mobileTools && panelOpen, mode === "navigate");
  const previewSession = running ? (preview.session || preview.url) : null;

  const loadProjects = async () => {
    setProjectsState("loading");
    try {
      const { projects } = await api.appProjects();
      setProjects(projects);
      setProjectsState("ready");
    } catch {
      setProjectsState("error");
    }
  };
  useEffect(() => { void loadProjects(); }, []);
  const starting = new URLSearchParams(window.location.hash.split("?")[1]).has("new");
  const recent = !param && !starting && projectsState === "ready" ? recentProjectId(projects) : null;
  useEffect(() => {
    if (!recent) return;
    const [page, id] = window.location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
    if (page === "canvas" && !id) window.location.replace(`#/canvas/${recent}`);
  }, [recent]);

  const loadedProjectId = project?.id;
  useEffect(() => {
    if (loadedProjectId && loadedProjectId === param) rememberProject(loadedProjectId);
  }, [loadedProjectId, param]);

  const loadedProjectName = project?.name;
  useEffect(() => {
    if (!loadedProjectId || loadedProjectId !== param || projectsState !== "ready") return;
    setProjects((items) => {
      const listed = items.find((item) => item.id === loadedProjectId);
      if (!listed) return [...items,{id:loadedProjectId,name:loadedProjectName}];
      if (listed.name === loadedProjectName) return items;
      return items.map((item) => item === listed ? { ...item, name: loadedProjectName } : item);
    });
  }, [loadedProjectId, loadedProjectName, param, projectsState]);

  useEffect(() => {
    setProject(null); setPreview(null); setProjectError(false); setComments([]); setLiveSteps([]);
    if (param) loadProject(param);
    else setFocusMode(false);
  }, [param]);
  useCopilotRefresh(() => { if (param) loadProject(param); });
  useCopilotObjects(project ? [{ kind: "app_project", id: project.id }] : [],
    project ? { external_project_id: project.id, title: project.name } : null);

  useEffect(() => {
    const onConversation = (event) => reportActivity(conversationEntry(event.detail, event.detail?.projectId));
    window.addEventListener("hoard:copilot-conversation", onConversation);
    return () => window.removeEventListener("hoard:copilot-conversation", onConversation);
  }, []);

  useEffect(() => {
    const expiries = liveSteps.map((step) => step.expiresAt).filter(Number.isFinite);
    if (!expiries.length) return undefined;
    const timer = setTimeout(() => setLiveSteps((steps) => steps.filter(
      (step) => !step.expiresAt || step.expiresAt > Date.now(),
    )), Math.max(0, Math.min(...expiries) - Date.now()) + 5);
    return () => clearTimeout(timer);
  }, [liveSteps]);

  useEffect(() => {
    const root = document.documentElement;
    root.toggleAttribute("data-canvas-focus", focusMode);
    return () => root.removeAttribute("data-canvas-focus");
  }, [focusMode]);

  // Floating conversation stays on the left when opened outside the inline rail.
  useEffect(() => {
    const root = document.documentElement;
    root.dataset.hoardCopilotPosition = "left";
    return () => { delete root.dataset.hoardCopilotPosition; };
  }, []);

  // One preview opening keeps the requested mode across frame replacements. A new opening starts in Navigate.
  useEffect(() => {
    const sameOpening = lastPreview.current?.project === param && lastPreview.current?.session === previewSession;
    const restore = sameOpening ? (modeChange.current?.mode || held.current) : "navigate";
    if (!sameOpening) {
      firstMobileSelection.current = true;
      setMobileTools(false);
    }
    lastPreview.current = hasFrame ? { project: param, session: previewSession } : null;
    capabilities.current = null;
    setModes(null);
    setConfirmedMode("navigate");
    clearModeChange();
    if (hasFrame && restore !== "navigate") queueMode(restore);
    return () => clearTimeout(modeChange.current?.timer);
  }, [param, hasFrame, previewSession, visible?.url, frameKey]);
  useEffect(() => { if (!running) setSelection([]); }, [running, param]);
  useEffect(() => { setSelection([]); }, [param]);

  const originOf = (frame) => { try { return new URL(frame.src, window.location.href).origin; } catch { return null; } };
  const send = (message) => {
    const frame = frameRef.current;
    // A new iframe still holds the host's about:blank document until the preview commits.
    if (!frame?.contentWindow || frame.contentDocument?.URL === "about:blank") return;
    const target = originOf(frame);
    if (target) frame.contentWindow.postMessage({ hoardDock: 1, ...message }, target);
  };

  const builder=useCanvasOperations({project,frameRef,visibleRevision,selection,send,lang,notify,
    onRevision:syncRevision,show:showTools});
  function clearModeChange() {
    clearTimeout(modeChange.current?.timer);
    modeChange.current = null;
    setRequestedMode(null);
  }

  function navigate() {
    setMobileTools(false);
    for (const leaving of new Set([modeChange.current?.mode, held.current])) {
      modeMessages("navigate", leaving).forEach(send);
    }
    clearModeChange();
    setConfirmedMode("navigate");
  }

  function requestMode(pending) {
    const now = Date.now();
    if (now < (pending.retryAfter ?? 0)) return;
    pending.retryAfter = now + MODE_RETRY;
    if (pending.timer === undefined) {
      pending.timer = setTimeout(() => {
        if (modeChange.current !== pending || pending.ready) return;
        navigate();
        notify(es ? "No se pudo activar el modo en la vista previa." : "Could not activate the mode in the preview.");
      }, MODE_TIMEOUT);
    }
    send(pending.message);
  }

  function queueMode(next) {
    clearModeChange();
    const message = { ...modeMessages(next, held.current)[0], mode_request: ++modeRequest.current };
    const pending = { mode: next, message, ready: false, pointer: null, pick: null };
    modeChange.current = pending;
    setRequestedMode(next);
    if (capabilities.current) requestMode(pending);
  }

  const finishModeChange = () => {
    const pending = modeChange.current;
    if (!pending?.ready || pending.pointer) return;
    if (pending.pick) send(pending.pick);
    clearModeChange();
  };

  const shieldDown = (event) => {
    const pending = modeChange.current;
    if (!pending || pending.pick || pending.pointer || event.button !== 0 || !event.isPrimary) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    pending.pointer = { id: event.pointerId, x: event.clientX, y: event.clientY };
  };

  const shieldEnd = (event) => {
    const pending = modeChange.current;
    const pointer = pending?.pointer;
    if (!pointer || pointer.id !== event.pointerId) return;
    if (event.type === "pointerup" && frameRef.current &&
        Math.hypot(event.clientX - pointer.x, event.clientY - pointer.y) <= 8) {
      pending.pick = previewPick(frameRef.current, event);
    }
    pending.pointer = null;
    finishModeChange();
  };

  const requestElements = (limit) => {
    clearTimeout(elementsTimer.current);
    send({ type: "inspect/elements", ...(Number.isSafeInteger(limit) ? {limit} : {}) });
    elementsTimer.current = setTimeout(() => setElements((current) => ({ ...current, error: true })), 3500);
  };

  // Ask for a fresh greeting on mount and load. A lost command can be resent on the next greeting with the same id.
  useEffect(() => {
    const frame = frameRef.current;
    if (!hasFrame || !frame) { setElements(null); return undefined; }
    setElements((current) => current?.items ? current : null);
    elementsTimer.current = setTimeout(() => setElements((current) => ({ ...current, error: true })), 3500);
    let connectUntil;
    const hello = () => send({ type: "inspect/hello", canvas: true });
    const onLoad = () => { connectUntil = Date.now() + CONNECT_WINDOW; hello(); };
    const onMessage = (event) => {
      const frame = frameRef.current;
      if (!isCanvasMessage(event, frame?.contentWindow, frame && originOf(frame))) return;
      const data = event.data;
      if (data.type === "dock/layout-missing") {
        notify(es ? "La pieza no está visible en esta página. Vuelve a la portada o repite la revisión." :
          "This piece is not visible on this page. Return to the home page or check again.");
      }
      if (data.type === "dock/area-selected") {
        if (data.limited) notify(es ? `Seleccionadas las primeras ${data.count} piezas. Reduce el área para elegir otras.` :
          `Selected the first ${data.count} pieces. Use a smaller area to choose others.`);
        else if (!data.count) notify(es ? "El área no contiene piezas completas." : "The area contains no complete pieces.");
      }
      if (data.type === "dock/inspector-ready") {
        const offered = supportedModes(data);
        capabilities.current = offered;
        setModes(offered);
        const pending = modeChange.current;
        if (pending && !offered.includes(pending.mode)) {
          navigate();
          notify(es ? "Esta vista previa no admite el modo solicitado." : "This preview does not support the requested mode.");
        } else if (pending && !pending.ready) requestMode(pending);
        else if (!pending) {
          const reported = modeFromPage(data);
          const previous = held.current;
          setConfirmedMode(reported);
          if (previous !== "navigate" && previous !== reported && offered.includes(previous)) queueMode(previous);
        }
        requestElements();
        if (Array.isArray(data.selection) && data.selection.length) setSelection(data.selection); // empty: PreviewSelection restores it
        return;
      }
      if (data.type === "dock/piece-chosen" && firstMobileSelection.current && window.matchMedia("(max-width:760px)").matches) {
        firstMobileSelection.current = false;
        setPanelOpen(true); setMobileTools(true);
      }
      if (data.type === "dock/select") {
        const next = modeFromPage(data);
        const pending = modeChange.current;
        if (pending && data.mode_request === pending.message.mode_request && next === pending.mode) {
          pending.ready = true;
          clearTimeout(pending.timer);
          setConfirmedMode(next);
          finishModeChange();
        } else if (!pending && data.mode_request === undefined) {
          if (next === "navigate" && held.current !== next) setMobileTools(false);
          if (next === "comment" && held.current !== "comment") { setPanelOpen(true); setRail("activity"); }
          setConfirmedMode(next);
        }
        if (Array.isArray(data.selection)) setSelection(data.selection);
      }
      if (data.type === "dock/comment-target" || data.type === "dock/comment-focus") { setPanelOpen(true); setRail("activity"); }
      if (data.type === "dock/elements" && Array.isArray(data.items)) {
        clearTimeout(elementsTimer.current);
        setElements(data);
      }
    };
    window.addEventListener("message", onMessage);
    frame.addEventListener("load", onLoad);
    onLoad();
    const probe = setInterval(() => {
      const pending = modeChange.current;
      if (pending ? !pending.ready : !capabilities.current && Date.now() < connectUntil) hello();
    }, HELLO_INTERVAL);
    return () => {
      clearTimeout(elementsTimer.current);
      clearInterval(probe);
      window.removeEventListener("message", onMessage);
      frame.removeEventListener("load", onLoad);
    };
  }, [hasFrame, visible?.url, frameKey, param, es]);

  // What the Dock host (Faustus) sees of this screen: the same active and expired elements the panel shows.
  useEffect(() => {
    window.HoardApp?.setContext?.(canvasContext({
      project, revision: visible?.revision, mode, selection: mode === "navigate" ? [] : selection, comments,
    }));
  }, [project?.id, project?.name, visible?.revision, mode, selection, comments]);
  useEffect(() => () => window.HoardApp?.setContext?.({}), []);

  const choose = (next) => {
    if (next === "navigate" || next === (modeChange.current?.mode || held.current)) { navigate(); return; }
    if (next === "handles") {
      clearModeChange();
      modeMessages(next, held.current).forEach(send);
      setConfirmedMode(next);
      return;
    }
    queueMode(next);
    if (next === "select") {setRail("design");setPanelOpen(true);}
    if (next === "comment") { setPanelOpen(true); setRail("activity"); }
  };
  useEffect(() => {
    // Route the host's mode shortcuts through the same handoff as the toolbar.
    const onKey = (event) => {
      if (event.target.closest?.("dialog[open], [aria-modal=true]")) return;
      if (event.altKey && event.shiftKey && (event.code === "KeyS" || event.code === "KeyC")) {
        const next = event.code === "KeyS" ? "select" : "comment";
        if (hasFrame && (!capabilities.current || capabilities.current.includes(next))) {
          event.preventDefault();
          event.stopImmediatePropagation();
          choose(next);
        }
      } else if (!event.defaultPrevented && event.key === "Escape" && !event.target.closest?.("[data-choosing-layer], [data-range-editing]")
          && (held.current !== "navigate" || modeChange.current)) {
        if (areaActive) { event.preventDefault(); setAreaActive(false); }
        else navigate();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  const moveModeFocus = (event) => {
    const buttons = Array.from(event.currentTarget.querySelectorAll("button"));
    const index = buttons.indexOf(document.activeElement);
    let next;
    if (event.key === "ArrowRight") next = (index + 1) % buttons.length;
    if (event.key === "ArrowLeft") next = (index - 1 + buttons.length) % buttons.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = buttons.length - 1;
    if (next !== undefined) { event.preventDefault(); buttons[next]?.focus(); }
  };

  const selectElement = (id, additive) => {
    send({ type: "inspect/element-select", id, additive, page: elements.page, revision: elements.revision });
  };
  const updateHistory = (updated) => {
    if (currentId.current !== param) return;
    if (!updated) { void loadProject(param); return; }
    projectRequest.current++;
    setProject((held) => (held?.id === updated.id && held.updated_ts <= updated.updated_ts ? updated : held));
  };

  const blankSource = project?.files?.["pages/index.html"] || "";
  const blankPage = /<main\b[^>]*\bdata-canvas-page[\s>]/i.test(blankSource);
  const emptyCanvas = blankPage && /^\s*<main\b[^>]*>\s*<\/main>\s*$/i.test(blankSource);
  const locale = es ? 0 : 1;
  const requestedLabel = requestedMode && MODE_TEXT[requestedMode][locale];
  const modeHint = !modes
    ? requestedMode
      ? (es ? `Conectando con la vista previa… Se activará «${requestedLabel}» al conectar.` : `Connecting to the preview… “${requestedLabel}” will activate when connected.`)
      : (es ? "Conectando con la vista previa…" : "Connecting to the preview…")
    : requestedMode
      ? (es ? `Activando «${requestedLabel}»…` : `Activating “${requestedLabel}”…`)
      : modes.length === 1
        ? (es ? "Esta vista previa solo admite navegar." : "This preview only supports navigating.")
        : MODE_TEXT[mode][es ? 2 : 3];

  const run = async (operation) => {
    const id = project.id; setBusy(operation);
    try { const result = await api.appProjectPreview(id, { operation, revision: project.revision }); if (currentId.current === id) setPreview(result); }
    catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };

  return <div className="canvas-page flex flex-col gap-3">
    <div className="canvas-heading flex items-center gap-3 flex-wrap">
      <h1 className="text-[20px] font-semibold">{es ? "Lienzo" : "Canvas"}</h1>
      {(projects.length > 0 || param) && <label className="label flex-row items-center gap-2">{es ? "Aplicación" : "Application"}
        <select aria-label={es ? "Aplicación" : "Application"} className="field" value={param || ""} onChange={(event) => {
          const id = event.target.value;
          if (!id) rememberProject(null);
          window.location.hash = id ? `#/canvas/${id}` : "#/canvas";
        }}>
          <option value="">{es ? "Elige una aplicación" : "Choose an application"}</option>
          {projects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>}
      {param && <button className="btn btn-sm canvas-project-toggle" type="button" aria-controls="canvas-project-actions"
        aria-expanded={projectActions} onClick={() => setProjectActions(open => !open)}>{es ? "Proyecto" : "Project"}</button>}
      <div id="canvas-project-actions" className="canvas-project-actions" data-expanded={projectActions}>
      {param && <a className="btn btn-sm" href="#/canvas?new=1">{es ? "Nueva aplicación" : "New application"}</a>}
      {project && <>
        {running && <button className="btn" disabled={!!busy} onClick={() => run("stop")}>{es ? "Detener vista previa" : "Stop preview"}</button>}
        <a className="btn" href={`#/projects/${project.id}`}>{es ? "Editar archivos" : "Edit files"}</a>
        {project.template === "platea" &&
          <CanvasProgramme key={`programme-${project.id}`} id={project.id} es={es} notify={notify} onSaved={syncRevision}
            disabled={!!busy || (hasFrame && visibleRevision !== project.revision)}/>}
        {hasFrame && visibleRevision === project.revision &&
          <CanvasDefaults key={project.id + visibleRevision} project={project} es={es} notify={notify} onSaved={syncRevision}/>}
        <CanvasExport key={project.id} project={project} revision={visibleRevision || project.revision}
          es={es} notify={notify} disabled={!!busy} />
        <button className="btn canvas-focus-toggle" type="button" aria-pressed={focusMode} onClick={() => setFocusMode((held) => !held)}>
          {es ? "Modo enfoque" : "Focus mode"}
        </button>
        {running && <span className="help" role="status">{previewRevisionLabel
          ? `${es ? "Vista previa" : "Preview"} · ${previewRevisionLabel}`
          : (es ? "Vista previa abierta" : "Preview open")}</span>}
      </>}
      </div>
      {project && !running && <button className="btn btn-primary canvas-preview-start" disabled={!!busy} onClick={() => run("start")}>
        {busy === "start" ? (es ? "Abriendo…" : "Opening…") : (es ? "Abrir vista previa" : "Open preview")}</button>}
    </div>
    {!param && (projectsState === "loading" || recent) ? <p className="help" role="status">{es ? "Cargando aplicaciones…" : "Loading applications…"}</p>
      : !param && projectsState === "error" ? <Empty><p role="alert">{es ? "No se pudieron cargar las aplicaciones." : "Could not load applications."}</p><button type="button" className="btn" onClick={loadProjects}>{es ? "Reintentar" : "Retry"}</button></Empty>
      : !param ? <CanvasStart lang={lang} notify={notify}/>
      : !project ? (projectError
        ? <Empty><p role="alert">{es ? "No se pudo cargar la aplicación." : "Could not load the application."}</p><button type="button" className="btn" onClick={() => loadProject(param)}>{es ? "Reintentar" : "Retry"}</button></Empty>
        : <p className="help" role="status">{es ? "Cargando…" : "Loading…"}</p>)
      : <>
        <div className="canvas-mode-bar">
          {hasFrame && <>
          <div role="toolbar" aria-label={es ? "Modo del lienzo" : "Canvas mode"} aria-describedby="canvas-mode-status" className="canvas-modes" onKeyDown={moveModeFocus}>
            {(modes || CONNECTING_MODES).map((item) => <button key={item} type="button" className="canvas-mode" aria-pressed={mode === item}
              aria-describedby="canvas-mode-status"
              aria-keyshortcuts={item === "select" ? "Alt+Shift+S" : item === "comment" ? "Alt+Shift+C" : undefined}
              onClick={() => choose(item)}>{MODE_TEXT[item][locale]}</button>)}
          </div>
          <div className="canvas-history-tools" role="group" aria-label={es ? "Historial del lienzo" : "Canvas history"}>
            <button type="button" className="btn btn-sm" aria-keyshortcuts="Control+Z Meta+Z"
              disabled={!builder.canUndo} onClick={() => builder.history(false)}>{es ? "Deshacer" : "Undo"}</button>
            <button type="button" className="btn btn-sm" aria-keyshortcuts="Control+Shift+Z Meta+Shift+Z Control+Y"
              disabled={!builder.canRedo} onClick={() => builder.history(true)}>{es ? "Rehacer" : "Redo"}</button>
          </div>
          <CanvasWidth es={es} width={canvasWidth} setWidth={setCanvasWidth} open={() => showTools("responsive")} />
          {project.palette_file && visibleRevision === project.revision &&
            <CanvasPalette key={project.id + visibleRevision} project={project} frameRef={frameRef}
              es={es} notify={notify} onSaved={syncRevision} />}
          <p className="help canvas-mode-hint" id="canvas-mode-status" role="status">{areaActive ? <>
            {es ? "Arrastra para rodear las piezas. " : "Drag around the pieces. "}
            <span className="canvas-area-keys">{es ? "Mayús añade a la selección. Esc cancela." : "Shift adds to the selection. Esc cancels."}</span>
            <span className="canvas-area-touch">{es ? "Vuelve a tocar Selección rectangular para cancelar." : "Tap Rectangle select again to cancel."}</span>
          </> : modeHint}</p>
          </>}
          {hasFrame && mode === "select" && !requestedMode && <AreaSelectionButton active={areaActive}
            onToggle={() => { builder.close(); setMobileTools(false); setAreaActive(active => !active); }}>
            {es ? "Selección rectangular" : "Rectangle select"}
          </AreaSelectionButton>}
          {running&&<button type="button" className="btn btn-sm" onClick={()=>{if(held.current!=="select")queueMode("select");showTools("design");}}>{es?"Inspector":"Inspector"}</button>}
          <button className="btn btn-sm canvas-panel-toggle" type="button" aria-expanded={panelOpen} aria-controls="canvas-rail"
            onClick={() => setPanelOpen((held) => !held)}>
            {panelOpen ? (es ? "Recoger panel" : "Collapse panel") : (es ? "Mostrar panel" : "Expand panel")}
          </button>
        </div>
        {builder.overlap && <div className="canvas-size-overlap" role="status">
          <span>{es
            ? `La ${builder.overlap.property === "height" ? "altura" : "anchura"} cambió durante el arrastre. Se guardó tu medida de ${Math.round(builder.overlap.local)} px.`
            : `The ${builder.overlap.property} changed during the drag. Your ${Math.round(builder.overlap.local)} px was saved.`}</span>
          <button type="button" className="btn btn-sm" onClick={builder.restoreSize}>{es ? "Recuperar" : "Restore"} {builder.overlap.other.label}</button>
          <button type="button" className="btn btn-sm" onClick={builder.keepSize}>{es ? "Mantener mi medida" : "Keep my size"}</button>
        </div>}
        {builder.menu && <PieceMenu at={builder.menu} es={es} multiple={selection.filter(n=>!n.expired).length>1}
          onClose={builder.close} show={showTools} send={send} operate={builder.operate} history={builder.history}
          clipboard={builder.clipboard} keep={builder.keep}/>}
        <div className="canvas-workspace" data-tools-open={mobileTools && panelOpen} data-panel-closed={!panelOpen || undefined}>
          {running
            ? <div className="canvas-stage" data-sized={canvasWidth || undefined}>
              <div className="relative min-w-0" style={canvasWidth ? {width: canvasWidth, marginInline: "auto"} : undefined}>
                <PreviewFrames frames={frames} frameRef={attachFrame} allow={previewAllow(project)} title={es ? "Vista previa de aplicación" : "Application preview"} height="var(--canvas-navigate-height, var(--canvas-height))" />
                {emptyCanvas && !mobileTools && !areaActive && <button type="button" className="btn canvas-first-piece"
                  onClick={() => {queueMode("select");showTools("design","pieces");}}>{es ? "Añadir primera pieza" : "Add first component"}</button>}
                {requestedMode && <div className="canvas-mode-shield" aria-hidden="true" onPointerDown={shieldDown}
                  onPointerUp={shieldEnd} onPointerCancel={shieldEnd} onLostPointerCapture={shieldEnd} />}
                {areaActive && mode === "select" && !requestedMode &&
                  <CanvasSelectionArea frameRef={frameRef} send={send} close={() => setAreaActive(false)} />}
              </div>
            </div>
            : <Empty>{es ? "Abre la vista previa para trabajar sobre la aplicación." : "Open the preview to work on the application."}</Empty>}
          <div className="canvas-rail-slot" inert={!panelOpen}>
            <aside id="canvas-rail" className="canvas-inspector" aria-label={es ? "Panel del lienzo" : "Canvas inspector"}>
              <button type="button" className="btn btn-sm canvas-mobile-dismiss" onClick={()=>{
                firstMobileSelection.current = false;
                setMobileTools(false);
                frameRef.current?.focus({preventScroll:true});
              }}>{es?"Volver al lienzo":"Back to canvas"}</button>
              <div className="canvas-rail-tabs" role="tablist" aria-label={es ? "Vistas del panel" : "Panel views"} onKeyDown={(event) => {
                if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
                event.preventDefault();
                const tabs=RAIL_TABS;
                const next = event.key === "Home" ? tabs[0] : event.key === "End" ? tabs.at(-1)
                  : tabs[(tabs.indexOf(rail)+(event.key==="ArrowLeft"?tabs.length-1:1))%tabs.length];
                setRail(next); document.getElementById(`canvas-tab-${next}`)?.focus();
              }}>
                {RAIL_TABS.map((tab) => <button key={tab} id={`canvas-tab-${tab}`} type="button" role="tab"
                  aria-selected={rail === tab} aria-controls={`canvas-pane-${tab}`} tabIndex={rail === tab ? 0 : -1}
                  onClick={() => showTools(tab)}>
                  {tab === "activity" ? (es ? "Conversación" : "Conversation") : tab==="design" ? (es ? "Diseño" : "Design") : tab === "elements" ? (es ? "Elementos" : "Elements") : (es ? "Tamaños" : "Sizes")}
                </button>)}
              </div>
              <MaterialAppearanceStatus projectId={project.id} selection={selection} es={es} />
              <div id="canvas-pane-activity" role="tabpanel" aria-labelledby="canvas-tab-activity" hidden={rail !== "activity"}>
                <CanvasConversation es={es} projectId={project.id} />
                <CanvasTimeline steps={liveSteps.filter((step) => step.projectId === param
                  && (step.kind !== "edit" || step.revision === visible?.revision))} es={es} />
                <ProjectCritiqueLoop key={project.id} project={project} visibleRevision={visible?.revision}
                  lang={lang} onRevision={syncRevision} />
                <CanvasHistory key={project.id} project={project} visibleRevision={visibleRevision} onChange={updateHistory} es={es} />
              </div>
              <div id="canvas-pane-design" role="tabpanel" aria-labelledby="canvas-tab-design" hidden={rail!=="design"}>
                {running ? <CanvasDesigner key={project.id} revision={mode === "select" ? project.revision : null}
                  active={panelOpen && rail === "design"} blankPage={blankPage && (!elements || elements.items.some(item => item.selector === '[data-vid="canvas"]' || item.tag === "main" && item.vsrc?.startsWith("pages/index.html:")))} es={es} selection={selection} operate={builder.operate} send={send}
                  section={section} onSection={setSection} layers={elements} frameRef={frameRef}/> : <p className="canvas-empty">{es?"Abre la vista previa para editar.":"Open the preview to edit."}</p>}
                <p className="piece-status" role="status">{builder.status}</p>
              </div>
              <div id="canvas-pane-elements" role="tabpanel" aria-labelledby="canvas-tab-elements" hidden={rail !== "elements"}>
                {running
                  ? <CanvasElements elements={elements} onSelect={selectElement} operate={builder.operate} send={send} onRetry={requestElements} es={es} />
                  : <div className="canvas-inspector-section">
                      <p className="canvas-empty">{es ? "Abre la vista previa para ver los elementos." : "Open the preview to see its elements."}</p>
                    </div>}
              </div>
              <div id="canvas-pane-responsive" role="tabpanel" aria-labelledby="canvas-tab-responsive" hidden={rail !== "responsive"}>
                {running ? <CanvasResponsive key={project.id} frameRef={frameRef} project={project} revision={visibleRevision}
                  active={panelOpen && rail === "responsive"} es={es} selection={mode === "select" ? selection : []}
                  width={canvasWidth} setWidth={setCanvasWidth} send={send} operate={builder.operate}
                  startSelecting={() => queueMode("select")} selecting={mode === "select"} />
                  : <p className="canvas-inspector-section">{es ? "Abre la vista previa para revisar los tamaños." : "Open the preview to check sizes."}</p>}
              </div>
              <PreviewSelection key={project.id} project={project} preview={preview} frameRef={frameRef} frameKey={frameKey}
                es={es} notify={notify} canvas selectionActive={mode !== "navigate"} onComments={setComments} />
            </aside>
          </div>
        </div>
      </>}
  </div>;
}
