import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { autoPlacement, canvasHistoryEntries, latestUndoableEdit, pieceFields } from "./canvasPanel.js";

export const compactRef = ({ selector, vsrc, tag, revision, box, vgen, expired, computed, label }) => ({
  selector,
  vsrc,
  tag,
  revision,
  box,
  vgen,
  expired,
  ...(label ? { label: String(label).slice(0, 200) } : {}),
  // Glass starts from the colour the piece shows and a lens follows its corners.
  ...(computed?.backgroundColor ? { fill: computed.backgroundColor } : {}),
  ...(computed?.borderRadius ? { radius: computed.borderRadius } : {}),
});

export function useCanvasViewport(frameRef, running, frameKey, sheetOpen, navigating) {
  useEffect(() => {
    const frame = frameRef.current;
    if (!running || !frame) return;
    const nav = document.querySelector(".app-navigation");
    const workspace = frame.closest(".canvas-workspace");
    const sheet = workspace?.querySelector(workspace.dataset.drawerOpen && matchMedia("(max-width:760px)").matches
      ? ".canvas-drawer-slot" : ".canvas-rail-slot");
    const headerHeight = () => {
      const rect = nav?.getBoundingClientRect();
      return rect && rect.width >= innerWidth * 0.8 && rect.top <= 1 ? rect.bottom : 0;
    };
    const narrowSheet = sheetOpen && matchMedia("(max-width:760px)").matches;
    let reveal = narrowSheet;
    if (narrowSheet) {
      const delta = frame.getBoundingClientRect().top - headerHeight() - 6;
      if (delta > 32) window.scrollBy(0, delta);
    }
    let raf = 0;
    const publish = () => {
      raf = 0;
      const rect = frame.getBoundingClientRect();
      const bottom = sheetOpen && sheet && getComputedStyle(sheet).position === "fixed"
        ? sheet.getBoundingClientRect().top : innerHeight;
      if (workspace && navigating && matchMedia("(max-width:760px)").matches) {
        // A dialog in the embedded application lays out against its own viewport.
        const available = Math.max(120, Math.floor(bottom - Math.max(headerHeight(), rect.top) - 8));
        workspace.style.setProperty("--canvas-navigate-height", available + "px");
      } else {
        workspace?.style.removeProperty("--canvas-navigate-height");
      }
      // The canvas may scale the frame and scroll it sideways: the page gets what is on screen, in its own pixels.
      const scale = rect.width / frame.offsetWidth || 1;
      const desk = frame.closest(".canvas-stage")?.getBoundingClientRect() || rect;
      if (frame.contentDocument?.URL === "about:blank") return; // nothing to tell a page that has not arrived
      frame.contentWindow?.postMessage(
        {
          hoardDock: 1,
          type: "inspect/viewport",
          reveal,
          top: Math.max(0, headerHeight() - rect.top) / scale,
          bottom: Math.min(rect.height, bottom - rect.top) / scale,
          left: Math.max(0, desk.left - rect.left) / scale,
          right: Math.min(rect.width, desk.right - rect.left) / scale,
        },
        new URL(frame.src).origin,
      );
      reveal = false;
    };
    const schedule = () => {
      if (!raf) raf = requestAnimationFrame(publish);
    };
    const observer = new ResizeObserver(schedule);
    // Measure again after the panel and preview have completed their layout transitions.
    const settled = narrowSheet && window.setTimeout(() => { reveal = true; schedule(); }, 280);
    const receive = (event) => {
      if (!narrowSheet || event.source !== frame.contentWindow || event.origin !== new URL(frame.src).origin ||
          event.data?.hoardDock !== 1) return;
      if (event.data.type === "dock/piece-chosen") { reveal = true; schedule(); }
      if (event.data.type === "dock/reveal-selection" && Number.isFinite(event.data.delta)) {
        window.scrollBy(0, event.data.delta);
      }
    };
    for (const element of [frame, nav, sheet]) if (element) observer.observe(element);
    window.addEventListener("scroll", schedule, true);
    window.addEventListener("resize", schedule);
    window.addEventListener("message", receive);
    frame.addEventListener("load", schedule);
    schedule();
    return () => {
      observer.disconnect();
      workspace?.style.removeProperty("--canvas-navigate-height");
      clearTimeout(settled);
      cancelAnimationFrame(raf);
      frame.removeEventListener("load", schedule);
      window.removeEventListener("scroll", schedule, true);
      window.removeEventListener("resize", schedule);
      window.removeEventListener("message", receive);
    };
  }, [frameRef, running, frameKey, sheetOpen, navigating]);
}

const materialProperties = ["borderWidth", "borderColor", "borderStyle", "boxShadow", "backdropFilter"];

export function MaterialAppearanceStatus({ projectId, selection, es }) {
  const prior = useRef({ projectId, items: new Map() });
  const [unaffected, setUnaffected] = useState([]);
  useEffect(() => {
    if (prior.current.projectId !== projectId) prior.current = { projectId, items: new Map() };
    const next = new Map();
    for (const item of selection) {
      if (item.expired || !item.selector || !item.revision) continue;
      const paint = materialProperties.map(property => item.computed?.[property]);
      if (paint.some(value => value === undefined)) continue;
      const previous = prior.current.items.get(item.selector);
      if (item.material_transitioning) {
        if (previous) next.set(item.selector, {...previous, unchanged: false});
        continue;
      }
      const samePaint = previous && paint.every((value, i) => value === previous.paint[i]);
      const unchanged = Boolean(item.material && samePaint && (previous.unchanged ||
        (item.material !== previous.material && item.revision !== previous.revision)));
      next.set(item.selector, {paint, material: item.material, revision: item.revision, unchanged, label: item.label || item.text || item.tag});
    }
    if (next.size) prior.current.items = next;
    setUnaffected([...next.values()].filter(item => item.unchanged).map(item => item.label));
  }, [selection, projectId]);
  if (!unaffected.length) return null;
  const message = unaffected.length === 1
    ? (es ? `El material se ha guardado. El borde, la sombra y el filtro de «${unaffected[0]}» siguen iguales en la vista previa.`
          : `Material saved. The border, shadow and filter on “${unaffected[0]}” look the same in the preview.`)
    : (es ? `El material se ha guardado. El borde, la sombra y el filtro siguen iguales en ${unaffected.length} piezas.`
          : `Material saved. The border, shadow and filter look the same on ${unaffected.length} components.`);
  return <p className="piece-status canvas-material-observation" role="status">{message}</p>;
}

export function useCanvasOperations({
  project,
  frameRef,
  visibleRevision,
  selection,
  send,
  lang,
  notify,
  onRevision,
  show,
}) {
  const [menu, setMenu] = useState(null),
    [status, setStatus] = useState(""),
    [overlap, setOverlap] = useState(null);
  const latest = useRef(null),
    queue = useRef(Promise.resolve()),
    recall = useRef(null),
    interaction = useRef(0);
  latest.current = { project, selection, send, lang, notify, onRevision, show };
  const getId = () => latest.current.project?.id;
  useEffect(() => {
    recall.current = null;
    interaction.current++;
    setMenu(null);
    setStatus("");
    setOverlap(null);
  }, [project?.id]);
  const operate = (operations, targets, concurrentSize = null, expectedRevision = null) => {
    const ctx = latest.current,
      id = ctx.project?.id,
      seq = interaction.current;
    if (!id) return;
    const refs = (targets || ctx.selection.filter((n) => !n.expired)).map((n) =>
      typeof n === "string" ? n : compactRef(n),
    );
    const task = async () => {
      try {
        const guarded = operations.some(op => op.op === "responsive" || op.op === "image");
        const result = await api.canvasOperations(id, { operations, targets: refs, lang: ctx.lang,
          ...(guarded || expectedRevision ? { expected_revision: expectedRevision || ctx.project.revision } : {}) });
        if (getId() !== id) return;
        if (result.changed) setOverlap(concurrentSize ? {...concurrentSize, targets: result.targets} : null);
        setStatus(result.changed ? (ctx.lang === "es" ? "Cambio guardado" : "Change saved") : "");
        if (!result.changed) latest.current.send({ type: "inspect/style-preview", styles: {} });
        if (result.changed && seq === interaction.current) {
          recall.current = { ...result, seq };
          latest.current.send({
            type: "inspect/recall",
            revision: result.revision,
            selectors: result.targets,
          });
        }
        ctx.onRevision();
        return result;
      } catch (error) {
        if (getId() === id) {
          latest.current.send({ type: "inspect/style-preview", styles: {} });
          const schemaError = error.code === "invalid_arguments" || error.status === 422;
          const message = schemaError && operations.some(operation => operation.op === "shape")
            ? (ctx.lang === "es" ? "La vista previa no admite esta forma. Actualiza Vitruvius y vuelve a abrir el lienzo."
              : "This preview does not support that shape. Update Vitruvius and reopen the canvas.")
            : error.message;
          setStatus(message);
          ctx.notify(message);
        }
      }
    };
    queue.current = queue.current.then(task, task);
    return queue.current;
  };
  const history = (redo) => {
    const ctx = latest.current,
      id = ctx.project?.id;
    if (!id) return;
    const task = async () => {
      try {
        const current = await api.appProject(id);
        const entries = canvasHistoryEntries(current),
          last = current.history?.at(-1);
        const target = redo ? entries[0]?.redoRevision : last?.undo_revision;
        const expected = { expected_revision: current.revision, expected_updated_ts: current.updated_ts };
        if (target) await api.appProjectUndo(id, { ...expected, revision: target, redo });
        else {
          const step = !redo && latestUndoableEdit(entries);
          if (!step) return;
          await api.appProjectUndoChange(id, { ...expected, change_id: step.id });
        }
        if (getId() === id) {
          recall.current = null;
          setOverlap(null);
          ctx.onRevision();
        }
      } catch (error) {
        if (getId() === id) ctx.notify(error.message);
      }
    };
    queue.current = queue.current.then(task, task);
  };
  const live = () => latest.current.selection.filter((item) => !item.expired);
  /** Adds a palette entry next to the selection, or at the end of the page when nothing is selected. */
  const insert = (entry, placement = "auto") => {
    const item = live()[0];
    if (!item) return latest.current.send({ type: "inspect/append-piece", component: entry });
    return operate([{ op: "insert", ...pieceFields(entry), ...(placement === "auto" ? autoPlacement(entry, item) : { placement }) }]);
  };
  const keep = async (name) => {
    const ctx = latest.current, id = getId(), targets = live().map(compactRef);
    if (!id || !targets.length) return null;
    const es = ctx.lang === "es";
    await queue.current.catch(() => {});
    try {
      const piece = await api.saveCanvasPiece(id, { targets, ...(name ? { name } : {}) });
      ctx.notify(es ? `«${piece.name}» está en Mis piezas.` : `“${piece.name}” is in My pieces.`);
      window.dispatchEvent(new CustomEvent("vitruvius:pieces"));
      return piece;
    } catch (error) { ctx.notify(error.message); return null; }
  };
  /** `refs` come with a shortcut pressed inside the page, whose selection can be a moment ahead of this one. */
  const clipboard = async (action, refs) => {
    const ctx = latest.current, id = getId();
    if (!id) return;
    const es = ctx.lang === "es";
    if (action === "paste") {
      const item = (refs || live())[0];
      if (!item) ctx.send({ type: "inspect/append-piece", component: "block:clip" });
      else void operate([{ op: "insert", block: "clip", placement: item.tag === "main" ? "inside" : "after" }], refs);
      return;
    }
    const targets = refs || live();
    if (!targets.length) return;
    await queue.current.catch(() => {});
    try {
      const piece = await api.copyCanvasPiece(id, { targets: targets.map(compactRef) });
      setStatus(es ? `Copiado: ${piece.name}` : `Copied: ${piece.name}`);
      if (action === "cut") void operate([{ op: "delete" }], targets);
    } catch (error) { ctx.notify(error.message); }
  };
  const methods = useRef(null);
  methods.current = { operate, history, clipboard };
  useEffect(() => {
    const r = recall.current;
    if (r && r.revision === visibleRevision && r.seq === interaction.current) {
      latest.current.send({ type: "inspect/recall", revision: r.revision, selectors: r.targets });
    }
  }, [visibleRevision]);
  useEffect(() => {
    const accept = (event) => {
      const frame = frameRef.current,
        data = event.data;
      if (
        !frame ||
        event.source !== frame.contentWindow ||
        event.origin !== new URL(frame.src).origin ||
        data?.hoardDock !== 1
      )
        return;
      if (data.type === "dock/piece-chosen") {
        interaction.current++;
        recall.current = null;
        setMenu(null);
      }
      if (data.type === "dock/operate") void methods.current.operate(data.operations, data.targets, data.overlap);
      if (data.type === "dock/clipboard") void methods.current.clipboard(data.action, Array.isArray(data.targets) ? data.targets : undefined);
      if (data.type === "dock/piece-history") methods.current.history(data.redo === true);
      if (data.type === "dock/piece-menu") {
        const rect = frame.getBoundingClientRect(), scale = rect.width / frame.offsetWidth || 1;
        setMenu({ x: rect.left + (data.x + frame.clientLeft) * scale, y: rect.top + (data.y + frame.clientTop) * scale });
      }
      if (
        data.type === "dock/inspector-ready" &&
        recall.current &&
        recall.current.revision === data.revision
      ) {
        latest.current.send({
          type: "inspect/recall",
          revision: data.revision,
          selectors: recall.current.targets,
        });
      }
    };
    const shortcut = (event) => {
      const { selection, send } = latest.current;
      if (event.defaultPrevented || event.isComposing) return;
      const target = event.target;
      if (event.composedPath().some(node => node.matches?.("input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],dialog,[aria-modal=true]"))) return;
      const key = event.key.toLowerCase();
      const mod = event.ctrlKey || event.metaKey;
      if (mod && !event.altKey && (key === "z" || key === "y") && getId()) {
        event.preventDefault();
        methods.current.history(key === "y" || event.shiftKey);
        return;
      }
      const board = { c: "copy", x: "cut", v: "paste" }[key];
      const onCanvas = target === document.body || target.closest?.(".canvas-layer-list");
      if (mod && !event.altKey && !event.shiftKey && board && onCanvas && getId() && !String(window.getSelection() || "") &&
          (board === "paste" || selection.some((item) => !item.expired))) {
        event.preventDefault();
        void methods.current.clipboard(board);
        return;
      }
      if (!selection.some((item) => !item.expired) || target.closest?.("[role=menu]")) return;
      if (event.altKey && event.key === "Enter") {
        event.preventDefault();
        frameRef.current?.focus({ preventScroll: true });
        send({ type: "inspect/focus-handle" });
        return;
      }
      if (target !== document.body && !target.closest?.(".canvas-layer-list")) return;
      if (mod && key === "d") void methods.current.operate([{ op: "duplicate" }]);
      else if (key === "delete" || key === "backspace") void methods.current.operate([{ op: "delete" }]);
      else return;
      event.preventDefault();
    };
    window.addEventListener("message", accept);
    window.addEventListener("keydown", shortcut);
    return () => {
      window.removeEventListener("message", accept);
      window.removeEventListener("keydown", shortcut);
    };
  }, [frameRef]);
  const entries = useMemo(() => project ? canvasHistoryEntries(project) : [], [project]);
  return { operate, history, insert, keep, clipboard, menu, close: () => setMenu(null), status, overlap,
    keepSize: () => setOverlap(null),
    restoreSize: () => {
      if (!overlap) return;
      const {property, other, targets} = overlap;
      const value = other.value && other.value + (other.priority ? " !important" : "");
      return operate([{op:"style", styles:{[property]:value}}], targets);
    },
    canUndo: Boolean(project?.history?.at(-1)?.undo_revision || latestUndoableEdit(entries)),
    canRedo: Boolean(entries[0]?.redoRevision) };
}

export function PieceMenu({ at, onClose, show, add, operate, history, clipboard, keep, send, es, multiple, site }) {
  const ref = useRef(null);
  const [point, setPoint] = useState(at);
  useEffect(() => {
    const root = ref.current,
      rect = root.getBoundingClientRect();
    setPoint({
      x: Math.max(4, Math.min(at.x, innerWidth - rect.width - 6)),
      y: Math.max(4, Math.min(at.y, innerHeight - rect.height - 6)),
    });
    root.querySelector("button")?.focus({ preventScroll: true });
    const away = (e) => {
      if (!root.contains(e.target)) onClose();
    };
    const cancel = (e) => {
      if (e.key === "Escape") {
        onClose();
        e.stopPropagation();
      }
    };
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("keydown", cancel, true);
    return () => {
      window.removeEventListener("pointerdown", away, true);
      window.removeEventListener("keydown", cancel, true);
    };
  }, [at]);
  const tr = (s, e) => (es ? s : e);
  const place = (placement) => () => send({ type: "inspect/pick-destination", placement });
  const relative = (direction) => () => send({ type: "inspect/relative", direction });
  // Each group is [entries, side by side]; an entry is [name, action, shortcut].
  const groups = [
    [[
      [tr("Copiar", "Copy"), () => clipboard("copy"), "Ctrl C"],
      [tr("Cortar", "Cut"), () => clipboard("cut"), "Ctrl X"],
      [tr("Pegar", "Paste"), () => clipboard("paste"), "Ctrl V"],
    ], true],
    [[
      [tr("Duplicar", "Duplicate"), () => operate([{ op: "duplicate" }]), "Ctrl D"],
      ...(site ? site.entries : []),
      [tr("Guardar en Mis piezas", "Save to My pieces"), () => keep()],
      [tr("Borrar", "Delete"), () => operate([{ op: "delete" }]), tr("Supr", "Del")],
    ]],
    [[
      [tr("Aspecto y material", "Appearance and material"), () => show("design", "surface")],
      [tr("Movimiento", "Motion"), () => show("design", "motion")],
      [tr("Tamaño, posición y anclaje", "Size, position and anchor"), () => show("design", "layout")],
      [tr("Texto y espaciado", "Type and spacing"), () => show("design", "type")],
      ...(multiple ? [[tr("Alinear y distribuir", "Align and distribute"), () => show("design", "align")]] : []),
    ]],
    [[
      [tr("Antes de…", "Before…"), place("before")],
      [tr("Dentro de…", "Inside…"), place("inside")],
      [tr("Después de…", "After…"), place("after")],
    ], true, tr("Mover", "Move")],
    [[
      [tr("Añadir una pieza…", "Add a piece…"), add],
      [tr("Árbol de capas", "Layer tree"), () => show("elements")],
    ]],
    [[
      [tr("Subir al padre", "Select parent"), relative("parent")],
      [tr("Bajar al hijo", "Select child"), relative("child")],
    ], true],
    [[
      [tr("Deshacer", "Undo"), () => history(false), "Ctrl Z"],
      [tr("Rehacer", "Redo"), () => history(true), "Ctrl ⇧ Z"],
    ], true],
  ];
  return (
    <div
      ref={ref}
      role="menu"
      className="piece-menu"
      aria-label={tr("Acciones del elemento", "Element actions")}
      style={{ left: point.x, top: point.y }}
      onKeyDown={(e) => {
        const all = [...ref.current.querySelectorAll("button")],
          i = all.indexOf(document.activeElement);
        const next = {
          ArrowDown: (i + 1) % all.length,
          ArrowRight: (i + 1) % all.length,
          ArrowUp: (i - 1 + all.length) % all.length,
          ArrowLeft: (i - 1 + all.length) % all.length,
          Home: 0,
          End: all.length - 1,
        }[e.key];
        if (next !== undefined) {
          e.preventDefault();
          all[next].focus();
        }
      }}
    >
      {groups.map(([entries, inline, title], index) => (
        <div key={index} role="group" className={inline ? "piece-menu-row" : undefined} aria-label={title}>
          {title && <span aria-hidden="true">{title}</span>}
          {entries.map(([name, fn, key]) => (
            <button type="button" role="menuitem" key={name} title={inline ? key : undefined}
              onClick={() => { onClose(); fn(); }}>
              {name}
              {key && !inline && <kbd>{key}</kbd>}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}
