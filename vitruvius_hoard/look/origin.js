/* Where a measured value is written: for each asked element, the rule that wins for a property (file, media, selector, value).
   (asked: [{i, el, props, pseudo, inherit, every}]) => [{i, at, src, display}]. Reads only; needs window.__lookEls from probe.js. */
(asked) => {
  const els = window.__lookEls || [], styles = [...document.querySelectorAll("style")], all = [];
  let n = 0;
  const name = (s) => { if (s.href) { const u = new URL(s.href, location.href); return u.origin === location.origin ? decodeURIComponent(u.pathname) : s.href; } return styles.includes(s.ownerNode) ? "<style>" : ""; };
  const walk = (list, file, media, layer, up) => {
    for (const r of list || []) {
      const kind = r.constructor.name;
      if (r.selectorText !== undefined) {
        all.push({ sel: r.selectorText, full: up ? (r.selectorText.includes("&") ? r.selectorText.replace(/&/g, ":is(" + up + ")") : ":is(" + up + ") " + r.selectorText) : r.selectorText, style: r.style, file, media, layer, n: n++, up });
        if (r.cssRules && r.cssRules.length) walk(r.cssRules, file, media, layer, r.selectorText);
      } else if (r.styleSheet) { try { walk(r.styleSheet.cssRules, name(r.styleSheet), media, layer); } catch (e) { /* another origin */ }
      } else if (r.cssRules && !/Keyframes|FontFace|Property/.test(kind)) {
        if (r.media && !matchMedia(r.media.mediaText).matches) continue;
        if (kind === "CSSSupportsRule" && !CSS.supports(r.conditionText)) continue;
        const layered = kind === "CSSLayerBlockRule";
        walk(r.cssRules, file, [...media, r.media ? "@media " + r.media.mediaText : layered ? "@layer " + (r.name || "") : kind === "CSSSupportsRule" ? "@supports " + r.conditionText : (r.cssText.split("{")[0] || "").trim()], layer || layered, up);
      }
    }
  };
  for (const s of document.styleSheets) { try { walk(s.cssRules, name(s), [], false); } catch (e) { /* another origin */ } }

  const parts = (s) => { const out = []; let d = 0, cur = ""; for (const c of s) { if (c === "(" || c === "[") d++; else if (c === ")" || c === "]") d--; if (c === "," && !d) { out.push(cur.trim()); cur = ""; } else cur += c; } out.push(cur.trim()); return out.filter(Boolean); };
  const weight = (s) => { s = s.replace(/:where\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)/g, ""); const c = (re) => (s.match(re) || []).length; return c(/#[\w-]+/g) * 1e4 + c(/\.[\w-]+|\[[^\]]*\]|(?<!:):(?!not\b|is\b|has\b|:)[\w-]+/g) * 100 + (s.replace(/[#.][\w-]+|\[[^\]]*\]|::?[\w-]+/g, " ").match(/[a-z][\w-]*/gi) || []).length; };
  const more = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] > b[i]; return false; };
  const find = (el, props, pseudo) => {
    let best = null;
    for (const r of all) {
      let prop = props.find((p) => r.style.getPropertyValue(p)); if (!prop) continue;
      for (const part of parts(r.full)) {
        const m = /::?(before|after|placeholder|marker)$/.exec(part); if ((m ? "::" + m[1] : "") !== (pseudo || "")) continue;
        let ok = false; try { ok = el.matches(m ? part.slice(0, m.index) || "*" : part); } catch (e) { /* not for matches() */ }
        if (!ok) continue;
        const hard = r.style.getPropertyPriority(prop) === "important", k = [hard ? 1 : 0, r.layer ? 0 : 1, weight(part), r.n];
        if (!best || more(k, best.k)) best = { k, r, prop, hard };
      }
    }
    const own = !pseudo && el.style && props.find((p) => el.style.getPropertyValue(p));
    if (own && !(best && best.hard)) return { inline: true, prop: own, value: el.style.getPropertyValue(own) };
    return best && { file: best.r.file, media: best.r.media, selector: best.r.sel, ...(best.r.up ? { inside: best.r.up } : {}), prop: best.prop, value: best.r.style.getPropertyValue(best.prop), important: best.hard || undefined };
  };
  const rule = (r, prop) => ({ file: r.file, media: r.media, selector: r.sel, ...(r.up ? { inside: r.up } : {}), prop, value: r.style.getPropertyValue(prop), important: r.style.getPropertyPriority(prop) === "important" || undefined });

  return asked.map(({ i, el: at, props, pseudo, inherit, every }) => {
    if (every === "hover-lift") {
      const found = [];
      for (const r of all) if (/:hover/.test(r.sel)) for (const p of ["transform", "translate", "scale"]) { const v = r.style.getPropertyValue(p); if (v && !/^none$/.test(v) && (p === "transform" ? /scale\(\s*1\.\d+|translate(Y|3d)?\([^)]*-\s*[\d.]+/.test(v) : p === "scale" ? parseFloat(v) > 1 : /-/.test(v))) { let live = true; try { live = parts(r.full).some((s) => document.querySelector(s.replace(/:hover/g, "").replace(/::[\w-]+$/, "") || "*")); } catch (e) { /* keep it */ } if (live) found.push(rule(r, p)); } }
      return { i, every: found.slice(0, 12) };
    }
    if (every === "transition-all") return { i, every: all.filter((r) => r.style.getPropertyValue("transition-property") === "all" && /^all\b|\ball\b/.test(r.style.getPropertyValue("transition") || "all")).slice(0, 16).map((r) => rule(r, "transition")) };
    let el = els[at], up = 0, found = null; if (!el) return { i };
    const src = el.closest?.("[data-vsrc]")?.getAttribute("data-vsrc") || undefined, display = getComputedStyle(el).display;
    while (el && el.matches && !(found = find(el, props, pseudo)) && inherit) { el = el.parentElement; up++; }
    return { i, at: found ? { ...found, ...(up ? { up } : {}) } : null, src, display };
  });
}
