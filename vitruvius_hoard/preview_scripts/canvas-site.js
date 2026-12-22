// What a page needs from the canvas when it belongs to a site: the copies of a linked piece, the thread that links an
// element to another page, and the two-finger gestures. Loaded only into the owned preview, like the rest of the canvas.
(() => {
  const PIECE = "data-piece", COPY = "data-copy", RECORD = "data-record", SLOT = "data-slot", OWN = "data-own", LIST = "data-list";
  const quoted = (value) => String(value).replace(/["\\]/g, "\\$&");
  const words = (value) => String(value || "").split(/\s+/).filter(Boolean);

  /** The linked piece, the list and the address of an element, for the panel and for the agents. */
  function siteOf(element, ref) {
    const found = {};
    const holder = element.closest?.(`[${PIECE}]`);
    if (holder) {
      const keeper = element.closest(`[${OWN}]`);
      const outer = holder.parentElement?.closest(`[${PIECE}]`);
      found.linked = {
        piece: holder.getAttribute(PIECE), copy: holder.getAttribute(COPY) || "", record: holder.getAttribute(RECORD) || "",
        root: holder === element, holder: ref(holder), slot: element.getAttribute(SLOT) || "",
        own: keeper && holder.contains(keeper) ? words(keeper.getAttribute(OWN)) : [],
        ...(keeper && holder.contains(keeper) && keeper !== element ? { keeper: ref(keeper) } : {}),
        ...(outer ? { inside: outer.getAttribute(PIECE) } : {}),
      };
    } else if (element.closest?.("[data-was]")) {
      const loose = element.closest("[data-was]");
      found.loose = { piece: loose.getAttribute("data-was"), holder: ref(loose) };
    }
    const list = element.closest?.(`[${LIST}]`);
    if (list) {
      found.list = { collection: list.getAttribute(LIST), piece: list.getAttribute("data-list-piece") || "", root: list === element, holder: ref(list),
        show: Number(list.getAttribute("data-list-show")) || 0, sort: list.getAttribute("data-list-sort") || "",
        only: list.getAttribute("data-list-only") || "", skip: words(list.getAttribute("data-list-skip")) };
    }
    const link = element.closest?.("a[href]") || (element.querySelectorAll?.("a[href]").length === 1 ? element.querySelector("a[href]") : null);
    if (link) found.link = { href: link.getAttribute("href"), self: link === element, bound: link.hasAttribute("data-go") };
    return found;
  }

  window.installCanvasSite = function ({ root, post, ui, getSelection, ref, label, active, host, es, repaint, cancelGesture, menuAt }) {
    const layer = document.createElement("div");
    layer.setAttribute("aria-hidden", "true");
    layer.innerHTML = `<style>
      .linked-copy{position:fixed;box-sizing:border-box;pointer-events:none;border:1px dashed #3559b7;border-width:calc(1px * var(--k, 1))}
      .linked-copy[data-own]{border-style:dotted;border-color:#8a5315}
      .linked-name{position:fixed;pointer-events:none;white-space:nowrap;font:600 11px/15px system-ui,sans-serif;color:#fff;background:#3559b7;
        padding:0 5px;border-radius:3px;transform:scale(var(--k, 1));transform-origin:0 0}
    </style><div></div>`;
    root.append(layer);
    const drawings = layer.lastElementChild;
    let pieces = {}, showAll = false;

    function frame(element, own) {
      const r = element.getBoundingClientRect();
      if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) return;
      const box = document.createElement("div");
      box.className = "linked-copy";
      if (own) box.setAttribute("data-own", "");
      Object.assign(box.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
      drawings.append(box);
      return r;
    }
    function paint() {
      drawings.replaceChildren();
      if (!active()) return;
      const chosen = getSelection().map((element) => element.closest?.(`[${PIECE}]`)).filter(Boolean);
      const keys = new Set(chosen.map((element) => element.getAttribute(PIECE)));
      if (!keys.size && !showAll) return;
      for (const copy of document.querySelectorAll(showAll ? `[${PIECE}]` : [...keys].map((key) => `[${PIECE}="${quoted(key)}"]`).join(","))) {
        const r = frame(copy, false);
        if (r && showAll && !copy.parentElement?.closest(`[${PIECE}]`)) {
          const name = document.createElement("div");
          name.className = "linked-name";
          name.textContent = pieces[copy.getAttribute(PIECE)]?.name || copy.getAttribute(PIECE);
          Object.assign(name.style, { left: r.left + "px", top: Math.max(0, r.top) + "px" });
          drawings.append(name);
        }
        for (const kept of copy.querySelectorAll(`[${OWN}]`)) frame(kept, true);
      }
    }

    // ---- the thread from an element to a page
    let thread = null;
    function begin(event, button) {
      const element = getSelection()[0];
      if (!element || event.button !== 0) return;
      thread = { id: event.pointerId, x: event.clientX, y: event.clientY, started: false, target: ref(element), label: label(element) };
      try { button.setPointerCapture(event.pointerId); } catch { /* a synthetic press has no pointer to hold */ }
    }
    const say = (phase, event) => post("dock/link-drag", { phase, x: event?.clientX, y: event?.clientY, target: thread.target, label: thread.label });
    function finish(event, cancelled) {
      if (!thread || (event && event.pointerId !== thread.id)) return false;
      const started = thread.started;
      if (started) {
        say(cancelled ? "cancel" : "end", event);
        post("dock/gesture", { phase: cancelled ? "cancel" : "end" });
      }
      thread = null;
      return started;
    }
    addEventListener("pointermove", (event) => {
      if (thread?.id !== event.pointerId) return;
      if (!thread.started && Math.hypot(event.clientX - thread.x, event.clientY - thread.y) < ui(5)) return;
      if (!thread.started) {
        thread.started = true;
        post("dock/gesture", { phase: "start" });
        say("start", { clientX: thread.x, clientY: thread.y });
      }
      say("move", event);
    }, true);
    let justLinked = 0;
    // The inspector swallows every press on the page before other listeners see it: it hands the release over.
    function release(event) {
      if (!thread || !["pointerup", "pointercancel"].includes(event.type)) return false;
      const ended = finish(event, event.type === "pointercancel");
      if (ended) justLinked = Date.now();
      return ended;
    }
    addEventListener("pointercancel", release, true);
    addEventListener("keydown", (event) => {
      if (thread?.started && event.key === "Escape") { event.preventDefault(); event.stopImmediatePropagation(); finish(null, true); }
    }, true);

    // ---- two fingers: zoom and move the desk. Screen coordinates do not change when the canvas scales this frame.
    let fingers = false, pinch = null, sent = 0, hold = 0, touched = null;
    const between = ({ 0: a, 1: b }) => ({ sx: (a.screenX + b.screenX) / 2, sy: (a.screenY + b.screenY) / 2,
      x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2, d: Math.hypot(a.screenX - b.screenX, a.screenY - b.screenY) || 1 });
    addEventListener("touchstart", (event) => {
      if (!host()) return;
      clearTimeout(hold);
      if (event.touches.length === 2 && fingers) {
        event.preventDefault();
        event.stopImmediatePropagation();
        cancelGesture();
        finish(null, true);
        pinch = between(event.touches);
        post("dock/pinch", { phase: "start", x: pinch.x, y: pinch.y });
      } else if (event.touches.length === 1 && active()) {
        const { clientX, clientY } = event.touches[0];
        touched = { x: clientX, y: clientY };
        hold = setTimeout(() => { if (touched && Date.now() - lastMenu > 900) menuAt(touched); touched = null; }, 620);
      }
    }, { capture: true, passive: false });
    let lastMenu = 0;
    addEventListener("contextmenu", () => { lastMenu = Date.now(); clearTimeout(hold); }, true);
    addEventListener("touchmove", (event) => {
      if (touched && event.touches.length === 1 && Math.hypot(event.touches[0].clientX - touched.x, event.touches[0].clientY - touched.y) > ui(8)) {
        clearTimeout(hold);
        touched = null;
      }
      if (!pinch || event.touches.length < 2) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const now = between(event.touches);
      if (sent) return;
      sent = requestAnimationFrame(() => { sent = 0; });
      post("dock/pinch", { phase: "move", ratio: now.d / pinch.d, dx: now.sx - pinch.sx, dy: now.sy - pinch.sy });
    }, { capture: true, passive: false });
    const lift = (event) => {
      clearTimeout(hold);
      touched = null;
      if (!pinch || event.touches.length >= 2) return;
      pinch = null;
      post("dock/pinch", { phase: "end" });
    };
    addEventListener("touchend", lift, true);
    addEventListener("touchcancel", lift, true);

    return {
      paint,
      begin,
      release,
      /** A press that ended a thread is not a click on what was under it. */
      suppress: () => Date.now() - justLinked < 150,
      nameOf(element) {
        const key = element.getAttribute?.(PIECE);
        if (!key || !pieces[key]) return "";
        const { name, pages = 0, copies = 0 } = pieces[key];
        const spanish = es();
        return pages > 1 ? `${name}, ${spanish ? `en ${pages} páginas` : `on ${pages} pages`}`
          : copies > 1 ? `${name}, ${copies} ${spanish ? "copias" : "copies"}` : name;
      },
      message(data) {
        if (data.type === "inspect/site") {
          if (data.pieces && typeof data.pieces === "object") pieces = data.pieces;
          showAll = data.show === true;
          fingers = data.fingers === true;
          repaint();
        }
        if (data.type === "inspect/pan" && Number.isFinite(data.y)) scrollBy({ top: data.y, behavior: "instant" });
      },
    };
  };
  window.installCanvasSite.describe = siteOf;
})();
