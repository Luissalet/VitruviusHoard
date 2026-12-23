import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api.js";

// The changes an agent proposed for a project and that still wait for a yes: see them, keep or discard them, undo, and
// choose whether the next ones are applied directly or wait.
const POLL = 3000;
const STALE = {
  es: { changed: "Has cambiado esto después", gone: "Ya no está en la página", ambiguous: "Hay varios sitios iguales", already: "Ya está así", dependency: "Depende de otro que no encaja" },
  en: { changed: "You changed this afterwards", gone: "It is no longer on the page", ambiguous: "Several places look the same", already: "It is already like this", dependency: "It depends on one that does not fit" },
};

export function useProposals({ projectId, revision, lang, notify, onRevision }) {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const stamp = useRef("");
  const load = useCallback(async () => {
    if (!projectId) return;
    try {
      const next = await api.appProjectProposals(projectId, lang);
      const key = JSON.stringify([next.project, next.revision, next.agent_edits, next.proposals]);
      if (key === stamp.current) return;
      stamp.current = key;
      setData(next);
    } catch { /* the next round tries again */ }
  }, [projectId, lang]);
  useEffect(() => { stamp.current = ""; setData(null); }, [projectId]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => { if (document.visibilityState === "visible") void load(); }, POLL);
    return () => clearInterval(timer);
  }, [load, revision]);
  const act = useCallback(async (work) => {
    setBusy(true);
    try {
      const out = await work();
      const lost = (out?.stale?.length || 0) + (out?.failed?.length || 0) + (out?.conflicts?.length || 0);
      if (lost) notify(lang === "es" ? `Cambios que ya no encajan: ${lost}. La página ha cambiado ahí.` : `Changes that no longer fit: ${lost}. The page changed there.`);
      stamp.current = "";
      await load();
      onRevision?.();
    } catch (error) { notify(error.message); } finally { setBusy(false); }
  }, [load, lang, notify, onRevision]);

  const own = data?.project === projectId ? data : null;
  const proposals = own?.proposals || [];
  const pending = proposals.flatMap((p) => p.changes.filter((c) => c.status === "pending").map((c) => ({ ...c, proposal: p.id })));
  const walk = pending.filter((c) => !(c.support && c.needed_by?.length));
  return {
    data: own, proposals, pending, walk, busy, mode: own?.agent_edits || "direct",
    decide: (change, what) => act(() => api.proposalDecide(change.proposal, { [what]: [change.id] })),
    decideAll: (id, what) => act(() => api.proposalDecide(id, { [what]: "all" })),
    explain: (change, why) => act(() => api.proposalWhy(change.proposal, { why, changes: [change.id] })),
    undo: (id) => act(() => api.proposalUndo(id)),
    setMode: (mode) => act(() => api.appProjectAgentEdits(projectId, mode)),
  };
}

/** Paints the waiting changes on the open preview, before or after. Returns which one is being looked at. */
export function useProposalPaint({ state, frameRef, frameKey, revision, send, lang }) {
  const [selected, setSelected] = useState("");
  const [view, setView] = useState("after");
  const paint = useRef(null);
  paint.current = (reveal = false) => {
    if (!state.data) return;
    send({ type: "inspect/proposals", revision: state.data.revision, lang, view, selected, held: "", reveal, files: state.data.files || {},
      items: state.pending.map(({ id, n, label, place, details, after, support }) => ({ id, n, label, place, details, after, support })) });
  };
  useEffect(() => { paint.current(); }, [state.data, view, lang, frameKey, revision]);
  useEffect(() => { paint.current(true); }, [selected]);
  useEffect(() => {
    const onMessage = (event) => {
      const frame = frameRef.current;
      if (!frame || event.source !== frame.contentWindow || event.data?.hoardDock !== 1) return;
      const { type, action, id } = event.data;
      if (type === "dock/inspector-ready") paint.current();
      if (type !== "dock/proposal") return;
      if (action === "select") setSelected(id);
      const change = state.pending.find((c) => c.id === id);
      if (change && (action === "keep" || action === "discard")) void state.decide(change, action);
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  });
  return { selected, setSelected, view, setView };
}

const asked = (p) => (p.request && !p.changes.some((c) => p.request.startsWith(c.label)) ? p.request : "");
const agentName = (value, es) => (value ? value[0].toUpperCase() + value.slice(1) : es ? "Un agente" : "An agent");

function Detail({ row }) {
  const name = row.name || row.property || row.attribute;
  return <div className="help break-words"><b>{name}</b>{" "}
    {row.before !== null && row.before !== undefined && <del>{row.before || "–"}</del>}{" "}
    {row.after !== null && row.after !== undefined && <span style={{ color: "var(--ink)" }}>→ {row.after || "–"}</span>}
  </div>;
}

function WhyNot({ change, state, es }) {
  const [text, setText] = useState("");
  useEffect(() => { setText(""); }, [change?.id]);
  if (!change) return null;
  if (change.why) return <p className="help">{es ? "Descartado:" : "Discarded:"} {change.why}</p>;
  return <form className="flex gap-2 flex-wrap items-end mt-2" onSubmit={(event) => { event.preventDefault(); if (text.trim()) void state.explain(change, text.trim()); }}>
    <label className="label flex-1 min-w-0">{es ? `Por qué no el ${change.n}` : `Why not ${change.n}`}<input className="field" value={text} maxLength={400} onChange={(event) => setText(event.target.value)} /></label>
    <button type="submit" className="btn btn-sm" disabled={!text.trim() || state.busy}>{es ? "Guardar" : "Save"}</button>
  </form>;
}

export function ModeChoice({ state, es }) {
  return <div className="flex gap-2 items-center flex-wrap" role="group" aria-label={es ? "Los cambios del asistente" : "The assistant's changes"}>
    <span className="help">{es ? "Los cambios del asistente" : "The assistant's changes"}</span>
    <button type="button" className={`btn btn-sm ${state.mode === "direct" ? "btn-active" : ""}`} aria-pressed={state.mode === "direct"} disabled={state.busy || !state.data} onClick={() => state.setMode("direct")}>{es ? "Se aplican solos" : "Are applied"}</button>
    <button type="button" className={`btn btn-sm ${state.mode === "propose" ? "btn-active" : ""}`} aria-pressed={state.mode === "propose"} disabled={state.busy || !state.data} onClick={() => state.setMode("propose")}>{es ? "Esperan tu sí" : "Wait for your yes"}</button>
  </div>;
}

const TYPING = "input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],[role=menu],dialog,[aria-modal=true],.hoard-copilot";

/** With the list on show: J and K walk the waiting changes, A keeps the one being looked at, X discards it, Z undoes. */
function useProposalKeys(state, paint) {
  const list = useRef(null);
  const next = useRef("");
  const look = (id) => {
    const card = id && list.current?.querySelector(`[data-change="${CSS.escape(id)}"]`);
    if (!card) return false;
    card.focus();
    card.scrollIntoView({ block: "nearest" });
    paint?.setSelected(id);
    return true;
  };
  useEffect(() => { if (next.current && !state.busy && look(next.current)) next.current = ""; }, [state.data, state.busy]);
  useEffect(() => {
    const onKey = (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented || !list.current?.offsetParent) return;
      if (event.composedPath().some((node) => node.matches?.(TYPING))) return;
      const key = event.key.toLowerCase();
      if (!["j", "k", "a", "x", "z"].includes(key)) return;
      event.preventDefault();
      if (state.busy || event.repeat) return;
      if (key === "z") {
        const last = state.proposals.findLast((p) => p.counts.kept || p.counts.discarded);
        if (last) void state.undo(last.id);
        return;
      }
      const cards = [...list.current.querySelectorAll('[data-change][data-status="pending"]')];
      const ids = cards.map((card) => card.dataset.change);
      const at = ids.indexOf(document.activeElement?.closest?.("[data-change]")?.dataset.change || paint?.selected);
      if (key === "j" || key === "k") {
        if (ids.length) look(ids[at < 0 ? 0 : (at + (key === "j" ? 1 : ids.length - 1)) % ids.length]);
        return;
      }
      const change = state.walk.find((c) => c.id === ids[at]);
      if (!change) return;
      next.current = ids[at + 1] || ids[at - 1] || "";
      void state.decide(change, key === "a" ? "keep" : "discard");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return list;
}

export function ProposalList({ state, es, paint }) {
  const list = useProposalKeys(state, paint);
  if (!state.data) return <p className="help">{es ? "Cargando…" : "Loading…"}</p>;
  if (!state.proposals.length) return <p className="help">{es ? "Nada por decidir." : "Nothing to decide."}</p>;
  return <div ref={list} className="flex flex-col gap-4" data-testid="proposal-list">
    {paint && state.pending.length > 0 && <div className="flex gap-2 items-center flex-wrap" role="group" aria-label={es ? "Ver la página" : "See the page"}>
      <span className="help">{es ? "En la página" : "On the page"}</span>
      {[["before", es ? "Antes" : "Before"], ["after", es ? "Después" : "After"]].map(([id, label]) =>
        <button key={id} type="button" className={`btn btn-sm ${paint.view === id ? "btn-active" : ""}`} aria-pressed={paint.view === id} onClick={() => paint.setView(id)}>{label}</button>)}
    </div>}
    {state.proposals.map((p) => {
      const rows = p.changes.filter((c) => (c.status === "pending" || c.status === "stale") && !(c.support && c.needed_by?.length));
      const decided = p.changes.filter((c) => c.status === "kept" || c.status === "discarded");
      const last = decided.filter((c) => c.status === "discarded" && c.decided_at).sort((x, y) => (x.decided_at < y.decided_at ? 1 : -1))[0];
      return <section key={p.id} className="flex flex-col gap-2 min-w-0" aria-label={p.request || p.title}>
        <p className="break-words"><b>{agentName(p.agent, es)}</b>{asked(p) && <> · {asked(p)}</>}{p.summary && <span className="help block">{p.summary}</span>}
          {p.status === "open" && <span className="chip">{es ? "Trabajando" : "Working"}</span>}</p>
        {p.counts.pending > 0 && <div className="flex gap-2 flex-wrap">
          <button type="button" className="btn btn-sm btn-primary" disabled={state.busy} onClick={() => state.decideAll(p.id, "keep")}>{es ? "Conservar todo" : "Keep all"}</button>
          <button type="button" className="btn btn-sm" disabled={state.busy} onClick={() => state.decideAll(p.id, "discard")}>{es ? "Descartar todo" : "Discard all"}</button>
        </div>}
        {rows.map((c) => <div key={c.id} className="card min-w-0" data-status={c.status} data-change={c.id} tabIndex={-1}>
          {paint && c.status === "pending"
            ? <button type="button" className="btn-link break-words text-left" aria-pressed={paint.selected === c.id} onClick={() => paint.setSelected(c.id)}>{c.n}. {c.label}</button>
            : <b className="break-words">{c.n}. {c.label}</b>}
          {c.reason && <p className="help break-words">{c.reason}</p>}
          {c.details.slice(0, 8).map((d, i) => <Detail key={i} row={d} />)}
          {!c.details.length && c.place?.kind === "text" && <Detail row={{ attribute: es ? "texto" : "text", before: c.before, after: c.after }} />}
          {c.op === "call" && <p className="help">{c.tool}</p>}
          {c.status === "stale" ? <p className="chip chip-amber chip-wrap mt-2">{STALE[es ? "es" : "en"][c.stale_reason] || c.stale_reason}</p> : <div className="flex gap-2 flex-wrap mt-2">
            <button type="button" className="btn btn-sm" disabled={state.busy} onClick={() => state.decide({ ...c, proposal: p.id }, "keep")}>{es ? "Conservar" : "Keep"}</button>
            <button type="button" className="btn btn-sm" disabled={state.busy} onClick={() => state.decide({ ...c, proposal: p.id }, "discard")}>{es ? "Descartar" : "Discard"}</button>
          </div>}
        </div>)}
        <WhyNot change={last && { ...last, proposal: p.id }} state={state} es={es} />
        {decided.length > 0 && <div className="flex gap-2 items-center flex-wrap">
          <span className="help">{es ? `Conservados: ${p.counts.kept} · descartados: ${p.counts.discarded}` : `Kept: ${p.counts.kept} · discarded: ${p.counts.discarded}`}</span>
          <button type="button" className="btn btn-sm" disabled={state.busy} onClick={() => state.undo(p.id)}>{es ? "Deshacer lo último" : "Undo the last"}</button>
        </div>}
      </section>;
    })}
  </div>;
}

/** Waiting changes per project id, for the list of projects. */
export function useWaiting() {
  const [waiting, setWaiting] = useState({});
  useEffect(() => {
    let live = true;
    const read = () => api.proposals({ limit: 200 }).then((found) => {
      const next = {};
      for (const p of found.proposals || []) {
        const id = /^hoard:\/\/vitruvius\/project\/(.+)$/.exec(p.uri || "")?.[1];
        if (id && p.counts?.pending) next[id] = (next[id] || 0) + p.counts.pending;
      }
      if (live) setWaiting(next);
    }).catch(() => {});
    read();
    const timer = setInterval(read, 10000);
    return () => { live = false; clearInterval(timer); };
  }, []);
  return waiting;
}
