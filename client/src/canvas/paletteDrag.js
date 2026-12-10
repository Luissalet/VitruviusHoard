import { useEffect, useRef } from "react";

function pointInPreview(frame, x, y) {
  if (!frame) return null;
  const rect = frame.getBoundingClientRect();
  const hit = document.elementFromPoint(x, y);
  if (!rect.width || !rect.height || (hit !== frame && hit !== frame.parentElement)) return null;
  const point = {
    x: (x - rect.left) * frame.offsetWidth / rect.width - frame.clientLeft,
    y: (y - rect.top) * frame.offsetHeight / rect.height - frame.clientTop,
  };
  return point.x >= 0 && point.x < frame.clientWidth && point.y >= 0 && point.y < frame.clientHeight ? point : null;
}

export function usePaletteDrag(frameRef, send) {
  const pointer = useRef(null);
  const suppressClick = useRef(false);
  const currentSend = useRef(send);
  currentSend.current = send;

  function report(gesture, phase) {
    currentSend.current({
      type: "inspect/palette", phase, component: gesture.component,
      point: phase === "cancel" ? null : pointInPreview(frameRef.current, gesture.x, gesture.y),
    });
  }

  function finish(phase) {
    const gesture = pointer.current;
    if (!gesture) return;
    pointer.current = null;
    cancelAnimationFrame(gesture.animation);
    if (gesture.active) {
      report(gesture, phase);
      document.documentElement.removeAttribute("data-canvas-palette-drag");
    }
    if (gesture.tile.hasPointerCapture(gesture.id)) gesture.tile.releasePointerCapture(gesture.id);
  }

  useEffect(() => {
    const escape = (event) => { if (event.key === "Escape") finish("cancel"); };
    const cancel = () => finish("cancel");
    window.addEventListener("keydown", escape);
    window.addEventListener("blur", cancel);
    return () => {
      window.removeEventListener("keydown", escape);
      window.removeEventListener("blur", cancel);
      cancel();
    };
  }, []);

  return {
    onPointerDown(event, component) {
      if (!event.isPrimary || event.button !== 0 || pointer.current) return;
      suppressClick.current = false;
      const tile = event.currentTarget;
      tile.setPointerCapture(event.pointerId);
      pointer.current = { id: event.pointerId, tile, component, startX: event.clientX, startY: event.clientY,
        x: event.clientX, y: event.clientY, animation: 0, active: false };
    },
    onPointerMove(event) {
      const gesture = pointer.current;
      if (gesture?.id !== event.pointerId) return;
      gesture.x = event.clientX;
      gesture.y = event.clientY;
      if (!gesture.active) {
        if (Math.hypot(gesture.x - gesture.startX, gesture.y - gesture.startY) < 5) return;
        gesture.active = true;
        suppressClick.current = true;
        document.documentElement.setAttribute("data-canvas-palette-drag", "");
      }
      if (!gesture.animation) gesture.animation = requestAnimationFrame(() => {
        gesture.animation = 0;
        report(gesture, "move");
      });
    },
    onPointerUp(event) {
      const gesture = pointer.current;
      if (gesture?.id !== event.pointerId) return;
      gesture.x = event.clientX;
      gesture.y = event.clientY;
      finish("drop");
    },
    cancel(event) {
      if (pointer.current?.id === event.pointerId) finish("cancel");
    },
    allowClick(event) {
      return event.detail === 0 || !suppressClick.current;
    },
  };
}
