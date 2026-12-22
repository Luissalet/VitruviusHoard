import React, { useEffect, useRef, useState } from "react";
import { canContainPiece, canvasHistoryEntries, canvasRevisionLabel, latestUndoableEdit, partitionLegacyHistory, recentHistoryEntries } from "./canvasPanel.js";
import { api } from "../api.js";
import { chipText } from "../preview-selection.js";
import PreviewTargetDetails from "../components/PreviewTargetDetails.jsx";
import { CanvasMaterials } from "./CanvasActivity.jsx";

export function CanvasElements({ elements, onSelect, onRetry, operate, send, es }) {
  const drag = useRef(null);
  const [drop,setDrop] = useState(null);
  const touchDrag = useRef(null);
  const items = elements?.items || [];
  const locate=n=>({selector:n.selector,vsrc:n.vsrc,tag:n.tag,revision:elements.revision});
  const [placementChoice, setPlacementChoice] = useState(null);
  const [multiple, setMultiple] = useState(false);
  const moveButton = useRef(null);
  const selected = items.filter(item => item.selected && item.vsrc && !item.vgen);
  const choosing = Boolean(placementChoice && selected.length);
  const excluded = new Set();
  for (const item of items) {
    if (item.selected || excluded.has(item.parentId)) excluded.add(item.id);
  }
  function inScope(source, item, place) {
    return source.mainId == null || (item.mainId === source.mainId && (item.id !== source.mainId || place === "inside"));
  }
  const validTarget = (item) => selected.every(source => inScope(source, item, placementChoice)) && item.vsrc && !item.vgen && !excluded.has(item.id)
    && (placementChoice !== "inside" || canContainPiece(item.tag));
  const destinations = choosing ? items.filter(validTarget) : items;
  const sendRef = useRef(send);
  sendRef.current = send;
  useEffect(() => {
    if (choosing) return () => sendRef.current({ type: "inspect/layer-destination", id: null });
  }, [choosing, placementChoice, elements?.revision]);
  function previewTarget(item, reveal = false) {
    if (choosing) send({ type: "inspect/layer-destination", id: item && validTarget(item) ? item.id : null,
      placement: placementChoice, page: elements.page, revision: elements.revision, reveal });
  }
  useEffect(() => { setPlacementChoice(null); setMultiple(false); }, [elements?.page]);
  useEffect(() => { if (!selected.length) setPlacementChoice(null); }, [selected.length]);
  function finishChoice() {
    setPlacementChoice(null);
    requestAnimationFrame(() => moveButton.current?.focus());
  }
  function activateLayer(item, event) {
    if (!choosing) return onSelect(item.id, multiple || event.shiftKey);
    if (!validTarget(item)) return;
    operate([{ op: "relocate", to: locate(item), placement: placementChoice }]);
    finishChoice();
  }
  function placement(event,n,element=event.currentTarget) {
    const rect=element.getBoundingClientRect();
    const part=(event.clientY-rect.top)/Math.max(1,rect.height);
    return !canContainPiece(n.tag) ? (part<.5?"before":"after")
      : part<.24?"before":part>.76?"after":"inside";
  }
  const layerById = new Map(items.map(item => [item.id, item]));
  function canDrop(source, item, place) {
    if (!source || !item?.vsrc || item.vgen || !inScope(source, item, place)) return false;
    for (let ancestor = item; ancestor; ancestor = layerById.get(ancestor.parentId)) {
      if (ancestor.id === source.id) return false;
    }
    return true;
  }
  const lastDrop = useRef(null);
  function showDrop(item, place) {
    if (lastDrop.current?.id === item?.id && lastDrop.current?.place === place) return;
    lastDrop.current = item ? {id: item.id, place} : null;
    setDrop(lastDrop.current);
    send({type: "inspect/layer-destination", id: item?.id ?? null,
      placement: place, page: elements.page, revision: elements.revision});
  }
  function touchDestination(event) {
    const button = document.elementFromPoint(event.clientX, event.clientY)?.closest("[data-layer-id]");
    const item = button && items.find((row) => row.id === Number(button.dataset.layerId));
    const place = item && placement(event, item, button);
    return canDrop(touchDrag.current, item, place) ? {item, place} : null;
  }
  const scrollFrame = useRef(0);
  const touchPoint = useRef(null);
  useEffect(() => () => cancelAnimationFrame(scrollFrame.current), []);
  function followTouch() {
    scrollFrame.current = 0;
    if (!touchDrag.current || !touchPoint.current) return;
    const {clientX, clientY, panel} = touchPoint.current;
    const rect = panel.getBoundingClientRect();
    const tabs = panel.querySelector(".canvas-rail-tabs")?.getBoundingClientRect();
    const top = Math.max(rect.top, tabs?.bottom || 0);
    const step = clientY < top + 22 ? -8 : clientY > rect.bottom - 22 ? 8 : 0;
    const previous = panel.scrollTop;
    if (step) panel.scrollTop += step;
    const destination = touchDestination({clientX, clientY});
    showDrop(destination?.item, destination?.place);
    if (panel.scrollTop !== previous) scrollFrame.current = requestAnimationFrame(followTouch);
  }
  function finishTouch(event) {
    const source = touchDrag.current;
    if (!source) return;
    const destination = event.type === "pointerup" && touchDestination(event);
    touchDrag.current = null;
    touchPoint.current = null;
    cancelAnimationFrame(scrollFrame.current);
    scrollFrame.current = 0;
    showDrop(null);
    if (destination) {
      operate([{op:"relocate", to:locate(destination.item), placement:destination.place}], [locate(source)]);
    }
  }
  const [focused, setFocused] = useState(null);
  const tabStop = destinations.some((item) => item.id === focused) ? focused : destinations[0]?.id;
  const moveLayerFocus = (event) => {
    const buttons = Array.from(event.currentTarget.querySelectorAll("button:enabled"));
    const current = buttons.indexOf(document.activeElement);
    let next;
    if (event.key === "ArrowDown") next = Math.min(current + 1, buttons.length - 1);
    if (event.key === "ArrowUp") next = Math.max(current - 1, 0);
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = buttons.length - 1;
    if (next !== undefined) { event.preventDefault(); buttons[next]?.focus(); }
  };
  return <section className="canvas-inspector-section" aria-labelledby="canvas-elements-title" data-choosing-layer={choosing || undefined}
    onKeyDown={event => {
      if (choosing && event.key === "Escape") { event.preventDefault(); event.stopPropagation(); finishChoice(); }
    }}>
    <h2 className="canvas-inspector-heading" id="canvas-elements-title" tabIndex={-1}>
      {es ? "Elementos" : "Elements"}
      {!!elements?.total && <span className="canvas-count">{elements.total}</span>}
    </h2>
    {elements?.error
      ? <p className="canvas-empty" role="status">{es ? "No se pudieron leer los elementos." : "Could not read page elements."} <button type="button" className="btn-link" onClick={onRetry}>{es ? "Reintentar" : "Retry"}</button></p>
      : !elements
        ? <p className="canvas-empty" role="status">{es ? "Leyendo la página…" : "Reading the page…"}</p>
        : !items.length
          ? <p className="canvas-empty">{es ? "Esta página no tiene elementos seleccionables." : "This page has no selectable elements."}</p>
          : <>
            <div className="layer-placement">
              {!choosing && <label>
                <input type="checkbox" checked={multiple} onChange={event => setMultiple(event.target.checked)} />
                {es ? "Seleccionar varias capas" : "Select multiple layers"}
              </label>}
              {choosing ? <>
                <label>{es ? "Colocar la selección" : "Place selection"}
                  <select autoFocus value={placementChoice} onChange={event => setPlacementChoice(event.target.value)}>
                    <option value="inside">{es ? "Dentro de" : "Inside"}</option>
                    <option value="before">{es ? "Antes de" : "Before"}</option>
                    <option value="after">{es ? "Después de" : "After"}</option>
                  </select>
                </label>
                <button className="btn-link" type="button" onClick={finishChoice}>{es ? "Cancelar" : "Cancel"}</button>
                <p role="status">{destinations.length ? (es ? "Elige la capa de destino." : "Choose the destination layer.")
                  : (es ? "No hay capas disponibles en esta posición." : "No layers available in this position.")}</p>
              </> : !!selected.length && <button ref={moveButton} className="btn btn-sm" type="button" onClick={() => setPlacementChoice("inside")}>
                {es ? "Mover a otra capa…" : "Move to another layer…"}
              </button>}
            </div>
            <ul className="canvas-layer-list" onKeyDown={moveLayerFocus} onPointerLeave={() => previewTarget(null)}>
              {items.map((item) => <li key={item.id}>
                <button type="button" aria-pressed={item.selected} tabIndex={item.id === tabStop ? 0 : -1}
                  data-layer-id={item.id} disabled={choosing && !validTarget(item)} draggable={Boolean(!choosing && item.vsrc && !item.vgen)}
                  data-drop={drop?.id===item.id?drop.place:undefined}
                  onDragStart={event=>{drag.current=item;event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("text/plain",item.text||item.tag);}}
                  onDragOver={event=>{if(!canDrop(drag.current,item,placement(event,item))){showDrop(null);return;}
                    event.preventDefault();showDrop(item,placement(event,item));}}
                  onDragLeave={event=>{if(!event.currentTarget.contains(event.relatedTarget))showDrop(null);}}
                  onDrop={event=>{event.preventDefault();const source=drag.current;drag.current=null;showDrop(null);
                    if(canDrop(source,item,placement(event,item)))operate([{op:"relocate",to:locate(item),placement:placement(event,item)}],[locate(source)]);}}
                  onDragEnd={()=>{drag.current=null;showDrop(null);}}
                  onFocus={() => { setFocused(item.id); previewTarget(item, true); }}
                  onBlur={() => previewTarget(null)}
                  onPointerMove={event => { if (event.pointerType === "mouse" && (event.movementX || event.movementY)) previewTarget(item); }}
                  style={{ paddingInlineStart: 8 + Math.min(item.depth, 9) * 15 }}
                  title={item.displayName || item.text || item.tag}
                  aria-label={item.text || item.displayName} aria-description={item.displayName}
                  onClick={(event) => activateLayer(item, event)}>
                  {!choosing && item.vsrc && !item.vgen && <span className="layer-touch-grip" aria-hidden="true"
                    onPointerDown={event=>{
                      if (event.pointerType === "mouse") return;
                      event.currentTarget.setPointerCapture(event.pointerId);
                      event.preventDefault();
                      touchDrag.current = item;
                    }}
                    onPointerMove={event=>{
                      if (touchDrag.current?.id !== item.id) return;
                      const slot = event.currentTarget.closest(".canvas-rail-slot");
                      const panel = slot.scrollHeight > slot.clientHeight ? slot : slot.querySelector(".canvas-inspector");
                      touchPoint.current = {clientX: event.clientX, clientY: event.clientY, panel};
                      if (!scrollFrame.current) scrollFrame.current = requestAnimationFrame(followTouch);
                    }}
                    onPointerUp={finishTouch} onPointerCancel={finishTouch}
                    onClick={event=>event.stopPropagation()}>⠿</span>}
                  <span>{item.displayName || item.text || item.tag}</span>
                  {drop?.id===item.id && <span className="layer-drop-label">{{inside:es?"Dentro":"Inside",before:es?"Antes":"Before",after:es?"Después":"After"}[drop.place]}</span>}
                </button>
              </li>)}
            </ul>
            {items.length < elements.total && <button type="button" className="btn btn-sm"
              onClick={() => onRetry(items.length + 200)}>
              {es ? `Mostrar más capas (${items.length}/${elements.total})` : `Show more layers (${items.length}/${elements.total})`}
            </button>}
          </>}
  </section>;
}

export function CanvasHistory({ project, visibleRevision, onChange, es }) {
  const [pending, setPending] = useState(null);
  const savingHistory = Boolean(pending);
  const [showAll, setShowAll] = useState(false);
  const [undoResult, setUndoResult] = useState(null);
  const focusAfterUndo = useRef(false);
  const heading = useRef(null);
  const history = project.history || [];
  const entries = canvasHistoryEntries(project);
  const redoTarget = entries[0]?.redoRevision;
  const recentCount = 2;
  const { recordedEntries, previous } = partitionLegacyHistory(entries, project.revision);
  const visibleEntries = showAll ? recordedEntries : recentHistoryEntries(recordedEntries, recentCount);
  const previousLabel = es
    ? `${previous.length} ${previous.length === 1 ? "versión anterior sin autor" : "versiones anteriores sin autor"}`
    : `${previous.length} earlier ${previous.length === 1 ? "revision" : "revisions"} without an author`;
  const last = history.at(-1);
  const currentIndex = recordedEntries.findIndex((entry) => entry.revision === project.revision);
  const previewIndex = recordedEntries.findIndex((entry) => entry.revision === visibleRevision);
  const legacy = !last || last.action === "legacy";
  const savedIndex = project.revisions.indexOf(project.revision);
  const undoTarget = legacy && savedIndex > 0 ? project.revisions[savedIndex - 1] : last?.undo_revision;
  // Right after an undo the previous state is the redo target; a further undo reverts the newest edit still active.
  const generalUndo = Boolean(undoTarget) && undoTarget !== redoTarget;
  const stepUndo = !generalUndo && !legacy ? latestUndoableEdit(recordedEntries) : null;

  const authorLabel = ({ author }) => {
    if (author?.via === "copilot") return es ? "Asistente" : "Assistant";
    if (author?.kind === "person") return es ? "Persona" : "Person";
    if (author?.kind === "system") return es ? "Sistema" : "System";
    if (author?.kind === "agent") return author.name || (author.id !== "agent" && author.id) || (es ? "Agente" : "Agent");
    return es ? "Autor sin registrar" : "Author unrecorded";
  };
  const revisionLabel = (revision) => canvasRevisionLabel(project.revisions, revision, es);
  const stepLabel = (step) => (es ? "Paso " : "Step ") + step;
  const labels = es ? { create: "Creación", edit: "Edición", undo: "Deshacer", redo: "Rehacer", "undo-change": "Paso deshecho", "critique-restore": "Mejor versión restaurada", "critique-undo": "Ronda deshecha", legacy: "Guardada" }
    : { create: "Created", edit: "Edited", undo: "Undo", redo: "Redo", "undo-change": "Step undone", "critique-restore": "Best revision restored", "critique-undo": "Round undone", legacy: "Saved" };
  const date = new Intl.DateTimeFormat(es ? "es-ES" : "en-GB", { dateStyle: "short", timeStyle: "short" });
  const undoMessages = es ? {
    alreadyUndone: "El paso ya estaba deshecho.",
    restored: "Versión restaurada.",
    undone: "Cambio deshecho.",
    redone: "Cambio rehecho.",
    redoFailed: "No se pudo rehacer. Comprueba la versión actual e inténtalo de nuevo.",
    conflict: "Hay ediciones posteriores en los mismos archivos. El paso se conserva.",
    failed: "No se pudo deshacer. Comprueba la versión actual e inténtalo de nuevo.",
  } : {
    alreadyUndone: "The step was already undone.",
    restored: "Revision restored.",
    undone: "Change undone.",
    redone: "Change redone.",
    redoFailed: "Could not redo. Check the current revision and try again.",
    conflict: "Later edits touch the same files. The step was kept.",
    failed: "Could not undo. Check the current revision and try again.",
  };

  useEffect(() => {
    if (!focusAfterUndo.current || savingHistory) return;
    focusAfterUndo.current = false;
    if (document.activeElement === document.body) heading.current?.focus({ preventScroll: true });
  }, [savingHistory, undoTarget, redoTarget]);

  const changeHistory = async (operation, step) => {
    setPending(operation); setUndoResult(null);
    focusAfterUndo.current = heading.current?.parentElement?.contains(document.activeElement);
    try {
      const expected = { expected_revision: project.revision, expected_updated_ts: project.updated_ts };
      const target = operation === "redo" ? redoTarget : undoTarget;
      const updated = step
        ? await api.appProjectUndoChange(project.id, { ...expected, change_id: step.id })
        : await api.appProjectUndo(project.id, { ...expected, revision: target, ...(operation === "redo" ? { redo: true } : {}) });
      onChange(updated);
      if (operation === "redo") setUndoResult("redone");
      else if (updated.already_undone) setUndoResult("alreadyUndone");
      else if (!step && legacy) setUndoResult("restored");
      else setUndoResult("undone");
    } catch (error) {
      const failure = operation === "redo" ? "redoFailed"
        : error.message.startsWith("Later changes overlap:") ? "conflict" : "failed";
      setUndoResult(failure);
      onChange();
    } finally {
      setPending(null);
    }
  };

  return <section className="canvas-inspector-section" aria-labelledby="canvas-history-title">
    <h2 className="canvas-inspector-heading" id="canvas-history-title" ref={heading} tabIndex={-1}>
      {es ? "Historial" : "History"}
      {entries.length > 0 && <span className="canvas-count">{entries.length}</span>}
    </h2>
    {entries.length ? <ol className="canvas-history-list" id="canvas-history-entries">
      {visibleEntries.map((entry) => {
        const position = recordedEntries.indexOf(entry);
        const status = position === previewIndex ? (es ? "En pantalla" : "In preview")
          : position === currentIndex ? (es ? "Guardada" : "Saved") : null;
        const targetName = entry.target_presentation ? chipText(entry.target_presentation, es)
          : entry.target ? (es ? "Elemento editado" : "Edited element") : null;
        const count = entry.files?.length || 0;
        const filesLabel = count === 1 ? (es ? "1 fichero" : "1 file") : (es ? `${count} ficheros` : `${count} files`);
        return <li key={entry.id || `${entry.revision}-${entry.ts || "legacy"}`}>
          <div className="canvas-history-line">
            <strong>{stepLabel(entry.step)}</strong>
            {entry.undone && <span className="chip">{es ? "Deshecho" : "Undone"}</span>}
            <span className={status ? "chip chip-accent" : "help"}>
              {revisionLabel(entry.revision)}{status && ` · ${status}`}
            </span>
          </div>
          <div className="canvas-history-meta">
            <span>{labels[entry.action || "legacy"]} · {authorLabel(entry)}</span>
            {entry.ts && <time dateTime={new Date(entry.ts * 1000).toISOString()}>{date.format(entry.ts * 1000)}</time>}
          </div>
          {(targetName || count > 0) && <>
            <p className="canvas-step-target">{targetName}{count > 0 && <span>{targetName && " · "}{filesLabel}</span>}</p>
            <PreviewTargetDetails es={es} locator={entry.target} files={entry.files} />
          </>}
          {entry.removed_controls?.map(({ file, form, control }) => {
            const subject = entry.author?.via === "copilot" ? (es ? "El asistente" : "The assistant")
              : entry.author?.name || (entry.author?.id !== "agent" && entry.author?.id) || (es ? "El agente" : "The agent");
            return <p className="canvas-step-target" key={JSON.stringify([file, form, control])}>
              {es ? subject + " quitó el control " + control + " (formulario " + form + ") a petición."
                : subject + " removed control " + control + " (form " + form + ") as requested."}
            </p>;
          })}
          <CanvasMaterials materials={entry.materials} es={es} />
          {entry.action === "edit" && entry.id && !entry.undone && <button type="button" className="btn-link canvas-step-undo"
            aria-disabled={savingHistory} aria-label={`${es ? "Deshacer" : "Undo"} · ${stepLabel(entry.step)}`}
            onClick={() => { if (!savingHistory) void changeHistory("undo", entry); }}>{es ? "Deshacer paso" : "Undo step"}</button>}
        </li>;
      })}
      {previous.length > 0 && <li>
        <details className="canvas-history-legacy">
          <summary>{previousLabel}</summary>
          <ol className="canvas-history-list">
            {previous.map((entry) => <li className="canvas-history-line" key={entry.id || entry.revision}>
              <span>{revisionLabel(entry.revision)}</span>
              {entry.ts && <time dateTime={new Date(entry.ts * 1000).toISOString()}>{date.format(entry.ts * 1000)}</time>}
            </li>)}
          </ol>
        </details>
      </li>}
    </ol> : <p className="canvas-empty">{es ? "Aún no hay revisiones." : "No revisions yet."}</p>}
    {recordedEntries.length > recentCount && <button type="button" className="btn-link canvas-history-more"
      aria-expanded={showAll} aria-controls="canvas-history-entries" onClick={() => setShowAll((value) => !value)}>
      {showAll ? (es ? "Mostrar solo los recientes" : "Show recent only")
        : (es ? "Ver el historial completo" : "Show full history")}
    </button>}
    {(generalUndo || stepUndo) && <button type="button" className="btn canvas-undo" aria-disabled={savingHistory}
      title={generalUndo ? revisionLabel(undoTarget) : stepLabel(stepUndo.step)}
      onClick={() => { if (!savingHistory) void changeHistory("undo", generalUndo ? undefined : stepUndo); }}>
      {pending === "undo" ? (es ? "Restaurando…" : "Restoring…")
        : legacy ? (es ? "Restaurar versión anterior" : "Restore previous revision")
        : (es ? "Deshacer último cambio" : "Undo last change")}
    </button>}
    {redoTarget && <button type="button" className="btn canvas-undo" aria-disabled={savingHistory}
      onClick={() => { if (!savingHistory) void changeHistory("redo"); }}>
      {pending === "redo" ? (es ? "Rehaciendo…" : "Redoing…") : (es ? "Rehacer" : "Redo")}
    </button>}
    {undoResult && <p className="canvas-empty" role={["conflict", "failed", "redoFailed"].includes(undoResult) ? "alert" : "status"}>
      {undoMessages[undoResult]}
    </p>}
  </section>;
}
