import React, { useEffect, useRef, useState } from 'react';
import { useApp } from '../App.jsx';
import { useCopilotForm, useCopilotObjects, useCopilotRefresh } from '../copilot-hooks.js';
import { api } from '../api.js';
import Bench, { Earlier } from '../components/Bench.jsx';
import './motion.css';

const SOUND_OFF = { enabled: false, preset: 'crisp', auto: true, events: [] };
const normalise = recipe => ({ width: 1280, height: 720, fps: 24, ...structuredClone(recipe), sound: { ...SOUND_OFF, ...(recipe.sound || {}) } });
const ROLES = [['tick', 'Tic', 'Tick'], ['tick.crisp', 'Tic seco', 'Crisp tick'], ['tock', 'Toc', 'Tock'], ['hit', 'Golpe', 'Hit'], ['land', 'Aterrizaje', 'Land'], ['land.light', 'Aterrizaje suave', 'Soft land'], ['pop', 'Pop', 'Pop'], ['whoosh.short', 'Barrido corto', 'Short whoosh'], ['whoosh.long', 'Barrido largo', 'Long whoosh'], ['suck', 'Succión', 'Suck'], ['riser', 'Subida', 'Riser'], ['drop', 'Caída', 'Drop'], ['key', 'Tecla', 'Key'], ['key.space', 'Barra espaciadora', 'Space key'], ['key.return', 'Intro', 'Return key'], ['click', 'Clic', 'Click'], ['click.confirm', 'Clic de confirmación', 'Confirm click'], ['snap', 'Chasquido', 'Snap'], ['swell', 'Crescendo', 'Swell'], ['bell', 'Campanilla', 'Bell'], ['text', 'Texto', 'Text']];
const PRESETS = [['crisp', 'Nítido', 'Crisp'], ['calm', 'Tranquilo', 'Calm'], ['minimal', 'Mínimo', 'Minimal'], ['launch', 'Lanzamiento', 'Launch']];
const EFFECTS = [['none', 'Sin efecto', 'None'], ['fade', 'Aparecer', 'Fade'], ['rise', 'Subir', 'Rise'], ['slide', 'Deslizar', 'Slide'], ['scale', 'Ampliar', 'Scale'], ['reveal', 'Revelar', 'Reveal']];
const KINDS = [['text', 'Texto', 'Text'], ['rect', 'Rectángulo', 'Rectangle'], ['circle', 'Círculo', 'Circle'], ['line', 'Línea', 'Line']];
const FONTS = [['sans', 'Sin remates', 'Sans'], ['serif', 'Con remates', 'Serif'], ['mono', 'Ancho fijo', 'Monospaced']];
const SIZES = { landscape: [1280, 720], portrait: [720, 1280], square: [1080, 1080] };
const downloadUrl = path => (path && path.startsWith('/api/') ? '/design' + path : path);
const seconds = value => `${Number(value).toFixed(Number(value) % 1 ? 1 : 0)} s`;

async function request(path, body) {
  const response = await fetch('/design/api/motions' + path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!response.ok) { const text = await response.text(); throw new Error(text.slice(0, 500)); }
  return path.startsWith('/preview') ? response.text() : response.json();
}

export default function Motion() {
  const { lang } = useApp(), es = lang === 'es';
  const label = (a, b) => es ? a : b;
  const [recipes, setRecipes] = useState({}), [saved, setSaved] = useState([]), [draft, setDraft] = useState(null), [record, setRecord] = useState(null);
  const [baseline, setBaseline] = useState(null), [current, setCurrent] = useState(0), [time, setTime] = useState(0);
  const draftRef = useRef(draft), frame = useRef(null);
  draftRef.current = draft;
  const [mixResult, setMixResult] = useState(null), [soundInfo, setSoundInfo] = useState(null);
  const [html, setHtml] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState(''), [download, setDownload] = useState(null), [dirty, setDirty] = useState(false);
  const stateRef = useRef({ record, draft, dirty });
  stateRef.current = { record, draft, dirty };
  const timeRef = useRef(0);
  timeRef.current = time;
  const [checks, setChecks] = useState(null), [stills, setStills] = useState([]);
  // The picture and the motion rules (durations, time to read, safe zone) follow every edit a moment later, at the same second.
  useEffect(() => {
    if (!draft) return undefined;
    let live = true;
    const timer = setTimeout(() => {
      request(`/preview?lang=${es ? 'es' : 'en'}&at=${timeRef.current}`, draft).then(page => { if (live) { setHtml(page); setError(''); } }).catch(e => live && setError(e.message));
      request('/stills', draft).then(r => live && setStills(r.scenes)).catch(() => {});
      fetch('/api/craft/motion-check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ composition: draft }) })
        .then(r => (r.ok ? r.json() : null)).then(r => live && setChecks(r)).catch(() => live && setChecks(null));
    }, 350);
    return () => { live = false; clearTimeout(timer); };
  }, [draft, es]);
  useEffect(() => {
    const hear = event => { if (event.source === frame.current?.contentWindow && typeof event.data?.motionTime === 'number') setTime(event.data.motionTime); };
    window.addEventListener('message', hear);
    return () => window.removeEventListener('message', hear);
  }, []);
  const refresh = async () => setSaved((await request('')).compositions);
  const load = (composition, row = null) => { setDraft(composition); setBaseline(composition); setRecord(row); setDirty(false); setDownload(null); setMixResult(null); setCurrent(0); setTime(0); };
  useEffect(() => { request('/sound/status').catch(() => null).then(setSoundInfo); request('/templates').then(r => { setRecipes(r.templates); load(normalise(r.templates.launch)); }).catch(e => setError(e.message)); refresh().catch(e => setError(e.message)); }, []);
  // An agent turn may have saved a newer revision: show it in place unless there are unsaved edits (a later save then reports the revision conflict).
  async function reloadFromAgent() {
    const before = stateRef.current;
    await refresh();
    const changed = () => {
      const now = stateRef.current;
      return !before.record || now.record?.id !== before.record.id || now.dirty || now.draft !== before.draft;
    };
    if (changed()) return;
    const latest = await api.motion(before.record.id);
    if (changed() || latest.revision <= stateRef.current.record.revision) return;
    setRecord(latest); setDraft(latest.composition); setBaseline(latest.composition); setDownload(null);
  }
  useCopilotRefresh(reloadFromAgent);
  useCopilotObjects(record ? [{ kind: 'motion', id: record.id }] : []);
  useCopilotForm(record ? 'motion-form' : 'motion-draft', { objectId: record?.id, initial: baseline || {}, current: draft || {} });
  const edit = value => { setDraft(value); setDirty(true); setDownload(null); };
  async function work(fn) { setError(''); setBusy(true); try { await fn(); } catch(e) { setError(e.message); } finally { setBusy(false); } }
  async function save() { const submitted = draftRef.current; const r = await request('', { composition: submitted, ...(record ? { id: record.id, expected_revision: record.revision } : {}) }); setRecord(r); setBaseline(submitted); setDirty(JSON.stringify(draftRef.current) !== JSON.stringify(submitted)); await refresh(); return r; }
  const exportVideo = () => work(async () => { const r = dirty || !record ? await save() : record; const result = await request('/render', { id: r.id, revision: r.revision, video: true }); if (result.error) throw new Error(result.error); setDownload(downloadUrl(result.download)); });
  if (!draft) return <><header className="page-bar"><h1>{label('Movimiento', 'Motion')}</h1></header>{error && <p role="alert" className="error p-4">{error}</p>}</>;

  const index = Math.min(current, draft.scenes.length - 1), scene = draft.scenes[index];
  const starts = draft.scenes.reduce((list, s) => [...list, list[list.length - 1] + (Number(s.duration) || 0)], [0]);
  const total = starts[starts.length - 1];
  const sound = draft.sound || SOUND_OFF;
  const sceneEdit = patch => edit({ ...draft, scenes: draft.scenes.map((s, i) => i === index ? { ...s, ...patch } : s) });
  const layerEdit = (layer, patch) => sceneEdit({ layers: scene.layers.map((l, i) => i === layer ? { ...l, ...patch } : l) });
  const soundEdit = patch => { edit({ ...draft, sound: { ...sound, ...patch } }); setMixResult(null); };
  const eventEdit = (at, patch) => soundEdit({ events: sound.events.map((e, i) => i === at ? { ...e, ...patch } : e) });
  const roleName = rol => { const r = ROLES.find(x => x[0] === rol); return r ? label(r[1], r[2]) : rol; };
  const go = t => { setTime(t); frame.current?.contentWindow?.postMessage({ motionSeek: t }, '*'); };
  const pick = i => { setCurrent(i); go(Math.min(total, starts[i] + Math.min(draft.scenes[i].duration * 0.98, 1.2))); };
  const move = by => { const list = [...draft.scenes], [taken] = list.splice(index, 1); list.splice(index + by, 0, taken); edit({ ...draft, scenes: list }); setCurrent(index + by); };
  const shape = draft.height > draft.width ? 'portrait' : draft.height === draft.width ? 'square' : 'landscape';
  const options = list => list.map(([v, a, b]) => <option key={v} value={v}>{label(a, b)}</option>);

  const side = <>
    <section className="motion-part" aria-label={label('Escena', 'Scene')}>
      <h3 className="section-title">{label('Escena', 'Scene')} {index + 1}</h3>
      <div className="motion-row"><label className="is-wide">{label('Nombre', 'Name')}<input className="field" value={scene.name} onChange={e => sceneEdit({ name: e.target.value })} /></label>
        <label>{label('Segundos', 'Seconds')}<input className="field" type="number" min="0.2" max="30" step="0.1" value={scene.duration} onChange={e => sceneEdit({ duration: Number(e.target.value) })} /></label>
        <label>{label('Fondo', 'Background')}<input type="color" value={scene.background || '#0b1130'} onChange={e => sceneEdit({ background: e.target.value })} /></label></div>
      {scene.layers.map((l, j) => <div key={j} className="motion-layer">
        {(l.kind || 'text') === 'text' ? <textarea className="field" aria-label={label('Texto', 'Text')} value={l.text} rows={2} onChange={e => layerEdit(j, { text: e.target.value })} /> : <b>{label(...KINDS.find(k => k[0] === l.kind).slice(1))}</b>}
        <div className="motion-row"><label className="is-wide">{label('Entrada', 'Entrance')}<select className="field" value={l.effect || 'rise'} onChange={e => layerEdit(j, { effect: e.target.value })}>{options(EFFECTS)}</select></label>
          <label>{label('Espera', 'Delay')}<input type="number" className="field" value={l.delay || 0} min="0" max="59" step="0.1" onChange={e => layerEdit(j, { delay: Number(e.target.value) })} /></label>
          <label>{label('Color', 'Colour')}<input type="color" value={l.color || '#f5f0df'} onChange={e => layerEdit(j, { color: e.target.value })} /></label></div>
        <details><summary>{label('Posición y tamaño', 'Position and size')}</summary>
          <div className="motion-grid">{[['x', 'X', 0, 1, .01, .5], ['y', 'Y', 0, 1, .01, .5], ['width', label('Anchura', 'Width'), .01, 1, .01, .8], ['height', label('Altura', 'Height'), .01, 1, .01, .15], ['size', label('Texto (px)', 'Text (px)'), 8, 300, 1, 56], ['enter', label('Entrada (s)', 'Entrance (s)'), .1, 10, .1, .6]].map(([key, title, min, max, step, fallback]) => <label key={key}>{title}<input className="field" type="number" min={min} max={max} step={step} value={l[key] ?? fallback} onChange={e => layerEdit(j, { [key]: Number(e.target.value) })} /></label>)}
            <label>{label('Elemento', 'Element')}<select className="field" value={l.kind || 'text'} onChange={e => layerEdit(j, { kind: e.target.value })}>{options(KINDS)}</select></label>
            {(l.kind || 'text') === 'text' && <label>{label('Letra', 'Typeface')}<select className="field" value={l.font || 'serif'} onChange={e => layerEdit(j, { font: e.target.value })}>{options(FONTS)}</select></label>}</div></details>
        {scene.layers.length > 1 && <button type="button" className="btn btn-sm" onClick={() => sceneEdit({ layers: scene.layers.filter((_, n) => n !== j) })}>{label('Quitar elemento', 'Remove element')}</button>}
      </div>)}
      <div className="motion-acts"><button type="button" className="btn btn-sm" disabled={scene.layers.length >= 40} onClick={() => sceneEdit({ layers: [...scene.layers, { kind: 'text', text: label('Nuevo texto', 'New text'), y: 0.7, size: 40, font: 'sans', effect: 'fade', delay: Math.min(0.5, scene.duration / 2) }] })}>{label('Añadir texto', 'Add text')}</button>
        <button type="button" className="btn btn-sm" disabled={!index} onClick={() => move(-1)}>{label('Antes', 'Earlier')}</button>
        <button type="button" className="btn btn-sm" disabled={index === draft.scenes.length - 1} onClick={() => move(1)}>{label('Después', 'Later')}</button>
        {draft.scenes.length > 1 && <button type="button" className="btn btn-sm" onClick={() => { edit({ ...draft, scenes: draft.scenes.filter((_, n) => n !== index) }); setCurrent(Math.max(0, index - 1)); }}>{label('Quitar escena', 'Remove scene')}</button>}</div>
    </section>
    <section className="motion-part" data-testid="sound-panel">
      <h3 className="section-title">{label('Sonido', 'Sound')}</h3>
      {soundInfo && soundInfo.available === false && <p className="help" role="note">{label('El motor de sonido no está instalado en esta copia; el vídeo se exporta sin audio.', 'The sound engine is not installed in this copy; the video is exported silent.')}</p>}
      <label className="motion-check"><input type="checkbox" checked={!!sound.enabled} onChange={e => soundEdit({ enabled: e.target.checked })} />{label('Vídeo con sonido', 'Video with sound')}</label>
      {sound.enabled && <>
        <label>{label('Estilo', 'Style')}<select className="field" value={sound.preset} onChange={e => soundEdit({ preset: e.target.value })}>{options(PRESETS)}</select></label>
        <label className="motion-check"><input type="checkbox" checked={sound.auto} onChange={e => soundEdit({ auto: e.target.checked })} />{label('Sonorizar escenas, textos y formas', 'Sound scenes, texts and shapes')}</label>
        {sound.events.map((ev, i) => <div key={i} className="motion-row">
          <label>{label('Segundo', 'Second')}<input className="field" type="number" min="0" max={Math.max(0, total - 0.01)} step="0.05" value={ev.t} onChange={e => eventEdit(i, { t: Number(e.target.value) })} /></label>
          <label className="is-wide">{label('Efecto', 'Effect')}<select className="field" value={ev.rol} onChange={e => eventEdit(i, { rol: e.target.value })}>{options(ROLES)}</select></label>
          <button type="button" className="btn btn-sm" onClick={() => soundEdit({ events: sound.events.filter((_, n) => n !== i) })}>{label('Quitar', 'Remove')}</button>
        </div>)}
        <div className="motion-acts">
          <button type="button" className="btn btn-sm" disabled={sound.events.length >= 200} onClick={() => soundEdit({ events: [...sound.events, { t: Math.round(Math.min(time, Math.max(0, total - 0.05)) * 20) / 20, rol: 'hit' }] })}>{label('Añadir efecto aquí', 'Add an effect here')}</button>
          <button type="button" className="btn btn-sm" disabled={busy || (soundInfo && soundInfo.available === false)} onClick={() => work(async () => setMixResult(await request('/sound/render', { composition: draft })))}>{label('Mezclar y escuchar', 'Mix and listen')}</button>
        </div>
        {mixResult && (mixResult.silent ? <p className="help" role="status">{label('No hay efectos que sonorizar en esta composición.', 'There is nothing to sound in this composition.')}</p> : <div className="motion-mix" data-testid="mix-result">
          <audio controls src={downloadUrl(mixResult.download)} aria-label={label('Mezcla de sonido', 'Sound mix')} />
          <dl><dt>{label('Volumen', 'Loudness')}</dt><dd>{mixResult.loudness?.lufs} LUFS</dd><dt>{label('Pico real', 'True peak')}</dt><dd>{mixResult.loudness?.true_peak_dbtp} dBTP</dd><dt>{label('Efectos', 'Effects')}</dt><dd>{mixResult.events.length}</dd><dt>{label('Desfase máximo', 'Largest offset')}</dt><dd>{mixResult.max_error_ms} ms</dd></dl>
          <details><summary>{label('Cada efecto', 'Every effect')}</summary><ul className="help">{mixResult.events.map((e, i) => <li key={i}>{Number(e.t).toFixed(2)} s {roleName(e.rol)}{e.measured_s != null ? ` (${label('medido', 'measured')} ${e.measured_s.toFixed(3)} s)` : ''}</li>)}{(mixResult.skipped || []).map((e, i) => <li key={'s' + i}>{Number(e.t).toFixed(2)} s {roleName(e.rol)}: {label('el estilo no lo usa', 'not used by the style')}</li>)}</ul></details>
        </div>)}
      </>}
    </section>
    <Earlier title={label('Guardados', 'Saved')} thing={['motion', 'design']} es={es} disabled={busy || dirty} current={record?.id} rows={saved.map(r => ({ id: r.id, title: r.title, detail: `v${r.revision}` }))} onOpen={id => work(async () => { const r = await request('/' + id); load(r.composition, r); })} />
    <Earlier title={label('Empezar desde', 'Start from')} es={es} disabled={busy || dirty} rows={Object.keys(recipes).map(k => ({ id: k, title: recipes[k].title }))} onOpen={k => load(normalise(recipes[k]))} />
  </>;

  return <Bench title={label('Movimiento', 'Motion')} side={side} tabs={<>
    <input className="field is-wide" aria-label={label('Título', 'Title')} value={draft.title} maxLength={120} onChange={e => edit({ ...draft, title: e.target.value })} />
    <div className="h-seg" role="group" aria-label={label('Formato', 'Format')}>{[['landscape', '16:9'], ['portrait', '9:16'], ['square', '1:1']].map(([k, text]) => <button key={k} type="button" aria-pressed={shape === k} onClick={() => edit({ ...draft, width: SIZES[k][0], height: SIZES[k][1] })}>{text}</button>)}</div></>}
    actions={<>
      <span className="help" role="status">{dirty ? label('Sin guardar', 'Not saved') : record ? `v${record.revision}` : ''}</span>
      {dirty && <button type="button" className="btn" disabled={busy} onClick={() => { setDraft(baseline); setDirty(false); }}>{label('Deshacer cambios', 'Undo changes')}</button>}
      <button type="button" className="btn" disabled={busy} onClick={() => work(save)}>{label('Guardar versión', 'Save version')}</button>
      {download ? <a href={download} download className="btn btn-primary">{label('Descargar vídeo', 'Download video')}</a> : <button type="button" className="btn btn-primary" disabled={busy} onClick={exportVideo}>{busy ? label('Trabajando…', 'Working…') : label('Exportar MP4', 'Export MP4')}</button>}
    </>}>
    {error && <p role="alert" className="error">{error}</p>}
    <iframe ref={frame} title={label('Composición animada', 'Motion composition')} sandbox="allow-scripts allow-downloads" srcDoc={html} className="motion-stage" data-shape={shape} />
    <div className="motion-line" role="group" aria-label={label('Escenas', 'Scenes')}>
      {draft.scenes.map((s, i) => <button key={i} type="button" className="motion-scene" aria-pressed={i === index} style={{ flexGrow: Math.max(0.2, s.duration || 0.2), '--escena': s.background || '#0b1130' }} onClick={() => pick(i)}>{stills[i] ? <img alt="" src={`data:image/svg+xml;utf8,${encodeURIComponent(stills[i])}`} /> : <i aria-hidden="true" />}<span>{s.name}</span><small>{seconds(s.duration || 0)}</small></button>)}
      {sound.enabled && sound.events.map((e, i) => <i key={'e' + i} className="motion-beat" title={`${roleName(e.rol)} ${e.t} s`} style={{ left: `${(100 * e.t) / (total || 1)}%` }} />)}
      <i className="motion-head" aria-hidden="true" style={{ left: `${(100 * time) / (total || 1)}%` }} />
    </div>
    <div className="motion-acts"><button type="button" className="btn btn-sm" disabled={draft.scenes.length >= 30} onClick={() => { edit({ ...draft, scenes: [...draft.scenes, { name: label('Nueva escena', 'New scene'), duration: 3, background: scene.background || '#0b1130', layers: [{ text: label('Tu mensaje', 'Your message'), font: 'sans' }] }] }); setCurrent(draft.scenes.length); }}>{label('Añadir escena', 'Add scene')}</button></div>
    {checks && <section data-testid="motion-rules">
      <div className="motion-rules"><h3 className="section-title">{label('Ritmo', 'Pace')}</h3><a href="/craft/motion/index.html" target="_blank" rel="noopener">{label('Curvas y duraciones', 'Curves and durations')}</a></div>
      {checks.ok ? <p className="help" role="status">{label('Entradas, tiempo de lectura, final y zona segura, bien.', 'Entrances, reading time, ending and safe zone are fine.')}</p>
        : <ul className="bench-lines">{checks.findings.map((f, i) => <li key={i}><span className={`h-ins ${f.severity === 'error' ? 'h-ins-x' : ''}`}>{f.severity === 'error' ? label('Fallo', 'Fault') : label('Aviso', 'Notice')}</span><span title={f.rule}>{f.message}</span><p className="help">{f.where}</p></li>)}</ul>}
    </section>}
  </Bench>;
}
