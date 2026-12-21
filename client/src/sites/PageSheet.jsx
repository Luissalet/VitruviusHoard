import React, { useEffect, useRef, useState } from "react";
import { previewNavigationUrl } from "../pages/projectLivePreview.js";

export const SHEET_WIDTH = 1280;

/**
 * A page of the site, live and small. It loads when it comes into view and again when the saved source changes; it never
 * takes the pointer or the focus, so it reads as a picture of the page.
 */
export default function PageSheet({ url, path, revision, title, ratio = 1.15 }) {
  const box = useRef(null);
  const [width, setWidth] = useState(0);
  const [near, setNear] = useState(false);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const measure = () => setWidth(box.current?.clientWidth || 0);
    measure();
    const sizes = new ResizeObserver(measure);
    sizes.observe(box.current);
    const seen = new IntersectionObserver((entries) => { if (entries.some((entry) => entry.isIntersecting)) setNear(true); }, { rootMargin: "400px" });
    seen.observe(box.current);
    return () => { sizes.disconnect(); seen.disconnect(); };
  }, []);
  const scale = width / SHEET_WIDTH;
  return <span className="site-sheet" ref={box} style={{ aspectRatio: `1 / ${ratio}` }} data-ready={ready || undefined}>
    {near && url && width > 0 && <iframe key={revision} src={previewNavigationUrl(url, path)} title={title} tabIndex={-1} aria-hidden="true" inert="" referrerPolicy="origin"
      onLoad={() => setReady(true)} style={{ width: SHEET_WIDTH, height: SHEET_WIDTH * ratio, transform: `scale(${scale})` }}/>}
  </span>;
}
