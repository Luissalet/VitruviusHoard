import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import ProjectCover from "../components/ProjectCover.jsx";
import CanvasPalette from "../canvas/CanvasPalette.jsx";
import CanvasCompanion from "../canvas/CanvasCompanion.jsx";
import CanvasBlocks from "../canvas/CanvasBlocks.jsx";
import { CanvasDesigner, ComponentPalette } from "../canvas/CanvasDesigner.jsx";
import { CanvasStage, ZoomControl, createZoom } from "../canvas/CanvasZoom.jsx";
import { useMedia } from "../canvas/useMedia.js";
import { CanvasResponsive, CanvasWidth } from "../canvas/CanvasResponsive.jsx";
import CanvasDefaults from "../canvas/CanvasDefaults.jsx";
import CanvasProgramme from "../canvas/CanvasProgramme.jsx";
import CanvasStart from "../canvas/CanvasStart.jsx";
import { MaterialAppearanceStatus, PieceMenu, useCanvasOperations, useCanvasViewport } from "../canvas/canvasOperations.jsx";
import { AgentEditsChoice, ProposalBar, ProposalPanel, useCanvasProposals } from "../canvas/CanvasProposals.jsx";
import "../canvas/builder.css";
import "../canvas/stage.css";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import { Empty, Icon } from "../components/ui.jsx";
import { CanvasExport } from "../components/ProjectExport.jsx";
import PreviewSelection from "../components/PreviewSelection.jsx";
import { CanvasElements, CanvasHistory } from "../canvas/CanvasInspector.jsx";
import { CanvasConversation, CanvasTimeline } from "../canvas/CanvasActivity.jsx";
import { conversationEntry, recordCanvasActivity } from "../canvas/canvasConversation.js";
import ProjectCritiqueLoop from "../components/ProjectCritiqueLoop.jsx";
import { PreviewFrames, previewAllow, useProjectPreviewCanvas } from "../canvas/projectPreview.jsx";
import { recentProjectId, rememberProject } from "../canvas/recentProject.js";
import CanvasSelectionArea, { AreaSelectionButton } from "../canvas/CanvasSelectionArea.jsx";
import { useSite } from "../sites/useSite.js";
import PageSwitch from "../sites/PageSwitch.jsx";
import PagesBoard from "../sites/PagesBoard.jsx";
import ContentBoard from "../sites/ContentBoard.jsx";
import LinkThread from "../sites/LinkThread.jsx";
import LinkedShelf from "../sites/LinkedShelf.jsx";
import SitePanel from "../sites/SitePanel.jsx";
import "../sites/site.css";
import { canvasContext, canvasRevisionLabel, insertEdit, isCanvasMessage, modeFromPage, modeMessages, previewPick, supportedModes } from "../canvas/canvasPanel.js";

const RAIL_TABS = ["activity", "design", "elements", "responsive"];
const MODE_TEXT = {
  navigate: ["Navegar", "Navigate", "Usa la aplicación como siempre.", "Use the application as usual."],
  select: ["Seleccionar", "Select", "Haz clic o elige un elemento en el panel. Mayús+clic añade o quita. Arrastra un tirador o pulsa Alt+Intro. Doble clic edita texto. Esc sale.", "Click or choose an element in the panel. Shift+click adds or removes. Drag a handle or press Alt+Enter. Double-click edits text. Esc leaves."],
  comment: ["Comentar", "Comment", "Haz clic en un elemento y escribe la nota en el panel. Esc sale.", "Click an element and write the note in the panel. Esc leaves."],
  handles: ["Tiradores", "Handles", "Arrastra los tiradores para cambiar tamaño, margen o relleno. Esc sale.", "Drag the handles to change size, margin or padding. Esc leaves."],
};
const MODE_ICON = {
  navigate: "M8 5l11 7-11 7z", select: "M5 3l14 8-6 2-3 6z", comment: "M4 5h16v11H9l-5 4z", handles: "M4 9V4h5M20 15v5h-5M4 4l16 16",
};
const MODE_KEYS = { navigate: "N", select: "V", comment: "Alt+Shift+C" };
const CONNECTING_MODES = ["navigate", "select", "comment"];
// From this width the canvas is a desk that fills the window; from the next one a page keeps its desktop layout in Auto width.
const DESK = "(min-width: 768px)";
const WIDE = "(min-width: 1100px)";
const DESKTOP_PAGE = 960;
// Below this width the pieces drawer and the phone view take turns, so the page keeps a usable size.
const ROOMY = "(min-width: 1600px)";
const SECTIONS_KEY = "vitruvius-canvas-sections";
const TYPING = "input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],[role=menu],dialog,[aria-modal=true],.hoard-copilot";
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
    if (!desk) setDrawer(false);
    setPanelOpen(true); setMobileTools(true); setRail(tab);
    if(part)setSection(part);
  };
  const [panelOpen, setPanelOpen] = useState(true);
  const desk = useMedia(DESK), wide = useMedia(WIDE), roomy = useMedia(ROOMY);
  const [zoom] = useState(createZoom);
  useEffect(() => zoom.set({ choice: "fit" }), [zoom, param]);
  const [drawer, setDrawer] = useState(false);
  const drawerOpen = useRef(drawer);
  drawerOpen.current = drawer;
  const [companion, setCompanion] = useState(false);
  const [pagePath, setPagePath] = useState(null);
  const [projectActions, setProjectActions] = useState(false);
  const projectMenu = useRef(null);
  useEffect(() => setProjectActions(false), [param]);
  // With a project open the app's sections fold to icons, unless the person chose to keep them.
  const [sections, setSections] = useState(() => {
    try { return localStorage.getItem(SECTIONS_KEY) === "open"; } catch { return false; }
  });
  const toggleSections = () => {
    setSections(!sections);
    try { localStorage.setItem(SECTIONS_KEY, sections ? "folded" : "open"); } catch { /* the choice lasts while the page is open */ }
  };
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
  useCanvasViewport(frameRef, hasFrame, frameKey, (mobileTools && panelOpen) || (drawer && !desk), mode === "navigate");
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
    setPagePath(null);
    if (param) loadProject(param);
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

  const folded = Boolean(param) && !sections;
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.toggleAttribute("data-canvas-focus", folded);
    return () => root.removeAttribute("data-canvas-focus");
  }, [folded]);

  useEffect(() => {
    if (!projectActions || !desk) return undefined;
    // Leaving the window covers a press inside the preview, which this document never sees.
    const away = (event) => { if (event.type === "blur" || !projectMenu.current?.contains(event.target)) setProjectActions(false); };
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("blur", away);
    return () => { window.removeEventListener("pointerdown", away, true); window.removeEventListener("blur", away); };
  }, [projectActions, desk]);

  // Floating conversation stays on the left when opened outside the inline rail.
  useEffect(() => {
    const root = document.documentElement;
    root.dataset.hoardCopilotPosition = "left";
    return () => { delete root.dataset.hoardCopilotPosition; };
  }, []);

  // One preview opening keeps the requested mode across frame replacements. A new opening starts in Select with the
  // Design panel, or in Navigate on a phone, where the panel covers the page.
  useEffect(() => {
    const sameOpening = lastPreview.current?.project === param && lastPreview.current?.session === previewSession;
    const editing = !sameOpening && hasFrame && window.matchMedia(DESK).matches;
    const restore = sameOpening ? (modeChange.current?.mode || held.current) : editing ? "select" : "navigate";
    if (!sameOpening) {
      firstMobileSelection.current = true;
      setMobileTools(false);
      if (editing) setRail((tab) => tab === "proposals" ? tab : "design");
    }
    lastPreview.current = hasFrame ? { project: param, session: previewSession } : null;
    capabilities.current = null;
    setModes(null);
    setConfirmedMode("navigate");
    clearModeChange();
    if (hasFrame && restore !== "navigate") queueMode(restore, editing);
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
  const site = useSite({ projectId: project?.id === param ? param : null, revision: project?.revision, visibleRevision, frameRef, frameKey, url: visible?.url,
    page: pagePath, desk, selection, send, lang, notify, onRevision: syncRevision });
  const proposed = useCanvasProposals({ projectId: project?.id === param ? param : null, revision: visibleRevision, frameRef, frameKey, send, lang, notify, site,
    onRevision: syncRevision, onArrive: () => { setPanelOpen(true); setRail("proposals"); } });
  const [linkFocus, setLinkFocus] = useState(0);
  const askLink = () => { showTools("design"); setLinkFocus((turn) => turn + 1); };
  const board = hasFrame && site.site && site.view !== "page" ? site.view : null;
  const railTabs = proposed.proposals.length ? ["proposals", ...RAIL_TABS] : RAIL_TABS;
  useEffect(() => { if (rail === "proposals" && !proposed.proposals.length && proposed.data) setRail("activity"); }, [rail, proposed.proposals.length, proposed.data]);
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
    if (!pending.sent) {
      pending.sent = true;
      clearTimeout(pending.timer);
      pending.timer = setTimeout(() => {
        if (modeChange.current !== pending || pending.ready) return;
        navigate();
        if (!pending.quiet) notify(es ? "No se pudo activar el modo en la vista previa." : "Could not activate the mode in the preview.");
      }, MODE_TIMEOUT);
    }
    send(pending.message);
  }

  // `quiet`: the canvas asked for the mode on its own, so a page without it goes back to Navigate with no notice.
  function queueMode(next, quiet = false) {
    clearModeChange();
    const message = { ...modeMessages(next, held.current)[0], mode_request: ++modeRequest.current };
    const pending = { mode: next, message, ready: false, pointer: null, pick: null, quiet };
    modeChange.current = pending;
    if (quiet) pending.timer = setTimeout(() => { if (modeChange.current === pending) navigate(); }, CONNECT_WINDOW);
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
        if (typeof data.page === "string") setPagePath(data.page);
        send({ type: "inspect/zoom", zoom: zoom.get().zoom });
        capabilities.current = offered;
        setModes(offered);
        const pending = modeChange.current;
        if (pending && !offered.includes(pending.mode)) {
          navigate();
          if (!pending.quiet) notify(es ? "Esta vista previa no admite el modo solicitado." : "This preview does not support the requested mode.");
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
      if (data.type === "dock/piece-chosen" && firstMobileSelection.current && !drawerOpen.current && window.matchMedia("(max-width:760px)").matches) {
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
  // A toolbar button sets its mode: a second click keeps it. Navigate, Esc and the shortcuts leave a mode.
  const pickMode = (next) => {
    site.setView("page");
    if (next !== (modeChange.current?.mode || held.current)) choose(next);
  };
  useEffect(() => {
    // Route the host's mode shortcuts through the same handoff as the toolbar.
    const onKey = (event) => {
      if (event.target.closest?.("dialog[open], [aria-modal=true]")) return;
      if (event.key === "Escape" && projectActions) {
        event.preventDefault();
        setProjectActions(false);
        projectMenu.current?.querySelector("button")?.focus();
        return;
      }
      if (hasFrame && !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey && !event.repeat && !event.isComposing &&
          /^[vn]$/i.test(event.key) && !event.composedPath().some((node) => node.matches?.(TYPING))) {
        const next = event.key.toLowerCase() === "v" ? "select" : "navigate";
        if (!capabilities.current || capabilities.current.includes(next)) { event.preventDefault(); pickMode(next); }
        return;
      }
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
  const blankHere = blankPage && (!elements || elements.items.some(item => item.selector === '[data-vid="canvas"]' || item.tag === "main" && item.vsrc?.startsWith("pages/index.html:")));
  const locale = es ? 0 : 1;
  const tr = (spanish, english) => es ? spanish : english;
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

  // The proposal reaches the canvas like the ones of the conversation: seen on the page, not saved yet.
  const dress = async () => {
    setBusy("dress");
    try {
      const made = await api.houseApply({ project_id: project.id, lang: es ? "es" : "en", mode: "propose" });
      if (!made.changed) notify(tr("Esta aplicación ya lleva el tema", "This application already wears the theme"));
      else if (!running) await run("start");
    } catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };
  const run = async (operation) => {
    const id = project.id; setBusy(operation);
    try { const result = await api.appProjectPreview(id, { operation, revision: project.revision }); if (currentId.current === id) setPreview(result); }
    catch (error) { notify(error.message); }
    finally { setBusy(""); }
  };

  // The page opens with the canvas. Once per visit: a preview the person stops stays stopped.
  const opened = useRef(null);
  useEffect(() => {
    if (!param) { opened.current = null; return; }
    if (project?.id !== param || !preview || opened.current === param) return;
    opened.current = param;
    if (preview.state !== "running" && preview.state !== "starting" && !project.archived) run("start");
  }, [param, project?.id, preview?.state]);

  const editMode = () => { if ((modeChange.current?.mode || held.current) !== "select") queueMode("select"); };
  const openDrawer = (open) => {
    setDrawer(open);
    if (!open) return;
    if (!roomy) setCompanion(false);
    setMobileTools(false); setAreaActive(false);
    if (hasFrame) editMode();
  };
  const live = selection.filter((item) => !item.expired);
  const insertPiece = (component, placement) => {
    const edit = insertEdit(component, placement, live[0], blankHere);
    if (edit) builder.operate(edit.operations, edit.targets);
    else send({ type: "inspect/place-component", component });
  };
  const toggleCompanion = () => {
    if (!companion && !roomy) setDrawer(false);
    setCompanion(!companion);
  };
  const toggleInspector = () => {
    if (desk) { setPanelOpen((open) => !open); return; }
    editMode();
    showTools("design");
  };
  const mirror = companion && wide && hasFrame && !board;
  const siteEntries = (item) => [
    [tr("Enlazar con…", "Link to…"), askLink],
    ...(item.linked ? item.linked.record ? [] : [[tr("Desenlazar de su pieza", "Unlink from its piece"), () => site.change("pieces", { action: "unlink", targets: [{ ...item.linked.holder, revision: item.revision }] })]]
      : [[tr("Hacer pieza enlazada", "Make a linked piece"), () => site.change("pieces", { action: "link", targets: "selection" })]]),
  ];
  const pickFromMirror = (data) => send({ type: "inspect/choose", selector: data.selector, page: data.page,
    revision: data.revision, additive: data.additive === true });

  return <div className={`canvas-page flex flex-col${param ? " gap-3 canvas-desk" : ""}`}>
    <div className={param ? "canvas-heading flex items-center gap-3 flex-wrap" : "canvas-heading page-bar"}>
      {param && <button type="button" className="btn btn-sm canvas-sections-toggle" aria-expanded={!folded} onClick={toggleSections}
        aria-label={folded ? tr("Mostrar los nombres de las secciones", "Show section names") : tr("Dejar solo los iconos de las secciones", "Show section icons only")}
        title={folded ? tr("Desplegar las secciones", "Expand sections") : tr("Plegar las secciones", "Fold sections")}>
        <Icon size={16} d="M4 5h16v14H4zM9 5v14"/>
      </button>}
      <h1 className="font-semibold">{tr("Lienzo", "Canvas")}</h1>
      {(projects.length > 0 || param) && <label className="label flex-row items-center gap-2"><span className="canvas-application-label">{tr("Aplicación", "Application")}</span>
        <select aria-label={tr("Aplicación", "Application")} className="field" value={param || ""} onChange={(event) => {
          const id = event.target.value;
          if (!id) rememberProject(null);
          window.location.hash = id ? `#/canvas/${id}` : "#/canvas";
        }}>
          <option value="">{tr("Elige una aplicación", "Choose an application")}</option>
          {projects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>}
      {param && <div className="canvas-project" ref={projectMenu}>
        <button className="btn btn-sm canvas-project-toggle" type="button" aria-controls="canvas-project-actions"
          aria-expanded={projectActions} onClick={() => setProjectActions(open => !open)}>{tr("Proyecto", "Project")}
          <Icon size={14} d="m6 9 6 6 6-6"/></button>
        <div id="canvas-project-actions" className="canvas-project-actions" data-expanded={projectActions}>
          {running && <span className="help canvas-version" role="status">{previewRevisionLabel
            ? <><span className="canvas-version-prefix">{tr("Vista previa", "Preview")}, </span>{previewRevisionLabel}</>
            : tr("Vista previa abierta", "Preview open")}</span>}
          {project?.template === "platea" &&
            <CanvasProgramme key={`programme-${project.id}`} id={project.id} es={es} notify={notify} onSaved={syncRevision}
              disabled={!!busy || (hasFrame && visibleRevision !== project.revision)}/>}
          {project && hasFrame && visibleRevision === project.revision &&
            <CanvasDefaults key={project.id + visibleRevision} project={project} es={es} notify={notify} onSaved={syncRevision}/>}
          {project && <CanvasExport key={project.id} project={project} revision={visibleRevision || project.revision}
            es={es} notify={notify} disabled={!!busy} />}
          <div className="canvas-project-menu" onClick={(event) => {
            if (desk && event.target.closest("a, button")) setProjectActions(false);
          }}>
            <a className="btn btn-sm" href="#/canvas?new=1">{tr("Nueva aplicación", "New application")}</a>
            {project && <>
              <a className="btn" href={`#/projects/${project.id}`}>{tr("Editar archivos", "Edit files")}</a>
              <button className="btn" type="button" disabled={!!busy} onClick={dress}>{tr("Vestir con el tema Hoard", "Dress in the Hoard theme")}</button>
              {running && <button className="btn" type="button" disabled={!!busy} onClick={() => run("stop")}>{tr("Detener vista previa", "Stop preview")}</button>}
            </>}
          </div>
        </div>
      </div>}
    </div>
    {!param && (projectsState === "loading" || recent) ? <p className="help" role="status">{tr("Cargando aplicaciones…", "Loading applications…")}</p>
      : !param && projectsState === "error" ? <Empty><p role="alert">{tr("No se pudieron cargar las aplicaciones.", "Could not load applications.")}</p><button type="button" className="btn" onClick={loadProjects}>{tr("Reintentar", "Retry")}</button></Empty>
      : !param ? <CanvasStart lang={lang} notify={notify}/>
      : !project ? (projectError
        ? <Empty><p role="alert">{tr("No se pudo cargar la aplicación.", "Could not load the application.")}</p><button type="button" className="btn" onClick={() => loadProject(param)}>{tr("Reintentar", "Retry")}</button></Empty>
        : <p className="help" role="status">{tr("Cargando…", "Loading…")}</p>)
      : <>
        <div className="canvas-mode-bar">
          <button type="button" className="btn btn-sm canvas-drawer-toggle" aria-expanded={drawer} aria-controls="canvas-drawer"
            title={tr("Piezas para añadir a la página", "Pieces to add to the page")} onClick={() => openDrawer(!drawer)}>
            <Icon size={16} d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM16.5 13v7M13 16.5h7"/>{tr("Piezas", "Pieces")}</button>
          {hasFrame && <PageSwitch state={site} es={es}/>}
          {hasFrame && <>
          <div role="toolbar" aria-label={tr("Modo del lienzo", "Canvas mode")} aria-describedby="canvas-mode-status" className="canvas-modes" onKeyDown={moveModeFocus}>
            {(modes || CONNECTING_MODES).map((item) => <button key={item} type="button" className="canvas-mode" aria-pressed={mode === item}
              aria-describedby="canvas-mode-status" title={`${MODE_TEXT[item][locale + 2]}${MODE_KEYS[item] ? ` (${MODE_KEYS[item]})` : ""}`}
              aria-keyshortcuts={item === "select" ? "V Alt+Shift+S" : item === "comment" ? "Alt+Shift+C" : item === "navigate" ? "N" : undefined}
              onClick={() => pickMode(item)}><Icon size={15} d={MODE_ICON[item]}/><span className="canvas-label">{MODE_TEXT[item][locale]}</span></button>)}
          </div>
          <AreaSelectionButton active={areaActive} disabled={mode !== "select" || Boolean(requestedMode)}
            title={tr("Selección rectangular: arrastra para rodear varias piezas", "Rectangle select: drag around several pieces")}
            onToggle={() => { builder.close(); setMobileTools(false); if (!desk) setDrawer(false); setAreaActive(active => !active); }}>
            <Icon size={16} d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M9 9h6v6H9z"/><span className="canvas-label-phone">{tr("Selección rectangular", "Rectangle select")}</span>
          </AreaSelectionButton>
          <div className="canvas-history-tools" role="group" aria-label={tr("Historial del lienzo", "Canvas history")}>
            <button type="button" className="btn btn-sm" aria-keyshortcuts="Control+Z Meta+Z" title={tr("Deshacer (Ctrl Z)", "Undo (Ctrl Z)")}
              disabled={!builder.canUndo} onClick={() => builder.history(false)}><Icon size={16} d="M8 4L3 9l5 5M3 9h11a5.5 5.5 0 010 11h-3"/><span className="canvas-label-phone">{tr("Deshacer", "Undo")}</span></button>
            <button type="button" className="btn btn-sm" aria-keyshortcuts="Control+Shift+Z Meta+Shift+Z Control+Y" title={tr("Rehacer (Ctrl Mayús Z)", "Redo (Ctrl Shift Z)")}
              disabled={!builder.canRedo} onClick={() => builder.history(true)}><Icon size={16} d="M16 4l5 5-5 5M21 9H10a5.5 5.5 0 000 11h3"/><span className="canvas-label-phone">{tr("Rehacer", "Redo")}</span></button>
          </div>
          <CanvasWidth es={es} width={canvasWidth} setWidth={setCanvasWidth} open={() => showTools("responsive")} />
          {project.palette_file && visibleRevision === project.revision &&
            <CanvasPalette key={project.id + visibleRevision} project={project} frameRef={frameRef}
              es={es} notify={notify} onSaved={syncRevision} />}
          </>}
          <span className="canvas-bar-gap"/>
          {hasFrame && desk && <ZoomControl zoom={zoom} es={es}/>}
          {hasFrame && wide && <button type="button" className="btn btn-sm canvas-companion-toggle" aria-pressed={companion} onClick={toggleCompanion}
            title={tr("Ver la misma página a 390 px junto al lienzo", "See the same page at 390 px beside the canvas")}>
            <Icon size={16} d="M8 3h8v18H8zM11 18h2"/><span className="canvas-label">{tr("Móvil al lado", "Phone beside")}</span></button>}
          {(desk || running) && <button type="button" className="btn btn-sm canvas-panel-toggle" aria-controls="canvas-rail"
            aria-expanded={desk ? panelOpen : mobileTools && panelOpen} onClick={toggleInspector}
            title={!desk ? undefined : panelOpen ? tr("Recoger el panel", "Collapse the panel") : tr("Mostrar el panel", "Show the panel")}>
            <Icon size={16} d="M4 5h16v14H4zM15 5v14"/><span className="canvas-label">Inspector</span></button>}
        </div>
        {builder.overlap && <div className="canvas-size-overlap" role="status">
          <span>{es
            ? `La ${builder.overlap.property === "height" ? "altura" : "anchura"} cambió durante el arrastre. Se guardó tu medida de ${Math.round(builder.overlap.local)} px.`
            : `The ${builder.overlap.property} changed during the drag. Your ${Math.round(builder.overlap.local)} px was saved.`}</span>
          <button type="button" className="btn btn-sm" onClick={builder.restoreSize}>{es ? "Recuperar" : "Restore"} {builder.overlap.other.label}</button>
          <button type="button" className="btn btn-sm" onClick={builder.keepSize}>{es ? "Mantener mi medida" : "Keep my size"}</button>
        </div>}
        {hasFrame && <ProposalBar state={proposed} es={es} show={() => showTools("proposals")}/>}
        {builder.menu && <PieceMenu at={builder.menu} es={es} multiple={live.length>1}
          onClose={builder.close} show={showTools} add={() => openDrawer(true)} send={send} operate={builder.operate} history={builder.history}
          clipboard={builder.clipboard} keep={builder.keep} site={live.length === 1 && site.site && { entries: siteEntries(live[0]) }}/>}
        <div className="canvas-workspace" data-tools-open={mobileTools && panelOpen} data-panel-closed={!panelOpen || undefined}
          data-drawer-open={drawer || undefined} data-board={board || undefined}>
          <div className="canvas-drawer-slot" id="canvas-drawer" role="region" aria-label={tr("Piezas", "Pieces")} inert={!drawer}>
            {drawer && <div className="canvas-drawer">
              <header><h2>{tr("Piezas", "Pieces")}</h2>
                <button type="button" aria-label={tr("Cerrar las piezas", "Close pieces")} title={tr("Cerrar", "Close")} onClick={() => openDrawer(false)}>
                  <Icon size={15} d="M6 6l12 12M18 6L6 18"/></button></header>
              {running ? <CanvasBlocks es={es} send={send} frameRef={frameRef} insert={builder.insert} keep={builder.keep}
                canKeep={live.length > 0} notify={notify}
                linked={<LinkedShelf state={site} es={es} frameRef={frameRef} send={send} insert={builder.insert}/>}
                basic={<ComponentPalette es={es} blankPage={blankHere} selection={live[0]} multiple={live.length > 1}
                  onInsert={insertPiece} send={send} frameRef={frameRef}/>}/>
                : <p className="canvas-empty">{tr("Abre la vista previa para añadir piezas.", "Open the preview to add pieces.")}</p>}
            </div>}
          </div>
          {board === "pages" && <PagesBoard key={project.id} state={site} es={es} url={visible.url} visibleRevision={visibleRevision}/>}
          {board === "content" && <ContentBoard key={project.id} state={site} id={project.id} revision={project.revision} es={es} notify={notify} selection={selection}/>}
          {hasFrame && <LinkThread state={site} frameRef={frameRef} es={es} url={visible.url} visibleRevision={visibleRevision} onOpen={askLink}/>}
          {running
            ? <CanvasStage zoom={zoom} width={canvasWidth} minimum={wide ? DESKTOP_PAGE : 0} enabled={desk} frameRef={frameRef} frameKey={frameKey} focus={live[0]?.box} send={send}
                floating={emptyCanvas && !mobileTools && !drawer && !areaActive && <button type="button" className="btn canvas-first-piece"
                  onClick={() => { if (desk) openDrawer(true); else { editMode(); showTools("design","pieces"); } }}>{tr("Añadir primera pieza", "Add first component")}</button>}>
                <PreviewFrames frames={frames} frameRef={attachFrame} allow={previewAllow(project)} title={tr("Vista previa de aplicación", "Application preview")} height="var(--canvas-frame-height)" />
                {requestedMode && <div className="canvas-mode-shield" aria-hidden="true" onPointerDown={shieldDown}
                  onPointerUp={shieldEnd} onPointerCancel={shieldEnd} onLostPointerCapture={shieldEnd} />}
                {areaActive && mode === "select" && !requestedMode &&
                  <CanvasSelectionArea frameRef={frameRef} send={send} close={() => setAreaActive(false)} />}
              </CanvasStage>
            : <div className="canvas-stage"><div className="canvas-opening">
                <ProjectCover item={project} alt="" large />
                <button type="button" className="btn btn-primary canvas-preview-start" disabled={!!busy} onClick={() => run("start")}>
                  {busy === "start" ? tr("Abriendo…", "Opening…") : tr("Abrir vista previa", "Open preview")}</button>
              </div></div>}
          {mirror && <CanvasCompanion key={project.id} es={es} url={visible.url} revision={visibleRevision} change={visible.change} page={pagePath}
            mainRef={frameRef} mainKey={frameKey} picking={mode === "select" && !requestedMode} selection={selection}
            onPick={pickFromMirror} onZoom={(direction) => zoom.step(direction)} onClose={() => setCompanion(false)}/>}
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
                const tabs=railTabs;
                const next = event.key === "Home" ? tabs[0] : event.key === "End" ? tabs.at(-1)
                  : tabs[(tabs.indexOf(rail)+(event.key==="ArrowLeft"?tabs.length-1:1))%tabs.length];
                setRail(next); document.getElementById(`canvas-tab-${next}`)?.focus();
              }}>
                {railTabs.map((tab) => <button key={tab} id={`canvas-tab-${tab}`} type="button" role="tab"
                  aria-selected={rail === tab} aria-controls={`canvas-pane-${tab}`} tabIndex={rail === tab ? 0 : -1}
                  onClick={() => showTools(tab)}>
                  {tab === "proposals" ? (es ? `Cambios ${proposed.walk.length}` : `Changes ${proposed.walk.length}`) : tab === "activity" ? (es ? "Conversación" : "Conversation") : tab==="design" ? (es ? "Diseño" : "Design") : tab === "elements" ? (es ? "Elementos" : "Elements") : (es ? "Tamaños" : "Sizes")}
                </button>)}
              </div>
              <MaterialAppearanceStatus projectId={project.id} selection={selection} es={es} />
              {proposed.proposals.length > 0 && <div id="canvas-pane-proposals" role="tabpanel" aria-labelledby="canvas-tab-proposals" hidden={rail !== "proposals"}>
                <ProposalPanel state={proposed} es={es}/>
              </div>}
              <div id="canvas-pane-activity" role="tabpanel" aria-labelledby="canvas-tab-activity" hidden={rail !== "activity"}>
                <AgentEditsChoice state={proposed} es={es}/>
                <CanvasConversation es={es} projectId={project.id} active={rail === "activity" && panelOpen && (desk || mobileTools)} />
                <CanvasTimeline steps={liveSteps.filter((step) => step.projectId === param
                  && (step.kind !== "edit" || step.revision === visible?.revision))} es={es} />
                <ProjectCritiqueLoop key={project.id} project={project} visibleRevision={visible?.revision}
                  lang={lang} onRevision={syncRevision} />
                <CanvasHistory key={project.id} project={project} visibleRevision={visibleRevision} onChange={updateHistory} es={es} />
              </div>
              <div id="canvas-pane-design" role="tabpanel" aria-labelledby="canvas-tab-design" hidden={rail!=="design"}>
                {running ? <CanvasDesigner extra={<SitePanel state={site} selection={mode === "select" ? selection : []} es={es} send={send} linkFocus={linkFocus}/>} key={project.id} revision={mode === "select" ? project.revision : null}
                  active={panelOpen && rail === "design"} blankPage={blankHere} es={es} selection={selection} operate={builder.operate} send={send}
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
        <p className="help canvas-mode-hint" id="canvas-mode-status" role="status" title={hasFrame && !areaActive ? modeHint : undefined}>{!hasFrame ? "" : areaActive ? <>
          {tr("Arrastra para rodear las piezas. ", "Drag around the pieces. ")}
          <span className="canvas-area-keys">{tr("Mayús añade a la selección. Esc cancela.", "Shift adds to the selection. Esc cancels.")}</span>
          <span className="canvas-area-touch">{tr("Vuelve a tocar Selección rectangular para cancelar.", "Tap Rectangle select again to cancel.")}</span>
        </> : modeHint}</p>
      </>}
  </div>;
}
