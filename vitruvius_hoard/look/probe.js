/* Measures one screen as it is painted. Runs in the page, changes nothing in it and answers plain data.
   (cfg) => {page, hits: [{rule, sel, text, box, got}], texts, hues, stats} */
(cfg) => {
  const L = cfg.limits;
  const vw = innerWidth, vh = innerHeight, sx = scrollX, sy = scrollY;
  const hits = [];
  const MEDIA = new Set(["IMG", "CANVAS", "VIDEO", "IFRAME", "PICTURE", "OBJECT", "EMBED", "MODEL-VIEWER"]);
  const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "LINK", "META", "HEAD", "TITLE", "BR", "WBR", "OPTION", "OPTGROUP", "DATALIST"]);
  const CONTENT = '[data-look="content"],[contenteditable]:not([contenteditable="false"]),.ProseMirror,.cm-content,.monaco-editor,textarea,pre,code,article.markdown,.markdown';
  const ignore = cfg.ignore || "";

  /* ---- colour */
  const cv = document.createElement("canvas"); cv.width = cv.height = 1;
  const cx2 = cv.getContext("2d", { willReadFrequently: true });
  const seen = new Map();
  const rgba = (c) => {
    if (!c || c === "none" || c === "transparent") return [0, 0, 0, 0];
    if (seen.has(c)) return seen.get(c);
    let out;
    const m = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+)(%?))?\s*\)$/.exec(c);
    if (m) out = [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : (m[5] ? +m[4] / 100 : +m[4])];
    else {
      cx2.clearRect(0, 0, 1, 1); cx2.fillStyle = "#000"; cx2.fillStyle = c; cx2.fillRect(0, 0, 1, 1);
      const d = cx2.getImageData(0, 0, 1, 1).data; out = [d[0], d[1], d[2], d[3] / 255];
    }
    seen.set(c, out); return out;
  };
  const over = (a, b) => { const k = a[3]; return [a[0] * k + b[0] * (1 - k), a[1] * k + b[1] * (1 - k), a[2] * k + b[2] * (1 - k), 1]; };
  const lab = (c) => {
    const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    const r = f(c[0]), g = f(c[1]), b = f(c[2]);
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b),
      s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
  };
  const dE = (a, b) => { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); };
  const lch = (c) => { const p = lab(c); return [p[0], Math.hypot(p[1], p[2]), (Math.atan2(p[2], p[1]) * 180 / Math.PI + 360) % 360]; };
  const hex = (c) => "#" + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
  const COLOR = /(rgba?\([^)]*\)|okl(?:ch|ab)\([^)]*\)|hsla?\([^)]*\)|color\([^)]*\)|#[0-9a-f]{3,8}\b|transparent)/gi;
  const split = (v) => { const out = []; let d = 0, s = ""; for (const ch of v) { if (ch === "(") d++; if (ch === ")") d--; if (ch === "," && !d) { out.push(s.trim()); s = ""; } else s += ch; } if (s.trim()) out.push(s.trim()); return out; };

  /* ---- the visible elements */
  const recs = [], byEl = new Map();
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const own = (el) => { let s = ""; for (const n of el.childNodes) if (n.nodeType === 3) s += n.nodeValue + " "; return clean(s); };
  const baseBg = (() => { for (const el of [document.body, document.documentElement]) { const c = rgba(getComputedStyle(el).backgroundColor); if (c[3] > 0.5) return over(c, [255, 255, 255, 1]); }
    return matchMedia("(prefers-color-scheme: dark)").matches && /dark/.test(getComputedStyle(document.documentElement).colorScheme) ? [18, 18, 18, 1] : [255, 255, 255, 1]; })();
  const walk = (el, parent, clip, alpha, content) => {
    if (recs.length > 9000 || SKIP.has(el.tagName)) return;
    if (ignore && el.matches && el.matches(ignore)) return;
    const cs = getComputedStyle(el);
    if (cs.display === "none") return;
    const op = alpha * parseFloat(cs.opacity || "1");
    if (op < 0.03) return;
    const b = el.getBoundingClientRect();
    const contents = cs.display === "contents";
    let r = [Math.max(b.left, clip[0]), Math.max(b.top, clip[1]), Math.min(b.right, clip[2]), Math.min(b.bottom, clip[3])];
    const shown = contents || (cs.visibility === "visible" && b.width > 0.5 && b.height > 0.5 && r[2] - r[0] > 0.5 && r[3] - r[1] > 0.5 && !(b.width <= 2 && b.height <= 2 && el.childElementCount + el.childNodes.length > 0));
    const isContent = content || !!(el.matches && el.matches(CONTENT));
    let rec = parent;
    const svg = el instanceof SVGElement;
    if (shown && !contents) {
      const fill = rgba(cs.backgroundColor);
      const back = parent ? parent.paint : baseBg;
      rec = { el, cs, parent, kids: [], op, content: isContent, svg,
        x: b.left + sx, y: b.top + sy, w: b.width, h: b.height, vis: [r[0] + sx, r[1] + sy, r[2] - r[0], r[3] - r[1]],
        text: own(el), fs: parseFloat(cs.fontSize) || 0, fw: parseInt(cs.fontWeight) || 400, fill, back,
        paint: fill[3] > 0.02 ? over([fill[0], fill[1], fill[2], fill[3] * op], back) : back };
      if (el.tagName === "INPUT" && !rec.text) rec.text = /^(button|submit|reset)$/.test(el.type) ? el.value : "";
      recs.push(rec); byEl.set(el, rec); if (parent) parent.kids.push(rec);
    }
    if (svg && el.tagName.toLowerCase() === "svg") return;
    if (MEDIA.has(el.tagName)) return;
    const esc = /^(fixed)$/.test(cs.position) ? [0, 0, vw, vh] : clip;
    let next = esc;
    if (/(hidden|clip|auto|scroll)/.test(cs.overflowX + cs.overflowY) && el !== document.body && el !== document.documentElement && !contents)
      next = [Math.max(esc[0], b.left), Math.max(esc[1], b.top), Math.min(esc[2], b.right), Math.min(esc[3], b.bottom)];
    if (el.tagName === "DETAILS" && !el.open) { const s = el.querySelector(":scope > summary"); if (s) walk(s, rec, next, op, isContent); return; }
    const kids = el.shadowRoot ? el.shadowRoot.children : (el.tagName === "SLOT" && el.assignedElements().length ? el.assignedElements() : el.children);
    for (const k of kids) walk(k, rec, next, op, isContent);
  };
  const roots = cfg.root ? [...document.querySelectorAll(cfg.root)] : [document.body];
  const page = [-1e5, -1e5, Math.max(vw, 1), 1e6];
  for (const el of roots) walk(el, null, page, 1, false);

  const UTIL = /[:\[\]\/!]|^(flex|grid|block|inline|hidden|relative|absolute|w-|h-|p[xytblr]?-|m[xytblr]?-|gap-|text-|bg-|border|rounded|items-|justify-|min-|max-|font-|leading-|overflow|shrink|grow|space-|z-|top-|left-|right-|bottom-|css-|sc-)/;
  const one = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id && !/\d{3,}|^:|^radix/.test(el.id)) return s + "#" + el.id;
    const cl = [...(el.classList || [])]; const good = cl.filter((c) => !UTIL.test(c)).slice(0, 2);
    for (const c of (good.length ? good : cl.slice(0, 2))) s += "." + c;
    return s;
  };
  const sel = (rec) => {
    const parts = [one(rec.el)]; let n = rec.el.parentElement || (rec.el.getRootNode().host ?? null), k = 0;
    while (n && n !== document.body && k < 5) {
      const s = one(n); if (/[#.]/.test(s) && !(parts[0] === s)) { parts.unshift(s); if (s.includes("#") || parts.length > 2) break; }
      n = n.parentElement || (n.getRootNode && n.getRootNode().host) || null; k++;
    }
    return parts.join(" ");
  };
  const deep = (rec) => clean(rec.el.innerText || rec.text || "");
  const label = (rec) => (rec.text || clean(rec.el.getAttribute?.("aria-label")) || deep(rec)).slice(0, 90);
  const box = (rec) => rec.vis.map(Math.round);
  const hit = (rule, rec, got, extra) => { if (hits.length < 1500) hits.push({ rule, sel: rec ? sel(rec) : "", text: rec ? label(rec) : "", box: rec ? box(rec) : null, got: got || {}, ...(extra || {}) }); };
  const R = (rec) => { const c = rec.cs; const n = (v) => (v || "0").includes("%") ? parseFloat(v) / 100 * Math.min(rec.w, rec.h) : parseFloat(v) || 0;
    return Math.max(n(c.borderTopLeftRadius), n(c.borderTopRightRadius), n(c.borderBottomLeftRadius), n(c.borderBottomRightRadius)); };
  const edges = (rec) => ["Top", "Right", "Bottom", "Left"].map((s) => { const w = parseFloat(rec.cs["border" + s + "Width"]) || 0; const c = rgba(rec.cs["border" + s + "Color"]);
    return rec.cs["border" + s + "Style"] === "none" || c[3] < 0.03 ? 0 : (dE(over(c, rec.back), rec.back) > 0.012 ? w : 0); });
  const filled = (rec) => rec.fill[3] > 0.02 && dE(rec.paint, rec.back) > 0.012;
  const boxed = (rec) => filled(rec) || edges(rec).filter((w) => w > 0).length >= 3 || /gradient/.test(rec.cs.backgroundImage) || (rec.cs.boxShadow !== "none" && !/^rgba\(0, 0, 0, 0\)/.test(rec.cs.boxShadow));
  const inter = (rec) => rec.el.matches?.('button,a[href],input,select,textarea,summary,[role=button],[role=tab],[role=option],[role=menuitem],[role=switch],[role=checkbox],[role=radio],[role=link],[tabindex="0"]');
  const areaOf = (rec) => rec.vis[2] * rec.vis[3];
  const under = (rec, q) => !!rec.el.closest?.(q);
  const overlay = (rec) => { for (let p = rec; p; p = p.parent) if (/^(fixed|absolute)$/.test(p.cs.position) && (p.fill[3] > 0.6 || p.cs.backdropFilter !== "none")) return p; return null; };

  /* ---- fills, light and shadow */
  const layers = (rec) => {
    const out = [["", rec.cs, areaOf(rec), rec.vis]];
    if (recs.length < 5000) for (const ps of ["::before", "::after"]) {
      const c = getComputedStyle(rec.el, ps);
      if (c.content !== "none" && c.content !== "normal" && c.display !== "none" && parseFloat(c.opacity) > 0.03) {
        const w = parseFloat(c.width) || rec.w, h = parseFloat(c.height) || rec.h; out.push([ps, c, w * h, rec.vis]);
      }
    }
    return out;
  };
  for (const rec of recs) {
    if (rec.svg || rec.content) continue;
    for (const [ps, c, area] of layers(rec)) {
      const bgi = c.backgroundImage || "none";
      if (/gradient\(/.test(bgi)) {
        const text = /text/.test(c.webkitBackgroundClip || c.backgroundClip || "");
        const stops = (bgi.match(COLOR) || []).map((s) => over(rgba(s), rec.back)); let d = 0, a = stops[0], b = stops[0];
        for (let i = 0; i < stops.length; i++) for (let j = i + 1; j < stops.length; j++) { const v = dE(stops[i], stops[j]); if (v > d) { d = v; a = stops[i]; b = stops[j]; } }
        const tile = split(c.backgroundSize || "").some((s) => { const m = /^([\d.]+)px/.exec(s); return m && +m[1] <= 80; });
        if (text && rec.text) hit("gradient-text", rec, { from: a && hex(a), to: b && hex(b) });
        else if ((tile || /repeating-/.test(bgi)) && d > 0.012 && area > 40000) hit("grid-backdrop", rec, { tile: c.backgroundSize });
        else if (d > L.gradient_delta && area > 500 && Math.min(rec.vis[2], rec.vis[3]) > 4) hit("gradient", rec, { from: hex(a), to: hex(b), delta: +d.toFixed(3), layer: ps || undefined });
      }
      for (const [prop, value] of [["box-shadow", c.boxShadow], ["text-shadow", c.textShadow]]) {
        if (!value || value === "none") continue;
        for (const s of split(value)) {
          const col = rgba((s.match(COLOR) || [])[0]); const px = (s.replace(COLOR, "").match(/-?[\d.]+px/g) || []).map(parseFloat);
          const [x = 0, y = 0, blur = 0, spread = 0] = px; const inset = /inset/.test(s);
          if (col[3] < 0.05) continue;
          const chroma = lch(col)[1];
          if (chroma > 0.05 && blur >= 6 && col[3] * rec.op > 0.08) hit("glow", rec, { prop, color: hex(col), alpha: +col[3].toFixed(2), blur, layer: ps || undefined });
          else if (prop === "text-shadow" && blur > 0 && col[3] > 0.15) hit("glow", rec, { prop, color: hex(col), alpha: +col[3].toFixed(2), blur });
          else if (!inset && blur + Math.max(0, spread) >= L.shadow_blur && col[3] >= 0.12 && !overlay(rec) && !/^(fixed|sticky|absolute)$/.test(rec.cs.position) && !under(rec, "dialog,[role=dialog],[role=menu]"))
            hit("floating-shadow", rec, { blur, y, alpha: +col[3].toFixed(2) });
        }
      }
      const blurPx = +(/blur\(([\d.]+)px\)/.exec(c.filter || "") || [0, 0])[1];
      if (blurPx >= 20 && area > 2500 && !rec.text) hit("blob", rec, { blur: blurPx, layer: ps || undefined });
      const ds = /drop-shadow\(([^)]*\)[^)]*|[^)]*)\)/.exec(c.filter || "");
      if (ds) { const col = rgba((ds[1].match(COLOR) || [])[0]); if (col[3] > 0.08 && lch(col)[1] > 0.05) hit("glow", rec, { prop: "drop-shadow", color: hex(col), alpha: +col[3].toFixed(2) }); }
    }
  }

  /* ---- shapes */
  const pills = [], tiles = [], glass = [], radii = new Map();
  for (const rec of recs) {
    if (rec.svg || rec.content) continue;
    const r = Math.min(R(rec), Math.min(rec.w, rec.h) / 2), painted = boxed(rec), t = deep(rec);
    if (rec.cs.backdropFilter && rec.cs.backdropFilter !== "none") glass.push(rec);
    if (painted && r > 0 && rec.w > 40 && rec.h > 16) { const k = Math.round(r); if (r < rec.h / 2 - 1) radii.set(k, (radii.get(k) || 0) + 1); }
    if (painted && t && t.length > 1 && rec.h >= 15 && rec.h <= 72 && r >= rec.h / 2 - 1.2 && rec.w >= rec.h * 1.6 && !rec.kids.some((k) => /^(INPUT|TEXTAREA)$/.test(k.el.tagName))
      && !under(rec, "[role=switch],[role=progressbar],[role=slider],meter,progress")) pills.push(rec);
    if (painted && rec.w * rec.h >= 12000 && rec.w < vw * 0.96 && r > L.radius && !MEDIA.has(rec.el.tagName)) hit("big-radius", rec, { radius: Math.round(r) });
    const e = edges(rec); const lc = rgba(rec.cs.borderLeftColor);
    if (e[3] >= 3 && e[3] > e[1] + 1 && rec.h >= 32 && t && lch(lc)[1] > 0.05 && !under(rec, "blockquote")) hit("side-stripe", rec, { width: e[3], color: hex(lc) });
    if (e[0] >= 3 && e[0] > e[2] + 1 && rec.w >= 80 && rec.h >= 48 && t && lch(rgba(rec.cs.borderTopColor))[1] > 0.05 && r > 0) hit("side-stripe", rec, { width: e[0], color: hex(rgba(rec.cs.borderTopColor)), side: "top" });
    if (painted && filled(rec) && !inter(rec) && !t && rec.w >= 26 && rec.w <= 72 && Math.abs(rec.w - rec.h) <= 2 && r >= 5 && rec.kids.length === 1) {
      const k = rec.kids[0]; if (k.w <= rec.w * 0.75 && (k.svg || k.el.tagName === "IMG" || k.el.tagName === "I")) tiles.push(rec);
    }
  }
  const pillGroups = new Map(); for (const p of pills) { const key = sel(p); pillGroups.set(key, (pillGroups.get(key) || 0) + 1); }
  for (const p of pills) hit("pill", p, { radius: Math.round(Math.min(R(p), p.h / 2)), height: Math.round(p.h), same: pillGroups.get(sel(p)) });
  if (tiles.length >= 2) for (const t of tiles) hit("icon-tile", t, { size: Math.round(t.w), n: tiles.length });
  if (radii.size > L.radii) hit("mixed-radii", null, { values: [...radii.keys()].sort((a, b) => a - b), n: radii.size });
  for (const g of glass) { let p = g.parent; while (p && !(p.cs.backdropFilter && p.cs.backdropFilter !== "none")) p = p.parent; if (p && !under(g, "dialog,[role=dialog],[role=menu],[role=listbox]")) hit("glass-on-glass", g, { inside: sel(p) }); }
  if (glass.length > L.glass) hit("too-much-glass", glass[L.glass], { n: glass.length, max: L.glass });

  /* ---- boxes: equal cards, figures in boxes, boxes inside boxes */
  const core = (rec) => { let n = rec, k = 0; while (!boxed(n) && n.kids.length === 1 && k++ < 3 && n.kids[0].w > n.w * 0.85) n = n.kids[0]; return n; };
  const mediaShare = (rec) => { let a = 0; const go = (n) => { for (const k of n.kids) { if (MEDIA.has(k.el.tagName) || (k.svg && k.w * k.h > 5000) || /url\(/.test(k.cs.backgroundImage)) a += k.w * k.h; else go(k); } }; if (/url\(/.test(rec.cs.backgroundImage)) return 1; go(rec); return a / Math.max(1, rec.w * rec.h); };
  const shape = (rec, d = 2) => rec.el.tagName + (d ? "(" + rec.kids.slice(0, 6).map((k) => shape(k, d - 1)).join() + ")" : "");
  const leaves = (rec) => { const out = []; const go = (n) => { if (n.text) out.push(n); n.kids.forEach(go); }; go(rec); return out; };
  for (const rec of recs) {
    if (rec.content || rec.kids.length < 3) continue;
    const loose = rec.kids.filter((k) => !k.svg && k.h < 170 && k.w < vw * 0.45).filter((k) => { const l = leaves(k); const big = l.find((t) => t.fs >= 21 && /\d/.test(t.text) && t.text.length <= 14); return big && l.length <= 4 && l.some((t) => t !== big && t.fs <= big.fs * 0.7); });
    if (loose.length >= 3 && loose.filter((k) => Math.abs(k.y - loose[0].y) <= 4).length >= 2) { hit("figure-tiles", rec, { n: loose.length, size: [Math.round(loose[0].w), Math.round(loose[0].h)], per_row: loose.filter((k) => Math.abs(k.y - loose[0].y) <= 4).length }); continue; }
    const cards = rec.kids.map(core).filter((k) => !k.svg && boxed(k) && k.w * k.h >= 7000 && k.h >= 56 && k.w < vw * 0.7);
    if (cards.length < 3) continue;
    const groups = []; for (const c of cards) { const g = groups.find((g) => Math.abs(g[0].w - c.w) <= 2 && Math.abs(g[0].h - c.h) <= 2); g ? g.push(c) : groups.push([c]); }
    const g = groups.sort((a, b) => b.length - a.length)[0];
    if (g.length < 3) continue;
    const row = g.filter((c) => Math.abs(c.y - g[0].y) <= 2).length; if (row < 2) continue;
    const figs = g.filter((c) => { const l = leaves(c); const big = l.find((t) => t.fs >= 20 && /\d/.test(t.text) && t.text.length <= 14); return big && l.some((t) => t !== big && t.fs <= big.fs * 0.7); });
    const got = { n: g.length, size: [Math.round(g[0].w), Math.round(g[0].h)], per_row: row };
    if (figs.length >= 3) hit("figure-tiles", rec, got);
    else if (g.reduce((s, c) => s + mediaShare(c), 0) / g.length < 0.3) hit("equal-cards", rec, { ...got, alike: new Set(g.map((c) => shape(c))).size === 1 });
  }
  const isBox = (rec) => !rec.svg && !inter(rec) && rec.w * rec.h > 5000 && rec.h > 36 && rec.w * rec.h < vw * vh * 0.62 && R(rec) > 1 && (edges(rec).filter((w) => w > 0).length >= 3 || filled(rec));
  for (const rec of recs) {
    if (rec.content || !isBox(rec)) continue;
    let n = 1; const chain = [one(rec.el)]; for (let p = rec.parent; p; p = p.parent) if (isBox(p)) { n++; chain.unshift(one(p.el)); if (/^(fixed|absolute)$/.test(p.cs.position)) break; }
    if (n >= L.nesting && !rec.kids.some((k) => isBox(k))) hit("box-in-box", rec, { levels: n, chain });
  }

  /* ---- text */
  const texts = [], sizes = new Map(), weights = new Map(), families = new Map();
  const EMOJI = /(\p{Emoji_Presentation}|\p{Extended_Pictographic}\uFE0F)/u;
  const es = (document.documentElement.lang || cfg.lang || "").toLowerCase().startsWith("es");
  const PHRASES = [/\b(aquí|desde aquí) (puedes|podrás|verás|encontrarás)\b/i, /\btodo (lo que|en un solo|lo importante)\b/i, /\b(a tu alcance|de un vistazo|sin esfuerzo|en segundos|al instante|a la vista\.)/i, /\b(gestiona|organiza|explora|descubre|potencia|transforma|domina|controla) (tu|tus|todo|toda)\b/i, /\bbienvenid[oa]s?\b/i, /^¡/, /\b(¡?hola|buenos días|buenas tardes|buenas noches)[,!. ]/i,
    /\b(here you can|all in one|at a glance|everything you need|seamless(ly)?|effortless(ly)?|supercharge|unlock|elevate|welcome( back)?|get started|powerful|beautiful(ly)?)\b/i, /\b(manage|organi[sz]e|explore|discover) (your|all)\b/i];
  const EN = /^(save|cancel|delete|settings|search|loading(…|\.\.\.)?|close|open|new|edit|back|next|submit|download|upload|copy|home|overview|dashboard|details|status|run|stop|retry|show|hide|more|none|yes|untitled|no results( found)?|add|remove|apply|reset|refresh|preview|export|import|help|error|success|warning|unknown|today|yesterday|pending|done|failed|running|draft|send|view|select|browse|actions|history|name|description|date|size|type|title|notes)$/i;
  const ES = /^(guardar|cancelar|borrar|eliminar|ajustes|buscar|cargando(…|\.\.\.)?|cerrar|abrir|nuevo|nueva|editar|atrás|siguiente|enviar|descargar|subir|copiar|inicio|resumen|detalles|estado|parar|reintentar|mostrar|ocultar|más|ninguno|sí|añadir|quitar|aplicar|actualizar|ayuda|hoy|ayer|pendiente|hecho)$/i;
  for (const rec of recs) {
    const t = rec.text; if (!t || rec.svg) continue;
    if (!rec.content) {
      const k = Math.round(rec.fs * 2) / 2; const add = (m, k) => { const v = m.get(k) || { n: 0, chars: 0, rec }; v.n++; v.chars += t.length; m.set(k, v); };
      add(sizes, k); add(weights, rec.fw); const fam = (rec.cs.fontFamily || "").split(",")[0].replace(/["']/g, "").trim(); if (!/mono|code|consol|courier/i.test(fam)) add(families, fam);
    }
    const rg = document.createRange(); let tb = null;
    for (const n of rec.el.childNodes) if (n.nodeType === 3 && n.nodeValue.trim()) { rg.selectNodeContents(n); for (const q of rg.getClientRects()) if (q.width > 1 && q.height > 1) { const c = [q.left, q.top, q.right, q.bottom]; tb = tb ? [Math.min(tb[0], c[0]), Math.min(tb[1], c[1]), Math.max(tb[2], c[2]), Math.max(tb[3], c[3])] : c; } }
    if (tb) { const v = [rec.vis[0] - sx, rec.vis[1] - sy]; tb = [Math.max(tb[0], v[0]), Math.max(tb[1], v[1]), Math.min(tb[2], v[0] + rec.vis[2]), Math.min(tb[3], v[1] + rec.vis[3])]; }
    rec.tb = tb && tb[2] - tb[0] > 2 && tb[3] - tb[1] > 2 ? [tb[0] + sx, tb[1] + sy, tb[2] - tb[0], tb[3] - tb[1]] : null;
    if (rec.tb && texts.length < 700 && !rec.el.closest?.("[disabled],[aria-disabled=true]")) {
      const ink = rgba(rec.cs.webkitTextFillColor || rec.cs.color);
      texts.push({ sel: sel(rec), text: t.slice(0, 60), box: rec.tb.map(Math.round), fs: rec.fs, fw: rec.fw, ink: ink.slice(0, 3).map(Math.round), alpha: +(ink[3] * rec.op).toFixed(3), content: rec.content });
    }
    if (rec.content) continue;
    if (EMOJI.test(t)) hit("emoji", rec, { char: EMOJI.exec(t)[0] });
    if (rec.fs > L.type) hit("huge-type", rec, { size: rec.fs, max: L.type });
    const letters = t.replace(/[^\p{L}]/gu, "");
    const up = rec.cs.textTransform === "uppercase" || rec.cs.fontVariantCaps.includes("small-caps");
    if (letters.length >= 4 && (up ? !/^[A-Z0-9]{2,5}$/.test(t) : (letters === letters.toUpperCase() && letters.length >= 7 && /\s/.test(t)))) hit("caps", rec, { via: up ? "css" : "text", size: rec.fs });
    const ls = parseFloat(rec.cs.letterSpacing) || 0;
    if (!up && letters.length >= 4 && ls / rec.fs > 0.045 && rec.fs < 18) hit("wide-tracking", rec, { em: +(ls / rec.fs).toFixed(3) });
    if (/^(undefined|null|nan|\[object object\])$/i.test(t) || /\b(undefined|NaN)\b|\[object Object\]/.test(t)) hit("leaked-value", rec, { value: t.slice(0, 40) });
    else if (/^[a-z][a-zA-Z0-9]*([._][a-zA-Z0-9]+)+$/.test(t) && !/\.(\w{1,5})$/.test(t) && !under(rec, "td,[role=cell],kbd,samp")) hit("raw-key", rec, { value: t.slice(0, 60) });
    if (es ? EN.test(t) && !/^(error|no)$/i.test(t) : ES.test(t) && document.documentElement.lang) hit("untranslated", rec, { lang: es ? "es" : document.documentElement.lang });
    const ph = PHRASES.find((p) => p.test(t)); if (ph && t.length < 260) hit("slogan", rec, { match: (ph.exec(t) || [""])[0] });
  }
  const heads = recs.filter((r) => !r.svg && !r.content && r.text && r.text.length <= 80 && (/^H[1-4]$/.test(r.el.tagName) || r.el.getAttribute("role") === "heading" || (r.fs >= 17 && r.fw >= 500)));
  const flat = recs.filter((r) => r.text && !r.svg && !r.content);
  const explained = new Set();
  for (const h of heads) {
    const near = flat.filter((r) => r !== h && r.y >= h.y + h.h * 0.6 && r.y - (h.y + h.h) < 30 && r.x < h.x + 48 && r.x >= h.x - 12 && r.fs < h.fs && !inter(r) && !r.el.closest?.("button,a,label,li,td,[role=row],[role=option]"));
    const s = near.sort((a, b) => a.y - b.y)[0]; if (!s) continue;
    const words = s.text.split(/\s+/).length;
    if (words >= 6 && !/\d/.test(s.text) && !/[?:]$/.test(s.text) && !explained.has(s)) { explained.add(s); hit("explaining-subtitle", s, { under: h.text.slice(0, 50), words }); }
  }
  for (const r of flat) {
    if (explained.has(r) || inter(r) || r.text.length < L.prose || under(r, "li,td,[role=row],[role=option],[role=listitem],[role=log],[role=dialog],[role=alert],[role=status],article,blockquote,label,figcaption,dd")) continue;
    hit("explaining-text", r, { chars: r.text.length });
  }
  const used = [...sizes].map(([k, v]) => [k, v.n]).sort((a, b) => a[0] - b[0]);
  if (used.length > L.sizes) hit("many-sizes", null, { n: used.length, max: L.sizes, sizes: used.map((u) => u[0]) });
  if (weights.size > L.weights) hit("many-weights", null, { n: weights.size, max: L.weights, weights: [...weights.keys()].sort() });
  if (families.size > L.families) hit("many-families", null, { families: [...families.keys()] });

  /* centred stacks: heading, sentence and button on one axis */
  const stacked = new Set();
  for (const rec of recs) {
    if (rec.svg || rec.content || rec.kids.length < 2 || rec.kids.length > 8 || rec.h < 90 || stacked.has(rec.parent)) { if (stacked.has(rec.parent)) stacked.add(rec); continue; }
    const c = rec.cs; const centred = c.textAlign === "center" || (/flex|grid/.test(c.display) && /center/.test(c.alignItems) && /column/.test(c.flexDirection));
    if (!centred) continue;
    const all = leaves(rec); if (all.length > 10) continue;
    const l = all.filter((t) => t.tb && Math.abs(t.tb[0] + t.tb[2] / 2 - (rec.x + rec.w / 2)) < 14); if (l.length < 2) continue;
    const top = l.find((t) => t.fs >= 15 && t.text.length <= 80), body = l.find((t) => t !== top && t.text.length > 28);
    if (top && body && top.y < body.y) {
      const icon = rec.kids.some((k) => k.svg || k.el.tagName === "IMG" || (!k.text && k.w < 120 && k.kids.length === 1)); const btn = !!rec.el.querySelector("button,a[href]");
      stacked.add(rec); hit("centred-stack", rec, { parts: [icon && "icon", "title", "text", btn && "button"].filter(Boolean) });
    }
  }

  /* ---- layout */
  const scrollable = (r) => { for (let p = r.parent; p; p = p.parent) if (/(auto|scroll)/.test(p.cs.overflowX) && p.el.scrollWidth > p.el.clientWidth + 1) return true; return false; };
  const over_x = document.documentElement.scrollWidth - vw;
  if (over_x > 1) {
    const out = recs.filter((r) => r.x + r.w > vw + sx + 1 && r.vis[0] + r.vis[2] >= vw + sx - 1 && !(r.parent && r.parent.x + r.parent.w > vw + sx + 1));
    hit("sideways-scroll", out[0] || null, { px: over_x, culprits: out.slice(0, 5).map((r) => sel(r) + " +" + Math.round(r.x + r.w - vw - sx)) });
  } else if (vw < 800) for (const r of recs) if (!r.svg && r.text && r.x + r.w > vw + 3 && r.vis[0] + r.vis[2] >= vw - 1 && !r.el.closest("[role=tablist],nav,table") && !scrollable(r)) hit("off-screen", r, { px: Math.round(r.x + r.w - vw) });
  for (const r of recs) {
    if (r.svg || !r.text || r.content) continue; const el = r.el, c = r.cs;
    const hx = /(hidden|clip)/.test(c.overflowX) && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 2, hy = /(hidden|clip)/.test(c.overflowY) && el.scrollHeight > el.clientHeight + r.fs * 0.6 && el.clientHeight > 2;
    if (hx && c.textOverflow === "ellipsis") { const named = !!el.closest("[title],[aria-label],[data-tooltip]"); const lost = 1 - el.clientWidth / el.scrollWidth; if (!named && lost > 0.12) hit("ellipsis-no-title", r, { hidden: Math.round(lost * 100) }); }
    else if (hx || (hy && c.webkitLineClamp === "none")) hit("cut-text", r, { px: hx ? el.scrollWidth - el.clientWidth : el.scrollHeight - el.clientHeight, axis: hx ? "x" : "y" });
  }
  const T = recs.filter((r) => r.tb && !r.content).sort((a, b) => a.tb[1] - b.tb[1]);
  for (let i = 0, n = 0; i < T.length && n < 12; i++) for (let j = i + 1; j < T.length; j++) {
    const a = T[i], b = T[j]; if (b.tb[1] > a.tb[1] + a.tb[3]) break; if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
    const w = Math.min(a.tb[0] + a.tb[2], b.tb[0] + b.tb[2]) - Math.max(a.tb[0], b.tb[0]), h = Math.min(a.tb[1] + a.tb[3], b.tb[1] + b.tb[3]) - Math.max(a.tb[1], b.tb[1]);
    if (w > 3 && h > Math.min(a.tb[3], b.tb[3]) * 0.45 && overlay(a) === overlay(b)) { hit("overlap", b, { with: a.text.slice(0, 40), px: [Math.round(w), Math.round(h)] }); n++; }
  }
  if (vw <= 520) for (const r of recs) if (!r.svg && inter(r) && !r.content && r.el.tagName !== "INPUT" && Math.min(r.w, r.h) < L.tap && !(r.el.tagName === "A" && r.parent && r.parent.text)) hit("small-target", r, { size: [Math.round(r.w), Math.round(r.h)], min: L.tap });
  if (!cfg.root) {
    const work = recs.filter((r) => !r.svg && r.w > 60 && r.h > 14 && !r.el.closest("nav,header,aside,[role=navigation],[role=banner],[role=tablist]") && (r.el.matches("tr,[role=row],[role=option],[role=listitem],canvas,iframe,video,textarea,[contenteditable]:not([contenteditable=false])") || (r.el.tagName === "LI" && r.parent && r.parent.kids.length >= 3) || (MEDIA.has(r.el.tagName) && r.w * r.h > 12000)));
    const first = work.sort((a, b) => a.y - b.y)[0]; if (first && first.y > vh * L.first && first.y < vh * 2) hit("content-low", first, { y: Math.round(first.y), max: Math.round(vh * L.first) });
  }

  /* ---- controls */
  const primary = [];
  for (const r of recs) {
    if (r.svg || r.content) continue; const tag = r.el.tagName;
    if (/^(BUTTON|INPUT|SELECT|TEXTAREA)$/.test(tag) && !/^(checkbox|radio|range|color|file|hidden)$/.test(r.el.type || "") && Math.abs(r.fs - 13.3333) < 0.01) hit("raw-control", r, { control: tag.toLowerCase(), font: r.cs.fontFamily.split(",")[0] });
    else if (tag === "SELECT" && /auto|menulist/.test(r.cs.appearance) && lab(r.paint)[0] > 0.95 && lab(r.back)[0] < 0.5) hit("raw-control", r, { control: "select" });
    if ((tag === "BUTTON" || r.el.getAttribute("role") === "button" || (tag === "A" && boxed(r))) && filled(r) && lch(r.paint)[1] > 0.07 && r.w > 40 && r.vis[1] < vh + sy) primary.push(r);
  }
  if (primary.length > L.primary) hit("many-primaries", primary[1], { n: primary.length, max: L.primary, labels: primary.slice(0, 6).map((p) => label(p).slice(0, 24)) });

  /* ---- colour: hues at work in the interface */
  const uses = [];
  for (const r of recs) {
    if (r.content || (r.el.closest && r.el.closest("canvas,picture,[data-look=data]"))) continue;
    const put = (c, area, as) => { if (c[3] < 0.15) return; const p = over(c, r.back), q = lch(p); if (q[1] > L.chroma && q[0] > 0.12 && q[0] < 0.97) uses.push({ hue: q[2], c: q[1], hex: hex(p), area, as, r }); };
    if (r.svg) { if (r.w <= 40) put(rgba(r.cs.color), 60, "icon"); continue; }
    if (filled(r)) put(r.fill, areaOf(r), "fill"); if (r.tb) put(rgba(r.cs.color), r.tb[2] * r.tb[3] * 0.2, "text");
    const e = edges(r); if (e.some((w) => w > 0)) { const i = e.indexOf(Math.max(...e)); put(rgba(r.cs["border" + ["Top", "Right", "Bottom", "Left"][i] + "Color"]), (r.w + r.h) * 2 * e[i], "border"); }
  }
  const hues = [];
  for (const u of uses.sort((a, b) => b.area - a.area)) { const g = hues.find((h) => { const d = Math.abs(h.hue - u.hue); return Math.min(d, 360 - d) < 26; }); if (g) { g.n++; g.area += u.area; } else hues.push({ hue: Math.round(u.hue), hex: u.hex, chroma: +u.c.toFixed(3), n: 1, area: u.area, as: u.as, sel: sel(u.r), text: label(u.r).slice(0, 40), box: box(u.r) }); }
  hues.forEach((h) => { h.area = Math.round(h.area); h.state = (h.hue >= 10 && h.hue <= 45) || (h.hue >= 55 && h.hue <= 100) || (h.hue >= 130 && h.hue <= 170); });
  hues.sort((a, b) => b.area - a.area);
  const real = hues.filter((h) => h.n >= 2 || h.area > 700); const extra = real.slice(1).filter((h) => !(h.state && h.area < vw * vh * 0.004));
  if (extra.length >= L.accents) for (const h of extra.slice(0, 4)) hits.push({ rule: "many-accents", sel: h.sel, text: h.text, box: h.box, got: { main: real[0].hex, other: h.hex, hue: h.hue, uses: h.n } });
  const main = real[0]; if (main && main.hue > 270 && main.hue < 320 && main.chroma > 0.09) hits.push({ rule: "stock-violet", sel: main.sel, text: main.text, box: main.box, got: { color: main.hex, hue: main.hue } });

  /* ---- movement */
  const anims = []; try { for (const a of document.getAnimations()) { const el = a.effect?.target; if (!el || a.playState !== "running") continue; const t = a.effect.getComputedTiming(); if (t.iterations === Infinity) anims.push([el, a, t]); } } catch (e) { /* none */ }
  for (const [el, a, t] of anims) { const r = byEl.get(el); if (!r || el.closest("[aria-busy=true],[role=progressbar],[role=status]") || /spin|load|busy|wait|progress|skeleton|shimmer/i.test(el.className?.baseVal ?? el.className ?? "") || /spin|load|busy/i.test(a.animationName || "")) continue; hit("endless-motion", r, { name: a.animationName || "", ms: Math.round(+t.duration || 0) }); }
  let all = 0, first = null; const ms = (v) => Math.max(...split(v || "0s").map((s) => parseFloat(s) * (/ms$/.test(s) ? 1 : 1000)));
  for (const r of recs) {
    if (r.svg) continue; const d = ms(r.cs.transitionDuration); if (d <= 0) continue;
    if (r.cs.transitionProperty === "all") { all++; first = first || r; } if (d > L.transition && inter(r)) hit("slow-transition", r, { ms: d, max: L.transition });
  }
  if (all > 3) hit("transition-all", first, { n: all });
  const lifts = new Set(); const scan = (rules) => { for (const rule of rules || []) { if (rule.cssRules && rule.cssRules.length && !rule.selectorText) { scan(rule.cssRules); continue; } const s = rule.selectorText || ""; if (!/:hover/.test(s) || !rule.style) continue; const st = rule.style; const v = [st.transform, st.scale && "scale(" + st.scale + ")", st.translate && "translate(" + st.translate + ")"].filter(Boolean).join(" "); if (/scale\(\s*1\.\d+/.test(v) || /translate(Y|3d)?\([^)]*-\s*[\d.]+/.test(v)) lifts.add(s.slice(0, 80) + " {" + clean(v) + "}"); } };
  for (const ss of document.styleSheets) { try { scan(ss.cssRules); } catch (e) { /* another origin */ } }
  const live = [...lifts].filter((l) => { try { return !!document.querySelector(l.split(" {")[0].split(",")[0].replace(/:hover/g, "").replace(/::?[\w-]+$/, "")); } catch (e) { return false; } });
  if (live.length) hits.push({ rule: "hover-lift", sel: live[0].split(" {")[0], text: "", box: null, got: { rules: live.slice(0, 5), n: live.length } });

  const media = recs.filter((r) => MEDIA.has(r.el.tagName) || (r.svg && r.w * r.h > 3000) || /url\(/.test(r.cs.backgroundImage) || (r.cs.backdropFilter && r.cs.backdropFilter !== "none") || r.el.matches?.("[data-look=content],[data-look=data]")).map(box);

  return { page: { title: document.title, lang: document.documentElement.lang, url: location.href, width: vw, height: vh, doc: [document.documentElement.scrollWidth, Math.max(document.documentElement.scrollHeight, vh)], bg: hex(baseBg), elements: recs.length },
    hits, texts, media, hues: hues.slice(0, 8), stats: { sizes: used, weights: [...weights].map(([k, v]) => [k, v.n]), families: [...families].map(([k, v]) => [k, v.n]), radii: [...radii], glass: glass.length } };
}
