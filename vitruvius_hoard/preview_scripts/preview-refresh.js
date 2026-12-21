(() => {
  if (window.parent === window || window.__vitruviusLivePreview) return;
  window.__vitruviusLivePreview = true;

  const provenance = (node) => (node.getAttribute("data-vsrc") || "").match(/^(.*):(\d+):(\d+)$/);
  const sourceFile = (node) => provenance(node)?.[1];
  const sourced = (root) => [...root.querySelectorAll("[data-vsrc]")];
  const revisionMeta = (root = document) => root.querySelector('meta[name="vitruvius-preview-revision"]');
  // Inline project scripts may already have populated controls by the time this bridge starts.
  // Compare authored documents, then apply their differences to the live nodes.
  let rendered = null;
  const initialDocument = readDocument(location.href, revisionMeta()?.content)
    .then(source => { rendered = source?.documentElement || null; }, () => {});
  let hostOrigin;
  let layer;

  function describe(elements) {
    return {
      sources: [...new Set(elements.map((node) => node.getAttribute("data-vsrc")).filter(Boolean))],
      selectors: elements.filter((node) => node.id).map((node) => "#" + CSS.escape(node.id)),
    };
  }

  function authoredRoots(root, files) {
    return sourced(root).filter((node) => {
      const file = sourceFile(node);
      return files.has(file) && !node.parentElement?.closest("[data-vsrc]")?.getAttribute("data-vsrc")?.startsWith(file + ":");
    });
  }

  function bySource(root) {
    const byKey = new Map();
    for (const node of sourced(root)) {
      const key = node.getAttribute("data-vsrc");
      if (!byKey.has(key)) byKey.set(key, []);
      byKey.get(key).push(node);
    }
    return byKey;
  }

  const sourceAssets = "script, style, link";
  const motion = "data-canvas-motion";   // patched in place like the style attribute: the piece keeps its listeners
  const unsafe = sourceAssets + ", template[shadowrootmode], [data-vgen]";
  const attributes = (node, identityAssigned) => [...node.attributes]
    .filter(({ name }) => name !== "data-vsrc" && name !== "style" && name !== motion && !(identityAssigned && name === "data-vid"))
    .map(({ name, value }) => [name, value]).sort();
  const text = node => [...node.childNodes].flatMap((child, index) =>
    child.nodeType === Node.TEXT_NODE ? [[index, child.data]] : []);

  // Patch direct text only. Replacing the enclosing button would discard its listeners,
  // focus and any live state in descendants, such as a script-driven counter.
  function planText(node, before, after, previous, next) {
    if (!node) return null;
    if (previous.length !== next.length) {
      // Clearing or restoring the sole label of a control.
      const plain = el => !el.firstChild || (el.firstChild === el.lastChild && el.firstChild.nodeType === Node.TEXT_NODE);
      if (!plain(before) || !plain(after) || !plain(node)) return null;
      return { node, label: next[0]?.[1] ?? "" };
    }
    // A project may prepend a badge or a separate text node at runtime. Trust the
    // order only if the authored text sequence still matches. Otherwise require
    // a unique match in both the source and the control.
    const live = [...node.childNodes].filter(child => child.nodeType === Node.TEXT_NODE);
    const aligned = live.length === previous.length && live.every((child, i) => child.data === previous[i][1]);
    const edits = [];
    for (const [i, [index, value]] of next.entries()) {
      const [oldIndex, old] = previous[i];
      if (oldIndex !== index) return null;
      if (old === value) continue;
      let child = live[i];
      if (!aligned) {
        const matches = live.filter(item => item.data === old);
        if (matches.length !== 1 || previous.filter(item => item[1] === old).length !== 1) return null;
        child = matches[0];
      }
      edits.push({ child, old, value });
    }
    return { node, edits };
  }

  function sameTemplateContents(before, after) {
    // Template contents live in separate fragments that isEqualNode does not compare.
    if (before.localName === "template") return before.innerHTML === after.innerHTML;
    const previous = before.querySelectorAll("template");
    if (!previous.length) return true;
    const next = after.querySelectorAll("template");
    return [...previous].every((template, index) => template.innerHTML === next[index]?.innerHTML);
  }

  const identity = el => el.id ? "#" + el.id : el.getAttribute("data-vid") && "@" + el.getAttribute("data-vid");
  const shape = el => JSON.stringify([el.tagName, sourceFile(el), attributes(el, true), el.textContent]);

  function matchLocalChildren(previous, next) {
    const matches = new Map();
    const compatible = (a, b) => a.tagName === b.tagName && (!identity(a) || !identity(b) || identity(a) === identity(b));
    const sameOrder = (a, b) => a.length === b.length && a.every((el, i) => compatible(el, b[i]));
    if (sameOrder(previous, next)) {
      next.forEach((el, i) => matches.set(el, previous[i]));
      return matches;
    }
    // A neighbouring insertion can shift all source offsets. Preserve anonymous siblings
    // only where their authored shape, or their order between keyed edits, identifies them.
    const groups = nodes => {
      const byShape = new Map();
      for (const el of nodes) {
        const key = shape(el);
        if (!byShape.has(key)) byShape.set(key, []);
        byShape.get(key).push(el);
      }
      return byShape;
    };
    // A duplicate has the same authored shape as the original and a fresh identity.
    // Match retained identities before considering anonymous siblings of that shape.
    const keyed = nodes => {
      const byId = new Map();
      for (const el of nodes) {
        const key = identity(el);
        if (key) byId.set(key, byId.has(key) ? null : el);
      }
      return byId;
    };
    const previousIds = keyed(previous), nextIds = keyed(next);
    for (const [key, el] of nextIds) {
      const prior = previousIds.get(key);
      if (el && prior && compatible(prior, el)) matches.set(el, prior);
    }
    const retained = new Set(matches.values());
    const old = groups(previous.filter(el => !retained.has(el)));
    for (const [key, incoming] of groups(next.filter(el => !matches.has(el)))) {
      const prior = old.get(key);
      if (!prior) continue;
      if (prior.length !== incoming.length) return null;
      if (sameOrder(prior, incoming)) incoming.forEach((el, i) => matches.set(el, prior[i]));
    }
    const kept = new Set(matches.values());
    const oldAnonymous = previous.filter(el => !kept.has(el) && !identity(el));
    const newAnonymous = next.filter(el => !matches.has(el) && !identity(el));
    if (oldAnonymous.length && newAnonymous.length) {
      if (!sameOrder(oldAnonymous, newAnonymous)) return null;
      newAnonymous.forEach((el, i) => matches.set(el, oldAnonymous[i]));
    }
    return matches;
  }

  function structuralLayouts(beforeRoots, afterRoots, liveNode) {
    // A changed source offset cannot identify an element that crossed a parent boundary.
    // Pair persistent identities across the page, then pair the remaining siblings in order.
    const index = (roots) => {
      const entries = new Map();
      for (const root of roots) {
        for (const el of [root, ...root.querySelectorAll("[id], [data-vid]")]) {
          const key = identity(el);
          if (key) entries.set(key, entries.has(key) ? null : el);
        }
      }
      return entries;
    };
    const previous = index(beforeRoots), next = index(afterRoots);
    const pairs = new Map();
    for (const [key, after] of next) {
      const before = previous.get(key);
      if (before && after && before.localName === after.localName) pairs.set(after, before);
    }
    // The first visual edit on imported HTML can assign an identity as part of the move.
    // On undo that identity disappears again. Only infer a match when its shape is unique.
    function pairNewIdentities(oldIndex, newIndex, roots, undo) {
      const assigned = [...newIndex].filter(([key, el]) => key.startsWith("@") && el && !oldIndex.has(key));
      if (!assigned.length) return;
      const unique = new Map(), claims = new Map();
      const tags = new Set(assigned.map(([, el]) => el.tagName));
      for (const root of roots) {
        for (const el of [root, ...sourced(root)]) {
          if (el.id || el.hasAttribute("data-vid") || !tags.has(el.tagName)) continue;
          const key = shape(el);
          unique.set(key, unique.has(key) ? null : el);
        }
      }
      for (const [, el] of assigned) {
        const key = shape(el);
        claims.set(key, claims.has(key) ? null : el);
      }
      for (const [key, el] of claims) {
        const anonymous = unique.get(key);
        if (el && anonymous) pairs.set(undo ? anonymous : el, undo ? el : anonymous);
      }
    }
    pairNewIdentities(previous, next, beforeRoots, false);
    pairNewIdentities(next, previous, afterRoots, true);
    const identified = new Set(pairs.values());
    const layouts = new Map();
    const visited = new Set();
    function visit(before, after) {
      if (visited.has(before) || (pairs.has(after) && pairs.get(after) !== before)) return false;
      visited.add(before);
      const original = [...before.children];
      const local = original.filter(el => !identified.has(el));
      const incoming = [...after.children];
      const matches = matchLocalChildren(local, incoming.filter(el => !pairs.has(el)));
      if (!matches) return false;
      const children = incoming.map(el => pairs.get(el) || matches.get(el));
      const retained = new Set(matches.values());
      const deleted = local.filter(el => !retained.has(el));
      if (children.length !== original.length || children.some((el, i) => el !== original[i])) {
        const node = liveNode(before);
        const direct = [...before.childNodes];
        if (!node || before.matches(unsafe) || after.matches(unsafe) ||
            direct.length !== node.childNodes.length || direct.some((child, i) =>
              child.nodeType === Node.ELEMENT_NODE ? liveNode(child) !== node.childNodes[i] :
                !child.isEqualNode(node.childNodes[i]))) return false;
        const removals = [];
        const canCopyOrRemove = (el, existing) => sourceFile(el) === sourceFile(before) &&
          !el.matches(unsafe) && !el.querySelector(unsafe) && ![...el.querySelectorAll("[id], [data-vid]")].some(child => existing.has(child));
        for (const el of deleted) {
          if (!canCopyOrRemove(el, identified)) return false;
          removals.push(liveNode(el));
        }
        const order = [], added = [];
        let nextChild = 0;
        for (const child of after.childNodes) {
          if (child.nodeType !== Node.ELEMENT_NODE) {
            order.push(child.cloneNode());
            continue;
          }
          const el = children[nextChild++];
          if (!el) {
            if (!canCopyOrRemove(child, pairs)) return false;
            const copy = child.cloneNode(true);
            order.push(copy);
            added.push(copy);
            continue;
          }
          const live = liveNode(el);
          if (!live || live.contains(node) || el.matches(unsafe) || el.querySelector(unsafe)) return false;
          order.push(live);
        }
        layouts.set(before, { node, children, order, removals, added });
      }
      return children.every((child, i) => !child || visit(child, incoming[i]));
    }
    return beforeRoots.every((root, i) => visit(root, afterRoots[i])) && layouts.size ? layouts : null;
  }

  function applyLayout({ node, order, removals }) {
    // Move the existing controls while both parents are connected. This retains handlers,
    // values, focus and selection. Rebuild only the authored text between siblings.
    for (const child of removals) child.remove();
    for (const child of [...node.childNodes]) if (child.nodeType !== Node.ELEMENT_NODE) child.remove();
    let anchor = null;
    for (let i = order.length - 1; i >= 0; i--) {
      const child = order[i];
      if (child.parentNode !== node || child.nextSibling !== anchor) {
        if (node.moveBefore && child.isConnected) node.moveBefore(child, anchor);
        else node.insertBefore(child, anchor);
      }
      anchor = child;
    }
  }

  function planRootSplices(previous, next, liveNode, plan) {
    if (!previous.length || !next.length) return null;
    const matches = matchLocalChildren(previous, next);
    if (!matches || matches.size !== Math.min(previous.length, next.length)) return null;
    const retained = new Set(matches.values());
    const original = previous.filter(el => retained.has(el));
    const incoming = next.filter(el => matches.has(el));
    if (original.some((el, i) => matches.get(incoming[i]) !== el)) return null;

    // Root pieces share their live parent with the application shell. Compare the shell
    // with retained pieces marked and new/deleted pieces omitted before touching a sibling.
    const scaffold = (roots, keep) => {
      const parent = roots[0].parentNode;
      if (roots.some(el => el.parentNode !== parent)) return null;
      const copy = parent.cloneNode(false);
      const all = new Set(roots);
      for (const child of parent.childNodes) {
        if (keep.has(child)) copy.append(document.createComment("canvas-piece"));
        else if (!all.has(child)) copy.append(child.cloneNode(true));
      }
      copy.normalize();
      return copy;
    };
    const oldShell = scaffold(previous, retained), newShell = scaffold(next, matches);
    if (!oldShell || !newShell || !oldShell.isEqualNode(newShell) || !sameTemplateContents(oldShell, newShell)) return null;
    const actions = [];
    const hosts = new Map(), retainedChanges = [];
    for (const after of incoming) {
      const before = matches.get(after), node = liveNode(before);
      const changes = plan(before, after);
      if (!node || !changes || (hosts.size && node.parentNode !== hosts.values().next().value.parentNode)) return null;
      hosts.set(after, node);
      retainedChanges.push(...changes);
    }
    for (const before of previous) {
      if (retained.has(before)) continue;
      const node = liveNode(before);
      if (!node || before.matches(unsafe) || before.querySelector(unsafe)) return null;
      actions.push({ node, removeRoot: true });
    }
    for (let i = 0; i < next.length; i++) {
      const first = next[i];
      if (matches.has(first)) continue;
      let last = first;
      const additions = [first];
      while (i + 1 < next.length && !matches.has(next[i + 1]) && last.nextSibling === next[i + 1]) {
        last = next[++i];
        additions.push(last);
      }
      const before = hosts.get(last.nextSibling);
      const node = before || hosts.get(first.previousSibling);
      if (!node || additions.some(el => el.matches(unsafe) || el.querySelector(unsafe))) return null;
      actions.push({ node, additions, prependToAnchor: Boolean(before) });
    }
    return [...actions, ...retainedChanges];
  }

  function planHtml(next, files) {
    if (!rendered?.querySelector("[data-vsrc]") || !next.querySelector("[data-vsrc]")) return null;
    const beforeRoots = authoredRoots(rendered, files);
    const afterRoots = authoredRoots(next, files);

    const active = bySource(document);
    const originals = bySource(rendered);
    const liveNode = (before) => {
      const key = before.getAttribute("data-vsrc");
      const original = originals.get(key);
      const present = active.get(key);
      return original?.length === present?.length && original ? present[original.indexOf(before)] : null;
    };
    const replace = (before, after) => {
      const node = liveNode(before);
      if (!node || !files.has(sourceFile(before)) || !files.has(sourceFile(after)) ||
          before.matches(unsafe) || after.matches(unsafe) || before.querySelector(unsafe) || after.querySelector(unsafe)) return null;
      return [{ node, after, replace: true }];
    };
    const plan = (before, after, layouts) => {
      if (before.isEqualNode(after) && sameTemplateContents(before, after)) return [];
      if (before.localName === "template" || after.localName === "template") return replace(before, after);
      const beforeKey = before.getAttribute("data-vsrc");
      const afterKey = after.getAttribute("data-vsrc");
      const node = beforeKey !== afterKey ? liveNode(before) : null;
      if (beforeKey !== afterKey && (!node || !afterKey)) return null;
      const reanchor = node ? [{ node, after }] : [];
      if (before.hasAttribute("data-vgen") && before.getAttribute("data-vgen") === after.getAttribute("data-vgen")) {
        return reanchor;
      }
      const identityAssigned = before.hasAttribute("data-vid") !== after.hasAttribute("data-vid");
      const layout = layouts?.get(before);
      const children = layout?.children || before.children;
      if (before.tagName !== after.tagName || children.length !== after.children.length ||
          JSON.stringify(attributes(before, identityAssigned)) !== JSON.stringify(attributes(after, identityAssigned))) {
        return replace(before, after);
      }
      if (before.matches(unsafe) || after.matches(unsafe)) {
        const file = sourceFile(before);
        if (!node || !before.matches(sourceAssets) || !files.has(file) || sourceFile(after) !== file) return null;
        // An insertion above an unchanged asset moves its source position. Keep the live asset in place.
        const moved = before.cloneNode(true);
        moved.setAttribute("data-vsrc", afterKey);
        return moved.isEqualNode(after) ? reanchor : null;
      }
      if (!layout) {
        const previous = text(before), next = text(after);
        if (JSON.stringify(previous) !== JSON.stringify(next)) {
          const edit = files.has(sourceFile(before)) && sourceFile(before) === sourceFile(after) &&
            planText(node || liveNode(before), before, after, previous, next);
          if (!edit) return replace(before, after);
          reanchor.push(edit);
        }
      }
      if (identityAssigned || before.getAttribute("style") !== after.getAttribute("style") ||
          before.getAttribute(motion) !== after.getAttribute(motion)) {
        const target = node || liveNode(before);
        if (!target?.style || !before.style || !after.style) return null;
        reanchor.push({ node: target, before, after, style: true, identityAssigned });
      }
      for (let i = 0; i < children.length; i++) {
        if (!children[i]) continue; // The layout already contains the new authored subtree.
        const child = plan(children[i], after.children[i], layouts);
        if (!child) return replace(before, after);
        reanchor.push(...child);
      }
      return reanchor;
    };

    if (beforeRoots.length !== afterRoots.length) return planRootSplices(beforeRoots, afterRoots, liveNode, plan);
    const planRoots = (layouts) => {
      const actions = [];
      for (let i = 0; i < beforeRoots.length; i++) {
        const action = plan(beforeRoots[i], afterRoots[i], layouts);
        if (!action) return null;
        actions.push(...action);
      }
      return actions;
    };
    const actions = planRoots();
    if (actions && !actions.some(action => action.replace)) return actions;
    const layouts = structuralLayouts(beforeRoots, afterRoots, liveNode);
    if (!layouts) return actions;
    const relocated = planRoots(layouts);
    return relocated && !relocated.some(action => action.replace)
      ? [...layouts.values(), ...relocated] : actions;
  }

  async function readDocument(route, expectedRevision) {
    const response = await fetch(route, { cache: "no-store", signal: AbortSignal.timeout(3500) });
    const revision = response.headers.get("X-Vitruvius-Revision");
    if (!response.ok || !response.headers.get("content-type")?.includes("text/html") ||
        (revision && expectedRevision && revision !== expectedRevision)) return null;
    const source = new DOMParser().parseFromString(await response.text(), "text/html");
    const servedRevision = revisionMeta(source)?.content;
    if (expectedRevision && servedRevision && servedRevision !== expectedRevision) return null;
    return source;
  }

  async function prepareHtml(change, files) {
    const route = location.href;
    const [documentAfter] = await Promise.all([readDocument(route, change.revision), initialDocument]);
    if (!documentAfter || location.href !== route) return null;
    const actions = planHtml(documentAfter, new Set(files));
    return actions && { documentAfter, actions };
  }

  function declarations(style) {
    // Let CSSOM parse the values, including custom properties, priority and shorthands containing var().
    // Shorthands with pending substitution expose empty values when enumerated as individual longhands.
    const remaining = document.createElement("span").style;
    remaining.cssText = style.cssText;
    const result = new Map();
    while (remaining.length) {
      const first = remaining.cssText.slice(0, remaining.cssText.indexOf(": "));
      const name = remaining.getPropertyValue(first) ? first : remaining.item(0);
      result.set(name, { value: remaining.getPropertyValue(name), priority: remaining.getPropertyPriority(name) });
      remaining.removeProperty(name);
    }
    return result;
  }

  function patchStyle(node, before, after) {
    if (node.style.cssText === before.style.cssText) {
      if (after.hasAttribute("style")) node.setAttribute("style", after.getAttribute("style"));
      else node.removeAttribute("style");
      return;
    }
    // Project scripts and live gestures can have added inline styles of their own.
    const previous = declarations(before.style);
    const next = declarations(after.style);
    for (const name of previous.keys()) if (!next.has(name)) node.style.removeProperty(name);
    for (const [name, { value, priority }] of next) {
      const prior = previous.get(name);
      if (prior?.value !== value || prior?.priority !== priority) node.style.setProperty(name, value, priority);
    }
    if (!node.style.length && !after.hasAttribute("style")) node.removeAttribute("style");
  }

  function applyHtml({ documentAfter, actions }) {
    const touched = [];
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const focused = actions.some(action => action.order) && document.activeElement;
    const selection = focused?.matches?.("input, textarea") && focused.selectionStart != null
      ? [focused.selectionStart, focused.selectionEnd, focused.selectionDirection] : null;
    for (const action of actions) {
      const { node, before, after, style, identityAssigned, replace } = action;
      if (action.additions) {
        const added = action.additions.map(el => document.importNode(el, true));
        if (action.prependToAnchor) node.before(...added);
        else node.after(...added);
        touched.push(...added);
      } else if (action.removeRoot) {
        node.remove();
      } else if (action.order) {
        applyLayout(action);
        touched.push(...(action.added.length ? action.added : [node]));
      } else if (action.edits) {
        for (const { child, value } of action.edits) child.data = value;
        touched.push(node);
      } else if (action.label !== undefined) {
        node.textContent = action.label;
        touched.push(node);
      } else if (style) {
        if (identityAssigned) {
          if (after.hasAttribute("data-vid")) node.setAttribute("data-vid", after.getAttribute("data-vid"));
          else node.removeAttribute("data-vid");
        }
        if (after.hasAttribute(motion)) node.setAttribute(motion, after.getAttribute(motion));
        else node.removeAttribute(motion);
        patchStyle(node, before, after);
        node.dispatchEvent(new CustomEvent("vitruvius:source-style", {
          bubbles: true, detail: { before: before.style, after: after.style },
        }));
        touched.push(node);
      } else if (replace) {
        const copy = document.importNode(after, true);
        node.replaceWith(copy);
        touched.push(copy);
        if (!reduced && copy.localName !== "template") {
          const opacity = Number(getComputedStyle(copy).opacity);
          copy.animate([{ opacity: opacity * 0.65 }, { opacity }], { duration: 180, easing: "ease-out" });
        }
      } else {
        node.setAttribute("data-vsrc", after.getAttribute("data-vsrc"));
      }
    }
    if (focused?.isConnected && document.activeElement === document.body && focused !== document.body) {
      focused.focus({ preventScroll: true });
    }
    // Some engines retain the focused field but collapse its range when an ancestor moves.
    if (selection && focused === document.activeElement &&
        (focused.selectionStart !== selection[0] || focused.selectionEnd !== selection[1] ||
         focused.selectionDirection !== selection[2])) focused.setSelectionRange(...selection);
    const proof = revisionMeta(documentAfter)?.getAttribute("data-vtext-edits");
    if (proof) revisionMeta()?.setAttribute("data-vtext-edits", proof);
    else revisionMeta()?.removeAttribute("data-vtext-edits");
    rendered = documentAfter.documentElement;
    return { ...describe(touched), exact: true };
  }

  function stylesheetRules(rules, result = new Map()) {
    for (const rule of rules) {
      if (rule.selectorText) {
        result.set(rule.selectorText, (result.get(rule.selectorText) || "") + rule.cssText);
      }
      if (rule.cssRules) stylesheetRules(rule.cssRules, result);
    }
    return result;
  }

  function sheetPath(href) {
    const url = new URL(href);
    return url.origin === location.origin ? decodeURIComponent(url.pathname).slice(1) : null;
  }

  function sheetPaths(sheet, paths = new Set()) {
    if (!sheet?.href) return paths;
    const path = sheetPath(sheet.href);
    if (!path || paths.has(path)) return paths;
    paths.add(path);
    for (const rule of sheet.cssRules) {
      if (rule.type === CSSRule.IMPORT_RULE) sheetPaths(rule.styleSheet, paths);
    }
    return paths;
  }

  function stageStyles(files, revision) {
    if (!files.length) return [];
    const paths = new Set(files.map((file) => file.replace(/^public\//, "")));
    const matched = new Set();
    const stages = [];
    for (const node of document.querySelectorAll('link[rel~="stylesheet"][href]')) {
      const path = sheetPath(node.href);
      if (!path || node.disabled || node.relList.contains("alternate")) continue;
      const affected = [path, ...sheetPaths(node.sheet)].filter((file) => paths.has(file));
      if (!affected.length) continue;
      for (const file of affected) matched.add(file);
      const next = node.cloneNode();
      const url = new URL(node.href);
      url.searchParams.set("__vitruvius_revision", revision);
      next.href = url.href;
      next.media = "not all";
      stages.push({ node, next });
    }
    return matched.size === paths.size ? stages : null;
  }

  async function loadStyles(stages) {
    const ready = await Promise.all(stages.map((stage) => new Promise((resolve) => {
      const { node, next } = stage;
      const finish = (loaded) => {
        clearTimeout(timer);
        next.onload = next.onerror = null;
        resolve(loaded);
      };
      const timer = setTimeout(() => finish(false), 3500);
      stage.finish = finish;
      next.onload = () => finish(Boolean(next.sheet));
      next.onerror = () => finish(false);
      node.after(next);
    })));
    return ready.every(Boolean);
  }

  function applyStyles(stages) {
    const selectors = new Set();
    for (const { node, next } of stages) {
      const oldRules = stylesheetRules(node.sheet?.cssRules || []);
      const newRules = stylesheetRules(next.sheet.cssRules);
      for (const selector of new Set([...oldRules.keys(), ...newRules.keys()])) {
        if (oldRules.get(selector) !== newRules.get(selector)) selectors.add(selector);
      }
    }
    // Activate every replacement before removing the old cascade.
    for (const { node, next } of stages) {
      if (node.hasAttribute("media")) next.setAttribute("media", node.getAttribute("media"));
      else next.removeAttribute("media");
    }
    for (const { node } of stages) node.remove();
    return selectors;
  }

  async function refreshDocument(change) {
    const route = location.href;
    const css = change.files.filter((file) => /\.css$/i.test(file));
    const pages = change.files.filter((file) => /^pages\/.+\.html$/i.test(file));
    if (css.length + pages.length !== change.files.length || !change.files.length) return { applied: false };
    window.__canvasProposals?.suspend();      // compare the page as it was served, without what is only proposed
    const stages = stageStyles(css, change.revision);
    if (!stages) return { applied: false };
    try {
      const [html, stylesReady] = await Promise.all([
        pages.length ? prepareHtml(change, pages).catch(() => null) : null,
        loadStyles(stages),
      ]);
      if (!stylesReady) return { applied: false, stylesheetFailed: true };
      if (location.href !== route || (pages.length && !html) || stages.some(({ node, next }) => !node.isConnected || !next.isConnected) ||
          html?.actions.some(({ node, edits }) => !node.isConnected ||
            edits?.some(({ child, old }) => child.parentNode !== node || child.data !== old))) return { applied: false };

      const selectors = applyStyles(stages);
      const targets = html ? applyHtml(html) : {};
      return { applied: true, targets: { ...targets, selectors: [...new Set([...selectors, ...(targets.selectors || [])])] } };
    } finally {
      for (const { node, next, finish } of stages) {
        finish?.(false);
        if (node.isConnected) next.remove();
      }
    }
  }

  function highlight(change, targets = []) {
    const sources = new Set(change.sources || []);
    if (sources.size) targets = sourced(document).filter((node) => sources.has(node.getAttribute("data-vsrc")));
    for (const selector of change.selectors || []) {
      try { targets.push(...document.querySelectorAll(selector)); } catch {}
    }
    if (!targets.length && !change.exact && change.ranges) {
      targets = sourced(document).filter((node) => {
        const position = provenance(node);
        const range = position && change.ranges[position[1]]?.after;
        return range && Number(position[2]) >= range[0] && Number(position[2]) <= range[1];
      });
    }
    if (!targets.length && !change.exact) targets = [document.querySelector("main") || document.body];
    if (!targets.length) return;

    layer?.remove();
    const overlay = document.createElement("div");
    overlay.dataset.vLiveLayer = "";
    overlay.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:2147483646;";
    const shadow = overlay.attachShadow({ mode: "open" });
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    for (const target of [...new Set(targets)].slice(0, 12)) {
      const rect = target.getBoundingClientRect();
      if (!rect.width || !rect.height || rect.bottom <= 0 || rect.top >= innerHeight ||
          rect.right <= 0 || rect.left >= innerWidth) continue;
      const border = document.createElement("div");
      border.style.cssText = "position:absolute;box-sizing:border-box;border:2px solid #1883ff;" +
        "border-radius:3px;box-shadow:0 0 0 1px white;pointer-events:none;";
      Object.assign(border.style, {
        left: Math.max(1, rect.left) + "px", top: Math.max(1, rect.top) + "px",
        width: (Math.min(innerWidth - 1, rect.right) - Math.max(1, rect.left)) + "px",
        height: (Math.min(innerHeight - 1, rect.bottom) - Math.max(1, rect.top)) + "px",
      });
      shadow.append(border);
      if (!reduced) border.animate([{ opacity: 0.3 }, { opacity: 1 }], { duration: 180, easing: "ease-out" });
    }
    document.body.append(overlay);
    layer = overlay;
    const dismiss = new AbortController();
    const remove = () => { overlay.remove(); dismiss.abort(); };
    window.addEventListener("scroll", remove, { once: true, signal: dismiss.signal });
    setTimeout(remove, 1250);
  }

  document.addEventListener("vitruvius:canvas-changed", ({ detail }) => {
    if (detail instanceof Element && detail.isConnected) highlight({ exact: true }, [detail]);
  });

  // Update only the actual root declarations in this preview's CSSOM. Keep the
  // cascade, component overrides and live form state intact during comparison.
  let trialSequence = 0;
  let restorePalette;
  function clearPalette() {
    trialSequence++;
    restorePalette?.();
    restorePalette = undefined;
  }
  window.addEventListener("pagehide", clearPalette);
  window.addEventListener("vitruvius:preview-updated", clearPalette);

  function typeMeasure() {
    const title = document.querySelector("h1");
    let lines = 0;
    if (title) {
      const range = document.createRange();
      range.selectNodeContents(title);
      lines = new Set([...range.getClientRects()].filter(r => r.width && r.height).map(r => Math.round(r.top))).size;
    }
    return { lines, width: innerWidth, overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth) };
  }

  async function trialPalette({revision, file, current, values, fonts}) {
    clearPalette();
    if (!values) return {applied: true};
    const sequence = trialSequence;
    const keys = Object.keys(values);
    const valid = (name, value) => typeof value === "string" && (fonts
      ? /^--vt-(heading|body)$/.test(name) && /^["'a-zA-Z0-9 ,_-]+$/.test(value) && CSS.supports("font-family", value)
      : name === "color-scheme"
      ? /^(light|dark)$/.test(value)
      : /^--(?:vt-)?(?:bg|fg|panel|soft|muted|line|primary|on-primary|ink|accent|surface)$/.test(name) &&
        /^#[a-fA-F0-9]{6}$/.test(value));
    if (!keys.length || keys.some(k => !valid(k, values[k]) || !valid(k, current?.[k]))) return {applied: false};
    let loaded = [];
    if (fonts) {
      try {
        loaded = await Promise.all(Object.entries(fonts).map(([name, src]) => {
          if (!["VT Barlow", "VT Instrument Serif"].includes(name) || !/^data:font\/ttf;base64,[A-Za-z0-9+/]+=*$/.test(src))
            throw new Error("Unsupported font");
          const descriptors = name === "VT Instrument Serif" ? {weight: "100 900"} : {};
          return new FontFace(name, 'url("' + src + '")', descriptors).load();
        }));
      } catch { return {applied: false}; }
    }
    if (sequence !== trialSequence || revisionMeta()?.content !== revision ||
        !["assets/style.css", "assets/starter-tokens.css"].includes(file)) return {applied: false};
    const sheets = [...document.styleSheets].filter(sheet => sheet.href && !sheet.disabled && sheetPath(sheet.href) === file);
    if (sheets.length !== 1) return {applied: false};
    const rule = sheets[0].cssRules[0];
    const root = document.documentElement;
    if (!rule?.selectorText || !root.matches(rule.selectorText)) return {applied: false};
    const matches = data => {
      const actual = getComputedStyle(root);
      return keys.every(k => actual.getPropertyValue(k).trim() === data[k]);
    };
    if (!matches(current) || keys.some(k => rule.style.getPropertyPriority(k) ||
        rule.style.getPropertyValue(k).trim() !== current[k])) return {applied: false};
    const before = fonts && typeMeasure();
    restorePalette = () => {
      for (const k of keys) {
        if (rule.style.getPropertyValue(k).trim() === values[k]) rule.style.setProperty(k, current[k]);
      }
      for (const face of loaded) document.fonts.delete(face);
    };
    for (const face of loaded) document.fonts.add(face);
    for (const k of keys) rule.style.setProperty(k, values[k]);
    if (matches(values)) return fonts ? {applied: true, before, after: typeMeasure()} : {applied: true};
    clearPalette();
    return {applied: false};
  }

  window.addEventListener("message", async (event) => {
    const message = event.data;
    if (event.source !== window.parent || message?.hoardDock !== 1 ||
        (hostOrigin && event.origin !== hostOrigin)) return;
    const reply = (result) => event.source.postMessage({
      hoardDock: 1, type: message.type + "/result", request: message.request, result,
    }, event.origin);
    if (message.type === "canvas/state") {
      hostOrigin = event.origin;
      reply({ route: location.pathname + location.search + location.hash, scroll: [scrollX, scrollY] });
    } else if (message.type === "canvas/restore") {
      hostOrigin = event.origin;
      if (Array.isArray(message.scroll) && message.scroll.length === 2 && message.scroll.every(Number.isFinite)) {
        window.scrollTo({ left: message.scroll[0], top: message.scroll[1], behavior: "instant" });
      }
      reply({ revision: revisionMeta()?.content });
    } else if (hostOrigin && message.type === "canvas/palette") {
      try { reply(await trialPalette(message)); }
      catch { clearPalette(); reply({ applied: false }); }
    } else if (hostOrigin && message.type === "canvas/refresh") {
      try {
        const { change } = message;
        const meta = revisionMeta();
        if (meta?.content && meta.content !== change.previous_revision) return reply({ applied: false });
        const result = await refreshDocument(change);
        if (result.applied) {
          if (meta) meta.content = change.revision;
          window.dispatchEvent(new Event("vitruvius:preview-updated"));
        }
        reply(result);
      } catch {
        reply({ applied: false });
      }
    } else if (hostOrigin && message.type === "canvas/changed") {
      highlight(message);
    }
  });
})();
