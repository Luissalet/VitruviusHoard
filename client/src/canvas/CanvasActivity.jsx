import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { groupCanvasActivity } from "./canvasConversation.js";

/** The assistant's panel in the Conversation tab. It opens with the tab; closing it leaves a button to open it again. */
export function CanvasConversation({ es, projectId, active }) {
  const slot = useRef(null);
  const opened = useRef(false);
  const button = useRef(null);
  const [open, setOpen] = useState(false);

  useLayoutEffect(() => {
    const container = slot.current;
    opened.current = false;
    setOpen(false);
    const update = (event) => {
      if (event.detail?.container === container) setOpen(Boolean(event.detail.visible));
    };
    window.addEventListener("hoard:copilot-visibility", update);
    return () => {
      window.removeEventListener("hoard:copilot-visibility", update);
      window.dispatchEvent(new CustomEvent("hoard:copilot-release", { detail: { container } }));
    };
  }, [projectId]);

  const show = (trigger) => {
    opened.current = true;
    if (!open) window.dispatchEvent(new CustomEvent("hoard:copilot-open", {
      detail: { container: slot.current, trigger },
    }));
  };
  useEffect(() => { if (active && !opened.current) show(button.current); }, [active, projectId]);

  return <section className="canvas-inspector-section">
    <button type="button" ref={button} className="btn btn-sm" hidden={open} aria-controls="canvas-conversation"
      aria-expanded={open} onClick={(event) => {
        show(event.currentTarget);
        slot.current?.querySelector(".hoard-copilot")?.focus();
      }}>{es ? "Abrir conversación" : "Open conversation"}</button>
    <div id="canvas-conversation" ref={slot} data-hoard-copilot-inline-slot />
  </section>;
}

const STEP_LABELS = {
  es: { edit: "Editando el código", click: "Clic", fill: "Entrada de texto", select: "Selección", navigate: "Navegación", scroll: "Desplazamiento", highlight: "Resaltado" },
  en: { edit: "Editing source", click: "Click", fill: "Text input", select: "Selection", navigate: "Navigation", scroll: "Scroll", highlight: "Highlight" },
};

function CanvasStep({ entry, es }) {
  const actor = entry.actor?.name || entry.actor?.id || (es ? "Agente" : "Agent");
  const locator = entry.target?.label ?? entry.target?.text;
  const target = entry.target?.vsrc || entry.target?.selector || entry.target?.sources?.[0] || entry.target?.files?.[0]
    || (typeof locator === "string" && locator)
    || (entry.target?.ref ? (es ? "Elemento " : "Element ") + entry.target.ref : null);
  return <li className="canvas-step">
    <strong>{STEP_LABELS[es ? "es" : "en"][entry.kind]} · {actor}</strong>
    <span className="chip">{entry.state === "active" ? (es ? "En curso" : "In progress")
      : entry.state === "failed" ? (es ? "Con error" : "Failed") : (es ? "Hecho" : "Done")}</span>
    {target && <code>{target}</code>}
    <CanvasMaterials materials={entry.target?.materials} es={es} />
  </li>;
}

export function CanvasTimeline({ steps, es }) {
  const request = steps.findLast((entry) => entry.role === "user");
  const requestNode = useRef(null);
  useEffect(() => {
    // With the chat open the request is already in it: scrolling here would move its writing box away.
    const chat = document.querySelector('[aria-controls="canvas-conversation"]');
    if (chat?.getAttribute("aria-expanded") === "true" || !requestNode.current?.getClientRects().length) return;
    requestNode.current.scrollIntoView({ block: "nearest" });
  }, [request?.id]);
  const speech = steps.filter((entry) => entry.kind === "speech");
  const actions = groupCanvasActivity(steps).filter((entry) => entry.kind !== "speech");
  return <div className="canvas-timeline" role="log" aria-label={es ? "Conversación y actividad" : "Conversation and activity"}
    aria-relevant="additions">
    {speech.length > 0 && <ol role="list">
      {speech.map((entry) => {
        const user = entry.role === "user";
        const label = user ? (es ? "Encargo" : "Request") : entry.speaker || (es ? "Agente" : "Agent");
        return <li key={entry.id} className="canvas-speech" data-role={entry.role}
          ref={entry.id === request?.id ? requestNode : undefined}>
          <strong>{label}</strong>
          <p>{entry.text}</p>
        </li>;
      })}
    </ol>}
    <ol className="canvas-timeline-actions" role="list" aria-label={es ? "Acciones en la vista previa" : "Preview actions"}>
      {actions.map((entry) => {
        if (entry.kind === "interactions") {
          const count = entry.steps.length;
          const unit = es ? (count === 1 ? "interacción" : "interacciones")
            : (count === 1 ? "interaction" : "interactions");
          return <li key={entry.id} className="canvas-interactions">
            <details>
              <summary>{count} {unit}</summary>
              <ul role="list">{entry.steps.map((step) => <CanvasStep key={step.id} entry={step} es={es} />)}</ul>
            </details>
          </li>;
        }
        return <CanvasStep key={entry.id} entry={entry} es={es} />;
      })}
    </ol>
  </div>;
}

export function CanvasMaterials({ materials, es }) {
  const { references = [], warnings = [] } = materials || {};
  if (!references.length && !warnings.length) return null;
  const labels = es
    ? { example: "Ejemplo", motion: "Movimiento", preset: "Preajuste", rule: "Regla", tokens: "Tokens" }
    : { example: "Example", motion: "Motion", preset: "Preset", rule: "Rule", tokens: "Tokens" };
  const title = (item) => es ? item.es : item.en;
  const chip = (item, index) => (
    <span key={index} className="chip chip-wrap">{labels[item.kind]}: {title(item)}</span>
  );
  const extra = references.slice(3);
  return <div className="canvas-materials">
    {references.slice(0, 3).map(chip)}
    {extra.length > 0 && <details className="canvas-materials-more">
      <summary className="chip" aria-label={es ? `Ver ${extra.length} referencias más` : `Show ${extra.length} more references`}>
        +{extra.length}
      </summary>
      <div className="canvas-materials-extra">{extra.map(chip)}</div>
    </details>}
    {warnings.length > 0 && <p className="canvas-materials-warnings">
      <strong>{es ? "Avisos del lint" : "Lint findings"}</strong>
      <span>{warnings.map(title).join(" · ")}</span>
    </p>}
  </div>;
}
