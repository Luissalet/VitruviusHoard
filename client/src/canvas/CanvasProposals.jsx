import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useMedia } from "./useMedia.js";
import "./proposals.css";

// What an agent proposes for the open application. The changes are painted on the page itself (canvas-proposals.js); here are the
// list with their reasons, the decisions and the keys: J and K walk them, A keeps, X discards, Z undoes.
const POLL = 2500;
const TYPING = "input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],dialog,[aria-modal=true],.hoard-copilot";

export function useCanvasProposals({ projectId, revision, frameRef, frameKey, send, lang, notify, site, onRevision, onArrive }) {
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState("");
  const [view, setView] = useState("after");
  const [held, setHeld] = useState("");
  const [busy, setBusy] = useState(false);
  const es = lang === "es";
  const stamp = useRef("");
  const arrive = useRef(onArrive);
  arrive.current = onArrive;

  const load = useCallback(async () => {
    if (!projectId) return;
    try {
      const next = await api.appProjectProposals(projectId, lang);
      const key = JSON.stringify([next.revision, next.agent_edits, next.proposals]);
      if (key === stamp.current) return;
      const known = new Set(JSON.parse(stamp.current || "[0,0,[]]")[2].map((p) => p.id));
      stamp.current = key;
      setData(next);
      if (next.proposals.some((p) => !known.has(p.id) && p.counts.pending)) arrive.current?.();
    } catch { /* the next round tries again */ }
  }, [projectId, lang]);

  useEffect(() => { stamp.current = ""; setData(null); setSelected(""); setView("after"); setHeld(""); }, [projectId]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => { if (document.visibilityState === "visible") void load(); }, POLL);
    return () => clearInterval(timer);
  }, [load, revision]);

  const proposals = data?.proposals || [];
  const changes = useMemo(() => proposals.flatMap((p) => p.changes.map((c) => ({ ...c, proposal: p.id }))), [data]);
  const pending = changes.filter((c) => c.status === "pending");
  const walk = pending.filter((c) => !(c.support && c.needed_by?.length));
  const current = pending.find((c) => c.id === selected) || null;
  useEffect(() => { if (walk.length && !walk.some((c) => c.id === selected)) setSelected(walk[0].id); if (!walk.length && selected) setSelected(""); }, [data]);

  const paint = useCallback((reveal = false) => {
    send({ type: "inspect/proposals", revision: data?.revision, lang, view, selected, held, reveal, files: data?.files || {},
      items: pending.map(({ id, n, label, place, details, after, support }) => ({ id, n, label, place, details, after, support })) });
  }, [data, view, selected, held, lang, send]);
  const latest = useRef(paint);
  latest.current = paint;
  useEffect(() => { paint(); }, [data, view, selected, held, frameKey, revision]);

  const act = useCallback(async (work) => {
    setBusy(true);
    try {
      const out = await work();
      const lost = (out?.stale?.length || 0) + (out?.failed?.length || 0) + (out?.conflicts?.length || 0);
      if (lost) notify(es ? `${lost === 1 ? "Un cambio ya no encaja" : `${lost} cambios ya no encajan`}: la página ha cambiado ahí.` : `${lost === 1 ? "One change no longer fits" : `${lost} changes no longer fit`}: the page changed there.`);
      stamp.current = "";
      await load();
      onRevision?.();
    } catch (error) { notify(error.message); } finally { setBusy(false); }
  }, [load, es, notify, onRevision]);

  // A change of another page is seen by going there.
  const elsewhere = (change) => { const page = change && site?.site?.pages.find((p) => p.file === change.file && !p.collection); return page && page.path !== site.here ? page : null; };
  const pick = (id) => { setSelected(id); const page = elsewhere(pending.find((c) => c.id === id)); if (page) site.open(page.path); };
  const follow = useRef("");
  useEffect(() => { const id = follow.current; follow.current = ""; if (id) pick(id); }, [revision]);

  const next = (id) => { const i = walk.findIndex((c) => c.id === id); return (walk[i + 1] || walk[i - 1])?.id || ""; };
  const decide = (change, what) => {
    const after = next(change.id);
    follow.current = what === "keep" ? after : "";       // what is kept arrives with a new revision, and the page is opened then
    void act(() => api.proposalDecide(change.proposal, { [what]: [change.id] }));
    if (what === "keep") setSelected(after); else pick(after);
  };
  const explain = (change, why) => act(() => api.proposalWhy(change.proposal, { why, changes: [change.id] }));
  const decideAll = (proposal, what) => act(() => api.proposalDecide(proposal, { [what]: "all" }));
  const undo = (proposal) => act(() => api.proposalUndo(proposal || proposals[0]?.id));
  const step = (by) => { if (!walk.length) return; const i = walk.findIndex((c) => c.id === selected); pick(walk[(i + by + walk.length) % walk.length].id); };
  const setMode = (mode) => act(() => api.appProjectAgentEdits(projectId, mode));

  const key = useRef(null);
  key.current = (name) => {
    if (busy) return;
    if (name === "j") step(1); else if (name === "k") step(-1);
    else if (name === "a" && current) decide(current, "keep"); else if (name === "x" && current) decide(current, "discard");
    else if (name === "z") void undo();
  };
  useEffect(() => {
    if (!proposals.length) return undefined;
    const onKey = (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented || event.composedPath().some((n) => n.matches?.(TYPING))) return;
      const name = event.key.toLowerCase();
      if ("jkaxz".includes(name) && name.length === 1) { event.preventDefault(); key.current(name); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [proposals.length > 0]);

  useEffect(() => {
    const onMessage = (event) => {
      const frame = frameRef.current;
      if (!frame || event.source !== frame.contentWindow || event.data?.hoardDock !== 1) return;
      const { type, action, id } = event.data;
      if (type === "dock/inspector-ready") latest.current();
      if (type !== "dock/proposal") return;
      if (action === "select") setSelected(id);
      if (action === "key") key.current(event.data.key);
      if (action === "keep" || action === "discard") { const change = pending.find((c) => c.id === id); if (change) decide(change, action); }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  });

  return { data, proposals, changes, pending, walk, selected, current, pick, elsewhere, view, setView, setHeld, busy, decide, decideAll, explain, undo, step, setMode, mode: data?.agent_edits || "propose" };
}

// With nothing asked, the request is only the names of the changes, and those are listed already.
const asked = (p) => (p.request && !p.changes.some((c) => p.request.startsWith(c.label)) ? p.request : "");
const agentName = (value, es) => (value ? value[0].toUpperCase() + value.slice(1) : es ? "Un agente" : "An agent");

/** Over the page: who asks, what for, how many are left, and before or after. */
export function ProposalBar({ state, es, show }) {
  const { proposals, walk, view, setView, busy } = state;
  const open = proposals.filter((p) => p.counts.pending);
  if (!open.length) return null;
  const first = open[0];
  const n = walk.length;
  return <div className="proposal-bar h-aviso" data-testid="proposal-bar">
    <button type="button" className="proposal-bar-text" onClick={() => { show(); if (state.current) state.pick(state.current.id); }} title={first.request}>
      <b>{es ? `${agentName(first.agent, es)} propone ${n} ${n === 1 ? "cambio" : "cambios"}` : `${agentName(first.agent, es)} proposes ${n} ${n === 1 ? "change" : "changes"}`}</b>
      {asked(first) && <span data-look="content">{asked(first)}</span>}
    </button>
    <div className="h-seg" role="group" aria-label={es ? "Ver la página" : "See the page"}>
      <button type="button" aria-pressed={view === "before"} onClick={() => setView("before")}>{es ? "Antes" : "Before"}</button>
      <button type="button" aria-pressed={view === "after"} onClick={() => setView("after")}>{es ? "Después" : "After"}</button>
    </div>
    <button type="button" className="h-btn h-btn-0" disabled={busy} onClick={() => state.decideAll(first.id, "discard")}>{es ? "Descartar todo" : "Discard all"}</button>
    <button type="button" className="h-btn" disabled={busy} onClick={() => state.decideAll(first.id, "keep")}>{es ? "Conservar todo" : "Keep all"}</button>
  </div>;
}

function Detail({ row }) {
  const name = row.name || row.property || row.attribute;
  const colour = (v) => typeof v === "string" && /^(#|rgb|hsl|okl)/.test(v.trim()) && <i className="proposal-colour" data-look="data" style={{ background: v }}/>;
  return <div className="proposal-detail"><span>{name}</span>
    {row.before !== null && row.before !== undefined && <del>{colour(row.before)}{row.before || "–"}</del>}
    {row.after !== null && row.after !== undefined && <ins>{colour(row.after)}{row.after || "–"}</ins>}
  </div>;
}

const STALE = {
  es: { changed: "Has cambiado esto después", gone: "Ya no está en la página", ambiguous: "Hay varios sitios iguales", already: "Ya está así", dependency: "Depende de otro que no encaja" },
  en: { changed: "You changed this afterwards", gone: "It is no longer on the page", ambiguous: "Several places look the same", already: "It is already like this", dependency: "It depends on one that does not fit" },
};

/** The side list: every change with its reason and what it was, in the order of the page. */
export function ProposalPanel({ state, es }) {
  const { proposals, selected, pick, elsewhere, busy, setHeld } = state;
  const touch = useMedia("(pointer:coarse)");
  const list = useRef(null);
  useEffect(() => { list.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" }); }, [selected]);
  if (!proposals.length) return <div className="h-vacio"><b>{es ? "Nada por decidir" : "Nothing to decide"}</b></div>;
  return <div ref={list} className="proposal-panel" data-testid="proposal-panel">
    {proposals.map((p) => {
      const decided = p.changes.filter((c) => c.status === "kept" || c.status === "discarded");
      const rows = p.changes.filter((c) => (c.status === "pending" || c.status === "stale") && !(c.support && c.needed_by?.length));
      return <section key={p.id} aria-label={p.request || p.title}>
        <header><b>{agentName(p.agent, es)}</b>{asked(p) && <span data-look="content">{asked(p)}</span>}{p.summary && <p>{p.summary}</p>}
          {p.status === "open" && <span className="h-ins h-ins-on">{es ? "Trabajando" : "Working"}</span>}</header>
        {rows.map((c) => <div key={c.id} className="proposal-row" aria-current={c.id === selected} data-status={c.status}>
          <button type="button" className="proposal-pick" onClick={() => pick(c.id)} disabled={c.status === "stale"}><span>{c.n}</span><b data-look="content">{c.label}</b>{elsewhere(c) && <small>{elsewhere(c).title}</small>}</button>
          {c.reason && <p className="proposal-reason">{c.reason}</p>}
          {c.status === "stale" ? <p className="proposal-stale">{STALE[es ? "es" : "en"][c.stale_reason] || c.stale_reason}</p> : c.id === selected && <>
            {c.details.slice(0, 8).map((d, i) => <Detail key={i} row={d}/>)}
            {!c.details.length && c.place?.kind === "text" && <Detail row={{ attribute: es ? "texto" : "text", before: c.before, after: c.after }}/>}
            {c.op === "call" && <p className="proposal-reason">{c.tool}</p>}
            <div className="proposal-actions">
              <button type="button" className="h-btn h-btn-0 h-btn-s" onPointerDown={() => setHeld(c.id)} onPointerUp={() => setHeld("")} onPointerLeave={() => setHeld("")}
                onKeyDown={(e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); setHeld(c.id); } }} onKeyUp={() => setHeld("")} onBlur={() => setHeld("")}
                title={es ? "Mantén pulsado para ver cómo estaba" : "Hold to see how it was"}>{es ? "Ver antes" : "See before"}</button>
              <button type="button" className="h-btn h-btn-s" disabled={busy} onClick={() => state.decide({ ...c, proposal: p.id }, "discard")}>{es ? "Descartar" : "Discard"}{!touch && <kbd className="h-tecl">X</kbd>}</button>
              <button type="button" className="h-btn h-btn-s" disabled={busy} onClick={() => state.decide({ ...c, proposal: p.id }, "keep")}>{es ? "Conservar" : "Keep"}{!touch && <kbd className="h-tecl">A</kbd>}</button>
            </div></>}
        </div>)}
        <WhyNot change={decided.filter((c) => c.status === "discarded" && c.decided_at).sort((x, y) => (x.decided_at < y.decided_at ? 1 : -1))[0]} proposal={p.id} state={state} es={es}/>
        {decided.length > 0 && <footer><span>{es ? `${p.counts.kept} ${p.counts.kept === 1 ? "conservado" : "conservados"}, ${p.counts.discarded} ${p.counts.discarded === 1 ? "descartado" : "descartados"}` : `${p.counts.kept} kept, ${p.counts.discarded} discarded`}</span>
          <button type="button" className="h-btn h-btn-0 h-btn-s" disabled={busy} onClick={() => state.undo(p.id)}>{es ? "Deshacer lo último" : "Undo the last"}</button></footer>}
      </section>;
    })}
  </div>;
}

/** The reason of the last discarded change, for whoever proposes next. */
function WhyNot({ change, proposal, state, es }) {
  const [text, setText] = useState("");
  useEffect(() => { setText(""); }, [change?.id]);
  if (!change) return null;
  if (change.why) return <p className="proposal-reason">{es ? "Descartado:" : "Discarded:"} {change.why}</p>;
  return <form className="proposal-why" onSubmit={(event) => { event.preventDefault(); if (text.trim()) void state.explain({ ...change, proposal }, text.trim()); }}>
    <label>{es ? `Por qué no el ${change.n}` : `Why not ${change.n}`}<input className="h-campo" value={text} maxLength={400} onChange={(event) => setText(event.target.value)}/></label>
    {text.trim() && <button type="submit" className="h-btn h-btn-s" disabled={state.busy}>{es ? "Guardar" : "Save"}</button>}
  </form>;
}

/** Whether the agent of the conversation proposes or changes the page directly. */
export function AgentEditsChoice({ state, es }) {
  return <div className="agent-edits"><span>{es ? "Lo que cambia el agente" : "What the agent changes"}</span>
    <div className="h-seg" role="group" aria-label={es ? "Lo que cambia el agente" : "What the agent changes"}>
      <button type="button" aria-pressed={state.mode === "propose"} disabled={state.busy} onClick={() => state.setMode("propose")}>{es ? "Lo propone" : "Is proposed"}</button>
      <button type="button" aria-pressed={state.mode === "direct"} disabled={state.busy} onClick={() => state.setMode("direct")}>{es ? "Se aplica" : "Is applied"}</button>
    </div></div>;
}
