import React, { useEffect, useState } from "react";
import { useApp } from "../App.jsx";
import { api } from "../api.js";
import ProjectCover from "../components/ProjectCover.jsx";
import "./compare.css";

export default function ProjectCompare({ param: id }) {
  const { lang, t } = useApp();
  const es = lang === "es";
  const [variantName, setVariantName] = useState("");
  const [creating, setCreating] = useState(false);
  const [variantError, setVariantError] = useState(false);
  const [results, setResults] = useState(null);
  const [selection, setSelection] = useState({});
  const [diff, setDiff] = useState(null);
  const [path, setPath] = useState(null);
  const [error, setError] = useState(false);
  const [diffError, setDiffError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [diffAttempt, setDiffAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setError(false);
    api.appProjectCompare(id, selection)
      .then((data) => { if (current) { setResults(data); setPath(data.changes[0]?.path ?? null); setDiff(null); } })
      .catch(() => { if (current) setError(true); });
    return () => { current = false; };
  }, [id, selection, attempt]);

  useEffect(() => {
    if (!results || !path) return undefined;
    let current = true;
    setDiffError(false);
    api.appProjectCompare(id, {
      base_revision: results.base_revision, target_revision: results.target_revision, path,
    }).then((data) => { if (current) setDiff(data.diff); })
      .catch(() => { if (current) setDiffError(true); });
    return () => { current = false; };
  }, [id, path, results, diffAttempt]);

  const changeRevision = (key, value) => {
    setResults(null);
    setPath(null);
    setDiff(null);
    setSelection({ base_revision: results.base_revision, target_revision: results.target_revision, [key]: value });
  };

  const selectPath = (name) => {
    setDiff(null);
    setDiffError(false);
    setPath(name);
  };

  const createVariant = async (event) => {
    event.preventDefault();
    setCreating(true);
    setVariantError(false);
    try {
      const project = await api.appProjectVariant(id, { revision: results.target_revision, name: variantName.trim() });
      window.location.hash = "#/projects/" + encodeURIComponent(project.id);
    } catch {
      setVariantError(true);
    } finally {
      setCreating(false);
    }
  };

  const number = (revision) => results.revisions.indexOf(revision) + 1;
  const revision = (key, label) => <label className="compare-revision"><span>{label}</span>
    <select className="field" value={results[key]} onChange={(event) => changeRevision(key, event.target.value)}>
      {results.revisions.map((value, i) => <option key={value} value={value}>{i + 1}</option>)}
    </select></label>;
  const back = <a className="btn" href={id ? "#/projects/" + encodeURIComponent(id) : "#/projects"}>{es ? "Volver" : "Back"}</a>;
  const types = es ? { added: "nuevo", removed: "eliminado", modified: "cambiado" } : { added: "added", removed: "removed", modified: "changed" };
  const loading = es ? "Cargando…" : "Loading…";
  const lineClass = (line) => line.startsWith("+++") || line.startsWith("---") || line.startsWith("@@") ? "is-place" : line.startsWith("+") ? "is-new" : line.startsWith("-") ? "is-old" : undefined;
  if (!results) return <>
    <header className="page-bar"><h1>{es ? "Comparar versiones" : "Compare revisions"}</h1><span className="h-crece" />{back}</header>
    <div className="page">{error ? <div role="alert" className="h-vacio"><b>{es ? "No se pudo cargar la comparación." : "Could not load the comparison."}</b>
      <button type="button" className="btn" onClick={() => setAttempt((value) => value + 1)}>{t("retry")}</button></div> : <p role="status" className="help">{loading}</p>}</div>
  </>;
  const same = results.changes.length === 0;

  return <>
    <header className="page-bar"><h1>{results.name}</h1>
      {revision("base_revision", es ? "De la versión" : "From revision")}
      {revision("target_revision", es ? "a la" : "to")}
      <span className="h-crece" />
      <details className="compare-new"><summary className="btn">{es ? "Aplicación nueva" : "New application"}</summary>
        <form onSubmit={createVariant}>
          <label className="label">{es ? "Nombre" : "Name"}<input className="field" value={variantName} onChange={(event) => setVariantName(event.target.value)} /></label>
          <button type="submit" className="btn btn-primary" disabled={creating || !variantName.trim()}>
            {creating ? (es ? "Creando…" : "Creating…") : (es ? `Crear con la versión ${number(results.target_revision)}` : `Create from revision ${number(results.target_revision)}`)}</button>
          {variantError && <p role="alert">{es ? "No se pudo crear. Vuelve a intentarlo." : "Could not be created. Try again."}</p>}
        </form></details>
      {back}
    </header>
    <div className="columns is-fill has-list">
      <div className="column-list">
        {same ? <p role="status" className="help">{results.revisions.length < 2 ? (es ? "Solo hay una versión." : "There is only one revision.") : (es ? "El código es el mismo." : "The source is the same.")}</p>
          : <ul aria-label={es ? "Archivos con cambios" : "Changed files"}>{results.changes.map(({ path: name, status }) => <li key={name}>
            <button type="button" className="h-fila" title={name} aria-pressed={path === name} onClick={() => { if (path !== name) selectPath(name); }}>
              <span className="h-crece">{name}</span><small>{types[status]}</small></button></li>)}</ul>}
      </div>
      <div className="column-main">
        <div className="compare-pictures">{["base_revision", "target_revision"].map((key) => <figure key={key + results[key]}>
          <ProjectCover item={{ id, revision: results[key] }} alt={es ? `Versión ${number(results[key])}` : `Revision ${number(results[key])}`} large />
          <figcaption>{es ? "Versión" : "Revision"} {number(results[key])}</figcaption></figure>)}</div>
        {path && <section aria-label={path}>
          {diffError ? <p role="alert">{es ? "No se pudo leer el archivo." : "Could not read the file."}{" "}
            <button type="button" className="btn btn-sm" onClick={() => { setDiffError(false); setDiffAttempt((value) => value + 1); }}>{t("retry")}</button></p>
            : !diff ? <p role="status" className="help">{loading}</p>
              : <pre className="compare-diff" tabIndex={0}>{diff.map((line, i) => <span key={i} className={lineClass(line)}>{line + "\n"}</span>)}</pre>}
        </section>}
      </div>
    </div>
  </>;
}
