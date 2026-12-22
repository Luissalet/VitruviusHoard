import React, { useRef, useState } from "react";
import CanvasCover, { useCoverDrafts } from "./CanvasCover.jsx";
import { api } from "../api.js";
import { Icon } from "../components/ui.jsx";
import CanvasTemplateGallery from "./CanvasTemplateGallery.jsx";
import { createCanvasProject, openCreatedCanvas } from "./createCanvasProject.js";

const starts = [
  ["gallery", "Elegir una plantilla", "Choose a template", "M3 4h18v16H3zM3 9h18M10 9v11"],
  ["recommend", "Describir lo que quiero", "Describe what I want", "M4 4h16v12H9l-5 4zM8 8h8M8 12h5"],
  ["cover", "Portada ilustrada", "Illustrated cover", "M3 3h18v18H3zM3 17l6-7 4 5 3-3 5 6M16 7h1v1h-1z"],
  ["blank", "Empezar en blanco", "Start from blank", "M5 3h10l4 4v14H5zM14 3v5h5M9 14h6M12 11v6"],
];

export default function CanvasStart({ lang, notify }) {
  const es = lang === "es";
  const [mode, setMode] = useState("gallery");
  const [description, setDescription] = useState("");
  const [choice, setChoice] = useState(null);
  const [name, setName] = useState("");
  const [languageOverride, setLanguageOverride] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const covers = useCoverDrafts(lang);
  const creating = useRef(false);

  const create = async (blank, cover, picked) => {
    const target = picked || choice;
    if (creating.current || (!blank && !cover && (target?.pendingColor || target?.provenance?.license_status !== "verified"))) return;
    creating.current = true;
    setBusy(true);
    setError("");
    const route = window.location.hash;
    try {
      const project = cover ? await api.appProjectCreate(cover, lang) : await createCanvasProject({
        choice: blank ? null : target, lang: languageOverride || lang, uiLang: lang,
        description: !blank && mode === "recommend" ? description : "",
        name: (!picked && name.trim()) || (!blank && target.name) || (es ? "Aplicación sin título" : "Untitled application"),
      });
      await openCreatedCanvas(project.id, route, notify);
    } catch (issue) {
      setError(issue.message);
    } finally {
      creating.current = false;
      setBusy(false);
    }
  };

  function start(value) {
    if (value === "blank") { void create(true); return; }
    if (value !== mode) {
      setChoice(null);
      setError("");
      setMode(value);
    }
  }

  return <section className="canvas-start" aria-labelledby="canvas-start-heading">
    <h2 id="canvas-start-heading">{es ? "Crear una aplicación" : "Create an application"}</h2>
    <div className="canvas-start-options">
      {starts.map(([value, spanish, english, icon]) => (
        <button key={value} type="button" className="canvas-start-option"
          aria-pressed={value === "blank" ? undefined : mode === value}
          onClick={() => start(value)} disabled={busy}>
          <Icon d={icon} size={24}/><span>{es ? spanish : english}</span>
        </button>
      ))}
    </div>
    <fieldset disabled={busy} className="canvas-start-content">
      {mode === "cover" ? <CanvasCover es={es} state={covers} onCreate={args => create(false, args)}/> :
        <CanvasTemplateGallery key={mode} mode={mode} es={es} chosen={choice} onChoose={setChoice}
        onOpen={picked => void create(false, null, picked)}
        description={description} onDescriptionChange={setDescription}
        footer={choice && <div className="canvas-start-confirm">
          <strong>{choice.name}</strong>
          <button type="submit" form="canvas-start-create" className="btn btn-primary" disabled={!!choice.pendingColor || choice.provenance?.license_status !== "verified"}>
            {busy ? (es ? "Abriendo…" : "Opening…") : (es ? "Crear y abrir en el lienzo" : "Create and open canvas")}
          </button>
        </div>}>
        {choice && <form id="canvas-start-create" className="canvas-start-create" onSubmit={(event) => {
          event.preventDefault(); void create(false);
        }}>
          <label className="label">{es ? "Nombre de la aplicación" : "Application name"}
            <input className="field" placeholder={choice.name} value={name} onChange={(event) => setName(event.target.value)} />
          </label>
          <label className="label">{es ? "Idioma de la aplicación" : "Application language"}
            <select className="field" value={languageOverride || lang} onChange={(event) => setLanguageOverride(event.target.value)}>
              <option value="es" lang="es">Español</option><option value="en" lang="en">English</option>
            </select>
          </label>
        </form>}
      </CanvasTemplateGallery>}
    </fieldset>
    {busy && <p role="status" className="help">{es ? "Abriendo la aplicación…" : "Opening the application…"}</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
