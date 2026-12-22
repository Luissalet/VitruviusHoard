import React, { useEffect, useLayoutEffect, useRef, useSyncExternalStore } from "react";
import { Icon } from "../components/ui.jsx";
import { ZOOM_CHOICES, clampZoom, deskLayout, revealSpan, stepZoom, wheelDelta, wheelZoom, zoomKey, zoomedScroll } from "./zoom.js";

/** The zoom lives outside the Canvas state, so a wheel gesture repaints the desk and its control and nothing else. */
export function createZoom() {
  const inputs = { choice: "fit", stage: 0, chosen: 0, minimum: 0, enabled: false };
  let state = { choice: "fit", page: 0, zoom: 1, ...deskLayout(inputs) };
  const listeners = new Set();
  return {
    get: () => state,
    subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
    /** 1 in, -1 out, 0 back to the size that fits. */
    step(direction) { this.set({ choice: direction ? stepZoom(state.zoom, direction) : "fit" }); },
    set(patch) {
      Object.assign(inputs, patch);
      const next = { choice: inputs.choice, stage: inputs.stage, ...deskLayout(inputs) };
      if (Object.keys(next).every((key) => next[key] === state[key])) return;
      state = next;
      listeners.forEach((listener) => listener());
    },
  };
}

export const useZoom = (zoom) => useSyncExternalStore(zoom.subscribe, zoom.get);

export function ZoomControl({ zoom, es }) {
  const { choice, zoom: scale } = useZoom(zoom);
  const percent = Math.round(scale * 100);
  const value = choice === "fit" ? "fit" : String(percent);
  return <div className="canvas-zoom" role="group" aria-label={es ? "Zoom del lienzo" : "Canvas zoom"}>
    <button type="button" aria-label={es ? "Alejar" : "Zoom out"} title={es ? "Alejar (Ctrl −)" : "Zoom out (Ctrl −)"}
      aria-keyshortcuts="Control+Minus" disabled={scale <= clampZoom(0)} onClick={() => zoom.step(-1)}><Icon size={15} d="M6 12h12"/></button>
    <span className="canvas-zoom-value">
      <span aria-hidden="true">{percent} %</span>
      <select aria-label={es ? "Nivel de zoom" : "Zoom level"} value={value}
        title={es ? "Ctrl+rueda acerca y aleja. Ctrl 0 ajusta al espacio." : "Ctrl+wheel zooms in and out. Ctrl 0 fits the space."}
        onChange={(event) => zoom.set({ choice: event.target.value === "fit" ? "fit" : Number(event.target.value) / 100 })}>
        <option value="fit">{es ? "Ajustar" : "Fit"}</option>
        {ZOOM_CHOICES.map((item) => <option key={item} value={item}>{item} %</option>)}
        {value !== "fit" && !ZOOM_CHOICES.includes(percent) && <option value={value}>{percent} %</option>}
      </select>
    </span>
    <button type="button" aria-label={es ? "Acercar" : "Zoom in"} title={es ? "Acercar (Ctrl +)" : "Zoom in (Ctrl +)"}
      aria-keyshortcuts="Control+Plus" disabled={scale >= clampZoom(9)} onClick={() => zoom.step(1)}><Icon size={15} d="M6 12h12M12 6v12"/></button>
  </div>;
}

/**
 * The desk under the preview. The page keeps its CSS width and a transform scales it; its height grows or shrinks so
 * the scaled page always fills the desk. Overlays in `children` share the page's own pixels, `floating` ones do not.
 */
export function CanvasStage({ zoom, width, minimum, enabled, frameRef, frameKey, focus, send, children, floating }) {
  const { choice, stage, page, zoom: scale } = useZoom(zoom);
  const box = useRef(null);
  const anchor = useRef(null);
  const painted = useRef(scale);
  const channel = useRef(send);
  channel.current = send;
  const focused = useRef(focus);
  focused.current = focus;

  useLayoutEffect(() => {
    zoom.set({ chosen: width, minimum, enabled, stage: box.current.clientWidth });
  }, [zoom, width, minimum, enabled]);
  useLayoutEffect(() => {
    const measure = () => zoom.set({ stage: box.current.clientWidth });
    const observer = new ResizeObserver(measure);
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [zoom]);

  // Keep the point under the pointer, or the selected piece in view when the zoom comes from a key or the control. The
  // desk scrolls sideways here; the page scrolls itself (see `inspect/zoom`).
  useLayoutEffect(() => {
    const from = painted.current;
    painted.current = scale;
    const at = anchor.current;
    anchor.current = null;
    if (from === scale) return;
    const desk = box.current.clientWidth, piece = !at && focused.current;
    const scroll = zoomedScroll({ stage: desk, page, from, to: scale, scroll: at?.scroll ?? box.current.scrollLeft, x: at?.x ?? desk / 2 });
    box.current.scrollLeft = piece ? revealSpan({ stage: desk, page, zoom: scale, scroll, x: piece.x, w: piece.w }) : scroll;
    channel.current({ type: "inspect/zoom", zoom: scale, ...(at ? { shift: at.y / from - at.y / scale } : { reveal: true }) });
  }, [scale, page]);
  useEffect(() => { channel.current({ type: "inspect/zoom", zoom: zoom.get().zoom }); }, [zoom, frameKey]);

  useEffect(() => {
    if (!enabled) return undefined;
    let wheel = null, raf = 0, fingers = null;
    const flush = () => {
      raf = 0;
      const { delta, at } = wheel;
      wheel = null;
      anchor.current = at && { ...at, scroll: box.current.scrollLeft };
      zoom.set({ choice: wheelZoom(zoom.get().zoom, delta) });
    };
    const spin = (delta, at) => {
      wheel = { delta: (wheel?.delta || 0) + delta, at };
      if (!raf) raf = requestAnimationFrame(flush);
    };
    const key = (direction) => { anchor.current = null; zoom.step(direction); };
    const inside = (x, y) => {
      const rect = box.current.getBoundingClientRect();
      return x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom ? { x: x - rect.left, y: y - rect.top } : null;
    };
    // Two fingers on the page: apart or together they zoom at the point between them, side by side they move the desk.
    const pinch = (frame, { phase, x, y, ratio, dx, dy }) => {
      if (phase === "start") {
        const rect = frame.getBoundingClientRect(), by = rect.width / frame.offsetWidth || 1;
        fingers = { zoom: zoom.get().zoom, at: inside(rect.left + x * by, rect.top + y * by), dx: 0, dy: 0 };
      } else if (phase === "end") fingers = null;
      else if (fingers && [ratio, dx, dy].every(Number.isFinite)) {
        const across = dx - fingers.dx, down = dy - fingers.dy, now = zoom.get().zoom;
        const at = fingers.at && { x: fingers.at.x + across, y: fingers.at.y + down };
        Object.assign(fingers, { at, dx, dy });
        box.current.scrollLeft -= across;
        if (down) channel.current({ type: "inspect/pan", y: -down / now });
        const next = clampZoom(fingers.zoom * ratio);
        if (Math.abs(next / now - 1) < .01) return;
        anchor.current = at && { ...at, scroll: box.current.scrollLeft };
        zoom.set({ choice: next });
      }
    };
    // Both listeners cancel the browser's own zoom while a preview is open.
    const onWheel = (event) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      if (!document.querySelector("dialog[open]")) spin(wheelDelta(event), inside(event.clientX, event.clientY));
    };
    const onKey = (event) => {
      const direction = zoomKey(event);
      if (direction === null) return;
      event.preventDefault();
      if (!document.querySelector("dialog[open]")) key(direction);
    };
    const onMessage = (event) => {
      const frame = frameRef.current, data = event.data;
      if (!frame || event.source !== frame.contentWindow || event.origin !== new URL(frame.src).origin ||
          data?.hoardDock !== 1) return;
      if (data.type === "dock/pinch") return pinch(frame, data);
      if (data.type !== "dock/zoom") return;
      if ([-1, 0, 1].includes(data.step)) key(data.step);
      else if (Number.isFinite(data.delta) && Number.isFinite(data.x) && Number.isFinite(data.y)) {
        const rect = frame.getBoundingClientRect(), by = rect.width / frame.offsetWidth || 1;
        spin(data.delta, inside(rect.left + data.x * by, rect.top + data.y * by));
      }
    };
    window.addEventListener("wheel", onWheel, { passive: false, capture: true });
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("message", onMessage);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("wheel", onWheel, { capture: true });
      window.removeEventListener("keydown", onKey, true);
      window.removeEventListener("message", onMessage);
    };
  }, [zoom, enabled, frameRef]);

  const follows = !width && page === stage;
  return <div className="canvas-stage" ref={box} data-sized={width || undefined} data-fit={choice === "fit" || undefined}
    data-zoomed={scale !== 1 || undefined}>
    <div className="canvas-sheet-space" style={{ width: follows && scale === 1 ? undefined : page * scale || undefined, "--canvas-zoom": scale }}>
      <div className="canvas-sheet" style={{ width: follows && scale === 1 ? undefined : page || undefined,
        transform: scale === 1 ? undefined : `scale(${scale})` }}>{children}</div>
      {floating}
    </div>
  </div>;
}
