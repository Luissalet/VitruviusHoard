import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { Icon } from "../components/ui.jsx";
import { ContrastChoice, ContrastFindings, findingCount } from "./CanvasContrast.jsx";
import { Comparison, changeLabel } from "./CaptureComparison.jsx";
import { BalanceEditor, HeadingList, TypeEditor } from "./CanvasType.jsx";
import "./responsive.css";

const WIDTHS = [320, 390, 768, 1440];
const PRESETS = {
  fit: ["Ajustar ancho", "Fit width"],
  wrap: ["Partir texto", "Wrap text"],
  grow: ["Altura automática", "Auto height"],
  stack: ["Apilar", "Stack"],
  flow: ["Varias filas", "Wrap row"],
};

export function CanvasWidth({ es, width, setWidth, open }) {
  return <div className="canvas-width">
    <select aria-label={es ? "Ancho de la vista previa" : "Preview width"} value={width}
      title={es ? "Ancho de la página. «Automático» sigue al espacio libre." : "Page width. Auto width follows the free space."}
      onChange={event => setWidth(Number(event.target.value))}>
      <option value="0">{es ? "Automático" : "Auto width"}</option>
      {[320, 390, 480, 768, 1024, 1440].map(w => <option key={w} value={w}>{w} px</option>)}
    </select>
    <button type="button" aria-controls="canvas-pane-responsive" onClick={open} title={es ? "Revisar tamaños" : "Check sizes"}>
      <Icon size={16} d="M3 5h12v9H3zM17 9h4v10h-4zM6 18h7"/><span className="canvas-label">{es ? "Revisar tamaños" : "Check sizes"}</span>
    </button>
  </div>;
}

function Issue({ issue, es, locate, stale }) {
  const title = issue.kind === "script" ? (es ? "Error de JavaScript" : "JavaScript error")
    : issue.kind === "overflow" ? (es ? "Sobresale" : "Overflow") + " · " + issue.px + " px"
    : issue.kind === "clip" ? (es ? "Texto cortado" : "Clipped text") + (issue.px > 0 ? " · " + issue.px + " px" : "")
    : (es ? "Textos superpuestos" : "Overlapping text") + " · " + issue.share + "%";
  return <li>
    <strong>{title}</strong>
    {[issue, issue.other, issue.container].filter(Boolean).map((part, i) => {
      const prefix = part === issue.container ? (es ? "contenedor " : "container ") : "";
      const label = prefix + part.element + (part.text ? " · " + part.text : "");
      return part.target ? <button type="button" key={i} disabled={stale} onClick={() => locate(part.target)}>
        {es ? "Localizar" : "Locate"} {label}
      </button> : <span key={i}>{label}</span>;
    })}
  </li>;
}

function Shot({ report, width, label, es }) {
  const file = report?.files?.find(item => item.width === width);
  if (!file) return null;
  const src = api.renderFileUrl(report.id, width + ".png");
  return <a className="size-shot" href={src} target="_blank" rel="noreferrer">
    <img alt={label + " · " + width + " px"} src={src} loading="lazy" />
    {label} ↗ {file.truncated && (es ? "(parcial)" : "(partial)")}
  </a>;
}

function StabilityMark({ check, es }) {
  const [icon, spanish, english] = {
    identical: ["=", "Píxeles idénticos", "Identical pixels"],
    below_threshold: ["≈", "Diferencia bajo el umbral", "Below threshold"],
    changed: ["≠", "Cambios detectados", "Changes detected"],
    partial: ["?", "Captura parcial", "Partial capture"],
    unavailable: ["?", "Comparación no disponible", "Comparison unavailable"],
  }[check.state];
  const label = es ? spanish : english;
  return <small data-state={check.state} title={label}>
    <span aria-hidden="true">{icon}</span><span className="sr-only">{label}</span>
  </small>;
}

function Repeatability({ result, active, es }) {
  const count = result.checks.filter(row => row.state === "identical").length;
  const check = result.checks.find(row => row.viewport_width === active);
  const title = es ? "Capturas idénticas" : "Identical captures";
  return <div className="size-repeat" role="status">
    <strong>{title} · {count}/{result.checks.length}</strong>
    <div>{active} px · {check?.error || !check ?
      (es ? "Comparación no disponible" : "Comparison unavailable") : changeLabel(check, es)}
      {check?.partial && (es ? " · Captura parcial" : " · Partial capture")}
    </div>
    <small>{es ? "Dos cargas con renderizado por software." : "Two loads with software rendering."}</small>
  </div>;
}

function Audit({ project, revision, es, width, setWidth, locate, report, setReport }) {
  const [before, setBefore] = useState(null);
  const [chosen, setChosen] = useState(390);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const stale = report && (report.app_project.revision !== revision || revision !== project.revision);
  const active = WIDTHS.includes(width) ? width : chosen;
  const row = report?.layout.find(item => item.width === active);
  const double = report?.repeatability;
  const check = async repeat => {
    setBusy(repeat ? "repeat" : "single");
    setError("");
    try {
      const result = await api.appProjectRender(project.id, { revision, widths: WIDTHS, isolated: true, repeat });
      if (result.error) throw new Error(result.hint || result.error);
      if (result.app_project?.revision !== revision || result.app_project?.id !== project.id ||
          !WIDTHS.every(w => result.layout?.some(item => item.width === w)) ||
          (repeat && (!result.repeatability?.first?.id ||
            !WIDTHS.every(w => result.repeatability.checks?.some(item => item.viewport_width === w))))) {
        throw new Error(es ? "La revisión no está completa." : "The check is incomplete.");
      }
      setBefore(result.repeatability?.first || report);
      setReport(result);
      if (!report) {
        const first = result.layout.find(findingCount);
        if (first) setChosen(first.width);
      }
    } catch (reason) {
      setError(reason.message);
    } finally { setBusy(false); }
  };
  return <section className="canvas-inspector-section size-audit">
    <h3 className="canvas-inspector-heading">{es ? "Portada guardada" : "Saved home page"}</h3>
    <p className="canvas-empty">{es ? "Mide títulos, desbordamientos, recortes, textos superpuestos y contraste bajo." :
      "Check headings, overflow, clipping, overlapping text and low contrast."}</p>
    <button className="btn btn-sm" type="button" disabled={!!busy || revision !== project.revision} onClick={() => check(false)}>
      {busy === "single" ? (es ? "Midiendo…" : "Measuring…") : report ? (es ? "Volver a medir" : "Check again")
        : (es ? "Medir 4 anchos" : "Check 4 widths")}
    </button>
    <button className="btn btn-sm" type="button" disabled={!!busy || revision !== project.revision}
      onClick={() => check(true)} aria-describedby="size-repeat-hint">
      {busy === "repeat" ? (es ? "Comparando cargas…" : "Comparing loads…")
        : (es ? "Comprobar estabilidad" : "Check repeatability")}
    </button>
    <p className="canvas-empty" id="size-repeat-hint">{es ?
      "Compara dos cargas independientes por ancho para detectar cambios sin editar." :
      "Compare two independent loads per width to spot changes without editing."}</p>
    {busy && <p className="canvas-empty" role="status">{es ? "Puedes seguir editando." : "You can keep editing."}</p>}
    {error && <p role="alert">{error}</p>}
    {report && <>
      {stale && <p className="size-stale" role="status">{es ? "La página cambió. Vuelve a medir para localizar las piezas." :
        "The page changed. Check again to locate elements."}</p>}
      <div className="size-widths" role="group" aria-label={es ? "Resultados por ancho" : "Results by width"}>
        {report.layout.map(item => <button type="button" key={item.width} aria-pressed={active === item.width}
          onClick={() => { setWidth(item.width); setChosen(item.width); }}>
          {item.width}
          <span>{item.error ? "?" : findingCount(item) || "✓"}</span>
          {double && <StabilityMark check={double.checks.find(check => check.viewport_width === item.width)} es={es} />}
        </button>)}
      </div>
      {double && <Repeatability result={double} active={active} es={es} />}
      <div className="size-shots">
        <Shot report={before} width={active} es={es} label={double ? (es ? "Carga 1" : "Load 1") : (es ? "Anterior" : "Previous")} />
        <Shot report={report} width={active} es={es} label={double ? (es ? "Carga 2" : "Load 2") : (es ? "Última" : "Latest")} />
      </div>
      <Comparison key={report.id + active} {...{report, before, width: active, es}} />
      <div role="status">
        {row.error ? (es ? "No se pudo medir" : "Measurement failed") :
          findingCount(row) ? (es ? "Avisos" : "Findings") + " · " + findingCount(row) :
          (es ? "Sin avisos detectados" : "No findings detected")} · {active} px
      </div>
      {row.issues?.length > 0 && <ul className="size-issues">
        {row.issues.map((issue, i) => <Issue key={i} issue={issue} es={es} stale={stale}
          locate={target => { setChosen(active); locate(target, row); }} />)}
      </ul>}
      <HeadingList headings={row.headings} es={es} stale={stale}
        locate={target => { setChosen(active); locate(target, row); }} />
      <ContrastFindings report={row.contrast} es={es} stale={stale}
        locate={target => { setChosen(active); locate(target, row); }} />
    </>}
  </section>;
}

function Adapt({ item, config, frameRef, es, width, setWidth, send, operate, limit, setLimit, contrast, samples }) {
  const [trial, setTrial] = useState("");
  const [saving, setSaving] = useState(false);
  const channel = useRef(send);
  channel.current = send;
  const uses = name => item.adapt?.includes(name + "-" + limit);
  const ink = contrast?.suggestion?.color;
  const coloring = trial === "contrast";
  const balancing = trial === "balance";
  const typing = trial === "type" || balancing;
  const gain = sample => sample.balance.ratio_pct - sample.ratio_pct;
  const best = samples.length && samples.every(x => x.balance)
    ? samples.reduce((a, b) => gain(b) > gain(a) ? b : a) : null;
  const Editor = balancing ? BalanceEditor : TypeEditor;
  useEffect(() => { if (balancing && !best) setTrial(""); }, [balancing, !!best]);
  useEffect(() => { if (coloring && !ink) setTrial(""); }, [coloring, ink]);
  useEffect(() => {
    if (!trial || typing || uses(trial) || (coloring && !ink)) return;
    channel.current({type: "inspect/style-preview", ...(coloring ? {styles: {color: ink}} :
      {styles: config.presets[trial], maxWidth: limit})});
    return () => channel.current({type: "inspect/style-preview", styles: {}, phase: "cancel"});
  }, [trial, limit, config, coloring, ink, typing]);
  const change = async () => {
    setSaving(true);
    try {
      const result = coloring
        ? await operate([{op: "style", styles: {color: ink}}], [item], null, contrast.target.revision)
        : await operate([{op: "responsive", value: trial, max_width: limit, enabled: !uses(trial)}], [item]);
      if (result) setTrial("");
    } finally { setSaving(false); }
  };
  const labels = item.adapt?.map(token => {
    const [name, value] = token.split("-");
    return PRESETS[name] && PRESETS[name][es ? 0 : 1] + " ≤ " + value;
  }).filter(Boolean);
  return <>
    <p className="size-target">{item.tag} · {item.text || item.selector}</p>
    {typing && (!balancing || best) ? <Editor {...{es, item, frameRef, samples, width, setWidth, send, operate, saving, setSaving}}
      cancel={() => setTrial("")}/> : /^(h[1-6]|p|blockquote|li|span|a|strong|label|button)$/.test(item.tag) && item.text &&
      <div className="size-presets">
        {best && <button className="btn btn-sm" type="button" disabled={saving} onClick={() => {
          if (!samples.some(x => x.width === width && gain(x) > 0)) setWidth(best.width);
          setTrial("balance");
        }}>{es ? "Equilibrar líneas" : "Balance lines"}</button>}
        <button className="btn btn-sm" type="button" disabled={saving} onClick={() => setTrial("type")}>
          {es ? "Tipografía fluida" : "Fluid type"}
        </button>
      </div>}
    {ink && <ContrastChoice item={contrast} es={es} trial={coloring} setTrial={setTrial} saving={saving} apply={change}/>}
    {!!labels?.length && <p className="canvas-empty">{labels.join(" · ")}</p>}
    <label className="size-limit">{es ? "Aplicar hasta" : "Apply up to"}
      <select className="field" disabled={saving} value={limit} onChange={event => {
        setTrial(""); setLimit(Number(event.target.value));
      }}>
        {config.limits.map(value => <option key={value} value={value}>{value} px</option>)}
      </select>
    </label>
    <div className="size-presets">
      {Object.entries(PRESETS).map(([name, text]) => <button className="btn btn-sm" type="button" key={name}
        aria-pressed={trial === name} disabled={saving} onClick={() => {
          if (!uses(name) && (!width || width > limit)) setWidth(limit === 480 ? 390 : limit);
          setTrial(trial === name ? "" : name);
        }}>{text[es ? 0 : 1]}{uses(name) && " ✓"}</button>)}
    </div>
    {trial && !coloring && !typing ? <>
      <p className="canvas-empty" role="status">{uses(trial) ? (es ? "Ajuste guardado" : "Saved setting") :
        width > limit || !width ? (es ? "Elige un ancho dentro del límite para probar." : "Choose a width in range to preview.") :
        (es ? "Vista previa sin guardar" : "Unsaved preview")}</p>
      <div className="size-presets">
        <button type="button" className="btn btn-sm" disabled={saving} onClick={change}>
          {uses(trial) ? (es ? "Quitar" : "Remove") : (es ? "Aplicar" : "Apply")} ≤ {limit} px
        </button>
        <button type="button" className="btn btn-sm" disabled={saving} onClick={() => setTrial("")}>
          {es ? "Cancelar" : "Cancel"}
        </button>
      </div>
    </> : !coloring && !typing && <p className="canvas-empty">{es ? "Elige un ajuste para probarlo. Los cambios se pueden deshacer." :
      "Choose a setting to try it. Changes can be undone."}</p>}
  </>;
}

export function CanvasResponsive({ project, frameRef, revision, active, es, selection, width, setWidth, send, operate, selecting, startSelecting }) {
  const [config, setConfig] = useState(null);
  const [failed, setFailed] = useState(false);
  const [limit, setLimit] = useState(480);
  const [report, setReport] = useState(null);
  const settings = useRef(null);
  const item = selection.length === 1 && selection[0];
  const editable = item && !item.expired && !item.vgen && item.vsrc && item.same_vsrc_count === 1 &&
    item.revision === revision && revision === project.revision;
  const fresh = editable && report?.app_project.id === project.id && report.app_project.revision === revision;
  const samples = fresh ? report.layout.flatMap(row => {
    const heading = row.headings?.find(h => h.target?.vsrc === item.vsrc && h.target.tag === item.tag);
    return heading ? [{ ...heading, width: row.width }] : [];
  }) : [];
  const contrast = fresh ? report.layout.find(row => row.width === width)?.contrast?.findings.find(
      entry => entry.suggestion && entry.target.vsrc === item.vsrc && entry.target.tag === item.tag)
    : null;
  useEffect(() => {
    if (active && !config && !failed) api.canvasBreakpoints(project.id).then(setConfig, () => setFailed(true));
  }, [active, project.id, config, failed]);
  useEffect(() => {
    if (active) {
      settings.current?.closest(".canvas-inspector")?.scrollTo(0, 0);
      settings.current?.closest(".canvas-rail-slot")?.scrollTo(0, 0);
    }
  }, [active]);
  const locate = (target, row) => {
    setWidth(row.width);
    setLimit(row.width <= 480 ? 480 : row.width <= 768 ? 768 : 1024);
    requestAnimationFrame(() => {
      send({ type: "inspect/layout-target", page: row.page, ...target });
      settings.current?.closest(".canvas-inspector")?.scrollTo(0, 0);
      settings.current?.closest(".canvas-rail-slot")?.scrollTo(0, 0);
    });
  };
  return <div className="canvas-responsive">
    <section className="canvas-inspector-section" ref={settings}>
      <h3 className="canvas-inspector-heading">{es ? "Adaptar pieza" : "Adapt element"}</h3>
      {!selecting ? <button type="button" className="btn btn-sm" onClick={startSelecting}>
        {es ? "Elegir en el lienzo" : "Pick on canvas"}
      </button> : !editable ? <p className="canvas-empty">
        {es ? "Selecciona una sola pieza de la plantilla, sin repeticiones." : "Select one non-repeating template element."}
      </p> : failed ? <button type="button" className="btn btn-sm" onClick={() => setFailed(false)}>
        {es ? "Reintentar" : "Retry"}
      </button> : active && config && <Adapt key={revision + item.vsrc + (report?.id || "")}
        {...{item, config, frameRef, es, width, setWidth, send, operate, limit, setLimit, contrast, samples}} />}
    </section>
    <Audit {...{project, revision, es, width, setWidth, locate, report, setReport}} />
  </div>;
}
