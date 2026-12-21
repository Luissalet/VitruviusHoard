import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import PageSheet from "./PageSheet.jsx";

/**
 * Linking by hand: while the person drags the link handle of an element out of the page, the other pages come up at the
 * bottom of the desk. Letting go over one makes the element lead there.
 */
export default function LinkThread({ state, frameRef, es, url, visibleRevision, onOpen }) {
  const { site, here, change } = state;
  const [pull, setPull] = useState(null);
  const latest = useRef(null);
  latest.current = { site, change, onOpen };
  const strip = useRef(null);
  const tr = (spanish, english) => es ? spanish : english;

  useEffect(() => {
    const receive = (event) => {
      const frame = frameRef.current, data = event.data;
      if (!frame || event.source !== frame.contentWindow || data?.hoardDock !== 1) return;
      if (data.type === "dock/link-open") { latest.current.onOpen(); return; }
      if (data.type !== "dock/link-drag") return;
      const rect = frame.getBoundingClientRect(), scale = rect.width / frame.offsetWidth || 1;
      const point = Number.isFinite(data.x) ? { x: rect.left + data.x * scale, y: rect.top + data.y * scale } : null;
      const over = point && [...(strip.current?.querySelectorAll("[data-page]") || [])].find((node) => {
        const box = node.getBoundingClientRect();
        return point.x >= box.left && point.x <= box.right && point.y >= box.top && point.y <= box.bottom;
      })?.dataset.page;
      if (data.phase === "start") setPull({ from: point, at: point, label: data.label, target: data.target, over: null });
      else if (data.phase === "move") {
        setPull((held) => held && { ...held, at: point, over: over ?? null });
        const box = strip.current?.getBoundingClientRect();
        if (box && point.y > box.top && (point.x < box.left + 48 || point.x > box.right - 48)) strip.current.scrollBy({ left: point.x < box.left + 48 ? -14 : 14 });
      } else {
        setPull(null);
        if (data.phase !== "end" || over === undefined) return;
        const { change: run } = latest.current;
        if (over) void run("link", { to: over, targets: [data.target] }, { stay: true });
        else void run("pages", { action: "add", title: String(data.label || "").slice(0, 60) || tr("Página nueva", "New page") }, { stay: true })
          .then((made) => made?.open && run("link", { to: made.open, targets: [{ ...data.target, revision: data.target.revision }] }, { stay: true }));
      }
    };
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, [frameRef, es]);

  if (!pull || !site) return null;
  const pages = site.pages.filter((page) => !page.collection);
  const records = site.collections.flatMap((collection) => site.pages.filter((page) => page.collection === collection.key).slice(0, 1));
  const { from, at } = pull;
  const bend = Math.max(30, Math.abs(at.y - from.y) * .45);
  return createPortal(<div className="site-pull" aria-hidden="true">
    <svg><path d={`M${from.x} ${from.y}C${from.x} ${from.y + bend} ${at.x} ${at.y - bend} ${at.x} ${at.y}`}/><circle cx={from.x} cy={from.y} r="4"/><circle cx={at.x} cy={at.y} r="4"/></svg>
    <div className="site-strip" ref={strip}>
      {[...pages, ...records].map((page) => <div key={page.path} data-page={page.path} data-over={pull.over === page.path || undefined} data-here={page.path === here || undefined}>
        <PageSheet url={url} path={page.path} revision={visibleRevision} title={page.title} ratio={.72}/><span>{page.title}</span></div>)}
      <div data-page="" data-over={pull.over === "" || undefined} className="site-strip-new"><b>+</b><span>{tr("Página nueva", "New page")}</span></div>
    </div>
  </div>, document.body);
}
