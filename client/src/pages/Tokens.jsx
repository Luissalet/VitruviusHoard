import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from "../copilot-hooks.js";
import { ConfirmButton } from "../components/ui.jsx";
import { bestTextColor, clock } from "../format.js";
import HouseSystem from "../components/HouseSystem.jsx";
import PresetPicker from "../components/PresetPicker.jsx";
import FigmaImport from "../components/FigmaImport.jsx";

const STYLE_OPTIONS = [["sharp", "Recto", "Sharp"], ["soft", "Suave", "Soft"], ["pill", "Píldora", "Pill"], ["flat", "Plano", "Flat"], ["hard-offset", "Sombra dura", "Hard offset"]];
const FORM_DEFAULTS = {
  name: "", base_color: "#1b2f9e", hue: 233, style: "", vibe: "", mode: "both", motion_intensity: 5,
  heading_font: "", body_font: "", mono_font: "", radius: "", density: "comfortable",
};
const RAMP_STEPS = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"];

function download(filename, content, type = "text/plain") {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

const FORMATS = [["css", "CSS"], ["tailwind", "Tailwind"], ["w3c", "W3C JSON"], ["json", "JSON"]];

function TokensResult({ ds, t, lang, notify, onDeleted }) {
  const es = lang === "es";
  const [dark, setDark] = useState(false);
  const [lintResult, setLintResult] = useState(null);
  const [busyLint, setBusyLint] = useState(false);
  const tokens = ds.tokens;

  const doPreviewLint = async () => {
    setBusyLint(true);
    try {
      const preview = await api.tokensPreview(ds.id, { dark });
      setLintResult(await api.lint({ render_id: preview.id }));
    } catch (e) { notify(e.message); } finally { setBusyLint(false); }
  };

  const exportFormat = async (format) => {
    try {
      if (format === "css" || format === "tailwind") {
        const text = await (await fetch(api.tokensExportUrl(ds.id, format))).text();
        download(`${ds.name}.css`, text, "text/css");
      } else {
        const res = await api.tokensExport(ds.id, format);
        download(`${ds.name}.${format}.json`, JSON.stringify(res.content, null, 2), "application/json");
      }
    } catch (e) { notify(e.message); }
  };

  if (!tokens) return null;
  const ramps = [["primary", tokens.color?.primary], ["neutral", tokens.color?.neutral], ...Object.entries(tokens.color?.semantic || {})];

  return <>
    <div className="column-main house-main">
      <div className="house-tools">
        <h2 className="section-title h-crece">{ds.name}</h2>
        <div className="h-seg" role="group" aria-label={es ? "Tema" : "Theme"}>
          <button type="button" aria-pressed={!dark} onClick={() => setDark(false)}>{es ? "Claro" : "Light"}</button>
          <button type="button" aria-pressed={dark} onClick={() => setDark(true)}>{es ? "Oscuro" : "Dark"}</button>
        </div>
        <button type="button" className="h-btn" onClick={doPreviewLint} disabled={busyLint}>{t("tokens_preview_lint")}</button>
      </div>
      {lintResult && <div className="h-aviso"><span className="h-crece">{t("critique_score")} {lintResult.score}: {lintResult.counts?.error || 0} {es ? "errores" : "errors"}, {lintResult.counts?.warn || 0} {es ? "avisos" : "warnings"}</span></div>}
      <iframe title="playground" src={api.tokensPlaygroundUrl(ds.id, dark)} className="house-screen is-short" style={{ background: "#fff" }} />
      <h3 className="section-title mt-4">{t("tokens_ramps")}</h3>
      <div className="token-ramps" data-look="data">{ramps.filter(([, ramp]) => ramp).map(([label, ramp]) => <React.Fragment key={label}><span>{label}</span>
        {RAMP_STEPS.map((step) => ramp[step] ? <i key={step} style={{ background: ramp[step], color: bestTextColor(ramp[step]) }} title={`${label} ${step} ${ramp[step]}`}>{step}</i> : <i key={step} />)}</React.Fragment>)}</div>
    </div>
    <aside className="column-side" aria-label={es ? "Detalle" : "Details"}>
      <h3 className="section-title">{es ? "Exportar" : "Export"}</h3>
      <div className="flex gap-2 flex-wrap">{FORMATS.map(([id, label]) => <button key={id} type="button" className="h-btn" onClick={() => exportFormat(id)}>{label}</button>)}</div>
      {tokens.typography?.scale && <>
        <h3 className="section-title mt-5">{t("tokens_type_scale")}</h3>
        <div className="house-type" data-look="content">{Object.entries(tokens.typography.scale).map(([step, value]) => <div key={step}><code>{step}</code><span style={{ fontSize: `min(${value}, 34px)`, lineHeight: 1.2, fontFamily: tokens.typography.heading }}>Aa</span><small>{value}</small></div>)}</div>
      </>}
      {tokens.spacing && <>
        <h3 className="section-title mt-5">{t("tokens_spacing")}</h3>
        <div className="token-space">{Object.entries(tokens.spacing).map(([step, value]) => <div key={step}><code>{step}</code><i style={{ width: value }} /><small>{value}</small></div>)}</div>
      </>}
      {tokens.motion && <>
        <h3 className="section-title mt-5">{t("tokens_motion")}</h3>
        <div className="token-space">{Object.entries(tokens.motion.duration || {}).map(([k, v]) => <div key={k}><code>{k}</code><span /><small>{v} ms</small></div>)}
          {Object.entries(tokens.motion.easing || {}).map(([k, v]) => <div key={k}><code>{k}</code><span /><small>{v}</small></div>)}</div>
      </>}
      {onDeleted && <div className="mt-6"><ConfirmButton t={t} onConfirm={() => onDeleted(ds.id)} className="h-btn h-btn-x" /></div>}
    </aside>
  </>;
}

export default function Tokens({ param }) {
  const { t, notify, lang } = useApp();
  const es = lang === "es";
  const [show, setShow] = useState("house"); // house | catalog | new | a saved id
  const [name, setName] = useState("");
  const [baseColor, setBaseColor] = useState("#1b2f9e");
  const [hue, setHue] = useState(233);
  const [style, setStyle] = useState("");
  const [vibe, setVibe] = useState("");
  const [mode, setMode] = useState("both");
  const [motionIntensity, setMotionIntensity] = useState(5);
  const [headingFont, setHeadingFont] = useState("");
  const [bodyFont, setBodyFont] = useState("");
  const [monoFont, setMonoFont] = useState("");
  const [radius, setRadius] = useState("");
  const [density, setDensity] = useState("comfortable");
  const [busy, setBusy] = useState(false);
  const [current, setCurrent] = useState(null);
  const [saved, setSaved] = useState(null);

  const loadSaved = async () => {
    try { setSaved((await api.tokensList(60)).design_systems); } catch (e) { notify(e.message); }
  };
  useEffect(() => { loadSaved(); }, []);
  useEffect(() => { if (param) openSaved(param); }, [param]);
  useCopilotRefresh(loadSaved);
  useCopilotObjects(current?.id && show === current.id ? [{ kind: "design-system", id: current.id }] : []);
  useCopilotForm("design-system-draft", {
    initial: FORM_DEFAULTS,
    current: {
      name, base_color: baseColor, hue, style, vibe, mode, motion_intensity: motionIntensity,
      heading_font: headingFont, body_font: bodyFont, mono_font: monoFont, radius, density,
    },
  });

  const generate = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    try {
      const res = await api.tokensCreate({
        name, base_color: baseColor || undefined, hue: baseColor ? undefined : hue, style: style || undefined, vibe: vibe || undefined, mode,
        knobs: { motion_intensity: motionIntensity },
        fonts: (headingFont || bodyFont || monoFont) ? { heading: headingFont, body: bodyFont, mono: monoFont } : undefined,
        radius: radius || undefined, density,
      });
      setCurrent(res); setShow(res.id);
      loadSaved();
    } catch (e) { notify(e.message); } finally { setBusy(false); }
  };

  const openSaved = async (id) => {
    try { setCurrent(await api.tokensGet(id)); setShow(id); } catch (e) { notify(e.message); }
  };
  const deleteSaved = async (id) => {
    try {
      await api.tokensDelete(id);
      if (current?.id === id) { setCurrent(null); setShow("house"); }
      loadSaved();
    } catch (e) { notify(e.message); }
  };

  const kind = ["house", "catalog", "new"].includes(show) ? show : "saved";
  return <>
    <header className="page-bar">
      <h1>{t("nav_tokens")}</h1>
      <div className="h-seg" role="group" aria-label={t("nav_tokens")}>
        <button type="button" aria-pressed={kind === "house"} onClick={() => setShow("house")}>Hoard</button>
        <button type="button" aria-pressed={kind === "saved"} onClick={() => saved?.length ? openSaved(current?.id || saved[0].id) : setShow("saved")}>{es ? "Guardados" : "Saved"}{saved?.length ? ` ${saved.length}` : ""}</button>
        <button type="button" aria-pressed={kind === "catalog"} onClick={() => setShow("catalog")}>{es ? "Catálogo" : "Catalogue"}</button>
      </div>
      <span className="h-crece" />
      <FigmaImport lang={lang} notify={notify} onOpenTokens={(id) => { loadSaved(); openSaved(id); }} />
      <button type="button" className={show === "new" ? "btn" : "btn btn-primary"} aria-expanded={show === "new"} onClick={() => setShow(show === "new" ? "house" : "new")}>{es ? "Nuevo sistema" : "New system"}</button>
    </header>
    <div className={`columns is-fill ${kind === "saved" ? "has-list has-side" : kind === "new" ? "" : "has-side"}`}>
      {kind === "saved" && <nav className="column-list" aria-label={t("tokens_saved_title")}>
        {saved?.map((s) => <button key={s.id} type="button" className="h-fila" aria-pressed={show === s.id} onClick={() => openSaved(s.id)}
          data-hoard-thing={"hoard://vitruvius/design-system/" + s.id} data-hoard-type="style" data-hoard-title={s.name}><span className="h-crece">{s.name}</span><small>{clock(s.created_ts, lang)}</small></button>)}
      </nav>}
      {kind === "house" && <HouseSystem lang={lang} notify={notify} />}
      {kind === "catalog" && <PresetPicker lang={lang} notify={notify} saved={saved} currentId={current?.id} onApplied={(id) => { loadSaved(); openSaved(id); }} />}
      {kind === "saved" && (current && show === current.id ? <TokensResult key={current.id} ds={current} t={t} lang={lang} notify={notify} onDeleted={deleteSaved} />
        : saved && !saved.length && <div className="column-main"><div className="h-vacio"><b>{es ? "Ningún sistema guardado" : "No saved systems"}</b><button type="button" className="h-btn" onClick={() => setShow("catalog")}>{es ? "Partir de un estilo del catálogo" : "Start from a catalogue style"}</button></div></div>)}
      {show === "new" && <form onSubmit={generate} className="column-main token-form">
        <h2 className="section-title">{t("tokens_form_title")}</h2>
        <label className="h-dato"><span>{t("tokens_name")}</span><input className="h-campo" value={name} autoFocus onChange={(e) => setName(e.target.value)} /></label>
        <div className="h-dato"><span>{t("tokens_base_color")}</span><span className="flex gap-3 items-center"><input type="color" aria-label={t("tokens_base_color")} value={baseColor || "#888888"} onChange={(e) => setBaseColor(e.target.value)} />
          <input type="range" className="flex-1" min="0" max="360" value={hue} aria-label={t("tokens_hue")} onChange={(e) => { setHue(Number(e.target.value)); setBaseColor(""); }} /><small className="help">{t("tokens_hue")} {hue}</small></span></div>
        <label className="h-dato"><span>{t("tokens_style")}</span><select className="h-sel" value={style} onChange={(e) => setStyle(e.target.value)}><option value="">{es ? "Automático" : "Automatic"}</option>{STYLE_OPTIONS.map(([id, a, b]) => <option key={id} value={id}>{es ? a : b}</option>)}</select></label>
        <label className="h-dato"><span>{t("tokens_vibe")}</span><input className="h-campo" value={vibe} onChange={(e) => setVibe(e.target.value)} /></label>
        <div className="h-dato"><span>{t("tokens_mode")}</span><div className="h-seg justify-self-start" role="group" aria-label={t("tokens_mode")}>{["light", "dark", "both"].map((m) => <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}>{t(`tokens_mode_${m}`)}</button>)}</div></div>
        <label className="h-dato"><span>{t("tokens_font_heading")}</span><input className="h-campo" value={headingFont} onChange={(e) => setHeadingFont(e.target.value)} /></label>
        <label className="h-dato"><span>{t("tokens_font_body")}</span><input className="h-campo" value={bodyFont} onChange={(e) => setBodyFont(e.target.value)} /></label>
        <label className="h-dato"><span>{t("tokens_font_mono")}</span><input className="h-campo" value={monoFont} onChange={(e) => setMonoFont(e.target.value)} /></label>
        <label className="h-dato"><span>{t("tokens_radius")}</span><input className="h-campo" value={radius} placeholder="6px" onChange={(e) => setRadius(e.target.value)} /></label>
        <label className="h-dato"><span>{t("tokens_density")}</span><select className="h-sel" value={density} onChange={(e) => setDensity(e.target.value)}>{[["compact", "Compacta", "Compact"], ["comfortable", "Cómoda", "Comfortable"], ["spacious", "Amplia", "Spacious"]].map(([id, a, b]) => <option key={id} value={id}>{es ? a : b}</option>)}</select></label>
        <label className="h-dato"><span>{t("tokens_knob_motion")}</span><span className="flex gap-3 items-center"><input type="range" className="flex-1" min="1" max="10" value={motionIntensity} onChange={(e) => setMotionIntensity(Number(e.target.value))} /><small className="help">{motionIntensity}</small></span></label>
        <button type="submit" className="h-btn h-btn-1 justify-self-start mt-2" disabled={busy || !name.trim()}>{busy ? t("tokens_generating") : t("tokens_generate")}</button>
      </form>}
    </div>
  </>;
}
