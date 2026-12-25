import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { request } from "../api.js";
import { compactRef } from "./canvasOperations.jsx";
import { previewNavigationUrl } from "../pages/projectLivePreview.js";

const pathOf = (route) => {
  const path = String(route || "/").split(/[?#]/)[0].replace(/\/index\.html$/, "/").replace(/\.html$/, "");
  return path.length > 1 ? path.replace(/\/+$/, "") : "/";
};

/** A page of the site, live and small. It never takes the pointer or the focus. */
function Sheet({ url, path, revision, title }) {
  return <span className="site-sheet"><iframe key={revision} src={previewNavigationUrl(url, path)} title={title} tabIndex={-1} aria-hidden="true" inert="" referrerPolicy="origin" /></span>;
}

/**
 * What the site puts on the canvas: the names of the linked pieces on their outlines, and the chain link of an element,
 * which opens its link with a press and, dragged out of the page, brings up the pages to let go over one.
 */
export default function CanvasSite({ projectId, revision, visibleRevision, url, page, es, notify, frameRef, frameKey, send, showCopies, onRevision, onOpen }) {
  const [site, setSite] = useState(null);
  const [pull, setPull] = useState(null);
  const strip = useRef(null);
  const latest = useRef(null);
  latest.current = { es, notify, onRevision, onOpen };
  const at = `/design/api/app-projects/${encodeURIComponent(projectId)}/site`;

  useEffect(() => {
    let live = true;
    request("GET", at).then((data) => { if (live) setSite(data); }, () => {});
    return () => { live = false; };
  }, [at, revision]);
  useEffect(() => {
    if (!site) return;
    const pieces = Object.fromEntries(site.pieces.map((piece) => [piece.key, {
      name: piece.name, copies: piece.copies.length + (piece.records || 0), pages: new Set(piece.copies.map((copy) => copy.page)).size }]));
    send({ type: "inspect/site", pieces, show: showCopies, fingers: false });
  }, [site, frameKey, page, visibleRevision, showCopies]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const change = async (kind, body) => {
      try {
        const made = await request("POST", `${at}/${kind}`, { body: { targets: [], ...body, lang: latest.current.es ? "es" : "en" } });
        latest.current.onRevision();
        return made;
      } catch (error) { latest.current.notify(error.message); return null; }
    };
    const receive = async (event) => {
      const frame = frameRef.current, data = event.data;
      if (!frame || event.source !== frame.contentWindow || data?.hoardDock !== 1) return;
      if (data.type === "dock/link-open") { latest.current.onOpen(); return; }
      if (data.type !== "dock/link-drag") return;
      const box = frame.getBoundingClientRect(), scale = box.width / frame.offsetWidth || 1;
      const point = Number.isFinite(data.x) ? { x: box.left + data.x * scale, y: box.top + data.y * scale } : null;
      const over = point && [...(strip.current?.querySelectorAll("[data-page]") || [])].find((node) => {
        const r = node.getBoundingClientRect();
        return point.x >= r.left && point.x <= r.right && point.y >= r.top && point.y <= r.bottom;
      })?.dataset.page;
      if (data.phase === "start") setPull({ from: point, at: point, over: null });
      else if (data.phase === "move") {
        setPull((held) => held && { ...held, at: point, over: over ?? null });
        const r = strip.current?.getBoundingClientRect();
        if (r && point.y > r.top && (point.x < r.left + 48 || point.x > r.right - 48)) strip.current.scrollBy({ left: point.x < r.left + 48 ? -14 : 14 });
      } else {
        setPull(null);
        if (data.phase !== "end" || over === undefined || over === null) return;
        const targets = [compactRef(data.target)];
        const to = over || (await change("pages", { action: "add", title: String(data.label || "").slice(0, 60) || (latest.current.es ? "Página nueva" : "New page") }))?.open;
        if (to) await change("link", { to, targets });
      }
    };
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, [at, frameRef]);

  if (!pull || !site) return null;
  const pages = site.pages.filter((item) => !item.collection);
  const records = site.collections.flatMap((collection) => site.pages.filter((item) => item.collection === collection.key).slice(0, 1));
  const { from, at: end } = pull, bend = Math.max(30, Math.abs(end.y - from.y) * .45);
  return createPortal(<div className="site-pull" aria-hidden="true">
    <svg><path d={`M${from.x} ${from.y}C${from.x} ${from.y + bend} ${end.x} ${end.y - bend} ${end.x} ${end.y}`} /><circle cx={from.x} cy={from.y} r="4" /><circle cx={end.x} cy={end.y} r="4" /></svg>
    <div className="site-strip" ref={strip}>
      {[...pages, ...records].map((item) => <div key={item.path} data-page={item.path} data-over={pull.over === item.path || undefined} data-here={item.path === pathOf(page) || undefined}>
        <Sheet url={url} path={item.path} revision={visibleRevision} title={item.title} /><span>{item.title}</span></div>)}
      <div data-page="" data-over={pull.over === "" || undefined}><span className="site-sheet site-sheet-new">+</span><span>{es ? "Página nueva" : "New page"}</span></div>
    </div>
  </div>, document.body);
}
