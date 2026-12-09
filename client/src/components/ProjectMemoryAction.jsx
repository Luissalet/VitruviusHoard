import React, { useState } from "react";
import { api } from "../api.js";

export default function ProjectMemoryAction({ id, lang }) {
  const es = lang === "es";
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const publish = async () => {
    setBusy(true);
    setResult(null);
    try {
      setResult(await api.publishProjectMemory(id));
    } catch {
      setResult({ ok: false });
    } finally {
      setBusy(false);
    }
  };

  return <>
    <button className="btn" type="button" disabled={busy} onClick={publish}>
      {busy ? (es ? "Publicando…" : "Publishing…")
        : (es ? "Publicar ficha en la memoria central" : "Publish project to central memory")}
    </button>
    {result && <p className="help basis-full" role={result.ok || result.queued ? "status" : "alert"}>
      {result.ok ? (es ? "Ficha publicada en la memoria central." : "Project published to central memory.")
        : result.queued ? (es ? "Envío pendiente. Vuelve a pulsar para reintentarlo." : "Publication pending. Press again to retry.")
          : (es ? "No se pudo publicar la ficha. Vuelve a intentarlo." : "Could not publish the project. Try again.")}
    </p>}
  </>;
}
