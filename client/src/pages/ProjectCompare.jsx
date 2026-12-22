import React, { useEffect, useState } from "react";
import { useApp } from "../App.jsx";
import { api } from "../api.js";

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
      .then((data) => { if (current) setResults(data); })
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

  const revision = (key, label) => (
    <label className="label min-w-0">
      {label}
      <select className="field" value={results[key]} onChange={(event) => changeRevision(key, event.target.value)}>
        {results.revisions.map((value, i) => <option key={value} value={value}>{i + 1}</option>)}
      </select>
    </label>
  );

  const types = es ? { added: "Añadido", removed: "Eliminado", modified: "Modificado" }
    : { added: "Added", removed: "Removed", modified: "Modified" };
  const loading = es ? "Cargando comparación…" : "Loading comparison…";

  return (
    <section className="flex flex-col gap-4 min-w-0">
      <a className="btn self-start" href={id ? "#/projects/" + encodeURIComponent(id) : "#/projects"}>
        {es ? "Volver al proyecto" : "Back to project"}
      </a>
      <h1 className="text-xl font-semibold">{es ? "Comparar versiones" : "Compare revisions"}</h1>
      {error && <div role="alert">
        {es ? "No se pudo cargar la comparación." : "Could not load the comparison."}{" "}
        <button className="btn-link" onClick={() => setAttempt((value) => value + 1)}>{t("retry")}</button>
      </div>}
      {!results && !error && <p role="status" className="help">{loading}</p>}
      {results && <>
        <p className="font-semibold break-words">{results.name}</p>
        <div className="grid gap-3 sm:grid-cols-2 max-w-md">
          {revision("base_revision", es ? "Versión de partida" : "Base revision")}
          {revision("target_revision", es ? "Versión de destino" : "Target revision")}
        </div>
        {results.changes.length === 0 && <p role="status" className="help">
          {results.revisions.length < 2
            ? (es ? "Guarda otra versión para compararlas." : "Save another revision to compare them.")
            : (es ? "Las versiones elegidas tienen el mismo código." : "The selected revisions have the same source.")}
        </p>}
        {results.changes.length > 0 && <>
          <ul className="panel flex flex-col gap-2 min-w-0" aria-label={es ? "Archivos con cambios" : "Changed files"}>
            {results.changes.map(({ path: name, status }) => <li key={name}>
              <button type="button" className={`btn w-full flex justify-between flex-wrap gap-2 text-left whitespace-normal ${path === name ? "btn-active" : ""}`}
                aria-pressed={path === name} onClick={() => { if (path !== name) selectPath(name); }}>
                <span className="mono min-w-0 break-all">{name}</span><span>{types[status]}</span>
              </button>
            </li>)}
          </ul>
          {path && <section className="min-w-0" aria-label={path}>
            {diffError && <p role="alert">
              {es ? "No se pudo leer el archivo." : "Could not read the file."}{" "}
              <button className="btn-link" onClick={() => { setDiffError(false); setDiffAttempt((value) => value + 1); }}>{t("retry")}</button>
            </p>}
            {!diffError && !diff && <p role="status" className="help">{loading}</p>}
            {diff && <pre className="panel max-w-full overflow-auto whitespace-pre text-sm" tabIndex={0}>
              {diff.join("\n")}
            </pre>}
          </section>}
        </>}
        <form className="flex items-end gap-2 flex-wrap" onSubmit={createVariant}>
          <label className="label min-w-0">
            {es ? "Nombre de la nueva aplicación" : "New application name"}
            <input className="field" value={variantName} onChange={(event) => setVariantName(event.target.value)} />
          </label>
          <button type="submit" className="btn" disabled={creating || !variantName.trim()}>
            {creating ? (es ? "Creando…" : "Creating…") : (es ? "Crear desde la versión de destino" : "Create from target revision")}
          </button>
          {variantError && <p className="basis-full" role="alert">
            {es ? "No se pudo crear la variante. Vuelve a intentarlo." : "Could not create the variant. Try again."}
          </p>}
        </form>
      </>}
    </section>
  );
}
