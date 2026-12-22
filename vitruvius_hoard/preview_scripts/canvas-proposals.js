// Shows what an agent proposes on the page itself: each change on its element, before and after, to keep or discard.
// Nothing is written: the changes are painted over the page being served and taken off again. Loaded only into the owned
// preview, never into an export.
(() => {
  if (window.parent === window || window.__canvasProposals) return;
  const TEXT = {
    es: { keep: "Conservar", discard: "Descartar", before: "Antes", after: "Después", hold: "Mantén pulsado para ver cómo estaba", out: "Se quita", mark: "Cambio" },
    en: { keep: "Keep", discard: "Discard", before: "Before", after: "After", hold: "Hold to see how it was", out: "Removed", mark: "Change" },
  };
  let post = () => {}, words = TEXT.es, zoom = 1;
  let items = [], files = {}, view = "after", selected = "", held = "", revision = "";
  const applied = new Map();      // change id -> {els: marked elements, undo}
  const sheets = new Map();       // stylesheet file -> {link, style}
  let host = null, root = null, frame = 0, watch = null;
  const quote = value => String(value).replace(/["\\]/g, "\\$&");
  const at = source => source ? [...document.querySelectorAll(`[data-vsrc="${quote(source)}"]`)] : [];
  const plain = value => value.replace(/\s+/g, " ").trim();

  /* ---- painting one change; every painter answers how to take it off */
  const painters = {
    tag(place, item) {
      const els = at(place.at), back = [];
      for (const el of els) for (const d of item.details) {
        if (d.property) {
          const was = [el.style.getPropertyValue(d.property), el.style.getPropertyPriority(d.property)];
          back.push(() => was[0] ? el.style.setProperty(d.property, was[0], was[1]) : el.style.removeProperty(d.property));
          if (d.after === null || d.after === undefined) el.style.removeProperty(d.property);
          else el.style.setProperty(d.property, d.after.replace(/\s*!important$/, ""), /!important$/.test(d.after) ? "important" : "");
        } else if (d.attribute === "class") {
          const had = new Set((d.before || "").split(/\s+/).filter(Boolean)), has = new Set((d.after || "").split(/\s+/).filter(Boolean));
          const add = [...has].filter(c => !had.has(c) && !el.classList.contains(c)), drop = [...had].filter(c => !has.has(c) && el.classList.contains(c));
          el.classList.add(...add); el.classList.remove(...drop);
          back.push(() => { el.classList.remove(...add); el.classList.add(...drop); });
        } else if (!/\{\{/.test(d.after || "") && !/^on/i.test(d.attribute)) {
          const was = el.getAttribute(d.attribute);
          back.push(() => was === null ? el.removeAttribute(d.attribute) : el.setAttribute(d.attribute, was));
          d.after === null || d.after === undefined ? el.removeAttribute(d.attribute) : el.setAttribute(d.attribute, d.after);
        }
      }
      return { els, undo: () => back.reverse().forEach(f => f()) };
    },
    text(place) {
      const els = at(place.at), back = [];
      for (const el of els) {
        const runs = [...el.childNodes].filter(n => n.nodeType === 3 && n.nodeValue.trim());
        const node = runs.find(n => plain(n.nodeValue) === plain(place.before)) || (runs.length === 1 || !place.before ? runs[place.index] : null);
        const fresh = decode(place.after);
        if (node) {
          const was = node.nodeValue, lead = /^\s*/.exec(was)[0], tail = /\s*$/.exec(was)[0];
          node.nodeValue = place.before && was.includes(decode(place.before)) ? was.replace(decode(place.before), () => fresh) : lead + fresh + tail;
          back.push(() => { node.nodeValue = was; });
        } else if (!place.before) {
          const made = document.createTextNode(fresh); el.append(made); back.push(() => made.remove());
        }
      }
      return { els, undo: () => back.reverse().forEach(f => f()) };
    },
    nodes(place) {
      const parents = place.at ? at(place.at) : [document.body], els = [], gone = [], back = [];
      for (const parent of parents) {
        const inside = source => at(source).filter(el => el.parentElement === parent);
        const out = place.gone.flatMap(inside);
        const box = document.createElement("template");
        box.innerHTML = place.html;
        box.content.querySelectorAll("script").forEach(s => s.remove());
        const come = [...box.content.children];
        const prev = out[0] || inside(place.prev).at(-1), next = inside(place.next)[0];
        const spot = document.createComment("proposal");
        if (prev) prev.before(spot), out[0] || prev.after(spot); else if (next) next.before(spot); else parent.append(spot);
        spot.after(box.content);
        come.forEach(el => el.setAttribute("data-v-proposed", ""));
        // What goes stays on the page, faded, when nothing takes its place: a change nobody can see cannot be judged.
        for (const el of out) {
          const was = el.getAttribute("style");
          el.setAttribute("data-v-leaving", come.length ? "replaced" : "gone");
          if (come.length) el.style.setProperty("display", "none", "important");
          gone.push(el);
          back.push(() => { el.removeAttribute("data-v-leaving"); was === null ? el.removeAttribute("style") : el.setAttribute("style", was); });
        }
        els.push(...(come.length ? come : out));
        back.push(() => { come.forEach(el => el.remove()); spot.remove(); });
      }
      return { els, undo: () => back.reverse().forEach(f => f()) };
    },
    head(place) {
      if (!place.html || /<script/i.test(place.html)) return { els: [], undo() {} };
      const box = document.createElement("template");
      box.innerHTML = place.html;
      // A sheet that is proposed too is not saved yet: its text goes in instead of its address.
      const made = [...box.content.children].map(el => {
        const file = el.localName === "link" && Object.keys(files).find(name => new URL(el.getAttribute("href") || "", location.href).pathname.endsWith("/" + name));
        return file ? Object.assign(document.createElement("style"), { textContent: files[file] }) : el;
      });
      const into = /<svg/i.test(place.html) ? document.body : document.head;
      place.first ? into.prepend(...made) : into.append(...made);
      return { els: [], undo: () => made.forEach(el => el.remove()) };
    },
  };
  const decode = value => { const box = document.createElement("textarea"); box.innerHTML = value; return box.value; };

  function styles(shown) {
    for (const { link, style } of sheets.values()) { link.disabled = false; if (link.sheet) link.sheet.disabled = false; style.remove(); }
    sheets.clear();
    const byFile = new Map();
    for (const item of shown) if (item.place?.kind === "css") byFile.set(item.place.file, [...(byFile.get(item.place.file) || []), item]);
    for (const [file, list] of byFile) {
      const link = [...document.querySelectorAll('link[rel~="stylesheet"]')].find(l => new URL(l.href, location.href).pathname.endsWith("/" + file));
      if (!link || typeof files[file] !== "string") continue;
      let text = "", from = 0;
      for (const item of list.sort((a, b) => a.place.start - b.place.start)) { text += files[file].slice(from, item.place.start) + (item.after || ""); from = Math.max(from, item.place.end); }
      text += files[file].slice(from);
      const style = document.createElement("style");
      style.textContent = text.replace(/url\(\s*(["']?)(?!data:|https?:|\/|#)([^"')]+)\1\s*\)/g, (_m, _q, path) => `url("${new URL(path, link.href).href}")`);
      link.after(style);
      if (link.sheet) link.sheet.disabled = true;
      sheets.set(file, { link, style });
    }
  }

  function paint() {
    watch?.disconnect();
    for (const one of [...applied.values()].reverse()) one.undo();
    applied.clear();
    const shown = items.filter(item => item.place && (view === "after" ? held !== item.id : held === item.id));
    for (const item of shown) {
      try { if (painters[item.place.kind]) applied.set(item.id, painters[item.place.kind](item.place, item)); } catch (error) { console.warn("proposal", item.id, error); }
    }
    styles(shown);
    watch?.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "style", "hidden", "open"] });
    schedule();
  }

  /* ---- the marks */
  const CSS = `:host{all:initial;position:absolute;inset:0 0 auto 0;z-index:2147482000;pointer-events:none;font:500 calc(12.5px*var(--k,1))/1.3 "Radio Canada","Segoe UI",system-ui,sans-serif;color:#ecebe8}
.m{position:absolute;box-sizing:border-box;border:calc(1.5px*var(--k,1)) solid rgba(236,184,79,.55);border-radius:calc(3px*var(--k,1))}
.m[data-on]{border-color:#ecb84f;background:rgba(236,184,79,.05)}
.m[data-out]{border-style:dashed;border-color:rgba(224,112,95,.75)}
.n{position:absolute;pointer-events:auto;box-sizing:border-box;min-width:calc(18px*var(--k,1));height:calc(18px*var(--k,1));padding:0 calc(5px*var(--k,1));border:0;border-radius:calc(3px*var(--k,1));background:#ecb84f;color:#1d1503;font:600 calc(11.5px*var(--k,1))/calc(18px*var(--k,1)) inherit;cursor:pointer}
.n[data-out]{background:#e0705f;color:#1c0502}
.bar{position:absolute;box-sizing:border-box;pointer-events:auto;display:flex;align-items:center;gap:calc(4px*var(--k,1));height:calc(38px*var(--k,1));max-width:calc(100vw - 16px);padding:0 calc(5px*var(--k,1)) 0 calc(12px*var(--k,1));border-radius:calc(7px*var(--k,1));background:rgba(42,42,41,.97);box-shadow:inset 0 1px 0 rgba(255,255,255,.13),0 6px 18px rgba(0,0,0,.4),0 0 0 1px rgba(0,0,0,.6);white-space:nowrap}
.bar span{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;max-width:calc(280px*var(--k,1));margin-right:calc(6px*var(--k,1))}
.bar button{flex:none;height:calc(28px*var(--k,1));padding:0 calc(10px*var(--k,1));border:0;border-radius:calc(5px*var(--k,1));background:#3a3a39;color:inherit;font:inherit;cursor:pointer;box-shadow:inset 0 1px 0 rgba(255,255,255,.13),0 0 0 1px rgba(0,0,0,.55)}
.bar button:hover{background:#454543}.bar button:active{background:#2a2a29}
.bar .f{background:none;box-shadow:none;color:#c2c1bd}.bar .f:hover{background:rgba(255,255,255,.055)}
button:focus-visible{outline:calc(2px*var(--k,1)) solid #ecb84f;outline-offset:1px}
@media (pointer:coarse){.bar{height:calc(50px*var(--k,1))}.bar button{height:calc(40px*var(--k,1))}.n{min-width:calc(28px*var(--k,1));height:calc(28px*var(--k,1));line-height:calc(28px*var(--k,1))}}`;
  const PAGE = `[data-v-leaving=gone]{opacity:.32!important;filter:grayscale(1)!important;text-decoration:line-through!important}`;
  let pageStyle = null;

  function ensure() {
    if (host?.isConnected) return;
    host = document.createElement("div");
    host.setAttribute("data-v-live-layer", "proposals");
    root = host.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${CSS}</style><div id="marks"></div>`;
    document.documentElement.append(host);
    pageStyle ??= Object.assign(document.createElement("style"), { textContent: PAGE });
    document.head.append(pageStyle);
  }

  function schedule() { if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw(); }); }

  function targets(item) {
    const own = applied.get(item.id)?.els || [];
    if (own.length) return own;
    const place = item.place;
    if (!place) return [];
    if (place.kind === "css") return place.selectors.flatMap(s => { try { return [...document.querySelectorAll(s.replace(/::?[\w-]+(\([^)]*\))?/g, "") || "*")]; } catch { return []; } }).filter(seen).slice(0, 6);
    return place.kind === "nodes" ? (place.gone.length ? place.gone.flatMap(at) : [...at(place.prev), ...at(place.next)].slice(0, 1)) : at(place.at);
  }
  const seen = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };

  function draw() {
    if (!items.length) { host?.remove(); pageStyle?.remove(); host = null; return; }
    ensure();
    host.style.setProperty("--k", 1 / zoom);
    const marks = root.getElementById("marks");
    const parts = [], sx = scrollX, sy = scrollY, k = 1 / zoom, used = [];
    let bar = null;
    for (const item of items) {
      if (item.support && (!item.place || item.place.quiet)) continue;
      const found = targets(item).filter(seen);
      const out = item.place?.kind === "nodes" && !item.place.html && view === "after";
      found.slice(0, 8).forEach((el, i) => {
        const r = el.getBoundingClientRect(), g = 3 * k;
        parts.push(`<div class="m" ${item.id === selected ? "data-on" : ""} ${out ? "data-out" : ""} style="left:${r.left + sx - g}px;top:${r.top + sy - g}px;width:${r.width + 2 * g}px;height:${r.height + 2 * g}px"></div>`);
        if (i) return;
        let x = Math.max(0, Math.min(r.right + sx - 12 * k, document.documentElement.clientWidth + sx - 26 * k)), y = Math.max(0, r.top + sy - 12 * k);
        while (used.some(u => Math.abs(u[0] - x) < 20 * k && Math.abs(u[1] - y) < 18 * k)) x -= 22 * k;
        used.push([x, y]);
        parts.push(`<button class="n" type="button" data-id="${item.id}" ${out ? "data-out" : ""} aria-label="${words.mark} ${item.n}" style="left:${x}px;top:${y}px">${item.n}</button>`);
        if (item.id === selected) bar = { item, r, out };
      });
    }
    if (bar) {
      const { item, r, out } = bar;
      const below = r.bottom + sy + 8 * k, tall = matchMedia("(pointer:coarse)").matches ? 50 : 38, above = r.top + sy - (tall + 10) * k;
      const top = r.bottom + (tall + 22) * k < innerHeight || above < sy ? below : above;
      parts.push(`<div class="bar" role="toolbar" style="top:${top}px;left:${Math.max(sx + 8 * k, r.left + sx)}px"><span></span><button class="f" type="button" data-hold title="${words.hold}">${held === item.id ? words.after : words.before}</button><button type="button" data-do="discard">${words.discard}</button><button type="button" data-do="keep">${words.keep}</button></div>`);
    }
    const busy = root.activeElement?.closest?.(".bar") ? root.activeElement.dataset.do || "hold" : "";
    marks.innerHTML = parts.join("");
    const box = marks.querySelector(".bar");
    if (box) {
      box.querySelector("span").textContent = bar.item.label;
      const over = box.getBoundingClientRect().right - document.documentElement.clientWidth + 8 * k;
      if (over > 0) box.style.left = Math.max(sx + 8 * k, parseFloat(box.style.left) - over) + "px";
      if (busy) (busy === "hold" ? box.querySelector("[data-hold]") : box.querySelector(`[data-do="${busy}"]`))?.focus({ preventScroll: true });
    }
  }

  function press(event) {
    const node = event.composedPath().find(n => n instanceof HTMLButtonElement);
    if (!host || !node || node.getRootNode() !== root) return;
    event.preventDefault(); event.stopImmediatePropagation();
    if (event.type === "pointerdown" && node.hasAttribute("data-hold")) { hold(selected); return; }
    if (event.type !== "click") return;
    if (node.dataset.id) post("dock/proposal", { action: "select", id: node.dataset.id });
    else if (node.dataset.do) post("dock/proposal", { action: node.dataset.do, id: selected });
  }
  function hold(id) { if (held === id) return; held = id; paint(); post("dock/proposal", { action: "hold", id: id || null }); }
  addEventListener("pointerdown", press, true);
  addEventListener("click", press, true);
  addEventListener("pointerup", () => held && hold(""), true);
  addEventListener("pointercancel", () => held && hold(""), true);
  addEventListener("keydown", event => {
    if (!items.length || event.ctrlKey || event.metaKey || event.altKey || event.target.closest?.("input,textarea,select,[contenteditable]:not([contenteditable=false])")) return;
    if (/^[jkaxz]$/i.test(event.key)) { event.preventDefault(); event.stopPropagation(); post("dock/proposal", { action: "key", key: event.key.toLowerCase() }); }
  }, true);
  addEventListener("scroll", schedule, { capture: true, passive: true });
  addEventListener("resize", schedule);
  addEventListener("load", schedule, true);
  watch = new MutationObserver(schedule);

  function receive(data, send) {
    post = send;
    if (data.type === "inspect/zoom") { if (data.zoom > 0) { zoom = data.zoom; schedule(); } return; }
    words = TEXT[data.lang] || words;
    if (data.revision && data.revision !== revision_now()) return;     // painted when this page is the one the changes speak of
    const before = selected;
    items = data.items || []; files = data.files || {}; view = data.view || "after"; selected = data.selected || ""; held = data.held || ""; revision = data.revision || "";
    paint();
    if (selected && (selected !== before || data.reveal)) {
      const el = targets(items.find(i => i.id === selected) || {}).find(seen);
      const r = el?.getBoundingClientRect();
      if (r && (r.top < 60 || r.bottom > innerHeight - 60)) scrollBy({ top: r.top - Math.max(80, (innerHeight - r.height) / 2), behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "instant" : "smooth" });
    }
  }
  const revision_now = () => document.querySelector('meta[name="vitruvius-preview-revision"]')?.content || "";
  /** Leaves the page as it was served, for the live refresh to compare it with the next revision. */
  function suspend() { watch.disconnect(); for (const one of [...applied.values()].reverse()) one.undo(); applied.clear(); styles([]); items = []; draw(); }
  window.__canvasProposals = { receive, suspend, state: () => ({ items: items.length, painted: applied.size, view, selected, held, revision }) };
})();
