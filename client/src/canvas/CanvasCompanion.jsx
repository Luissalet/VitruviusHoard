import React, { useEffect, useRef, useState } from "react";
import { Icon } from "../components/ui.jsx";
import { frameRequest, previewNavigationUrl } from "../pages/projectLivePreview.js";

export const COMPANION_WIDTH = 390;
const LOAD_TIMEOUT = 12000;

const originOf = (frame) => new URL(frame.src, window.location.href).origin;
const post = (frame, message) => {
  // A new iframe still holds the host's blank document until its page commits.
  if (!frame?.contentWindow || frame.contentDocument?.URL === "about:blank") return;
  frame.contentWindow.postMessage({ hoardDock: 1, ...message }, originOf(frame));
};

/**
 * The same page at phone width, beside the canvas. It only mirrors: it never greets the page as a Dock host, so the
 * agent's tools keep a single preview, and the inspector inside it runs as a mirror (no handles, no own selection).
 * A pick here selects the same element in the main preview.
 */
export default function CanvasCompanion({ es, url, revision, change, page, mainRef, mainKey, picking, selection, onPick, onZoom, onClose }) {
  const [frames, setFrames] = useState([]);
  const [scale, setScale] = useState(1);
  const box = useRef(null);
  const elements = useRef(new Map());
  const shown = useRef(null); // the frame on screen: {key, revision, page}
  const sequence = useRef(0);
  const state = useRef(null);
  state.current = { picking, onPick, onZoom, scale,
    selectors: picking ? selection.filter((item) => !item.expired && item.selector).map((item) => item.selector).slice(0, 24) : [] };
  const current = () => elements.current.get(shown.current?.key);
  const here = url && (page || previewNavigationUrl(url).slice(new URL(previewNavigationUrl(url)).origin.length));
  const configure = (frame) => post(frame, { type: "inspect/mirror", pick: state.current.picking, zoom: state.current.scale,
    selectors: state.current.selectors });

  useEffect(() => {
    const measure = () => setScale(Math.min(1, box.current.clientWidth / COMPANION_WIDTH) || 1);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  // Follow the main preview: patch the open page when the change allows it, or load the next one behind it.
  useEffect(() => {
    if (!url) return undefined;
    const controller = new AbortController();
    const { signal } = controller;
    const follow = async () => {
      const held = shown.current;
      const frame = current();
      const samePage = held?.page === here;
      if (held && samePage && held.revision === revision) return;
      const was = frame && await frameRequest(frame, frame.src, "canvas/state", {}, signal);
      if (signal.aborted) return;
      if (was && samePage && change && change.mode !== "full" && change.change.revision === revision &&
          change.change.previous_revision === held.revision) {
        const patch = await frameRequest(frame, frame.src, "canvas/refresh", { mode: change.mode, change: change.change }, signal, 5000);
        if (signal.aborted) return;
        if (patch?.applied) {
          shown.current = { ...held, revision };
          post(frame, { type: "canvas/changed", ...change.change, ...patch.targets });
          return;
        }
      }
      const key = ++sequence.current;
      const loaded = new Promise((resolve) => {
        signal.addEventListener("abort", () => resolve(false), { once: true });
        setTimeout(() => resolve(false), LOAD_TIMEOUT);
        setFrames((list) => [...list.filter((item) => item.key === held?.key),
          { key, src: previewNavigationUrl(url, (samePage && was?.route) || here), onLoad: () => resolve(true) }]);
      });
      const ready = await loaded;
      if (signal.aborted) return;
      const next = elements.current.get(key);
      if (ready && samePage && was?.scroll) await frameRequest(next, next.src, "canvas/restore", { scroll: was.scroll }, signal);
      if (signal.aborted) return;
      shown.current = { key, revision, page: here };
      setFrames((list) => list.filter((item) => item.key === key).map((item) => ({ ...item, visible: true })));
      configure(next);
    };
    void follow();
    return () => controller.abort();
  }, [url, revision, here]);

  useEffect(() => {
    const frame = current();
    if (frame) configure(frame);
  }, [picking, scale, state.current.selectors.join("\n")]);

  // Scroll both views in proportion, whichever the person moves, and hand a pick to the main preview.
  useEffect(() => {
    const listen = () => post(mainRef.current, { type: "inspect/scroll-sync", on: true });
    const receive = ({ source, origin, data }) => {
      if (data?.hoardDock !== 1) return;
      const main = mainRef.current, mirror = current();
      const from = [main, mirror].find((frame) => frame && frame.contentWindow === source && originOf(frame) === origin);
      if (!from) {
        const loading = [...elements.current.values()].find((frame) => frame.contentWindow === source && originOf(frame) === origin);
        if (loading && data.type === "dock/inspector-ready") configure(loading);
        return;
      }
      if (data.type === "dock/inspector-ready") { if (from === main) listen(); else configure(from); }
      if (data.type === "dock/scroll" && Number.isFinite(data.ratio)) {
        post(from === main ? mirror : main, { type: "inspect/scroll-to", ratio: data.ratio });
      }
      if (data.type === "dock/mirror-pick" && from === mirror && typeof data.selector === "string") state.current.onPick(data);
      if (data.type === "dock/zoom" && from === mirror && [-1, 0, 1].includes(data.step)) state.current.onZoom(data.step);
    };
    window.addEventListener("message", receive);
    listen();
    return () => {
      window.removeEventListener("message", receive);
      post(mainRef.current, { type: "inspect/scroll-sync", on: false });
    };
  }, [mainRef, mainKey]);

  return <section className="canvas-companion" aria-label={es ? "Vista móvil" : "Phone view"}>
    <header>
      <span>{es ? "Móvil" : "Phone"} · {COMPANION_WIDTH} px</span>
      <button type="button" aria-label={es ? "Cerrar la vista móvil" : "Close phone view"} title={es ? "Cerrar" : "Close"} onClick={onClose}>
        <Icon size={15} d="M6 6l12 12M18 6L6 18"/>
      </button>
    </header>
    <div className="canvas-companion-view" ref={box}>
      {frames.map(({ key, src, onLoad, visible }) => <iframe key={key} src={src} onLoad={onLoad} referrerPolicy="origin"
        ref={(node) => { if (node) elements.current.set(key, node); else elements.current.delete(key); }}
        title={es ? "Vista previa a 390 píxeles" : "Preview at 390 pixels"} tabIndex={visible ? undefined : -1}
        data-companion="" aria-hidden={visible ? undefined : true}
        style={{ width: COMPANION_WIDTH, height: `calc(100% / ${scale})`, transform: scale === 1 ? undefined : `scale(${scale})`,
          ...(visible ? {} : { opacity: 0, pointerEvents: "none" }) }}/>)}
    </div>
  </section>;
}
