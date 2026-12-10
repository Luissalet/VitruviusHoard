import { useEffect, useRef } from "react";
import { conversationEntry } from "../canvas/canvasConversation.js";

// How long after an edit's presence the preview still shows that agent's cursor (the bridge's 4 s presence linger).
const PRESENCE_LINGER_MS = 4000;
// The window a repeated presence has to place the cursor again.
const FOLLOW_WINDOW_MS = 1500;

/**
 * The presence to send again once the preview shows `revision`, or null.
 *
 * An edit's presence points the agent's cursor at the element its change starts at, before the change is saved. The
 * live refresh can then replace or remove that element (a removed field, a replaced block), and the bridge only keeps
 * following a target that is still in the page. Sent again for the new revision, the same hint (source positions) places
 * the same cursor on the element now at that position, while the cursor is still on screen.
 */
export function followPresence(last, revision, now = Date.now()) {
  if (!last || !revision || last.revision === revision || now >= last.until) return null;
  return {
    type: "canvas/presence", id: "follow-" + last.id, actor: last.actor, target: last.target, revision,
    expires_at: now + FOLLOW_WINDOW_MS,
  };
}

export function presenceRecord(call, now = Date.now()) {
  if (call?.type !== "canvas/presence" || typeof call.id !== "string" || !call.target || typeof call.revision !== "string") return null;
  const expires = Number.isFinite(call.expires_at) ? call.expires_at : now;
  return { id: call.id, actor: call.actor, target: call.target, revision: call.revision, until: expires + PRESENCE_LINGER_MS };
}

// Vitruvius hosts a second Dock frame while its own Dock bridge remains a page.
export function useProjectCanvas(frameRef, projectId, previewUrl, revision, locale, onActivity) {
  const report = useRef(onActivity);
  report.current = onActivity;
  // The last edit presence of this project, kept across the frame's reconnections to the new revision.
  const presence = useRef(null);
  useEffect(() => {
    const frame = frameRef.current;
    if (!frame || !projectId || !previewUrl) return undefined;
    const origin = new URL(previewUrl, window.location.href).origin;
    const route = `/design/api/app-projects/${encodeURIComponent(projectId)}/canvas`;
    const pending = new Map();
    let events;
    let session;
    let selection;
    let sequence = 0;
    let lastSent;

    function publishSelection() {
      if (!session || !selection) return;
      const body = JSON.stringify(selection);
      if (body === lastSent) return;
      lastSent = body;
      void fetch(route + "/selection", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...selection, session, sequence: ++sequence }),
      }).catch(() => { if (lastSent === body) lastSent = undefined; });
    }

    function send(message) {
      frame.contentWindow?.postMessage({ hoardDock: 1, ...message }, origin);
    }

    function close() {
      events?.close();
      events = undefined;
      session = undefined;
      lastSent = undefined;
      pending.clear();
    }

    function greet() {
      close();
      try {
        if (frame.contentWindow?.location.href === "about:blank") return;
      } catch {
        // The frame has loaded its own preview origin.
      }
      send({ type: "dock/hello", host: "faustus", session: projectId, locale });
    }

    function onMessage(event) {
      const message = event.data;
      if (event.source !== frame.contentWindow || event.origin !== origin || message?.hoardDock !== 1) return;
      if (["dock/select", "dock/inspector-ready"].includes(message.type) && typeof message.selection_visible === "boolean" &&
          message.revision && Array.isArray(message.selection)) {
        selection = { revision: message.revision, selection: message.selection_visible ? message.selection : [] };
        publishSelection();
      }
      if (message.type === "dock/conversation") {
        const entry = conversationEntry(message.entry, projectId);
        if (entry) report.current?.(entry);
      }
      if (message.type === "dock/ready" && !events) {
        const follow = presence.current?.projectId === projectId ? followPresence(presence.current, revision) : null;
        if (follow) {
          presence.current = null;
          send(follow);
        }
        const query = revision ? "?revision=" + encodeURIComponent(revision) : "";
        events = new EventSource(route + "/events" + query);
        events.addEventListener("ready", (event) => {
          pending.clear();
          session = JSON.parse(event.data);
          lastSent = undefined;
          publishSelection();
          send({type: "inspect/report-selection"});
        });
        events.addEventListener("call", (event) => {
          if (!session) return;
          const call = JSON.parse(event.data);
          const edit = call.type === "canvas/presence";
          const tool = String(call.tool || "").replace(/^app_/, "");
          const action = call.type === "dock/call" && ["click", "fill", "select", "navigate", "scroll", "highlight"].includes(tool);
          const activity = edit || action ? {
            id: call.id, projectId, actor: call.actor, kind: edit ? "edit" : tool, revision: call.revision || revision,
            target: {
              ref: typeof call.args?.ref === "string" ? call.args.ref : undefined,
              ...call.change, ...(call.target || call.presence),
            },
            state: "active",
            expiresAt: edit ? call.expires_at : Date.now() + 47000,
          } : null;
          const record = edit ? presenceRecord(call) : null;
          if (record) presence.current = { ...record, projectId };
          if (call.id) pending.set(call.id, activity);
          if (activity) report.current?.(activity);
          send(call);
        });
        events.onerror = () => { session = undefined; pending.clear(); };
      }
      if (message.type === "dock/result" && session && pending.has(message.id)) {
        const activity = pending.get(message.id);
        pending.delete(message.id);
        if (activity && activity.kind !== "edit") {
          report.current?.({ ...activity, state: message.ok ? "done" : "failed", expiresAt: null });
        }
        void fetch(route + "/result", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session, id: message.id, ok: message.ok,
            result: message.result, error: message.error, discard_if_closed: true }),
        }).catch(() => {});
      }
    }

    window.addEventListener("message", onMessage);
    window.addEventListener("pagehide", close);
    window.addEventListener("pageshow", greet);
    frame.addEventListener("load", greet);
    greet();
    return () => {
      frame.removeEventListener("load", greet);
      window.removeEventListener("pageshow", greet);
      window.removeEventListener("pagehide", close);
      window.removeEventListener("message", onMessage);
      close();
    };
  }, [frameRef, projectId, previewUrl, revision, locale]);
}
