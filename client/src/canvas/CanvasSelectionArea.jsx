import React, { useEffect, useRef } from "react";
import { previewPoint } from "./canvasPanel.js";

export function AreaSelectionButton({ active, disabled, title, onToggle, children }) {
  const touch = useRef(null);
  return <button className="btn btn-sm canvas-area-toggle" type="button" aria-pressed={active} disabled={disabled} title={title}
    aria-describedby="canvas-mode-status" onPointerDown={event => {
      touch.current = event.isPrimary && event.pointerType === "touch"
        ? { id: event.pointerId, x: event.clientX, y: event.clientY } : null;
    }} onPointerCancel={() => { touch.current = null; }} onPointerUp={event => {
      const start = touch.current;
      if (start?.id !== event.pointerId || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 8) return;
      // Some mobile browsers omit the compatibility click immediately after a captured drag.
      touch.current = { handled: true };
      onToggle();
    }} onClick={event => {
      if (!event.detail || !touch.current?.handled) onToggle();
      touch.current = null;
    }}>{children}</button>;
}

export default function CanvasSelectionArea({ frameRef, send, close }) {
  const box = useRef(null);
  const drag = useRef(null);
  const channel = useRef(send);
  channel.current = send;
  useEffect(() => () => {
    if (drag.current) channel.current({type: "inspect/cancel-area"});
  }, []);

  function start(event) {
    if (!event.isPrimary || event.button !== 0 || !frameRef.current || drag.current) return;
    const point = previewPoint(frameRef.current, event, true);
    if (!point) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    send({type: "inspect/begin-area"});
    drag.current = { pointer: event.pointerId, point, additive: event.shiftKey };
  }

  function bounds(event) {
    const active = drag.current;
    if (active?.pointer !== event.pointerId || !frameRef.current) return null;
    const point = previewPoint(frameRef.current, event, true);
    return point && { left: Math.min(active.point.x, point.x), top: Math.min(active.point.y, point.y),
      right: Math.max(active.point.x, point.x), bottom: Math.max(active.point.y, point.y) };
  }

  function draw(event) {
    const rect = bounds(event);
    if (!rect) return;
    const frame = frameRef.current;
    Object.assign(box.current.style, { left: rect.left + frame.clientLeft + "px", top: rect.top + frame.clientTop + "px",
      width: rect.right - rect.left + "px", height: rect.bottom - rect.top + "px" });
    box.current.hidden = false;
  }

  function finish(event) {
    const rect = bounds(event);
    if (!rect) return;
    if (event.type === "pointerup" && rect.right - rect.left >= 3 && rect.bottom - rect.top >= 3) {
      send({ type: "inspect/select-area", ...rect, additive: drag.current.additive || event.shiftKey });
    } else send({type: "inspect/cancel-area"});
    drag.current = null;
    // Keep the receiver until the browser has finished dispatching the touch release.
    requestAnimationFrame(close);
  }

  return <div className="canvas-mode-shield canvas-selection-area" aria-hidden="true"
    onPointerDown={start} onPointerMove={draw} onPointerUp={finish} onPointerCancel={finish} onLostPointerCapture={finish}>
    <div className="canvas-selection-rectangle" hidden ref={box} />
  </div>;
}

