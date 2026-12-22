import { useCallback, useEffect, useRef, useState } from "react";
import { compactRef } from "../canvas/canvasOperations.jsx";
import { previewNavigationUrl } from "../pages/projectLivePreview.js";
import { siteApi } from "./api.js";

/** The address of a page as the site knows it: without query, section, index.html or final slash. */
export function pathOf(route) {
  const path = String(route || "/").split(/[?#]/)[0].replace(/\/index\.html$/, "/").replace(/\.html$/, "");
  return path.length > 1 ? path.replace(/\/+$/, "") : "/";
}

/**
 * The site of the open project: what it has, how to change it and which page is on screen. A change that ends on another
 * page opens it once the preview serves the new revision.
 */
export function useSite({ projectId, revision, visibleRevision, frameRef, frameKey, url, page, desk, selection, send, lang, notify, onRevision }) {
  const [site, setSite] = useState(null);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState("page");
  const latest = useRef(null);
  latest.current = { projectId, selection, send, lang, notify, onRevision, url, visibleRevision };
  const waiting = useRef(null);
  const queue = useRef(Promise.resolve());

  useEffect(() => { setSite(null); setView("page"); waiting.current = null; }, [projectId]);
  useEffect(() => {
    if (!projectId || !revision) return undefined;
    let current = true;
    siteApi.read(projectId).then((data) => { if (current) setSite(data); }, () => { if (current) setSite((held) => held || null); });
    return () => { current = false; };
  }, [projectId, revision]);

  const go = useCallback((path) => {
    const frame = frameRef.current;
    if (frame && latest.current.url) frame.src = previewNavigationUrl(latest.current.url, path);
  }, [frameRef]);
  const open = useCallback((path) => { setView("page"); if (pathOf(path) !== pathOf(latest.current.page)) go(path); }, [go]);
  latest.current.page = page;

  useEffect(() => {
    const next = waiting.current;
    if (!next || next.revision !== visibleRevision) return;
    waiting.current = null;
    if (next.open && pathOf(next.open) !== pathOf(latest.current.page)) go(next.open);
    else if (next.targets) latest.current.send({ type: "inspect/recall", revision: visibleRevision, selectors: next.targets });
  }, [visibleRevision, go]);

  // The page writes the names of the linked pieces on their outlines.
  const [showCopies, setShowCopies] = useState(false);
  useEffect(() => {
    if (!site) return;
    const pieces = Object.fromEntries(site.pieces.map((piece) => [piece.key, {
      name: piece.name, copies: piece.copies.length + (piece.records || 0), pages: new Set(piece.copies.map((copy) => copy.page)).size }]));
    send({ type: "inspect/site", pieces, show: showCopies, fingers: Boolean(desk) });
  }, [site, frameKey, page, visibleRevision, showCopies, desk]);

  /** kind: pages, link, pieces or content. `targets: "selection"` sends the selected elements. Resolves to null when it fails. */
  const change = useCallback((kind, body, { stay = false } = {}) => {
    const id = latest.current.projectId;
    const refs = body.targets === "selection" ? latest.current.selection.filter((item) => !item.expired).map(compactRef)
      : (body.targets || []).map((item) => typeof item === "string" ? item : { ...compactRef(item) });
    const task = async () => {
      setBusy(true);
      try {
        const result = await siteApi.change(id, kind, { ...body, targets: refs, lang: latest.current.lang });
        if (latest.current.projectId !== id) return null;
        const next = stay ? null : result.open;
        if (result.changed && (next || result.targets)) {
          waiting.current = { revision: result.revision, open: next, targets: result.targets };
          if (result.revision === latest.current.visibleRevision && next) { waiting.current = null; go(next); }
        }
        latest.current.onRevision();
        return result;
      } catch (error) {
        if (latest.current.projectId === id) latest.current.notify(error.message);
        return null;
      } finally {
        setBusy(false);
      }
    };
    queue.current = queue.current.then(task, task);
    return queue.current;
  }, [go]);

  const here = pathOf(page);
  const current = site?.pages.find((item) => item.path === here) || null;
  return { site, busy, change, go, open, here, current, view, setView, showCopies, setShowCopies };
}
