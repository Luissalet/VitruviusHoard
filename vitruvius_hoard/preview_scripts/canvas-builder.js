// Direct manipulation in the running document. Only the final operation crosses the frame.
(() => {
  const LEAVES = new Set(
    "area base br col embed hr img input link meta param source track wbr button a label select option textarea svg path h1 h2 h3 h4 h5 h6 p".split(
      " ",
    ),
  );

  // Adapted guideline matching. Compare the leading edge, centre and trailing edge
  // with each candidate and use the smallest signed correction inside the threshold.
  function nearestGuide(positions, guides, threshold) {
    let best;
    for (const pos of positions) {
      for (const guide of guides) {
        const offset = pos - guide;
        const distance = Math.abs(offset);
        if (distance <= threshold && (!best || distance < best.distance)) best = { offset, distance, guide };
      }
    }
    return best;
  }

  window.installCanvasBuilder = function ({
    root,
    getSelection,
    describe,
    targetLabel,
    hitAt,
    choose,
    post,
    active,
    es,
    repaint,
    ui = (pixels) => pixels, // screen pixels in page pixels: the canvas may scale the frame
    visibleX = () => [0, innerWidth],
    thread = null, // starts the link from the selected element to a page
  }) {
    const stage = document.createElement("div");
    stage.innerHTML =
      '<style>.piece-tools,.piece-drop-label{position:fixed;box-sizing:border-box;font:600 12px/1.2 system-ui,sans-serif;color:#f6f7fa;background:#202733;border:1px solid #53667c;border-radius:6px;box-shadow:0 2px 6px #10172230}.piece-tools{display:flex;padding:2px;pointer-events:auto;gap:1px;z-index:2}.piece-tools button{appearance:none;display:grid;place-items:center;min-width:30px;height:28px;padding:3px;border:0;border-radius:4px;background:transparent;color:inherit;cursor:pointer}.piece-tools button:focus-visible,.piece-tools button:hover{background:#475b78;outline:1px solid #b1caff}.piece-tools [data-action=move]{cursor:move;touch-action:none}.piece-tools svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}.piece-drop{position:fixed;box-sizing:border-box;pointer-events:none;border:2px solid #135ad1;background:#2375eb1c}.piece-drop-label{padding:4px 7px;pointer-events:none;z-index:3}.piece-guide{position:fixed;pointer-events:none;background:#d64288}.piece-guide.x{width:1px;top:0;bottom:0}.piece-guide.y{height:1px;left:0;right:0}[hidden]{display:none!important}</style><div class="piece-tools" role="toolbar" hidden></div><div class="piece-drop" hidden></div><div class="piece-drop-label" hidden></div><i class="piece-guide x" hidden></i><i class="piece-guide y" hidden></i>';
    root.append(stage);
    const tools = stage.querySelector(".piece-tools"),
      marker = stage.querySelector(".piece-drop");
    const label = stage.querySelector(".piece-drop-label"),
      xGuide = stage.querySelector(".x"),
      yGuide = stage.querySelector(".y");
    const containerOutline = document.createElement("div");
    containerOutline.className = "piece-drop-container";
    containerOutline.style.cssText = "position:fixed;box-sizing:border-box;pointer-events:none;border:2px dashed #2476d7;background:#2375eb14";
    containerOutline.hidden = true;
    stage.prepend(containerOutline);
    const paths = {
      relocate: "M5 4h.1M9 4h.1M5 8h.1M9 8h.1M5 12h.1M9 12h.1M12 9l2 2-2 2",
      move: "M8 3l-2 2m2-2 2 2M8 3v10m0 0-2-2m2 2 2-2M3 8l2-2M3 8l2 2M3 8h10m0 0-2-2m2 2-2 2",
      link: "M7 9.5l2-3M6.5 5.5l1.2-1.6a2.4 2.4 0 0 1 3.8 2.9L10.2 8.4M9.5 10.5l-1.2 1.6a2.4 2.4 0 0 1-3.8-2.9L5.8 7.6",
      parent: "M4 10l4-4 4 4",
      child: "M4 6l4 4 4-4",
      more: "M3 8h.1M8 8h.1M13 8h.1",
    };
    const names = {
      relocate: ["Arrastrar para colocar", "Drag to place"],
      move: ["Mover libremente", "Move freely"],
      link: ["Enlazar: arrastra hasta una página", "Link: drag to a page"],
      parent: ["Subir al padre", "Select parent"],
      child: ["Bajar al hijo", "Select child"],
      more: ["Acciones del elemento", "Element actions"],
    };
    if (!thread) delete paths.link;
    for (const [action, path] of Object.entries(paths)) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.action = action;
      if (action === "relocate" || action === "link") {
        button.style.touchAction = "none";
        button.style.cursor = "grab";
      }
      button.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="' + path + '"/></svg>';
      tools.append(button);
    }
    let gesture = null,
      nextPoint = null,
      animation = 0,
      suppressClick = false,
      palette = null,
      awaiting = null;
    let previewSheet, layerTarget;
    // Keep selection outlines and handles out of a held comparison, even if
    // the trial changes the size or placement of the selected elements.
    const comparisonMask = document.createElement("style");
    comparisonMask.textContent = ":host { display: none !important }";
    let previewTargets = [], previewHeld = false;
    const touchSheet = new CSSStyleSheet();
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, touchSheet];
    let touchTargets = [];
    function allowTouchDrag(nodes) {
      if (nodes.length === touchTargets.length && nodes.every((node, i) => node === touchTargets[i])) return;
      touchTargets = nodes;
      const selectors = nodes.map((node) => describe(node).selector).filter(Boolean);
      touchSheet.replaceSync(selectors.length ? selectors.join(",") + "{touch-action:none!important}" : "");
    }
    function clearPreview() {
      comparisonMask.remove();
      if (previewSheet)
        document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== previewSheet);
      previewSheet = null;
      previewTargets = [];
      previewHeld = false;
    }
    // A trial uses an important sheet, but the saved style is a normal inline
    // declaration. Inspect all breakpoints before showing a direct-pick preview.
    function acceptsType(element, balance) {
      const keys = balance ? ["text-wrap-style", "text-wrap", "all"] : ["font-size", "font", "all"];
      const protectedType = style => keys.some(key => style.getPropertyPriority(key));
      let budget = 5000;
      function check(rules) {
        for (const rule of rules) {
          if (--budget < 0) return false;
          if (rule.selectorText && rule.style && protectedType(rule.style) &&
              (rule.selectorText.includes("&") || element.matches(rule.selectorText))) return false;
          if (rule.cssRules && !check(rule.cssRules)) return false;
          if (rule.styleSheet && !check(rule.styleSheet.cssRules)) return false;
        }
        return true;
      }
      try {
        return !protectedType(element.style) && [...document.styleSheets, ...document.adoptedStyleSheets]
          .every(sheet => sheet.disabled || check(sheet.cssRules));
      } catch { return false; }
    }
    // The open preview may show different data, fonts or a different page
    // at this revision. Require both line measurements to match the audit.
    function matchesLines(element, phase, after) {
      const expected = after ? phase.proposed : phase.original;
      if (!Array.isArray(expected) || !expected.length || element.childElementCount ||
          innerWidth !== phase.width || element.innerText.trim() !== phase.text ||
          getComputedStyle(element).textWrapStyle !== (after ? "balance" : "auto")) return false;
      const range = document.createRange();
      range.selectNodeContents(element);
      const rects = [...range.getClientRects()].filter(r => r.width > .5 && r.height > .5);
      return rects.length === expected.length && rects.every((r, i) => Math.abs(r.width - expected[i]) <= 1);
    }
    // The brush trial sits above normal declarations. A pasted style can
    // lose to an important rule. Check the selection together, including
    // narrower breakpoints and logical longhands from shorthands.
    function brushLocks(nodes) {
      const locks = nodes.map(() => new Set());
      let budget = 5000;
      function group(name) {
        if (name === "all") return "all";
        if (name === "color" || name === "background-color") return "colors";
        if (name.startsWith("border-") || name === "box-shadow") return "edges";
        if (name.startsWith("padding-")) return "padding";
        if (/^(font-(family|size|weight|style)|line-height|letter-spacing|text-transform)$/.test(name)) return "type";
      }
      function inspect(style, applies) {
        if (!style.cssText.includes("!important")) return;
        const blocked = new Set();
        for (const prop of style) {
          const key = group(prop);
          if (key && style.getPropertyPriority(prop)) blocked.add(key);
        }
        if (blocked.size) nodes.forEach((node, i) => {
          if (applies(node)) blocked.forEach(key => locks[i].add(key));
        });
      }
      function scan(rules) {
        for (const rule of rules) {
          if (--budget < 0) throw new Error("Too many rules");
          if (rule.selectorText && rule.style) {
            inspect(rule.style, node => rule.selectorText.includes("&") || node.matches(rule.selectorText));
          }
          if (rule.cssRules) scan(rule.cssRules);
          if (rule.styleSheet) scan(rule.styleSheet.cssRules);
        }
      }
      try {
        for (const node of nodes) inspect(node.style, target => node === target);
        for (const sheet of [...document.styleSheets, ...document.adoptedStyleSheets]) {
          if (!sheet.disabled && sheet !== previewSheet && sheet !== touchSheet) scan(sheet.cssRules);
        }
        return locks.map(set => [...set]);
      } catch {
        return nodes.map(() => ["unknown"]);
      }
    }
    function preview(styles, phase, maxWidth) {
      if (phase === "release") {
        previewHeld = false;
        return;
      }
      if (!styles || !Object.keys(styles).length) {
        if (!previewHeld || phase === "cancel") clearPreview();
        return;
      }
      clearPreview();
      const balance = phase?.kind === "balance";
      const typeTrial = phase?.kind === "type" || balance;
      if (typeTrial) {
        const nodes = selected();
        const item = nodes.length === 1 && describe(nodes[0]);
        const matches = item && item.vsrc === phase.vsrc && item.tag === phase.tag &&
          item.revision === phase.revision && item.same_vsrc_count === 1 && !item.vgen;
        const allowed = !!matches && acceptsType(nodes[0], balance) && (balance
          ? styles["text-wrap-style"] === "balance" && matchesLines(nodes[0], phase, false)
          : CSS.supports("font-size", styles["font-size"]));
        if (!allowed) {
          post("dock/type-check", {request: phase.request, allowed: false});
          return;
        }
      }
      const declarations = document.createElement("span").style;
      for (const [k, v] of Object.entries(styles)) declarations.setProperty(k, v, "important");
      previewTargets = selected();
      if (!previewTargets.length) return;
      previewHeld = phase === "hold" || phase === "brush";
      const selectors = previewTargets.map(el => describe(el).selector);
      previewSheet = new CSSStyleSheet();
      const rule = selectors.join(",") + "{" + declarations.cssText + "}";
      previewSheet.replaceSync(Number.isInteger(maxWidth) ? "@media (max-width:" + maxWidth + "px){" + rule + "}" : rule);
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, previewSheet];
      if (phase === "brush") root.appendChild(comparisonMask);
      if (typeTrial) {
        const allowed = !balance || matchesLines(previewTargets[0], phase, true);
        if (!allowed) clearPreview();
        post("dock/type-check", {request: phase.request, allowed});
      }
    }
    window.addEventListener("vitruvius:preview-updated", () => { if (!previewHeld) clearPreview(); });
    const name = (spanish, english) => (es() ? spanish : english);
    const snap = (n) => Math.round(n / ui(1)) * ui(1);
    const position = (element, x, y) => {
      element.style.left = snap(x) + "px";
      element.style.top = snap(y) + "px";
    };
    const clamp = (n, low, high) => Math.max(low, Math.min(n, Math.max(low, high)));
    const ref = (element) => {
      const { selector, vsrc, revision, tag, box, vgen } = describe(element);
      return { selector, vsrc, revision, tag, box, vgen };
    };
    const authored = (node) =>
      node?.closest("[data-vsrc]")?.closest("[data-vgen]") ? null : node?.closest("[data-vsrc]");
    const selected = () => getSelection().filter((el) => el.isConnected);
    // A palette entry is a component name, or block:<id> (|original keeps the block's own colours).
    const piece = (entry) => {
      if (!entry.startsWith("block:")) return { component: entry };
      const [block, colors] = entry.slice(6).split("|");
      return { block, ...(colors ? { colors } : {}) };
    };
    const commit = (operations, targets) => post("dock/operate", { operations, targets });
    function menu(point) {
      post("dock/piece-menu", { x: point.x, y: point.y });
    }
    function relative(action) {
      const n = selected()[0];
      const next =
        action === "parent" ? authored(n?.parentElement) : n?.querySelector("[data-vsrc]:not([data-vgen])");
      if (next && next !== n) choose(next);
    }
    let toolbarLayout;
    function placeTools(node, rect) {
      const w = ui(tools.offsetWidth), h = ui(tools.offsetHeight), edge = ui(4);
      const [start, end] = visibleX();
      const key = [rect.x, rect.y, rect.width, rect.height, w, h, start, end, innerHeight,
        document.querySelector('meta[name="vitruvius-preview-revision"]')?.content].join("/");
      if (toolbarLayout?.key === key && toolbarLayout.node === node) return;
      toolbarLayout = {key, node};
      const gap = ui(12);
      const candidates = [
        [rect.right + gap, rect.top], [rect.left - w - gap, rect.top],
        [rect.left, rect.top - h - gap], [rect.left, rect.bottom + gap],
        [rect.right - w, rect.top - h - gap], [rect.right - w, rect.bottom + gap],
        [end - w - edge, edge], [start + edge, edge], [end - w - edge, innerHeight - h - edge], [start + edge, innerHeight - h - edge],
      ];
      let best, lowest = Infinity;
      const range = document.createRange();
      for (const [left, top] of candidates) {
        const x = clamp(left, start + edge, end - w - edge), y = clamp(top, edge, innerHeight - h - edge);
        // A small margin around the bar keeps it from touching the text it avoids.
        const m = edge;
        const area = r => Math.max(0, Math.min(x+w+m, r.right)-Math.max(x-m,r.left)) *
          Math.max(0, Math.min(y+h+m,r.bottom)-Math.max(y-m,r.top));
        let cost = 4 * area(rect);
        const under = new Set();
        // Sample the whole bar, edges included: a heading that only reaches its top or bottom edge still counts.
        for (const dx of [0, .25, .5, .75, 1]) {
          for (const dy of [0, .5, 1]) {
            for (const el of document.elementsFromPoint(clamp(x-m+(w+2*m)*dx, 0, innerWidth-1), clamp(y-m+(h+2*m)*dy, 0, innerHeight-1))) {
              if (el === document.body || el === document.documentElement) break;
              under.add(el);
            }
          }
        }
        for (const el of under) {
          if (el.matches("input,textarea,select,button,img,svg,video")) cost += area(el.getBoundingClientRect());
          for (const child of el.childNodes) {
            if (child.nodeType !== Node.TEXT_NODE || !child.textContent.trim()) continue;
            range.selectNodeContents(child);
            for (const line of range.getClientRects()) cost += area(line);
          }
        }
        if (cost < lowest) {best = [x,y]; lowest = cost;}
        if (!cost) break;
      }
      position(tools, ...best);
    }
    function paint() {
      const selection = selected();
      const n = selection[0];
      allowTouchDrag(active() ? selection : []);
      if (previewSheet && (!active() || previewTargets.length !== selection.length ||
          previewTargets.some(node => !selection.includes(node)))) clearPreview();
      if (!active()) {
        awaiting = null;
        layerTarget = null;
        hideFeedback();
      }
      if (layerTarget?.el.isConnected) hint(layerTarget.el, layerTarget.placement);
      tools.hidden = !active() || !n || Boolean(gesture?.started);
      if (tools.hidden) return;
      const rect = n.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > innerHeight || rect.right < 0 || rect.left > innerWidth) {
        tools.hidden = true;
        return;
      }
      tools.setAttribute("aria-label", name("Selección", "Selection"));
      for (const b of tools.children) {
        b.title = names[b.dataset.action][es() ? 0 : 1];
        b.setAttribute("aria-label", b.title);
      }
      placeTools(n, rect);
    }
    function hideFeedback() {
      marker.hidden = true;
      containerOutline.hidden = true;
      label.hidden = true;
      xGuide.hidden = true;
      yGuide.hidden = true;
    }
    function hint(el, placement) {
      const r = el.getBoundingClientRect();
      const inside = placement === "inside",
        after = placement === "after";
      const container = inside ? el : el.parentElement;
      const bounds = container.getBoundingClientRect();
      position(containerOutline, bounds.left, bounds.top);
      containerOutline.style.width = bounds.width + "px";
      containerOutline.style.height = bounds.height + "px";
      containerOutline.hidden = false;
      const flow = getComputedStyle(container);
      const horizontal = flow.display.includes("flex") && flow.flexDirection.startsWith("row");
      const reverse = flow.display.includes("flex") && flow.flexDirection.endsWith("reverse");
      const last = inside && [...el.children].reverse().find(child => child.getClientRects().length);
      const edge = last ? last.getBoundingClientRect() : r;
      const trailing = (inside ? Boolean(last) : after) !== reverse;
      const line = ui(3);
      const lineX = horizontal && trailing ? edge.right - line : edge.left;
      const lineY = !horizontal && trailing ? edge.bottom - line : edge.top;
      position(marker, lineX, lineY);
      marker.style.width = (horizontal ? line : edge.width) + "px";
      marker.style.height = (horizontal ? edge.height : line) + "px";
      marker.hidden = false;
      label.textContent =
        {
          inside: name("Dentro de", "Inside"),
          before: name("Antes de", "Before"),
          after: name("Después de", "After"),
        }[placement] +
        " · " +
        targetLabel(el).slice(0, 64);
      label.hidden = false;
      position(
        label,
        clamp(r.left, visibleX()[0] + ui(4), visibleX()[1] - ui(label.offsetWidth + 4)),
        clamp((after ? r.bottom : r.top) - ui(24), ui(4), innerHeight - ui(26)),
      );
    }
    function withinMain(target, placement, sources) {
      const parent = placement === "inside" ? target : target?.parentElement;
      return parent && sources.every(node => !node.closest("main") || node.closest("main").contains(parent));
    }
    function destination(point, sources) {
      let el = authored(hitAt({ clientX: point.x, clientY: point.y }));
      if (el?.matches("span,strong,em,b,i,small,path")) {
        const parent = authored(el.parentElement);
        if (parent) el = parent;
      }
      if (!el || sources.some((source) => source === el || source.contains(el))) return null;
      const r = el.getBoundingClientRect();
      const flex = el.parentElement && getComputedStyle(el.parentElement);
      const horizontal = flex?.display.includes("flex") && flex.flexDirection.startsWith("row");
      const part = horizontal
        ? (point.x - r.left) / Math.max(1, r.width)
        : (point.y - r.top) / Math.max(1, r.height);
      const fraction = flex?.display.includes("flex") && flex.flexDirection.endsWith("reverse") ? 1 - part : part;
      if (fraction >= 0.22 && fraction <= 0.78 && el.matches("p,h1,h2,h3,h4,h5,h6")) {
        const container = authored(el.parentElement);
        if (container && !LEAVES.has(container.localName) && !sources.some(source => source.contains(container)) && withinMain(container, "inside", sources))
          return { el: container, placement: "inside" };
      }
      const placement = LEAVES.has(el.localName)
        ? fraction < 0.5
          ? "before"
          : "after"
        : fraction < 0.22
          ? "before"
          : fraction > 0.78
            ? "after"
            : "inside";
      return withinMain(el, placement, sources) ? { el, placement } : null;
    }
    function begin(event, free, element) {
      if (!active() || event.button !== 0 || !element || event.shiftKey) return;
      const nodes = selected().includes(element) ? selected() : [element];
      const rect = element.getBoundingClientRect();
      const guides = { x: [0, innerWidth / 2, innerWidth], y: [0, innerHeight / 2, innerHeight] };
      if (free)
        for (const sibling of element.parentElement?.children || []) {
          if (nodes.includes(sibling)) continue;
          const r = sibling.getBoundingClientRect();
          guides.x.push(r.left, r.left + r.width / 2, r.right);
          guides.y.push(r.top, r.top + r.height / 2, r.bottom);
        }
      gesture = {
        free,
        nodes,
        targets: nodes.map(ref),
        rect,
        guides,
        x: event.clientX,
        y: event.clientY,
        id: event.pointerId,
        started: false,
      };
      event.composedPath().find(node => ["relocate", "move"].includes(node.dataset?.action))
        ?.setPointerCapture(event.pointerId);
    }
    function draw() {
      animation = 0;
      if (!gesture || !nextPoint) return;
      const g = gesture,
        p = nextPoint;
      let dx = p.x - g.x,
        dy = p.y - g.y;
      if (!g.started && Math.hypot(dx, dy) < ui(5)) return;
      if (!g.started) {
        g.started = true;
        post("dock/gesture", { phase: "start" });
      }
      if (!g.free) {
        const drop = destination(p, g.nodes);
        g.drop = drop;
        if (drop) hint(drop.el, drop.placement);
        else hideFeedback();
      } else {
        const r = g.rect;
        const sx =
          !p.alt && nearestGuide([r.left + dx, r.left + r.width / 2 + dx, r.right + dx], g.guides.x, ui(5));
        const sy =
          !p.alt && nearestGuide([r.top + dy, r.top + r.height / 2 + dy, r.bottom + dy], g.guides.y, ui(5));
        if (sx) {
          dx -= sx.offset;
          xGuide.style.left = sx.guide + "px";
        }
        xGuide.hidden = !sx;
        if (sy) {
          dy -= sy.offset;
          yGuide.style.top = sy.guide + "px";
        }
        yGuide.hidden = !sy;
        g.delta = { x: Math.round(dx), y: Math.round(dy) };
        position(marker, r.left + dx, r.top + dy);
        marker.style.width = r.width + "px";
        marker.style.height = r.height + "px";
        marker.hidden = false;
      }
    }
    function end(event, cancelled = false) {
      if (!gesture || event.pointerId !== gesture.id) return;
      if (animation) cancelAnimationFrame(animation);
      if (!cancelled) {
        nextPoint = { x: event.clientX, y: event.clientY, alt: event.altKey };
        draw();
      }
      const g = gesture;
      gesture = null;
      nextPoint = null;
      animation = 0;
      hideFeedback();
      if (g.started) {
        suppressClick = true;
        setTimeout(() => {
          suppressClick = false;
        }, 120);
        if (!cancelled && g.free && g.delta) commit([{ op: "move", ...g.delta }], g.targets);
        if (!cancelled && !g.free && g.drop)
          commit([{ op: "relocate", to: ref(g.drop.el), placement: g.drop.placement }], g.targets);
        post("dock/gesture", { phase: cancelled ? "cancel" : "end" });
      }
      repaint();
    }
    function pointer(event) {
      if (event.type === "pointerdown") {
        const action = event.composedPath().find((node) => node.dataset?.action)?.dataset.action;
        if (action === "relocate" || action === "move") {
          begin(event, action === "move" || event.altKey, selected()[0]);
          return true;
        }
        if (action === "link") {
          thread(event, event.composedPath().find((node) => node.dataset?.action === "link"));
          return true;
        }
        if (action || awaiting) return false;
        if (event.composedPath().includes(root)) return false;
        const hit = authored(hitAt(event));
        const piece = hit && selected().find(node => node.contains(hit));
        if (piece) begin(event, event.altKey, piece);
      }
      if (event.type === "pointerup" || event.type === "pointercancel") {
        const wasDrag = gesture?.started;
        end(event, event.type === "pointercancel");
        return wasDrag;
      }
      return false;
    }
    window.addEventListener(
      "pointermove",
      (event) => {
        if (gesture?.id !== event.pointerId) return;
        nextPoint = { x: event.clientX, y: event.clientY, alt: event.altKey };
        if (!animation) animation = requestAnimationFrame(draw);
      },
      true,
    );
    window.addEventListener("pointercancel", (event) => end(event, true), true);
    tools.addEventListener("click", (event) => {
      const action = event.target.closest("button")?.dataset.action;
      if (suppressClick) return;
      if (action === "relocate") nextDrop({ auto: true });
      else if (action === "link") post("dock/link-open");
      else if (action === "more") {
        const r = tools.getBoundingClientRect();
        menu({ x: r.left, y: r.bottom });
      } else if (action === "parent" || action === "child") relative(action);
    });
    function shortcut(event) {
      if (
        !active() ||
        event.isComposing ||
        (event.composedPath().some((n) => n.matches?.("input,textarea,[contenteditable=true]")) &&
          event.composedPath().includes(root))
      )
        return false;
      const key = event.key.toLowerCase(),
        mod = event.ctrlKey || event.metaKey;
      if (key === "escape" && awaiting) {
        awaiting = null;
        hideFeedback();
        return true;
      }
      const targets = selected().map(ref);
      if (mod && !event.altKey && !event.shiftKey && ["c", "x", "v"].includes(key)) {
        if (key === "v" || targets.length) post("dock/clipboard", { action: { c: "copy", x: "cut", v: "paste" }[key], targets });
        return key === "v" || Boolean(targets.length);
      }
      if (!targets.length) return false;
      if (key === "delete" || key === "backspace") {
        commit([{ op: "delete" }], targets);
        return true;
      }
      if (mod && key === "d") {
        commit([{ op: "duplicate" }], targets);
        return true;
      }
      if (event.altKey && ["arrowup", "arrowdown"].includes(key)) {
        relative(key === "arrowup" ? "parent" : "child");
        return true;
      }
      if (key.startsWith("arrow") && !mod) {
        const d = event.shiftKey ? 10 : 1;
        commit(
          [
            {
              op: "move",
              x: key === "arrowleft" ? -d : key === "arrowright" ? d : 0,
              y: key === "arrowup" ? -d : key === "arrowdown" ? d : 0,
            },
          ],
          targets,
        );
        return true;
      }
      if (key === "contextmenu" || (event.shiftKey && key === "f10")) {
        const r = tools.getBoundingClientRect();
        menu({ x: r.left, y: r.bottom });
        return true;
      }
      return false;
    }
    function dragPalette(event) {
      if (!palette) return;
      event.preventDefault();
      const drop = destination({ x: event.clientX, y: event.clientY }, []);
      if (event.type === "dragover") {
        if (drop) hint(drop.el, drop.placement);
        else hideFeedback();
      } else {
        if (drop)
          commit([{ op: "insert", ...piece(palette), to: ref(drop.el), placement: drop.placement }], []);
        palette = null;
        hideFeedback();
      }
    }
    window.addEventListener("dragover", dragPalette, true);
    window.addEventListener("drop", dragPalette, true);
    function nextDrop(data) {
      awaiting = { ...data, targets: selected().map(ref) };
      label.textContent = name("Pulsa el destino · Esc para salir", "Click the destination · Esc to leave");
      position(label, visibleX()[0] + ui(8), ui(8));
      label.hidden = false;
    }
    function pickDestination(event) {
      if (!awaiting || event.composedPath().includes(root)) return false;
      const point = {x: event.clientX, y: event.clientY};
      const drop = awaiting.auto ? destination(point, selected()) : null;
      const node = awaiting.auto ? drop?.el : authored(hitAt(event));
      if (!node) return true;
      const { component, targets } = awaiting;
      const placement = drop?.placement ?? awaiting.placement;
      if (!component && !withinMain(node, placement, selected())) return true;
      awaiting = null;
      hideFeedback();
      commit(
        [
          component
            ? {
                op: "insert",
                ...piece(component),
                to: ref(node),
                placement: LEAVES.has(node.localName) ? "after" : "inside",
              }
            : { op: "relocate", to: ref(node), placement },
        ],
        component ? [] : targets,
      );
      return true;
    }
    // No selection: the piece goes after the last section of the page.
    function append(entry) {
      const page = document.querySelector("[data-canvas-page]") || document.querySelector("main[data-vsrc]") || document.body;
      const last = [...page.children].reverse().find((child) => child.hasAttribute("data-vsrc") && !child.closest("[data-vgen]") &&
        !child.matches("script,style,link") && child.getClientRects().length);
      const target = last || (page.hasAttribute("data-vsrc") && page);
      if (target) commit([{ op: "insert", ...piece(entry), to: ref(target), placement: last ? "after" : "inside" }], []);
    }
    return {
      append,
      paint,
      pointer,
      cancel: () => gesture && end({ pointerId: gesture.id }, true),
      shortcut,
      relative,
      brushLocks,
      preview,
      nextDrop,
      pickDestination,
      showDestination(el, placement, reveal) {
        if (el?.isConnected && ["inside", "before", "after"].includes(placement)) {
          layerTarget = { el, placement };
          if (reveal) el.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
          hint(el, placement);
        } else if (layerTarget) {
          layerTarget = null;
          hideFeedback();
        }
      },
      bounds: () => (tools.hidden ? [] : [tools.getBoundingClientRect()]),
      hit: (e) => e.composedPath().includes(stage),
      suppress: () => suppressClick,
      menu,
      setPalette: (value, point, phase) => {
        palette = value;
        if (!phase) { if (!value) hideFeedback(); return; }
        const drop = value && point && destination(point, []);
        if (phase === "move" && drop) { hint(drop.el, drop.placement); return; }
        if (phase === "drop" && drop) {
          commit([{ op: "insert", ...piece(value), to: ref(drop.el), placement: drop.placement }], []);
        }
        if (phase !== "move") palette = null;
        hideFeedback();
      },
    };
  };
})();
