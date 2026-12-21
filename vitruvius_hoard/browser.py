"""The Playwright worker: one background thread owning a sync Playwright
instance, fed through a queue.Queue, one page at a time. Launches lazily on
the first job. Jobs never block the asyncio event loop — callers submit a
job and wait on a threading.Event-backed future with a timeout.

Tests never touch this module's real browser: they inject a ``FakeBrowser``
(same public interface: ``capture`` and ``probe``) through ``Services``.

Which browser to start (`hoard_link.web.browser`: system Chrome / Edge, Playwright's Chromium wherever it was installed),
which URLs may be opened (`hoard_link.web.safety`: public hosts only; every redirect and every sub-request the page makes is
checked too) and how the scroll video is encoded (`hoard_link.media`) are the shared Hoard Link pieces.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import queue
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote, urlsplit

from .hoard_link.media import bins as media_bins
from .hoard_link.media.ffmpeg import FFmpeg
from .hoard_link.web import browser as web_browser
from .hoard_link.web import safety
from .render_coverage import capture_full_page

log = logging.getLogger("vitruvius.browser")


def _origin(url: str) -> tuple[str, Optional[str], int]:
    parts = urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


def loopback_preview(url: Optional[str]) -> bool:
    if not url:
        return False
    try:
        host = urlsplit(url).hostname
        local = host == "localhost" or ipaddress.ip_address(host or "").is_loopback
        return local and safety.check_url(url, safety.INTERNAL) is None
    except ValueError:
        return False

# The probe JS: must never throw. Every metric is wrapped in try/catch and
# missing/failed metrics are simply omitted or null.
FORM_CONTROLS_JS = r"""
() => {
  const nativeSelector = "select, input:is([type=date], [type=time], [type=radio], [type=checkbox])";
  const all = [...document.querySelectorAll(nativeSelector)].slice(0, 250);
  const visible = (element) => {
    const style = getComputedStyle(element);
    return element.getClientRects().length > 0 && style.visibility === "visible" &&
      Number(style.opacity) > .01 && (element.checkVisibility?.({ opacityProperty: true }) ?? true);
  };
  const controls = all.filter(visible);
  const hasForm = controls.length > 0 || [...document.querySelectorAll("form,[role=form]")].some(visible);
  const tokenized = (style) => {
    const known = ["--color-bg", "--color-background", "--color-surface", "--color-primary",
                   "--color-primary-500", "--color-on-bg", "--ds-surface", "--ds-primary"];
    if (known.some((token) => style.getPropertyValue(token).trim())) return true;
    const short = ["--surface", "--paper", "--bg", "--ink", "--accent", "--primary", "--line", "--border"];
    return short.filter((token) => style.getPropertyValue(token).trim()).length >= 2;
  };
  if (!controls.length) return { has_form: hasForm, unstyled: [] };

  // The shadow tree holds browser defaults, isolated from this page's author styles.
  const host = document.createElement("span");
  host.setAttribute("aria-hidden", "true");
  host.style.cssText = "all:initial;position:fixed;left:-10000px;top:0;visibility:hidden;pointer-events:none";
  const shadow = host.attachShadow({mode: "open"});
  document.body.append(host);
  try {
    const face = ["appearance", "backgroundColor", "backgroundImage", "borderTopColor", "borderTopStyle",
                  "borderTopWidth", "borderTopLeftRadius", "boxShadow"];
    const defaults = new Map();
    const unstyled = [];
    for (const element of controls) {
      const select = element.localName === "select";
      const kind = select ? "select" : element.type;
      const style = getComputedStyle(element);
      const props = kind === "radio" || kind === "checkbox" ? [...face, "accentColor"] : face;
      const scheme = style.colorScheme;
      const key = JSON.stringify([kind, scheme, element.disabled, element.multiple, element.size]);
      if (!defaults.has(key)) {
        const baseline = document.createElement(select ? "select" : "input");
        if (select) {
          baseline.multiple = element.multiple;
          if (element.hasAttribute("size")) baseline.size = element.size;
        } else baseline.type = kind;
        baseline.disabled = element.disabled;
        baseline.style.colorScheme = scheme;
        shadow.append(baseline);
        const bare = getComputedStyle(baseline);
        defaults.set(key, props.map((prop) => bare[prop]));
      }
      if (!props.every((prop, i) => style[prop] === defaults.get(key)[i])) continue;
      const label = element.labels?.[0]?.textContent || element.getAttribute("aria-label") || "";
      unstyled.push({
        kind,
        index: all.indexOf(element),
        element: (element.id ? element.localName + "#" + element.id : element.localName).slice(0, 120),
        label: label.replace(/\s+/g, " ").trim().slice(0, 120),
        tokenized: tokenized(style),
      });
    }
    return { has_form: hasForm, unstyled };
  } finally {
    host.remove();
  }
}
"""


PROBE_JS = r"""
() => {
  const out = {};
  const safe = (key, fn) => { try { out[key] = fn(); } catch (e) { out[key] = null; out[key + "_error"] = String(e && e.message || e); } };

  safe("page_meta", () => {
    const meta = (name) => { const el = document.querySelector(`meta[name="${name}"], meta[property="${name}"]`); return el ? (el.getAttribute("content") || "") : ""; };
    return { title: document.title || "", description: meta("description") || meta("og:description"), og_title: meta("og:title"), og_image: meta("og:image"), lang: document.documentElement.lang || "" };
  });

  safe("viewport_meta", () => {
    const m = document.querySelector('meta[name="viewport"]');
    return m ? m.getAttribute("content") : null;
  });
  safe("lang", () => document.documentElement.lang || null);

  safe("fonts", () => {
    const families = new Set();
    try { document.fonts.forEach(f => families.add(f.family)); } catch (e) {}
    const pick = (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      return getComputedStyle(el).fontFamily;
    };
    return { loaded: Array.from(families), h1: pick("h1"), h2: pick("h2"), p: pick("p"), button: pick("button") };
  });

  safe("colors", () => {
    const seen = new Map();
    const all = Array.from(document.querySelectorAll("*")).slice(0, 2000);
    const sized = all.map(el => {
      const r = el.getBoundingClientRect();
      return { el, area: r.width * r.height };
    }).sort((a, b) => b.area - a.area).slice(0, 300);
    for (const { el } of sized) {
      const cs = getComputedStyle(el);
      const key = cs.color + "|" + cs.backgroundColor;
      if (!seen.has(key)) seen.set(key, { color: cs.color, background: cs.backgroundColor, count: 0, els: [] });
      const row = seen.get(key);
      row.count += 1;
      if (row.els.length < 3) {
        const c = (typeof el.className === "string" ? el.className : "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
        const name = el.localName + (el.id ? "#" + el.id : "") + (c.length ? "." + c.join(".") : "");
        if (!row.els.includes(name)) row.els.push(name);
      }
    }
    return Array.from(seen.values()).slice(0, 40);
  });
  // What the page is painted on: the root and body fills plus any block that covers half of the document.
  safe("surfaces", () => {
    const page = Math.max(1, document.documentElement.scrollWidth * document.documentElement.scrollHeight);
    const rows = [];
    for (const el of [document.documentElement, ...Array.from(document.querySelectorAll("body, body *")).slice(0, 400)]) {
      const r = el.getBoundingClientRect(), bg = getComputedStyle(el).backgroundColor;
      if (bg === "rgba(0, 0, 0, 0)" || (el !== document.body && el !== document.documentElement && r.width * r.height < page * 0.5)) continue;
      rows.push({ el: el.localName, background: bg });
    }
    return rows.length ? rows.slice(0, 8) : [{ el: "html", background: "rgb(255, 255, 255)" }];
  });

  safe("heading_order", () => {
    const heads = Array.from(document.querySelectorAll("h1,h2,h3,h4,h5,h6"));
    return heads.map(h => parseInt(h.tagName[1], 10));
  });

  safe("images_without_alt", () => {
    return Array.from(document.querySelectorAll("img")).filter(img => !img.hasAttribute("alt")).length;
  });

  safe("small_tap_target_details", () => {
    const targets = Array.from(document.querySelectorAll("button,a"));
    const details = [];
    for (const t of targets) {
      if (typeof t.checkVisibility === 'function' && !t.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
      const r = t.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0 || (r.width >= 44 && r.height >= 44)) continue;
      const segments = [];
      for (let el = t; el && el !== document.body; el = el.parentElement) {
        if (el.id) { segments.unshift('#' + CSS.escape(el.id)); break; }
        const siblings = el.parentElement ? Array.from(el.parentElement.children).filter(s => s.localName === el.localName) : [el];
        segments.unshift(el.localName + (siblings.length > 1 ? ':nth-of-type(' + (siblings.indexOf(el) + 1) + ')' : ''));
      }
      details.push({selector: segments.join(' > '), width: Math.round(r.width * 10) / 10, height: Math.round(r.height * 10) / 10});
    }
    return details;
  });
  out.small_tap_targets = (out.small_tap_target_details || []).length;
  safe("page_background", () => {
    const body = document.body && getComputedStyle(document.body).backgroundColor;
    return body && body !== 'rgba(0, 0, 0, 0)' ? body : getComputedStyle(document.documentElement).backgroundColor;
  });

  safe("contrast_pairs", () => {
    const nodes = [];
    const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode()) && nodes.length < 400) {
      if (n.textContent && n.textContent.trim().length > 1) nodes.push(n.parentElement);
    }
    const pairs = [];
    const firstStop = (img) => { const m = (img || "").match(/rgba?\([^)]*\)/); return m ? m[0] : null; };
    const effectiveBg = (el) => {
      // Walk up until a non-transparent background (or the first stop of a gradient).
      let node = el;
      while (node && node !== document.documentElement) {
        const cs = getComputedStyle(node);
        const bg = cs.backgroundColor || "";
        const m = bg.match(/rgba?\(([^)]*)\)/);
        if (m) { const parts = m[1].split(",").map(Number); if (parts.length < 4 || parts[3] > 0.05) return bg; }
        const stop = firstStop(cs.backgroundImage);
        if (stop) return stop;
        node = node.parentElement;
      }
      const root = getComputedStyle(document.documentElement).backgroundColor;
      return (/rgba\(.*, ?0\)/.test(root) || root === "transparent") ? "rgb(255, 255, 255)" : root;
    };
    const seen = new Set();
    for (const el of nodes) {
      if (!el || seen.has(el)) continue;
      seen.add(el);
      const cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.fontSize) < 6) continue;
      pairs.push({ color: cs.color, background: effectiveBg(el), text: (el.textContent || "").trim().slice(0, 40), size: parseFloat(cs.fontSize), weight: cs.fontWeight });
    }
    return pairs.slice(0, 200);
  });

  safe("reduced_motion_css_present", () => {
    for (const sheet of document.styleSheets) {
      try {
        for (const rule of sheet.cssRules || []) {
          if (rule.media && rule.media.mediaText && rule.media.mediaText.includes("prefers-reduced-motion")) return true;
        }
      } catch (e) { /* cross-origin sheet */ }
    }
    return false;
  });

  safe("color_scheme_present", () => {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) return true;
    for (const sheet of document.styleSheets) {
      try {
        for (const rule of sheet.cssRules || []) {
          if (rule.style && rule.style.getPropertyValue && rule.style.getPropertyValue("color-scheme")) return true;
          if (rule.media && rule.media.mediaText && rule.media.mediaText.includes("prefers-color-scheme")) return true;
        }
      } catch (e) {}
    }
    return false;
  });

  safe("animations_count", () => {
    let count = 0;
    for (const el of document.querySelectorAll("*")) {
      try { count += el.getAnimations().length; } catch (e) {}
    }
    return count;
  });

  safe("scroll_driven_count", () => {
    let count = 0;
    for (const el of document.querySelectorAll("*")) {
      const cs = getComputedStyle(el);
      if (cs.animationTimeline && cs.animationTimeline !== "auto") count += 1;
    }
    return count;
  });

  safe("external_libs", () => {
    const w = window;
    const libs = [];
    if (w.gsap) libs.push("gsap");
    if (w.Motion || w.framerMotion) libs.push("framer-motion");
    if (w.Lenis) libs.push("lenis");
    if (w.THREE) libs.push("three");
    if (w.Swiper) libs.push("swiper");
    if (w.lottie) libs.push("lottie");
    if (w.anime) libs.push("anime");
    if (w.AOS) libs.push("aos");
    if (w.LocomotiveScroll) libs.push("locomotive-scroll");
    return libs;
  });

  safe("dom_size", () => document.querySelectorAll("*").length);

  safe("font_sizes", () => {
    const sizes = new Set();
    for (const sel of ["h1", "h2", "h3", "h4", "p", "span", "a", "button"]) {
      for (const el of Array.from(document.querySelectorAll(sel)).slice(0, 20)) {
        sizes.add(getComputedStyle(el).fontSize);
      }
    }
    return Array.from(sizes);
  });

  safe("long_paragraphs", () => {
    let count = 0;
    for (const p of Array.from(document.querySelectorAll("p")).slice(0, 100)) {
      const r = p.getBoundingClientRect();
      const fs = parseFloat(getComputedStyle(p).fontSize) || 16;
      if (r.width > 0 && r.width / (fs * 0.5) > 90) count += 1;
    }
    return count;
  });

  safe("long_transition_count", () => {
    let count = 0;
    for (const el of Array.from(document.querySelectorAll("*")).slice(0, 1000)) {
      const cs = getComputedStyle(el);
      const durations = (cs.transitionDuration || "").split(",").map(s => parseFloat(s) || 0);
      if (durations.some(d => d > 0.8)) count += 1;
    }
    return count;
  });

  safe("linear_easing_count", () => {
    let count = 0;
    for (const el of Array.from(document.querySelectorAll("*")).slice(0, 1000)) {
      const cs = getComputedStyle(el);
      if ((cs.transitionTimingFunction || "").includes("linear") || (cs.animationTimingFunction || "").includes("linear")) count += 1;
    }
    return count;
  });

  safe("generic_defaults", () => {
    // A computed font-family is the requested stack, even when its first
    // face never loaded. Resolve the first available face against two fallbacks.
    const generic = new Set(["serif", "sans-serif", "monospace", "system-ui",
      "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "cursive", "fantasy"]);
    const stockSans = new Set(["inter", "roboto", "arial", "helvetica", "helvetica neue",
      "-apple-system", "system-ui", "segoe ui", "sans-serif", "blinkmacsystemfont",
      "ui-sans-serif", "verdana", "tahoma"]);
    const stock = new Set([...generic, ...stockSans, "times new roman", "georgia", "courier new"]);
    const canvas = document.createElement("canvas").getContext("2d");
    const sample = "Hamburgefonts 0123456789 ÁçMWil";
    const widths = (family, base, weight) => {
      canvas.font = weight + " 40px " + (family ? family + ", " : "") + base;
      return canvas.measureText(sample).width;
    };
    const resolved = new Map();
    const renderedFamily = (cs) => {
      const key = cs.fontWeight + " " + cs.fontFamily;
      if (resolved.has(key)) return resolved.get(key);
      let used = "";
      for (const part of cs.fontFamily.match(/"[^"]*"|'[^']*'|[^,]+/g) || []) {
        const css = part.trim();
        const name = css.replace(/["']/g, "").toLowerCase();
        const available = canvas && ["monospace", "serif"].some(base =>
          widths(css, base, cs.fontWeight) !== widths("", base, cs.fontWeight));
        if (available || generic.has(name) && !name.startsWith("ui-")) {
          used = name;
          break;
        }
      }
      resolved.set(key, used);
      return used;
    };
    const text = Array.from(document.querySelectorAll("h1,h2,h3,h4,p,li,label,blockquote,td"))
      .filter(el => el.getClientRects().length && el.textContent.trim().length > 3)
      .slice(0, 160);
    const families = new Map();
    for (const el of text) {
      const cs = getComputedStyle(el);
      if (cs.visibility !== "visible" || +cs.opacity === 0) continue;
      const rendered = renderedFamily(cs);
      if (!rendered) continue;
      const row = families.get(rendered) || {rendered, requested: new Set(), elements: new Set()};
      row.requested.add(cs.fontFamily);
      row.elements.add(el.localName + (el.id ? "#" + el.id : ""));
      families.set(rendered, row);
    }
    const fonts = [...families.values()].map(({rendered, requested, elements}) =>
      ({rendered, requested: [...requested].slice(0, 4), elements: [...elements].slice(0, 6)}));
    const onlyGeneric = fonts.length > 0 && (fonts.every(f => stockSans.has(f.rendered)) ||
      fonts.length === 1 && stock.has(fonts[0].rendered));
    const buttons = Array.from(document.querySelectorAll("button, .btn, [class*=button], a[class*=cta], [role=button]")).slice(0, 30);
    let purpleBlueGradient = false;
    const hueOf = (rgb) => {
      const m = rgb.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/); if (!m) return null;
      const r = +m[1] / 255, g = +m[2] / 255, b = +m[3] / 255, max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
      if (d < 0.08) return null;
      let h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
      h = Math.round(h * 60); return h < 0 ? h + 360 : h;
    };
    for (const b of buttons) {
      const bg = getComputedStyle(b).backgroundImage || "";
      if (!bg.includes("gradient")) continue;
      const hues = (bg.match(/rgba?\([^)]*\)/g) || []).map(hueOf).filter(h => h !== null);
      // purple/violet (250-300) meeting blue (200-250) = the stock gradient
      if (hues.some(h => h >= 250 && h <= 300) && hues.some(h => h >= 195 && h < 250)) { purpleBlueGradient = true; break; }
    }
    const emojiIcons = /\p{Extended_Pictographic}/u.test((document.body && document.body.innerText || "").slice(0, 4000));
    const sections = document.querySelectorAll("section, main > div").length;
    return { fonts_only_generic: onlyGeneric, fonts, purple_blue_gradient_buttons: purpleBlueGradient, emoji_icons: emojiIcons, section_count: sections };
  });

  safe("native_controls", () => {
    const controls = [];
    const language = (document.documentElement.lang || "").toLowerCase();
    const browserLanguage = navigator.language.toLowerCase();
    const dateTypes = ["date", "datetime-local", "month", "week", "time"];
    const selector = "select," + dateTypes.map(type => 'input[type="' + type + '"]').join(",");
    for (const el of Array.from(document.querySelectorAll(selector)).slice(0, 60)) {
      const cs = getComputedStyle(el);
      if (cs.appearance !== "auto" || cs.visibility !== "visible" || +cs.opacity === 0 ||
          cs.display === "none" || el.closest("[hidden], [inert]")) continue;
      const dialog = el.closest("dialog:not([open])");
      const rect = el.getBoundingClientRect();
      if (!(rect.width > 0 && rect.height > 0) && !dialog) continue;
      const type = el.localName === "select" ? "select" : el.type;
      controls.push({
        type, selector: el.localName + (el.id ? "#" + el.id : ""),
        label: el.getAttribute("aria-label") || Array.from(el.labels || []).map(label => label.textContent.trim()).join(" "),
        state: dialog ? "closed_dialog" : "rendered",
        locale_mismatch: type !== "select" && language !== "" &&
          language.split("-")[0] !== browserLanguage.split("-")[0],
      });
    }
    return {controls, language, browser_language: browserLanguage};
  });

  return out;
}
"""

# Layout measured at one viewport width (run after each resize): real sideways scroll with the elements that stick
# out, text cut by its own box (a line crossing the clipping edge, or whole lines hidden right below it; an ellipsis
# or line-clamp marks it as intended) and the visible ink of two text elements covering each other.
LAYOUT_JS = r"""
projectChecks => {
  const W = window.innerWidth;
  const sx = window.scrollX, sy = window.scrollY;
  const doc = document.documentElement;
  const out = {width: W, page_width: doc.scrollWidth, overflow_px: Math.max(0, doc.scrollWidth - W),
               overflowing: [], clipped: [], overlaps: []};
  const label = (el) => {
    let s = el.localName;
    if (el.id) s += '#' + el.id;
    const c = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
    if (c.length) s += '.' + c.join('.');
    return s;
  };
  // Bind evidence to a literal, unique source position. A label alone is not an edit target.
  const sourceCounts = new Map();
  for (const el of document.querySelectorAll('[data-vsrc]')) {
    const key = el.getAttribute('data-vsrc');
    sourceCounts.set(key, (sourceCounts.get(key) || 0) + 1);
  }
  const target = el => {
    const vsrc = el.getAttribute('data-vsrc');
    return vsrc && vsrc.length <= 512 && sourceCounts.get(vsrc) === 1 && !el.closest('[data-vgen]')
      ? {vsrc, tag: el.localName} : null;
  };
  out.page = location.pathname + location.search;
  const words = (el) => (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  const shown = (cs) => cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity || '1') > 0.05;
  const all = document.body ? Array.from(document.body.querySelectorAll('*')).slice(0, 5000) : [];
  const styles = new Map();
  const st = (el) => { let cs = styles.get(el); if (!cs) { cs = getComputedStyle(el); styles.set(el, cs); } return cs; };
  // Chromium can give closed disclosure content line boxes over the next section.
  // Only the first summary (and its descendants) is painted in a closed details.
  const behindDisclosure = el => {
    for (let d = el.closest('details:not([open])'); d; d = d.parentElement?.closest('details:not([open])')) {
      if (!d.querySelector(':scope > summary')?.contains(el)) return true;
    }
    return false;
  };
  const hiddenByAncestor = (el) => {
    if (behindDisclosure(el)) return true;
    for (let p = el; p; p = p.parentElement) if (!shown(st(p))) return true;
    return false;
  };
  const textRects = (el, deep) => {
    const rects = [];
    const range = document.createRange();
    const nodes = deep ? (() => { const a = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) a.push(n); return a; })()
                       : Array.from(el.childNodes).filter(n => n.nodeType === 3);
    for (const n of nodes) {
      if (!n.textContent.trim() || !n.parentElement || !shown(st(n.parentElement)) || behindDisclosure(n.parentElement)) continue;
      range.selectNodeContents(n);
      for (const q of range.getClientRects()) if (q.width > 0.5 && q.height > 0.5) rects.push(q);
    }
    return rects;
  };

  // 1. Real sideways scroll: the innermost elements that stick out past the viewport, outside any scrolling or clipping box.
  if (out.overflow_px > 2) {
    const clippedX = (el) => { for (let p = el.parentElement; p && p !== document.body && p !== doc; p = p.parentElement) { if (st(p).overflowX !== 'visible') return true; } return false; };
    const off = [];
    for (const el of all) {
      const cs = st(el);
      if (!shown(cs) || cs.position === 'fixed' || hiddenByAncestor(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1 || clippedX(el)) continue;
      // A nowrap heading or an unbroken URL can scroll beyond an otherwise well-fitting box.
      let right = r.right;
      if (cs.overflowX === 'visible' && el.scrollWidth > el.clientWidth + 2) {
        for (const q of textRects(el, false)) right = Math.max(right, q.right);
      }
      if (right + sx > W + 2) off.push({el, r, right: right + sx});
    }
    const inner = off.filter(a => !off.some(b => b !== a && a.el.contains(b.el)));
    inner.sort((a, b) => b.right - a.right);
    const protruding = new Set(off.map(({el}) => el));
    out.overflowing = inner.slice(0, 6).map(({el, r, right}) => {
      // Offer the container too when a fixed-width ancestor is carrying its children outside the viewport.
      let container;
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
        if (protruding.has(p) && target(p)) container = {el: label(p), target: target(p)};
      }
      return {el: label(el), target: target(el), text: words(el), width: Math.round(r.width), container,
              right: Math.round(right), by: Math.round(right - W)};
    });
  }

  // 2. Text cut by its own box: a line crossing the clipping edge, or whole lines hidden right below it.
  for (const el of all) {
    if (out.clipped.length >= 12) break;
    const cs = st(el);
    const clipX = cs.overflowX === 'hidden' || cs.overflowX === 'clip';
    const clipY = cs.overflowY === 'hidden' || cs.overflowY === 'clip';
    if ((!clipX && !clipY) || hiddenByAncestor(el)) continue;
    const box = el.getBoundingClientRect();
    if (box.width < 4 || box.height < 4) continue;
    const rects = textRects(el, true);
    if (!rects.length) continue;
    let crossX = 0, crossY = 0, below = 0;
    for (const q of rects) {
      const inX = q.right > box.left && q.left < box.right;
      if (clipY && inX && q.top < box.bottom - 1 && q.bottom > box.bottom + 1) crossY++;
      if (clipY && inX && q.top >= box.bottom - 1 && q.top < box.bottom + 4 * Math.max(q.height, 8)) below++;
      if (clipX && q.top < box.bottom && q.bottom > box.top && q.left < box.right - 1 && q.right > box.right + 1) crossX++;
    }
    if (!crossX && !crossY && !below) continue;
    const intended = cs.textOverflow === 'ellipsis' || (cs.webkitLineClamp && cs.webkitLineClamp !== 'none');
    out.clipped.push({el: label(el), target: target(el), text: words(el), axis: crossX ? (crossY || below ? 'both' : 'x') : 'y',
      lines_cut: crossX + crossY, lines_hidden: below, hidden_px: Math.round(crossX ? el.scrollWidth - el.clientWidth : el.scrollHeight - el.clientHeight),
      intended: !!intended});
  }

  // 3. Text over text: the visible ink of two separate text elements covering each other (ink cut by a clipping
  // ancestor does not count: it is not on screen).
  const clipCache = new Map();
  const clipOf = (el) => {
    if (!el || el === doc) return {l: -Infinity, t: -Infinity, r: Infinity, b: Infinity};
    if (clipCache.has(el)) return clipCache.get(el);
    const up = clipOf(el.parentElement);
    const cs = st(el);
    let c = up;
    if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
      const r = el.getBoundingClientRect();
      c = {l: cs.overflowX !== 'visible' ? Math.max(up.l, r.left) : up.l, r: cs.overflowX !== 'visible' ? Math.min(up.r, r.right) : up.r,
           t: cs.overflowY !== 'visible' ? Math.max(up.t, r.top) : up.t, b: cs.overflowY !== 'visible' ? Math.min(up.b, r.bottom) : up.b};
    }
    clipCache.set(el, c);
    return c;
  };
  const leaves = [];
  for (const el of all) {
    if (leaves.length >= 500) break;
    const cs = st(el);
    if (!shown(cs)) continue;
    const c = clipOf(el);
    const rects = textRects(el, false).map(q => ({left: Math.max(q.left, c.l), right: Math.min(q.right, c.r), top: Math.max(q.top, c.t), bottom: Math.min(q.bottom, c.b)}))
      .filter(q => q.right - q.left > 0.5 && q.bottom - q.top > 0.5).map(q => ({...q, width: q.right - q.left, height: q.bottom - q.top}));
    if (!rects.length) continue;
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    for (const q of rects) { l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); }
    if (r - l < 2 || b - t < 2 || hiddenByAncestor(el)) continue;
    leaves.push({el, rects, l, t, r, b});
  }
  const inkOverlap = (A, B) => {
    let area = 0;
    for (const p of A.rects) for (const q of B.rects) {
      const w = Math.min(p.right, q.right) - Math.max(p.left, q.left), h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
      if (w > 0 && h > 0) area += w * h;
    }
    return area;
  };
  const inkArea = (A) => A.rects.reduce((s, q) => s + q.width * q.height, 0);
  // A bar or button pinned to the bottom edge is a layer of its own: the page scrolls behind it. It only hides text for
  // good when the document ends underneath it, so text counts as covered there and nowhere else.
  const pinned = new Map();
  const pinnedBar = (el) => {
    if (!el || el === document.documentElement) return null;
    if (pinned.has(el)) return pinned.get(el);
    const cs = getComputedStyle(el);
    let bar = null;
    if ((cs.position === 'fixed' || cs.position === 'sticky') && cs.bottom !== 'auto') {
      const r = el.getBoundingClientRect();
      if (window.innerHeight - r.bottom <= 40 && r.bottom - window.innerHeight <= 40 && r.height < window.innerHeight * 0.5) bar = el;
    }
    bar = bar || pinnedBar(el.parentElement);
    pinned.set(el, bar);
    return bar;
  };
  const toEnd = Math.max(0, doc.scrollHeight - window.innerHeight - window.scrollY);
  const endsUnder = (bar, bottom) => getComputedStyle(bar).position === 'fixed' && bottom - toEnd > bar.getBoundingClientRect().top + 2;
  for (let i = 0; i < leaves.length && out.overlaps.length < 10; i++) {
    for (let j = i + 1; j < leaves.length && out.overlaps.length < 10; j++) {
      const A = leaves[i], B = leaves[j];
      if (A.r <= B.l || B.r <= A.l || A.b <= B.t || B.b <= A.t) continue;
      if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
      const barA = pinnedBar(A.el), barB = pinnedBar(B.el);
      if (!barA !== !barB && !endsUnder(barA || barB, barA ? B.b : A.b)) continue;
      const shared = inkOverlap(A, B);
      const share = shared / Math.max(1, Math.min(inkArea(A), inkArea(B)));
      if (share < 0.2) continue;
      out.overlaps.push({a_target: target(A.el), b_target: target(B.el), a: label(A.el), a_text: words(A.el), b: label(B.el), b_text: words(B.el), share: Math.round(share * 100),
        at: [Math.round(Math.max(A.l, B.l) + sx), Math.round(Math.max(A.t, B.t) + sy)]});
    }
  }
  // The last lines of the document under a filled fixed bar can never be scrolled into view.
  const filled = (el) => { const m = (getComputedStyle(el).backgroundColor.match(/rgba?\(([^)]*)\)/) || [null, ''])[1].split(',').map(Number); return m.length === 3 || m[3] > 0.5; };
  for (const bar of new Set(leaves.map(q => pinnedBar(q.el)).filter(Boolean))) {
    if (out.overlaps.length >= 10 || !filled(bar) || out.overlaps.some(o => o.b === label(bar) || o.a === label(bar))) continue;
    const box = bar.getBoundingClientRect();
    const under = leaves.filter(q => !pinnedBar(q.el) && q.r > box.left && q.l < box.right && endsUnder(bar, q.b)).sort((p, q) => q.b - p.b)[0];
    if (!under) continue;
    const covered = Math.min(under.b - toEnd, box.bottom) - Math.max(under.t - toEnd, box.top);
    out.overlaps.push({a_target: target(bar), b_target: target(under.el), a: label(bar), a_text: words(bar), b: label(under.el), b_text: words(under.el),
      share: Math.round(100 * Math.min(1, covered / Math.max(1, under.b - under.t))), covers_end: true, bar_px: Math.round(window.innerHeight - box.top),
      at: [Math.round(under.l + sx), Math.round(under.t + sy)]});
  }
  // 4. In an isolated project render, measure headings and check text on plain colours.
  // Never infer a backdrop from the first stop of a gradient or a photo.
  if (projectChecks === true) {
    const hex = color => {
      const match = /^rgb\((\d+), (\d+), (\d+)\)$/.exec(color);
      return match && '#' + match.slice(1).map(n => (+n).toString(16).padStart(2, '0')).join('');
    };
    const surface = el => {
      let background;
      for (let p = el; p; p = p.parentElement) {
        const cs = st(p);
        if (+cs.opacity !== 1 || cs.mixBlendMode !== 'normal' || cs.filter !== 'none' ||
            cs.backdropFilter !== 'none' || cs.maskImage !== 'none') return null;
        if (background) continue;
        if (cs.backgroundImage !== 'none' || cs.boxShadow.includes('inset')) return null;
        if (cs.backgroundColor === 'rgba(0, 0, 0, 0)') continue;
        background = hex(cs.backgroundColor);
        if (!background) return null;
      }
      // The screenshot still has to confirm the canvas colour.
      return background || '#ffffff';
    };
    // The preview uses a temporary sheet, while saving writes normal inline styles.
    // Avoid promises when the cascade can override it. Read rules without touching
    // the live DOM or firing the page's mutation observers.
    const protectedInk = style => style.getPropertyPriority('color') || style.getPropertyPriority('all') ||
      style.getPropertyValue('-webkit-text-fill-color');
    const canOverride = protectedStyle => {
      const selectors = [];
      let budget = 5000;
      const inspect = rules => {
        for (const rule of rules) {
          if (--budget < 0 || selectors.length > 200) return false;
          if (rule.selectorText && rule.style && protectedStyle(rule.style)) {
            if (rule.selectorText.includes('&')) return false;
            selectors.push(rule.selectorText);
          }
          if (rule.cssRules && !inspect(rule.cssRules)) return false;
          if (rule.styleSheet && !inspect(rule.styleSheet.cssRules)) return false;
        }
        return true;
      };
      try {
        for (const sheet of [...document.styleSheets, ...document.adoptedStyleSheets]) {
          if (!sheet.disabled && !inspect(sheet.cssRules)) return () => false;
        }
      } catch { return () => false; }
      return el => {
        try {
          return !protectedStyle(el.style) && !selectors.some(selector => el.matches(selector));
        } catch { return false; }
      };
    };
    const editableInk = canOverride(protectedInk);
    const editableSize = canOverride(style => style.getPropertyPriority('font-size') ||
      style.getPropertyPriority('font') || style.getPropertyPriority('all'));
    const editableWrap = canOverride(style => style.getPropertyPriority('text-wrap-style') ||
      style.getPropertyPriority('text-wrap') || style.getPropertyPriority('all'));
    // Only the isolated render runs this trial. A temporary sheet leaves the
    // app's inline styles, DOM observers and saved screenshot untouched.
    const trialWrap = (el, entry, rects, cs) => {
      if (rects.length !== entry.lines || entry.lines > 6) return;
      const widths = boxes => boxes.map(rect => +rect.width.toFixed(1));
      entry.line_px = widths(rects);
      if (cs.whiteSpace !== 'normal' || cs.textWrapStyle !== 'auto' ||
          cs.textAlign === 'justify' || !editableWrap(el) || el.scrollWidth > el.clientWidth + 1 ||
          el.scrollHeight > el.clientHeight + 1 || !CSS.supports('text-wrap-style','balance')) return;
      if (entry.lines === 1) {
        entry.balanced_px = entry.line_px;
        return;
      }
      const previous = [...document.adoptedStyleSheets];
      const box = el.getBoundingClientRect();
      try {
        const trial = new CSSStyleSheet();
        trial.replaceSync('[data-vsrc="' + CSS.escape(entry.target.vsrc) + '"]{text-wrap-style:balance!important}');
        document.adoptedStyleSheets = [...previous, trial];
        const next = textRects(el, false), after = el.getBoundingClientRect();
        if (cs.textWrapStyle !== 'balance' || next.length !== entry.lines ||
            new Set(next.map(r => Math.round(r.top))).size !== entry.lines ||
            box.width !== after.width || box.height !== after.height ||
            box.left !== after.left || box.top !== after.top ||
            el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) return;
        entry.balanced_px = widths(next);
      } catch { /* Leave just the original measurements on unsupported pages. */ }
      finally { document.adoptedStyleSheets = previous; }
    };
    // Keep multi-line titles as measurements, not defects. Use a detached canvas
    // for the estimated one-line width, without changing the app or its listeners.
    const headings = [];
    let metrics;
    try { metrics = document.createElement('canvas').getContext('2d'); }
    catch { /* The line count is still available without font metrics. */ }
    for (const {el} of leaves) {
      if (headings.length >= 12) break;
      if (!/^h[1-6]$/.test(el.localName) || el.childElementCount || el.isContentEditable) continue;
      const cs = st(el), size = parseFloat(cs.fontSize);
      if (!(size > 0) || cs.writingMode !== 'horizontal-tb') continue;
      const text = el.innerText.trim();
      const rects = textRects(el, false);
      if (!text || text.length > 240 || !rects.length) continue;
      const lines = new Set(rects.map(r => Math.round(r.top))).size;
      const space = Math.floor(el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight));
      const entry = {el: label(el).slice(0,100), text, lines, size: +size.toFixed(2), space: Math.max(0,space)};
      headings.push(entry);
      if (!target(el) || !editableSize(el)) continue;
      entry.target = target(el);
      if (space <= 0 || !['block','flow-root'].includes(cs.display) ||
          !['normal','nowrap'].includes(cs.whiteSpace) || cs.textIndent !== '0px' ||
          cs.fontStretch !== '100%' || cs.fontVariationSettings !== 'normal' ||
          cs.webkitLineClamp !== 'none' || cs.textOverflow === 'ellipsis' ||
          ['::before','::after'].some(p => getComputedStyle(el,p).content !== 'none')) continue;
      trialWrap(el, entry, rects, cs);
      if (!metrics) continue;
      let natural;
      try {
        metrics.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
        metrics.fontKerning = cs.fontKerning;
        natural = metrics.measureText(text).width;
      } catch { continue; }
      // Do not rely on tightened tracking to make a smaller size fit.
      const extra = Math.max(0, parseFloat(cs.letterSpacing) || 0) * text.length +
        Math.max(0, parseFloat(cs.wordSpacing) || 0) * (text.split(' ').length - 1);
      const overflow = el.scrollWidth > el.clientWidth + 1;
      if (natural > 0) {
        entry.needs_fit = lines > 1 || overflow;
        entry.cap = Math.min(320, Math.floor(size), Math.floor(size * (space * .96 - extra) / natural));
      }
    }
    if (headings.length) out.headings = headings;
    const candidates = [];
    for (const {el, rects} of leaves) {
      const cs = st(el), fg = hex(cs.color);
      if (!fg || !parseFloat(cs.fontSize) || cs.textShadow !== 'none' ||
          cs.webkitTextFillColor !== cs.color || parseFloat(cs.webkitTextStrokeWidth) > 0 ||
          el.closest('svg,canvas,textarea,select,script,style,[hidden],:disabled')) continue;
      const bg = surface(el);
      if (!bg) continue;
      const samples = rects.slice(0, 3).map(r => [
        Math.ceil(r.left + sx), Math.ceil(r.top + sy), Math.floor(r.right + sx), Math.floor(r.bottom + sy)
      ]);
      const direct = Array.from(el.childNodes).filter(n => n.nodeType === 3)
        .map(n => n.textContent).join(' ').trim().replace(/\s+/g, ' ');
      const simple = direct.length <= 512 && !el.childElementCount && !el.isContentEditable &&
        // An identical local fill may be currentColor and follow any edit.
        fg !== hex(cs.backgroundColor) && editableInk(el) &&
        ['::before','::after'].every(p => getComputedStyle(el, p).content === 'none');
      candidates.push({el: label(el).slice(0,100), text: direct.slice(0,512), target: target(el), simple,
        fg, bg, size: parseFloat(cs.fontSize), weight: parseFloat(cs.fontWeight), samples});
    }
    out.contrast = {candidates, total: leaves.length, limited: leaves.length >= 500 || all.length >= 5000};
  }
  return out;
}
"""


# A compact snapshot of the rendered DOM at one viewport width, for the render-time design rules: every visible element
# (capped) with its box in page coordinates and the handful of computed styles those rules read. Defaults are left out
# to keep it small. The rules read it in Python (``rules/dom.py``); nothing is judged here.
DOM_JS = r"""
() => {
  const CAP = 520;
  const W = window.innerWidth, H = window.innerHeight, sx = window.scrollX, sy = window.scrollY;
  const doc = document.documentElement;
  const out = {width: W, height: H, page_height: doc.scrollHeight, page_width: doc.scrollWidth, els: [], truncated: false};
  const body = document.body;
  if (!body) return out;
  const n = (v) => { const f = parseFloat(v); return isNaN(f) ? 0 : Math.round(f * 100) / 100; };
  const SKIP = new Set(['SCRIPT','STYLE','LINK','META','NOSCRIPT','TEMPLATE','HEAD','TITLE','BR','SOURCE','TRACK','WBR']);
  const SVG_INNER = (el) => el.namespaceURI === 'http://www.w3.org/2000/svg' && el.localName !== 'svg';
  const all = Array.from(body.querySelectorAll('*')).slice(0, 6000);
  const index = new Map(), refs = [];
  const put = (o, k, v, def) => { if (v !== def && v !== undefined && v !== null && v !== '') o[k] = v; };
  const first4 = (cs, a, b, c, d) => [n(cs[a]), n(cs[b]), n(cs[c]), n(cs[d])];
  const painted = (el) => typeof el.checkVisibility !== 'function'
    || el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  const textPainted = (el) => {
    let box = el;
    while (box && getComputedStyle(box).display === 'contents') box = box.parentElement;
    return !!box && getComputedStyle(el).visibility === 'visible' && painted(box);
  };
  const range = document.createRange();
  const textRects = (node) => {
    range.selectNodeContents(node);
    return Array.from(range.getClientRects()).filter(q => q.width > 0 && q.height > 0);
  };
  const own = (el) => {
    const rects = [], chunks = [];
    for (const node of el.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue;
      const boxes = textRects(node);
      if (!boxes.length) continue;
      rects.push(...boxes);
      chunks.push(node.textContent);
    }
    return {text: chunks.join(' ').replace(/\s+/g, ' ').trim(), rects};
  };
  const textLines = (el, action) => {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode: (node) => node.nodeType === Node.TEXT_NODE || node.localName === 'br'
        ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP,
    });
    const rects = [];
    let segment = 0;
    let node;
    while ((node = walker.nextNode())) {
      if (node.nodeType === Node.ELEMENT_NODE) {
        // A laid-out line break separates text even when the line boxes overlap.
        if (node.getClientRects().length) segment++;
        continue;
      }
      const parent = node.parentElement;
      if (!node.textContent.trim() || !textPainted(parent)
          || (action && parent.closest('[aria-hidden="true"]'))) continue;
      for (const box of textRects(node)) rects.push({box, node, segment});
    }
    const center = (r) => (r.top + r.bottom) / 2;
    rects.sort((a, b) => a.segment - b.segment || center(a.box) - center(b.box));
    const lines = [];
    for (const {box: q, node, segment} of rects) {
      const line = lines[lines.length - 1];
      const prior = line?.nodes.get(node);
      if (line?.segment === segment && (prior ? Math.abs(prior.top - q.top) <= 0.5 : sharesLine(line, q))) {
        line.nodes.set(node, q);
        if (q.height > line.anchor.height) line.anchor = q;
        line.left = Math.min(line.left, q.left);
        line.right = Math.max(line.right, q.right);
        continue;
      }
      lines.push({anchor: q, nodes: new Map([[node, q]]), left: q.left, right: q.right, segment});
    }
    return lines;

    function sharesLine(line, q) {
      const a = line.anchor;
      const smaller = Math.min(q.height, a.height);
      if (Math.abs(center(q) - center(a)) <= smaller * 0.5) return true;
      // A smaller inline label can share a baseline with taller text even
      // when their centres differ. Require side-by-side boxes with vertical overlap.
      const overlap = Math.min(a.bottom, q.bottom) - Math.max(a.top, q.top);
      return Math.abs(a.height - q.height) > 1 && overlap >= smaller * 0.5
        && (q.left >= line.right - 0.5 || q.right <= line.left + 0.5);
    }
  };
  // A bar or button pinned to the bottom edge is a layer of its own: the page scrolls behind it. It only hides text for
  // good when the document ends underneath it, so text counts as covered there and nowhere else.
  const pinned = new Map();
  const pinnedBar = (el) => {
    if (!el || el === document.documentElement) return null;
    if (pinned.has(el)) return pinned.get(el);
    const cs = getComputedStyle(el);
    let bar = null;
    if ((cs.position === 'fixed' || cs.position === 'sticky') && cs.bottom !== 'auto') {
      const r = el.getBoundingClientRect();
      if (window.innerHeight - r.bottom <= 40 && r.bottom - window.innerHeight <= 40 && r.height < window.innerHeight * 0.5) bar = el;
    }
    bar = bar || pinnedBar(el.parentElement);
    pinned.set(el, bar);
    return bar;
  };
  const toEnd = Math.max(0, doc.scrollHeight - window.innerHeight - window.scrollY);
  const endsUnder = (bar, bottom) => getComputedStyle(bar).position === 'fixed' && bottom - toEnd > bar.getBoundingClientRect().top + 2;
  for (const [at, el] of all.entries()) {
    if (out.els.length >= CAP) { out.truncated = true; break; }
    if (SKIP.has(el.tagName) || SVG_INNER(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none') continue;
    const r = el.getBoundingClientRect();
    const hasBox = r.width >= 1 && r.height >= 1;
    // Preserving boxed, unpainted elements lets visibility diagnostics inspect them.
    const isPainted = cs.display === 'contents' ? textPainted(el) : painted(el);
    const {text, rects} = hasBox || isPainted ? own(el) : {text: '', rects: []};
    if (!hasBox && (!isPainted || !rects.length)) continue;
    const bounds = hasBox ? r : rects[0];
    const rec = {i: out.els.length, tag: el.localName};
    let p = el.parentElement; while (p && !index.has(p)) p = p.parentElement;
    rec.p = p ? index.get(p) : -1;
    const cls = (typeof el.className === 'string' ? el.className : '').trim();
    put(rec, 'c', cls.slice(0, 80), '');
    put(rec, 'id', el.id, '');
    rec.r = [Math.round(bounds.left + sx), Math.round(bounds.top + sy), Math.round(bounds.width), Math.round(bounds.height)];
    if (!isPainted) rec.painted = false;
    put(rec, 't', text.slice(0, 120), '');
    if (text) {
      rec.tl = text.length;
      rec.wc = text.split(' ').length;
      rec.ty = Math.round(rects[0].top + sy);
      rec.tx = [Math.round(Math.min(...rects.map(q => q.left)) + sx), Math.round(Math.max(...rects.map(q => q.right)) + sx)];
    }
    const current = el.getAttribute('aria-current');
    if (current && current !== 'false') rec.cur = true;
    put(rec, 'role', el.getAttribute('role'), '');
    const s = {};
    put(s, 'color', cs.color, '');
    put(s, 'bg', cs.backgroundColor, 'rgba(0, 0, 0, 0)');
    put(s, 'bgi', cs.backgroundImage.slice(0, 200), 'none');
    s.fs = n(cs.fontSize); s.fw = cs.fontWeight;
    s.ff = (cs.fontFamily || '').split(',')[0].replace(/["']/g, '').trim();
    if (cs.lineHeight !== 'normal') s.lh = n(cs.lineHeight);
    if (cs.letterSpacing !== 'normal') s.ls = n(cs.letterSpacing);
    put(s, 'tt', cs.textTransform, 'none');
    put(s, 'fst', cs.fontStyle, 'normal');
    put(s, 'ta', cs.textAlign, 'start');
    put(s, 'disp', cs.display, 'block');
    put(s, 'pos', cs.position, 'static');
    put(s, 'op', n(cs.opacity), 1);
    put(s, 'vis', cs.visibility, 'visible');
    put(s, 'ovx', cs.overflowX, 'visible'); put(s, 'ovy', cs.overflowY, 'visible');
    put(s, 'cp', cs.clipPath, 'none');
    put(s, 'sh', cs.boxShadow.slice(0, 200), 'none');
    put(s, 'tsh', cs.textShadow.slice(0, 120), 'none');
    put(s, 'bf', cs.backdropFilter, 'none'); put(s, 'flt', cs.filter, 'none');
    put(s, 'tw', cs.textWrap, 'wrap'); put(s, 'fvn', cs.fontVariantNumeric, 'normal');
    put(s, 'ws', cs.whiteSpace, 'normal'); put(s, 'to', cs.textOverflow, 'clip');
    put(s, 'lc', cs.webkitLineClamp, 'none');
    put(s, 'bg_clip', cs.webkitBackgroundClip || cs.backgroundClip, 'border-box');
    const tl = n(cs.borderTopLeftRadius), tr = n(cs.borderTopRightRadius), bl = n(cs.borderBottomLeftRadius), br = n(cs.borderBottomRightRadius);
    if (tl || tr || bl || br) s.rad = [tl, tr, br, bl];
    const bw = first4(cs, 'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth');
    if (bw.some(v => v > 0)) {
      s.bw = bw;
      s.bc = [cs.borderTopColor, cs.borderRightColor, cs.borderBottomColor, cs.borderLeftColor];
      s.bst = [cs.borderTopStyle, cs.borderRightStyle, cs.borderBottomStyle, cs.borderLeftStyle];
    }
    const pad = first4(cs, 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft');
    if (pad.some(v => v > 0)) s.pad = pad;
    const mar = first4(cs, 'marginTop', 'marginRight', 'marginBottom', 'marginLeft');
    if (mar.some(v => v !== 0)) s.mar = mar;
    if (cs.display.includes('grid')) s.gtc = cs.gridTemplateColumns.slice(0, 80);
    if (cs.display.includes('flex')) { s.fd = cs.flexDirection; s.fwrap = cs.flexWrap; }
    put(s, 'gap', n(cs.rowGap) || n(cs.columnGap) || 0, 0);
    rec.s = s;
    if (hasBox && /^(h[1-6]|p|li|dt|dd|label|summary|small|footer)$/.test(el.localName)) {
      const renderedText = (el.innerText || "").replace(/\s+/g, " ").trim();
      if (renderedText && renderedText !== text) rec.rendered_text = renderedText.slice(0, 220);
    }
    // direct element children that carry boxes
    rec.n = el.children.length;
    if (el.localName === 'img') {
      rec.img = {nw: el.naturalWidth, nh: el.naturalHeight, ok: el.complete && el.naturalWidth > 0, done: el.complete, src: (el.currentSrc || el.getAttribute('src') || '').slice(0, 120),
                 alt: el.hasAttribute('alt') ? el.getAttribute('alt') : null};
    }
    if (el.localName === 'svg') rec.svg = {shapes: el.querySelectorAll('path,circle,rect,ellipse,polygon,line,polyline').length};
    const action = el.localName === 'a' || el.localName === 'button';
    if (action) { rec.act = true; const href = el.getAttribute('href'); if (href) rec.href = href.slice(0, 120); }
    if (el.localName === 'button') rec.bt = el.type;
    if (el.localName === 'label') put(rec, 'for', el.htmlFor, '');
    if (el.localName === 'input' || el.localName === 'textarea' || el.localName === 'select') {
      rec.ctl = el.getAttribute('type') || el.localName;
      if (el.getAttribute('aria-label')?.trim() || el.getAttribute('aria-labelledby')?.trim()) rec.named = true;
    }
    if (isPainted && (action || (text && /^(h[1-6]|p|li|label|span|div)$/.test(el.localName))) && r.width > 8) {
      const lines = textLines(el, action);
      if (lines.length) rec.ln = lines.length;
      if (lines.length >= 2) {
        const last = lines[lines.length - 1];
        rec.last = Math.round(last.right - last.left);
      }
    }
    if (text && isPainted) rec.font_node = at;
    out.els.push(rec);
    index.set(el, rec.i); refs.push(el);
  }
  // Text in the first screen with something opaque painted over its centre (elementFromPoint ignores pointer-events:none
  // layers, so a decorative overlay does not count).
  out.occluded = [];
  try {
    for (const rec of out.els) {
      if (out.occluded.length >= 8) break;
      if (!rec.t || rec.tl < 3 || rec.r[1] > H || rec.r[1] + rec.r[3] < 0 || rec.s.op < 0.5 || rec.s.vis === 'hidden') continue;
      const cx = Math.round(rec.r[0] - sx + Math.min(rec.r[2], 40) / 2 + 2), cy = Math.round(rec.r[1] - sy + Math.min(rec.r[3], 24) / 2);
      if (cx < 0 || cy < 0 || cx >= W || cy >= H) continue;
      const top = document.elementFromPoint(cx, cy);
      const mine = refs[rec.i];
      if (!top || !mine || top === mine || mine.contains(top) || top.contains(mine) || top === body || top === doc) continue;
      const tcs = getComputedStyle(top);
      const m = (tcs.backgroundColor.match(/rgba?\(([^)]*)\)/) || [null, ''])[1].split(',').map(Number);
      const opaque = ['IMG', 'VIDEO', 'CANVAS', 'PICTURE'].includes(top.tagName) || (m.length >= 3 && (m.length < 4 || m[3] > 0.9));
      if (!opaque || parseFloat(tcs.opacity) < 0.9) continue;
      const bar = pinnedBar(top);
      if (bar && !bar.contains(mine) && !endsUnder(bar, rec.r[1] - sy + rec.r[3])) continue;
      out.occluded.push({el: rec.tag + ': ' + rec.t.slice(0, 40), by: top.localName + ((typeof top.className === 'string' && top.className) ? '.' + top.className.trim().split(/\s+/)[0] : '')});
    }
  } catch (e) {}
  return out;
}
"""


SOURCE_CAP = 400_000

# The text of every readable stylesheet, for static rules on a captured URL (cross-origin sheets are skipped).
CSS_TEXT_JS = r"""
() => {
  const out = [];
  for (const sheet of document.styleSheets) {
    try { out.push(Array.from(sheet.cssRules).map(r => r.cssText).join("\n")); } catch (e) {}
  }
  return out.join("\n");
}
"""


def _sync_playwright_available() -> bool:
    return web_browser.playwright_installed()


def launch_attempts() -> list[tuple[str, dict[str, Any]]]:
    """Every way to start a browser, best first: the family's channel order (system Chrome / Edge, Playwright's Chromium), then any
    Chromium found in a Playwright browsers folder and any system browser found on disk (`hoard_link.web.browser`)."""
    attempts: list[tuple[str, dict[str, Any]]] = []
    channels = web_browser.channel_order()
    preferred = os.getenv("VITRUVIUS_BROWSER_CHANNEL")
    if preferred and preferred in channels:
        channels = [preferred, *(channel for channel in channels if channel != preferred)]
    for channel in channels:
        attempts.append((channel or "chromium", {"channel": channel} if channel else {}))
    exe = web_browser.find_chromium()
    if exe:
        attempts.append((f"chromium ({Path(exe).parent.parent.name})", {"executable_path": exe}))
    for path in web_browser.system_browsers():
        attempts.append((Path(path).name, {"executable_path": path}))
    return attempts


def launch_args() -> list[str]:
    """Chromium refuses to run as root (containers) without `--no-sandbox`."""
    return ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []


def ffmpeg_path() -> Optional[str]:
    tool = media_bins.find("ffmpeg")
    return tool.path if tool else None


VITALS_MOBILE_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Mobile Safari/537.36")
VITALS_INIT = """
(() => {
  const v = window.__vit = {lcp: 0, fcp: 0, shifts: [], longtasks: [], events: {}};
  const watch = (type, cb, extra) => { try { new PerformanceObserver(l => l.getEntries().forEach(cb)).observe(Object.assign({type, buffered: true}, extra || {})); } catch (e) {} };
  watch('largest-contentful-paint', e => { v.lcp = e.startTime; });
  watch('paint', e => { if (e.name === 'first-contentful-paint') v.fcp = e.startTime; });
  watch('layout-shift', e => { if (!e.hadRecentInput) v.shifts.push([e.startTime, e.value]); });
  watch('longtask', e => { v.longtasks.push([e.startTime, e.duration]); });
  watch('event', e => { if (e.interactionId) v.events[e.interactionId] = Math.max(v.events[e.interactionId] || 0, e.duration); }, {durationThreshold: 16});
})();
"""
VITALS_SPOT = """
() => {
  const w = innerWidth, h = innerHeight;
  for (let y = Math.round(h * 0.4); y < h; y += 24) for (let x = 6; x < w; x += 40) {
    const el = document.elementFromPoint(x, y);
    if (el && !el.closest('a,button,input,select,textarea,summary,label,[onclick],[role=button]')) return [x, y];
  }
  return null;
}
"""
VITALS_COLLECT = """
() => {
  const v = window.__vit || {lcp: 0, fcp: 0, shifts: [], longtasks: [], events: {}};
  const nav = performance.getEntriesByType('navigation')[0];
  let cls = 0, win = 0, start = 0, last = 0;
  for (const [t, val] of v.shifts) {
    if (t - last > 1000 || t - start > 5000) { win = 0; start = t; }
    win += val; last = t; cls = Math.max(cls, win);
  }
  let tbt = 0;
  for (const [t, d] of v.longtasks) if (t >= v.fcp && d > 50) tbt += d - 50;
  const inp = Object.values(v.events);
  const res = performance.getEntriesByType('resource');
  const bytes = res.reduce((n, r) => n + (r.transferSize || r.encodedBodySize || 0), 0) + (nav ? (nav.transferSize || 0) : 0);
  return {lcp_ms: Math.round(v.lcp) || null, fcp_ms: Math.round(v.fcp) || null, cls: Math.round(cls * 1000) / 1000,
          ttfb_ms: nav ? Math.round(nav.responseStart) : null, tbt_ms: Math.round(tbt), inp_ms: inp.length ? Math.round(Math.max(...inp)) : null,
          transfer_bytes: bytes, requests: res.length + 1, text_chars: (document.body ? document.body.innerText.length : 0)};
}
"""


def _sample_platform_fonts(page, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    """Ask Chromium which faces painted representative text at this viewport."""
    samples = {}
    for element in snapshot.get("els", []):
        if "font_node" not in element:
            continue
        family = element["s"].get("ff")
        kind = "heading" if element["tag"] in {"h1", "h2", "h3"} else "body"
        if family and (kind, family) not in samples:
            samples[kind, family] = element
    if not samples:
        return []
    session = page.context.new_cdp_session(page)
    try:
        session.send("DOM.enable")
        session.send("CSS.enable")
        root = session.send("DOM.getDocument")["root"]["nodeId"]
        nodes = session.send("DOM.querySelectorAll", {"nodeId": root, "selector": "body *"})["nodeIds"]
        readings = []
        for (kind, family), element in list(samples.items())[:24]:
            index = element["font_node"]
            if index >= len(nodes):
                continue
            faces = session.send("CSS.getPlatformFontsForNode", {"nodeId": nodes[index]}).get("fonts") or []
            if faces:
                actual = sorted(faces, key=lambda f: -f["glyphCount"])
                readings.append({"role": kind, "declared": family, "element": element["tag"],
                                 "text": element["t"][:40], "used": [f["familyName"] for f in actual]})
        return readings
    finally:
        session.detach()


class Job:
    def __init__(self, kind: str, payload: dict[str, Any]):
        self.kind = kind
        self.payload = payload
        self.event = threading.Event()
        self.result: Any = None
        self.error: Optional[str] = None


class BrowserWorker:
    """One thread, one Playwright instance, one queue. `p.chromium.launch()`
    then channels "msedge"/"chrome" on failure. Every job returns a dict;
    on unrecoverable failure to get any browser, every job returns
    ``{"error": "no browser", "hint": ...}`` instead of raising.
    """

    def __init__(self, data_dir: Path, timeout_s: float = 45.0, *, profile: str = safety.PUBLIC, resolver: Any = None,
                 software_raster: bool = False):
        self.data_dir = Path(data_dir)
        self.timeout_s = timeout_s
        self.profile = profile  # which hosts a page may reach (`hoard_link.web.safety`): public ones unless the operator opted in
        self.resolver = resolver  # tests only: a fake DNS
        self.software_raster = software_raster
        self.launched_with: Optional[str] = None
        self._queue: "queue.Queue[Job]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._starting = threading.Lock()
        self._pw = None
        self._browser = None
        self._launch_error: Optional[str] = None
        self._lock = threading.Lock()

    # -- lifecycle -----------------------------------------------------
    def start(self) -> None:
        with self._starting:            # a background render can ask for it while the app is closing
            if self._thread is not None or self._stop.is_set():
                return
            thread = threading.Thread(target=self._run, name="vitruvius-browser", daemon=True)
            thread.start()
            self._thread = thread

    def stop(self) -> None:
        with self._starting:
            self._stop.set()
            self._queue.put(Job("_stop", {}))
        if self._thread is not None:
            self._thread.join()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def _ensure_browser(self):
        if self._browser is not None:
            return self._browser
        if not _sync_playwright_available():
            self._launch_error = "playwright is not installed"
            return None
        from playwright.sync_api import sync_playwright

        if self._pw is None:
            self._pw = sync_playwright().start()
        for name, extra in launch_attempts():
            try:
                args = launch_args() + (["--disable-gpu"] if self.software_raster else [])
                self._browser = self._pw.chromium.launch(args=args, **extra)
                self.launched_with = name
                self._launch_error = None
                return self._browser
            except Exception as error:  # noqa: BLE001
                self._launch_error = str(error).strip().splitlines()[0][:200] if str(error).strip() else type(error).__name__
                log.info("browser launch failed (%s): %s", name, self._launch_error)
        return None

    def _run(self) -> None:
        while not self._stop.is_set():
            job = self._queue.get()
            if job.kind == "_stop":
                break
            try:
                job.result = self._handle(job)
            except Exception as error:  # noqa: BLE001
                job.error = str(error)
            finally:
                job.event.set()
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:  # noqa: BLE001
                pass
        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:  # noqa: BLE001
                pass

    # -- what a page may reach ---------------------------------------------
    def url_problem(self, url: Optional[str]) -> Optional[str]:
        """Why `url` may not be opened (private or loopback host, credentials in the URL, metadata address ...), or None.
        A host that does not resolve passes: the browser reports its own DNS error."""
        if not url:
            return None
        problem = safety.check_url(url, self.profile, self.resolver)
        if problem and problem.startswith(safety.UNRESOLVABLE_PREFIX):
            return None
        return problem

    def _guard(self, context: Any, preview_url: Optional[str] = None) -> None:
        """Refuse every request of the page (redirects, scripts, images, frames) that goes to a host the policy forbids; the
        verdict per host is kept for the capture."""
        verdicts: dict[str, Optional[str]] = {}
        preview_origin = _origin(preview_url) if preview_url else None

        def handler(route: Any) -> None:
            url = route.request.url
            if url.split(":", 1)[0].lower() not in ("http", "https", "ws", "wss"):
                route.continue_()  # data:, blob:, about:, file: are not network requests
                return
            if preview_origin and _origin(url) == preview_origin:
                route.continue_()
                return
            key = url.split("/")[2].lower() if url.count("/") >= 2 else url.lower()
            if key not in verdicts:
                verdicts[key] = self.url_problem(url.replace("wss:", "https:", 1).replace("ws:", "http:", 1))
            if verdicts[key]:
                log.info("browser request refused: %s (%s)", url[:120], verdicts[key])
                route.abort("blockedbyclient")
            else:
                route.continue_()

        context.route("**/*", handler)

    def _submit(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.start()
        if self.stopping:
            return {"error": "stopped", "hint": "the app is closing"}
        job = Job(kind, payload)
        self._queue.put(job)
        timeout = (max(self.timeout_s, 600) if kind == "remake_capture" else max(self.timeout_s, 300) if kind in ("motion", "parity", "fetch", "look")
                   else (max(self.timeout_s, 150) if kind == "vitals" else self.timeout_s))
        if not job.event.wait(timeout):
            return {"error": "timeout", "hint": f"render job exceeded {self.timeout_s}s"}
        if job.error:
            return {"error": job.error}
        return job.result

    def _handle(self, job: Job) -> dict[str, Any]:
        browser = self._ensure_browser()
        if browser is None:
            return {"error": "no browser", "hint": "python -m playwright install chromium"}
        if job.kind == "capture":
            return self._capture(browser, job.payload)
        if job.kind == "motion":
            from .motion import Composition, export_frames
            audio = job.payload.get("audio")
            return export_frames(browser, Composition.model_validate(job.payload["composition"]), Path(job.payload["out_dir"]), Path(audio) if audio else None)
        if job.kind == "vitals":
            return self._vitals(browser, job.payload)
        if job.kind == "parity":
            return self._parity(browser, job.payload)
        if job.kind == "remake_capture":
            return self._remake_capture(browser, job.payload)
        if job.kind == "fetch":
            return self._fetch(browser, job.payload)
        if job.kind == "look":
            from .look.check import check
            return check(browser=browser, prepare=self._guard, **job.payload)
        return {"error": f"unknown job kind {job.kind}"}

    # -- a folder served as a web site (remake candidates) ------------------------
    @staticmethod
    def _mount(context: Any, mount: Optional[dict[str, Any]], missing: list[str]) -> None:
        """Answer every request to `mount["origin"]` from the files under `mount["root"]` (registered after the guard, so it
        runs first); paths that are not there answer 404 and are listed in `missing`."""
        if not mount:
            return
        import mimetypes
        from urllib.parse import unquote, urlsplit
        root = Path(mount["root"]).resolve()
        origin = str(mount["origin"]).rstrip("/")

        def serve(route: Any) -> None:
            path = unquote(urlsplit(route.request.url).path).lstrip("/") or "index.html"
            target = (root / path).resolve()
            if (root in target.parents) and target.is_file():
                kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                if kind.startswith("text/") or kind in ("application/javascript", "image/svg+xml"):
                    kind += "; charset=utf-8"
                route.fulfill(path=str(target), content_type=kind, headers={"Cache-Control": "no-store"})
                return
            if path not in missing and len(missing) < 500:
                missing.append(path)
            route.fulfill(status=404, body="", content_type="text/plain")

        context.route(origin + "/**", serve)

    # -- remake: the reference, frozen, with its layout, snapshot and files -----------
    def _remake_capture(self, browser, payload: dict[str, Any]) -> dict[str, Any]:
        """Load the reference `loads` times at each width in the frozen browser of the parity check and save one full-page
        PNG per load (`reference-<width>-<load>.png`). The first load of each width also returns the layout (`remake.OUTLINE_JS`)
        and saves every stylesheet, image, font, script and plain video the page loaded into `raw/`; the first load of the
        first width also returns the static snapshot of the rendered page, the original document and the sign-in/payment check."""
        from . import parity, remake
        url = payload.get("url")
        problem = self.url_problem(url)
        if problem:
            return {"error": "This URL cannot be opened.", "hint": problem}
        out_dir = Path(payload["out_dir"])
        raw_dir = out_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        wait_ms = int(payload.get("wait_ms", 800))
        cap = parity.MAX_PAGE_HEIGHT
        result: dict[str, Any] = {"captures": [], "outlines": {}, "assets": [], "errors": [],
                                  "browser": {"version": browser.version, "launcher": self.launched_with}}
        saved: dict[str, dict[str, Any]] = {}
        total = 0
        keep_types = ("stylesheet", "image", "font", "media", "script", "other")
        for index, width in enumerate(payload["widths"]):
            vh = parity.viewport_height(int(width))
            for load in range(1, int(payload.get("loads", 2)) + 1):
                context = browser.new_context(viewport={"width": int(width), "height": vh}, device_scale_factor=1, color_scheme="light",
                                              reduced_motion="reduce", locale="es-ES", timezone_id="UTC")
                self._guard(context)
                from .showcase.library import mount as mount_showcase
                mount_showcase(context, url)
                context.add_init_script(parity.FREEZE_JS)
                page = context.new_page()
                responses: list[Any] = []
                if load == 1:
                    page.on("response", lambda r: responses.append(r) if len(responses) < 3000 else None)
                try:
                    try:
                        response = page.goto(url, wait_until="networkidle", timeout=25000)
                    except Exception:  # noqa: BLE001
                        response = page.goto(url, wait_until="load", timeout=30000)
                    if index == 0 and load == 1:
                        status = response.status if response else 0
                        if remake.looks_like_bot_wall(status, page.content()):
                            return {"error": "bot check", "wall": True, "hint": f"{url} answers with a bot check"}
                        result["status"] = status
                        result["final_url"] = page.url
                        try:
                            result["document_html"] = response.text() if response else ""
                        except Exception:  # noqa: BLE001
                            result["document_html"] = ""
                    page.wait_for_timeout(wait_ms)
                    height = int(page.evaluate(parity.SETTLE_JS))
                    path = out_dir / f"reference-{width}-{load}.png"
                    shot = {"full_page": True, "animations": "disabled", "caret": "hide", "path": str(path)}
                    if height > cap:
                        shot["clip"] = {"x": 0, "y": 0, "width": int(width), "height": cap}
                    page.screenshot(**shot)
                    result["captures"].append({"width": int(width), "load": load, "path": str(path), "document_height": height})
                    if load != 1:
                        continue
                    result["outlines"][str(width)] = page.evaluate(remake.OUTLINE_JS)
                    if index == 0:
                        result["sensitive"] = page.evaluate(remake.SENSITIVE_JS)
                        result["snapshot"] = page.evaluate(remake.SNAPSHOT_JS)  # changes the page: last
                    for r in responses:
                        try:
                            rurl = r.url
                            if rurl in saved or not rurl.startswith(("http://", "https://")) or not 200 <= r.status < 300 or r.status == 206:
                                continue
                            rtype = r.request.resource_type
                            if rtype not in keep_types or remake.is_tracker(rurl):
                                continue
                            headers = r.headers
                            ctype = (headers.get("content-type") or "").split(";")[0].strip().lower()
                            if rtype == "other" and not ctype.startswith(("image/", "font/", "text/css", "application/font")):
                                continue
                            length = int(headers.get("content-length") or 0)
                            if length > remake.MAX_ASSET_BYTES or total > remake.MAX_TOTAL_BYTES:
                                continue
                            body = r.body()
                            if len(body) > remake.MAX_ASSET_BYTES:
                                continue
                            file = raw_dir / f"{len(saved):05d}.bin"
                            file.write_bytes(body)
                            total += len(body)
                            saved[rurl] = {"url": rurl, "content_type": ctype, "resource_type": rtype, "file": str(file), "bytes": len(body)}
                        except Exception:  # noqa: BLE001 - a response without a body (redirect, aborted) is skipped
                            continue
                except Exception as error:  # noqa: BLE001
                    result["errors"].append(f"{width} px, carga {load}: {str(error).strip().splitlines()[0][:200] if str(error).strip() else type(error).__name__}")
                finally:
                    context.close()
        result["assets"] = list(saved.values())
        return result

    def _fetch(self, browser, payload: dict[str, Any]) -> dict[str, Any]:
        """Download files one at a time (a short pause between them), each address checked like a page request."""
        out_dir = Path(payload["out_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        context = browser.new_context()
        files, errors = [], []
        try:
            for i, url in enumerate(payload.get("urls") or []):
                problem = self.url_problem(url)
                if problem:
                    errors.append(f"{url}: {problem}")
                    continue
                try:
                    r = context.request.get(url, timeout=20000, max_redirects=5)
                    if not r.ok:
                        errors.append(f"{url}: {r.status}")
                        continue
                    body = r.body()
                    if len(body) > 20_000_000:
                        continue
                    file = out_dir / f"{i:05d}.bin"
                    file.write_bytes(body)
                    files.append({"url": url, "file": str(file), "content_type": (r.headers.get("content-type") or "").split(";")[0].strip().lower(),
                                  "bytes": len(body)})
                except Exception as error:  # noqa: BLE001
                    errors.append(f"{url}: {str(error).strip().splitlines()[0][:160] if str(error).strip() else type(error).__name__}")
                time.sleep(0.3)
        finally:
            context.close()
        return {"files": files, "errors": errors}

    # -- visual parity: frozen full-page captures ------------------------------
    def _parity(self, browser, payload: dict[str, Any]) -> dict[str, Any]:
        """Load one page `loads` times at each width in a frozen browser (fixed clock, seeded random numbers, no transitions or
        animations, videos on frame 0), force lazy content by scrolling to the bottom and back, and save one full-page PNG per
        load and width as `<tag>-<width>-<load>.png`. Reports the document height seen at each capture."""
        from . import parity
        html: Optional[str] = payload.get("html")
        url: Optional[str] = payload.get("url")
        mount = payload.get("mount")
        served = bool(mount and url and url.startswith(str(mount["origin"]).rstrip("/") + "/"))
        problem = self.url_problem(url) if html is None and not served else None
        if problem:
            return {"error": "This URL cannot be opened.", "hint": problem}
        out_dir = Path(payload["out_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        tag = payload.get("tag", "page")
        wait_ms = int(payload.get("wait_ms", 600))
        cap = int(payload.get("max_height", parity.MAX_PAGE_HEIGHT))
        captures: list[dict[str, Any]] = []
        errors: list[str] = []
        missing: list[str] = []
        outline_js = None
        if payload.get("outline"):
            from .remake import OUTLINE_JS as outline_js
        for width in payload["widths"]:
            vh = int(payload.get("viewport_heights", {}).get(str(width)) or parity.viewport_height(width))
            for load in range(1, int(payload.get("loads", 1)) + 1):
                context = browser.new_context(viewport={"width": int(width), "height": vh}, device_scale_factor=1,
                                              color_scheme="dark" if payload.get("dark") else "light", reduced_motion="reduce",
                                              locale="es-ES", timezone_id="UTC")
                self._guard(context)
                self._mount(context, mount, missing)
                from .showcase.library import mount as mount_showcase
                mount_showcase(context, url)
                context.add_init_script(parity.FREEZE_JS)
                page = context.new_page()
                try:
                    if html is not None:
                        page.set_content(html, wait_until="load")
                    else:
                        try:
                            page.goto(url, wait_until="networkidle", timeout=20000)
                        except Exception:  # noqa: BLE001
                            page.goto(url, wait_until="load", timeout=25000)
                    page.wait_for_timeout(wait_ms)
                    height = int(page.evaluate(parity.SETTLE_JS))
                    path = out_dir / f"{tag}-{width}-{load}.png"
                    shot = {"full_page": True, "animations": "disabled", "caret": "hide", "path": str(path)}
                    if height > cap:
                        shot["clip"] = {"x": 0, "y": 0, "width": int(width), "height": cap}
                    page.screenshot(**shot)
                    row = {"width": int(width), "load": load, "path": str(path), "document_height": height}
                    if outline_js and load == 1:
                        try:
                            row["outline"] = page.evaluate(outline_js)
                        except Exception:  # noqa: BLE001 - the score stands without the layout
                            pass
                    captures.append(row)
                except Exception as error:  # noqa: BLE001
                    errors.append(f"{width} px, carga {load}: {str(error).strip().splitlines()[0][:200] if str(error).strip() else type(error).__name__}")
                finally:
                    context.close()
        out = {"captures": captures, "errors": errors}
        if mount:
            out["missing"] = missing
        return out

    # -- Core Web Vitals (lab) -----------------------------------------------
    def _vitals(self, browser, payload: dict[str, Any]) -> dict[str, Any]:
        """Load `url` once in a real page and read LCP, CLS, FCP, TTFB, TBT and an INP estimate from the performance observers.
        Lab data: one load on this machine, optionally with the CPU and network slowed down (`throttle`). INP comes from three
        synthetic interactions (a click on an empty spot and two Tab presses), so it is an estimate, not field INP."""
        url = payload.get("url")
        problem = self.url_problem(url)
        if problem:
            return {"error": "This URL cannot be opened.", "hint": problem}
        mobile = payload.get("profile", "mobile") != "desktop"
        throttle = bool(payload.get("throttle", True))
        options: dict[str, Any] = ({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True,
                                    "user_agent": VITALS_MOBILE_UA} if mobile else {"viewport": {"width": 1350, "height": 940}})
        context = browser.new_context(**options)
        self._guard(context)
        context.add_init_script(VITALS_INIT)
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)[:200]) if len(errors) < 10 else None)
        conditions = {"label": "móvil" if mobile else "escritorio", "viewport": f"{options['viewport']['width']}x{options['viewport']['height']}",
                      "cpu_slowdown": 1, "network": "sin limitar"}
        try:
            if throttle:
                try:
                    cdp = context.new_cdp_session(page)
                    rate = 4 if mobile else 2
                    cdp.send("Emulation.setCPUThrottlingRate", {"rate": rate})
                    cdp.send("Network.enable")
                    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1_600_000 / 8, "uploadThroughput": 750_000 / 8})
                    conditions.update(cpu_slowdown=rate, network="1,6 Mbit/s con 150 ms de latencia")
                    conditions["label"] += " con CPU " + str(rate) + "× más lenta y red 4G lenta"
                except Exception:  # noqa: BLE001 - throttling is best effort; the conditions say what was applied
                    pass
            try:
                page.goto(url, wait_until="load", timeout=60000)
            except Exception as error:  # noqa: BLE001
                return {"error": "page did not load", "hint": str(error).strip().splitlines()[0][:200] if str(error).strip() else type(error).__name__}
            page.wait_for_timeout(2500)
            try:
                spot = page.evaluate(VITALS_SPOT)
                if spot:
                    page.mouse.click(spot[0], spot[1])
                page.keyboard.press("Tab")
                page.keyboard.press("Tab")
                page.wait_for_timeout(600)
            except Exception:  # noqa: BLE001 - no interaction: INP stays unmeasured
                pass
            data = page.evaluate(VITALS_COLLECT)
            rendered_html = page.content()[:1_500_000]
        finally:
            context.close()
        metrics = {k: data.get(k) for k in ("lcp_ms", "cls", "fcp_ms", "ttfb_ms", "tbt_ms", "inp_ms", "transfer_bytes", "requests")}
        return {"profile": "mobile" if mobile else "desktop", "conditions": conditions, "metrics": metrics, "js_errors": errors,
                "rendered_text_chars": data.get("text_chars", 0),
                "rendered_html": rendered_html,
                "note": "Medida de laboratorio: una carga en este equipo. INP se estima con tres interacciones sintéticas."}

    # -- capture ---------------------------------------------------------
    def _capture(self, browser, payload: dict[str, Any]) -> dict[str, Any]:
        html: Optional[str] = payload.get("html")
        url: Optional[str] = payload.get("url")
        widths: list[int] = payload.get("widths") or [390, 1024, 1440]
        full_page: bool = payload.get("full_page", True)
        dark: bool = payload.get("dark", False)
        wait_ms: int = payload.get("wait_ms", 800)
        record: bool = payload.get("record", False)
        out_dir: Path = Path(payload["out_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)

        page_path = Path(payload["page_path"]) if payload.get("page_path") else None
        preview_url = url if payload.get("local_preview") and loopback_preview(url) else None
        problem = self.url_problem(url) if html is None and not preview_url else None
        if problem:
            return {"error": "This URL cannot be opened.", "hint": problem}
        fresh = bool(payload.get("load_each_width") and preview_url)
        script_errors: list[str] = []
        local_origin = "https://preview.invalid"

        def open_page():
            session = browser.new_context(color_scheme="dark" if dark else "light")
            self._guard(session, preview_url)
            if page_path:
                self._mount(session, {"origin": local_origin, "root": str(page_path.parent)}, [])
            tab = session.new_page()
            tab.on("pageerror", lambda error: script_errors.append(str(error)[:300]) if len(script_errors) < 10 else None)
            return session, tab

        context, page = open_page()
        try:
            if page_path:
                page.goto(local_origin + "/" + quote(page_path.name), wait_until="load")
            elif html is not None:
                page.set_content(html, wait_until="load")
            elif url and not fresh:
                try:
                    page.goto(url, wait_until="networkidle", timeout=15000)
                except Exception:  # noqa: BLE001
                    page.goto(url, wait_until="load", timeout=20000)
            elif not url:
                return {"error": "no html or url given"}
            if not fresh:
                page.wait_for_timeout(wait_ms)

            files = []
            layout: dict[str, Any] = {}
            dom: dict[str, Any] = {}
            platform_fonts = []
            forms: dict[str, Any] = {}
            for w in widths:
                if fresh and files:
                    # Navigating through about:blank keeps storage and cookies from the preceding width.
                    context.close()
                    context, page = open_page()
                errors_before = len(script_errors)
                page.set_viewport_size({"width": w, "height": 900})
                if fresh:
                    response = page.goto(url, wait_until="load", timeout=15000)
                    if not response or not response.ok:
                        return {"error": f"Preview failed at {w}px (HTTP {response.status if response else '?'})"}
                    page.wait_for_timeout(wait_ms)
                    page.evaluate("Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 1500))]).then(() => true)")
                try:
                    # Pieces moved by the canvas are measured and painted in their place, not halfway through an entrance.
                    page.evaluate("() => { window.__canvasMotion?.hold?.(true); }")
                    page.wait_for_timeout(120)
                    layout[str(w)] = page.evaluate(LAYOUT_JS, True) if fresh else page.evaluate(LAYOUT_JS)
                    if fresh and len(script_errors) > errors_before:
                        layout[str(w)]["script_errors"] = script_errors[errors_before:]
                except Exception as error:  # noqa: BLE001 - a page that breaks the probe still gets its screenshots
                    layout[str(w)] = {"error": str(error)[:200]}
                try:
                    dom[str(w)] = page.evaluate(DOM_JS)
                except Exception as error:  # noqa: BLE001 - the snapshot is optional; the rules that need it skip
                    dom[str(w)] = {"error": str(error)[:200]}
                if w == max(widths):
                    try:
                        platform_fonts = _sample_platform_fonts(page, dom[str(w)])
                    except Exception:  # noqa: BLE001 - a capture can still report the declared CSS stack
                        log.debug("Could not sample platform fonts", exc_info=True)
                for element in dom[str(w)].get("els", []):
                    element.pop("font_node", None)
                try:
                    forms[str(w)] = page.evaluate(FORM_CONTROLS_JS)
                except Exception:  # noqa: BLE001 - only use measured form evidence
                    pass
                path = out_dir / f"{w}.png"
                if full_page:
                    coverage = capture_full_page(page, path, w)
                else:
                    page.screenshot(path=str(path))
                    coverage = {"h": 900}
                if fresh and "contrast" in layout[str(w)]:
                    from PIL import Image
                    from .canvas_contrast import confirm_backgrounds
                    try:
                        confirm_backgrounds(layout[str(w)], path)
                    except (OSError, ValueError, TypeError, KeyError, Image.DecompressionBombError):
                        log.debug("Could not confirm flat backgrounds", exc_info=True)
                files.append({"width": w, "path": str(path), "full_page": full_page, "w": w, **coverage})

            probe = {}
            try:
                probe = page.evaluate(PROBE_JS)
            except Exception as error:  # noqa: BLE001
                probe = {"error": str(error)}
            if layout:
                probe["layout"] = layout
            if dom:
                probe["dom"] = dom
            if platform_fonts:
                probe["rendered_fonts"] = platform_fonts
            if forms:
                probe["form_controls"] = {
                    "has_form": any(report["has_form"] for report in forms.values()),
                    "widths": {width: report["unstyled"] for width, report in forms.items()},
                }
            probe["script_errors"] = script_errors
            if payload.get("keyboard", True):
                from . import keyboard
                probe["keyboard"] = keyboard.walk(page)
            if url or page_path:
                # a captured URL has no source HTML on our side: hand the rules the serialised page and its stylesheets
                try:
                    probe["html_text"] = page.content()[:SOURCE_CAP]
                    probe["css_text"] = (page.evaluate(CSS_TEXT_JS) or "")[:SOURCE_CAP]
                except Exception:  # noqa: BLE001
                    pass

            video_path = None
            poster_path = None
            if record and ffmpeg_path():
                video_path, poster_path = self._record_video(browser, html, url, dark, out_dir)

            return {"files": files, "probe": probe, "video": video_path, "poster": poster_path}
        finally:
            context.close()

    def _record_video(self, browser, html, url, dark, out_dir: Path):
        video_dir = tempfile.mkdtemp(prefix="vitruvius-video-")
        context = browser.new_context(
            record_video_dir=video_dir, record_video_size={"width": 1440, "height": 900},
            viewport={"width": 1440, "height": 900}, color_scheme="dark" if dark else "light",
        )
        self._guard(context)
        page = context.new_page()
        try:
            if html is not None:
                page.set_content(html, wait_until="load")
            elif url:
                try:
                    page.goto(url, wait_until="networkidle", timeout=15000)
                except Exception:  # noqa: BLE001
                    page.goto(url, wait_until="load", timeout=20000)
            page.wait_for_timeout(300)
            poster = out_dir / "poster.png"
            page.screenshot(path=str(poster))
            height = page.evaluate("() => document.documentElement.scrollHeight")
            steps = 30
            for i in range(steps + 1):
                y = int(height * i / steps)
                page.evaluate(f"window.scrollTo(0, {y})")
                page.wait_for_timeout(int(5000 / steps))
            for i in range(steps, -1, -1):
                y = int(height * i / steps)
                page.evaluate(f"window.scrollTo(0, {y})")
                page.wait_for_timeout(int(1000 / steps))
        finally:
            page_video = page.video
            context.close()
        try:
            webm_path = Path(page_video.path()) if page_video else None
        except Exception:  # noqa: BLE001
            webm_path = None
        if webm_path is None or not webm_path.exists():
            return None, str(poster)
        mp4_path = out_dir / "scroll.mp4"
        try:
            FFmpeg().run(["-i", webm_path, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4_path], timeout=60)
            return str(mp4_path), str(poster)
        except Exception:  # noqa: BLE001
            dest = out_dir / "scroll.webm"
            try:
                shutil.copy(webm_path, dest)
                return str(dest), str(poster)
            except Exception:  # noqa: BLE001
                return None, str(poster)

    # -- public API --------------------------------------------------------
    def capture(self, *, html: Optional[str] = None, url: Optional[str] = None, widths: Optional[list[int]] = None,
                full_page: bool = True, dark: bool = False, wait_ms: int = 800, record: bool = False,
                out_dir: Optional[Path] = None, page_path: Optional[Path] = None,
                local_preview: bool = False, load_each_width: bool = False) -> dict[str, Any]:
        out_dir = out_dir or (self.data_dir / "renders" / uuid.uuid4().hex)
        return self._submit("capture", {
            "html": html, "url": url, "widths": widths or [390, 1024, 1440], "full_page": full_page,
            "dark": dark, "wait_ms": wait_ms, "record": record, "out_dir": str(out_dir),
            "page_path": str(page_path) if page_path else None, "local_preview": local_preview,
            "load_each_width": load_each_width,
        })

    def parity_capture(self, *, html: Optional[str] = None, url: Optional[str] = None, widths: list[int], loads: int = 1,
                       out_dir: Path, tag: str = "page", dark: bool = False, wait_ms: int = 600, mount: Optional[dict[str, Any]] = None,
                       outline: bool = False) -> dict[str, Any]:
        """Frozen full-page captures of one page for the visual-parity comparison (`vitruvius_hoard.parity`). `mount`
        ({origin, root}) serves a local folder at that origin; `outline` also returns the layout of the first load."""
        return self._submit("parity", {"html": html, "url": url, "widths": widths, "loads": loads, "out_dir": str(out_dir),
                                       "tag": tag, "dark": dark, "wait_ms": wait_ms, "mount": mount, "outline": outline})

    def remake_capture(self, *, url: str, widths: list[int], out_dir: Path, wait_ms: int = 800, loads: int = 2) -> dict[str, Any]:
        """The reference of a remake: frozen captures, layout, snapshot and the files it loaded (`vitruvius_hoard.remake`)."""
        return self._submit("remake_capture", {"url": url, "widths": widths, "out_dir": str(out_dir), "wait_ms": wait_ms, "loads": loads})

    def look(self, **payload: Any) -> dict[str, Any]:
        """Measure a page for the generated look (`look.check`) with this worker's browser and its rules about hosts."""
        return self._submit("look", payload)

    def fetch_files(self, *, urls: list[str], out_dir: Path) -> dict[str, Any]:
        """Download these files one by one into `out_dir`."""
        return self._submit("fetch", {"urls": list(urls), "out_dir": str(out_dir)})

    def status(self) -> dict[str, Any]:
        ok = self._browser is not None
        return {"ok": ok, "error": None if ok else self._launch_error, "playwright_installed": _sync_playwright_available()}
