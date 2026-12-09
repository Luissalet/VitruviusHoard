import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { enhanceFamilyLinks } from "../familyLinks.js";

export default function SharedWorkspaceAction({ id, lang }) {
  const es = lang === "es";
  const [workspace, setWorkspace] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const attachLinks = useCallback((element) => enhanceFamilyLinks(element, lang), [lang]);

  useEffect(() => {
    let current = true;
    api.projectWorkspace(id).then((data) => { if (current) setWorkspace(data); })
      .catch(() => { if (current) setWorkspace({}); });
    return () => { current = false; };
  }, [id]);

  const link = async () => {
    setBusy(true);
    setError(false);
    try {
      const result = await api.linkProjectWorkspace(id);
      setWorkspace(result);
      setError(!result.ok);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  if (!workspace) return <p className="help" role="status">{es ? "Cargando proyecto compartido…" : "Loading shared project…"}</p>;

  return <>
    {workspace.uri && <span ref={attachLinks} key={workspace.uri} className="flex items-center">
      <a className="btn" href={workspace.uri}>{es ? "Abrir proyecto en Atlas" : "Open project in Atlas"}</a>
    </span>}
    {!workspace.linked && (
      <button type="button" className="btn" disabled={busy} onClick={link}>
        {busy ? (es ? "Enlazando…" : "Linking…")
          : workspace.uri ? (es ? "Completar el enlace en Atlas" : "Finish linking in Atlas")
            : (es ? "Crear proyecto en Atlas" : "Create project in Atlas")}
      </button>
    )}
    {error && <p className="help basis-full" role="alert">
      {es ? "No se pudo completar el enlace con Atlas. Vuelve a intentarlo." : "Could not finish linking with Atlas. Try again."}
    </p>}
  </>;
}
