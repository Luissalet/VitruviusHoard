import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { findingCount } from "./CanvasContrast.jsx";
import { headingChange } from "./CanvasType.jsx";

export function changeLabel(data, es) {
  const format = number => number.toLocaleString(es ? "es-ES" : "en-GB", { maximumFractionDigits: 2 });
  const height = data.size_b[1] - data.size_a[1];
  const growth = height ? (es ? " · alto " : " · height ") + (height > 0 ? "+" : "") + height + " px" : "";
  if (data.exact_match) return es ? "Píxeles idénticos" : "Identical pixels";
  if (!data.changed_pixels) {
    return format(data.raw_changed_pixels) + (es ? " px bajo el umbral · máx. " : " px below threshold · max ") +
      data.max_channel_delta + "/255";
  }
  const share = data.diff_pct < 0.01 ? "<" + format(0.01) : format(data.diff_pct);
  return share + "% · " + format(data.changed_pixels) + (es ? " px con cambios" : " changed px") + growth;
}

function frameStyle(region, data) {
  const [x0, y0, x1, y1] = region.bbox;
  return { left: 100 * x0 / data.width + "%", top: 100 * y0 / data.height + "%",
    width: 100 * (x1 - x0) / data.width + "%", height: 100 * (y1 - y0) / data.height + "%" };
}

function RegionDetail({ data, region, sources, labels }) {
  // Use one viewBox for both crops. A removed row stays empty on the latest side.
  const [x0, y0, x1, y1] = region.bbox;
  const w = Math.max(84, x1 - x0 + 32, (y1 - y0 + 16) * 3);
  if (w > 320) return null;
  const h = w / 3;
  const x = Math.max(0, Math.min(data.width - w, (x0 + x1 - w) / 2));
  const y = Math.max(0, Math.min(data.height - h, (y0 + y1 - h) / 2));
  return <div className="size-detail">
    {[data.size_a, data.size_b].map(([width, height], i) => <figure key={i}>
      <figcaption>{labels[i]}</figcaption>
      <svg viewBox={[x, y, w, h].join(" ")} aria-label={labels[i]} role="img">
        <image href={sources[i]} width={width} height={height} />
      </svg>
    </figure>)}
  </div>;
}

export function Comparison({ before, report, width, es }) {
  // The caller keys this component by the capture and viewport so late responses cannot
  // put an old mask on a new screenshot.
  const ref = useRef(null);
  const scroll = useRef(null);
  const pair = useRef(null);
  const [cut, setCut] = useState(50);
  const [zoom, setZoom] = useState(false);
  const repeat = report.repeatability?.checks.find(row => row.viewport_width === width);
  const [data, setData] = useState(repeat || null);
  const [active, setActive] = useState(null);
  const [error, setError] = useState(false);
  const region = data?.regions?.[active];
  const highlight = Boolean(region);

  function jump() {
    const view = scroll.current;
    const frame = pair.current;
    if (!region || !view || !frame) return;
    const [x0, y0, x1, y1] = region.bbox;
    const center = (a, b, scale, viewport) =>
      Math.min((a + b) * scale / 2 - viewport / 2, a * scale - 18);
    view.scrollTo(center(x0, x1, frame.clientWidth / data.width, view.clientWidth),
      center(y0, y1, frame.clientHeight / data.height, view.clientHeight));
  }

  useEffect(() => {
    if (!highlight) return;
    const resize = new ResizeObserver(jump);
    resize.observe(pair.current);
    resize.observe(scroll.current);
    return () => resize.disconnect();
  }, [region, zoom]);

  const previous = before?.layout?.find(item => item.width === width);
  const latest = report.layout.find(item => item.width === width);
  if (repeat ? repeat.error : !previous?.issues || !latest?.issues) return null;
  const left = repeat ? (es ? "Carga 1" : "Load 1") : (es ? "Anterior" : "Previous");
  const right = repeat ? (es ? "Carga 2" : "Load 2") : (es ? "Última" : "Latest");
  const title = es ? "Comparar capturas" : "Compare screenshots";
  const findings = repeat ? left + " / " + right :
    findingCount(previous) + " → " + findingCount(latest) + (es ? " avisos" : " findings");
  const change = !repeat && headingChange(previous, latest, es);
  const summary = change && !findingCount(previous) && !findingCount(latest) ? change : findings;
  const source = capture => api.renderFileUrl(capture.id, width + ".png");
  const count = data?.regions.length;
  const threshold = data && (es ? "Se marca una diferencia de al menos " : "Marks differences of at least ") +
    data.threshold + (es ? "/255 en un canal RGB y los píxeles sin pareja." : "/255 in any RGB channel and unpaired pixels.");
  const open = async () => {
    ref.current.showModal();
    scroll.current.scrollTo(0, 0);
    if (data) return;
    setError(false);
    try {
      const result = await api.renderCompare({ render_a: before.id, render_b: report.id, width });
      if (result.error || result.viewport_width !== width || !result.regions) throw new Error();
      setData(result);
    } catch { setError(true); }
  };
  return <>
    <button type="button" className="btn btn-sm" aria-haspopup="dialog" onClick={open}>
      {change && summary === change ? <>{title}<span>{summary}</span></> : title + " · " + summary}
    </button>
    <dialog className="size-compare" ref={ref} aria-label={title} style={{"--capture-width": width + "px"}}
      onClose={() => {setCut(50); setZoom(false); setActive(null);}}>
      <div className="size-controls">
        <strong>{width} px · {summary}{change && summary !== change && ' · ' + change}</strong>
        <button type="button" className="btn btn-sm" aria-pressed={zoom} onClick={() => setZoom(!zoom)}>
          {zoom ? (es ? "Encajar" : "Fit") : "100%"}
        </button>
        <button type="button" className="btn btn-sm" onClick={() => ref.current.close()}>{es ? "Cerrar" : "Close"}</button>
      </div>
      <div className="size-changes">
        <div role="status" title={threshold || undefined}>
          {error ? (es ? "No se pudieron comparar los píxeles." : "Pixel comparison unavailable.") :
            data ? changeLabel(data, es) : (es ? "Comparando píxeles…" : "Comparing pixels…")}
          {data?.partial && <strong>{es ? " · Captura parcial" : " · Partial capture"}</strong>}
        </div>
        {count > 0 && !error && <button type="button" className="btn btn-sm" aria-pressed={highlight}
          onClick={() => setActive(highlight ? null : 0)}>
          {es ? "Destacar cambios" : "Highlight changes"}
        </button>}
      </div>
      {highlight ? <div className="size-controls size-regions">
        <button type="button" disabled={count < 2} aria-label={es ? "Zona anterior" : "Previous region"}
          onClick={() => setActive((active + count - 1) % count)}>←</button>
        <button type="button" aria-live="polite" onClick={jump}>
          {es ? "Zona " : "Region "}{active + 1}/{count} · {region.pixels.toLocaleString(es ? "es-ES" : "en-GB")} px
        </button>
        <button type="button" disabled={count < 2} aria-label={es ? "Zona siguiente" : "Next region"}
          onClick={() => setActive((active + 1) % count)}>→</button>
      </div> : <div className="size-controls">
        <button type="button" onClick={() => setCut(100)}>{left}</button>
        <input type="range" min="0" max="100" value={cut} aria-label={es ? "División entre capturas" : "Screenshot divider"}
          aria-valuetext={left + " " + cut + "% · " + right + " " + (100 - cut) + "%"}
          onChange={event => setCut(Number(event.target.value))} />
        <button type="button" onClick={() => setCut(0)}>{right}</button>
      </div>}
      {highlight && <RegionDetail data={data} region={region}
        sources={[source(before), source(report)]} labels={[left, right]} />}
      <div className="size-comparison-scroll" ref={scroll}>
        <div className="size-comparison-pair" data-highlight={highlight || undefined} ref={pair}
          style={{width, maxWidth: zoom ? "none" : "100%", "--split": cut + "%"}}>
          <img alt={left} src={source(before)} loading="lazy" />
          <img alt={right} src={source(report)} loading="lazy" />
          {highlight && <>
            <img className="size-mask" alt={threshold} src={api.renderFileUrl(report.id, data.mask_file)}
              onError={() => { setActive(null); setError(true); setData(null); }} />
            <span className="size-region" style={frameStyle(region, data)} />
          </>}
        </div>
      </div>
    </dialog>
  </>;
}
