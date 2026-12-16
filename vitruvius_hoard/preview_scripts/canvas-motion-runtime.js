// Plays the motion saved on canvas pieces: data-canvas-motion names the effects and the --canvas-motion-* values of the
// style attribute tune them. Animations are laid over the finished page with the Web Animations API, so the piece keeps
// its own transform, translate and transitions, and without this script (or with reduced motion, in print or in a
// capture) every piece simply shows its final state.
(() => {
  if (window.__canvasMotion) return;
  const { ease, effects } = __MOTION__;
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const STATE = "data-canvas-motion-state", GROUND = "data-canvas-motion-ground";
  const SVGISH = "img,video,canvas,svg,iframe,picture,input,select,textarea,hr,br";
  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  const names = el => (el.getAttribute("data-canvas-motion") || "").split(/\s+/);
  const effect = (el, family) => names(el).find(name => effects[name]?.family === family);
  const setting = (el, family, name) => {
    const own = parseFloat(el.style.getPropertyValue(`--canvas-motion-${family}-${name}`));
    return Number.isFinite(own) ? own : effects[effect(el, family)]?.[name] ?? 0;
  };
  const pieces = () => [...document.querySelectorAll("[data-canvas-motion]")];

  let held = false, opened = false, frame = 0, idle = 0, sized = 0;
  const running = new Set(), rows = new Map(), hot = new Map(), pressed = new Map();
  const pending = new Set(), waiting = new Map(), measured = new Map();

  function track(el, frames, options) {
    const animation = el.animate(frames, options);
    const drop = () => running.delete(animation);
    running.add(animation);
    animation.finished.then(() => { if (animation.effect?.getTiming().fill !== "both") drop(); }, drop);
    return animation;
  }

  // ---- entrances: on load for what is in view, on the way down for the rest
  const entering = {
    fade: () => null,
    rise: n => ({ transform: [`translateY(${n * 0.64}px)`, "none"] }),
    "from-left": n => ({ transform: [`translateX(${-n * 1.2}px)`, "none"] }),
    "from-right": n => ({ transform: [`translateX(${n * 1.2}px)`, "none"] }),
    zoom: n => ({ transform: [`scale(${1 - n * 0.003})`, "none"] }),
    focus: n => ({ filter: [`blur(${n * 0.24}px)`, "blur(0px)"] }),
    // The frame is wider than the piece so its shadow is not cut at the end.
    wipe: () => ({ clipPath: ["inset(-4rem 100% -4rem -4rem)", "inset(-4rem)"] }),
  };
  function entrance(el) {
    const name = effect(el, "enter");
    if (!name) return [];
    const inside = names(el).includes("cascade") ? [...el.children].filter(child =>
      !child.matches("script,style,template,svg[data-canvas-lens]") && !effect(child, "enter")) : [];
    const moves = entering[name](setting(el, "enter", "intensity"));
    const list = (inside.length ? inside : [el]).flatMap((part, index) => {
      const timing = { duration: setting(el, "enter", "duration"), easing: ease.enter, fill: "backwards",
        delay: setting(el, "enter", "delay") + Math.min(index, 12) * setting(el, "enter", "stagger") };
      return [
        ...(name === "wipe" ? [] : [track(part, [{ opacity: 0 }, {}], timing)]),
        ...(moves ? [track(part, moves, { ...timing, composite: name === "wipe" ? "replace" : "add" })] : []),
      ];
    });
    if (name === "from-right") {
      // Coming from the right must not add a horizontal scrollbar for a moment.
      root.setAttribute("data-canvas-motion-clip", "");
      const done = () => root.removeAttribute("data-canvas-motion-clip");
      Promise.all(list.map(animation => animation.finished)).then(done, done);
    }
    return list;
  }
  function open() {
    for (const el of pieces()) {
      const box = effect(el, "enter") && el.getBoundingClientRect();
      if (!box || (!box.width && !box.height) || box.bottom <= 0) continue;
      if (box.top < innerHeight) entrance(el);
      else pending.add(el);
    }
  }
  function look(moving) {
    for (const el of [...pending]) {
      const box = el.getBoundingClientRect(), armed = waiting.get(el);
      const top = box.top - (armed?.shift || 0), height = el.offsetHeight || box.height;
      const forget = () => { pending.delete(el); waiting.delete(el); };
      if (!el.isConnected || top + height <= 0) {
        forget();
        armed?.list.forEach(animation => animation.cancel());
      } else if (innerHeight - top > Math.min(height * 0.2, 120)) {
        forget();
        if (armed) armed.list.forEach(animation => (moving ? animation.play() : animation.cancel()));
        else if (moving) entrance(el);
      } else if (moving && !armed && top < innerHeight * 1.6) {
        // Hidden only while the page is moving and just under the fold: a page at rest is always complete.
        const list = entrance(el);
        list.forEach(animation => animation.pause());
        waiting.set(el, { list, shift: el.getBoundingClientRect().top - box.top });
      }
    }
  }
  function rest() {
    for (const { list } of waiting.values()) list.forEach(animation => animation.cancel());
    waiting.clear();
  }

  // ---- loops
  const looping = {
    float: (el, n, ms) => [track(el, { transform: ["none", `translateY(${-n * 0.24}px)`] },
      { duration: ms / 2, direction: "alternate", iterations: Infinity, easing: ease.move, composite: "add" })],
    pulse(el, n, ms) {
      // A piece as wide as the page beats inwards, so it never causes a horizontal scrollbar.
      const size = n * 0.0012 * (el.offsetWidth > innerWidth * 0.9 ? -1 : 1);
      const beat = [[0, 0], [0.14, 1], [0.28, 0], [0.42, 0.7], [0.7, 0], [1, 0]];
      return [track(el, beat.map(([offset, k]) => ({ offset, transform: `scale(${1 + size * k})`, easing: ease.move })),
        { duration: ms, iterations: Infinity, composite: "add" })];
    },
    // The gradient is twice the size of the piece; fading to a copy placed at its other end reads as a slide.
    drift: (el, n, ms) => (el.hasAttribute(GROUND) ? [track(el, { opacity: [0, 1] },
      { pseudoElement: "::before", duration: ms / 2, direction: "alternate", iterations: Infinity, easing: ease.move })] : []),
    marquee(el, n, ms) {
      const loose = [...el.childNodes].some(node => node.nodeType === 3 && node.data.trim());
      if (loose || !el.children.length) {
        const row = document.createElement("span");
        row.setAttribute("data-canvas-motion-row", "");
        row.append(...el.childNodes);
        el.append(row);
        rows.set(el, () => row.replaceWith(...row.childNodes));
      }
      const start = el.getBoundingClientRect().left + el.clientLeft - el.scrollLeft;
      const items = [...el.children].map(item => ({ item, box: item.getBoundingClientRect() })).filter(({ box }) => box.width);
      if (!items.length || !el.clientWidth) return [];
      const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
      const widest = Math.max(...items.map(({ box }) => box.width));
      const trip = Math.max(items.at(-1).box.right - items[0].box.left + gap, el.clientWidth + widest);
      // Each item leaves on the left and comes back on the right, so nothing has to be copied.
      return items.map(({ item, box }) => {
        const out = box.right - start, offset = clamp(out / trip, 0, 1);
        const at = x => `translateX(${x}px)`;
        return track(item, [{ transform: at(0), offset: 0 }, { transform: at(-out), offset },
          { transform: at(trip - out), offset }, { transform: at(0), offset: 1 }],
        { duration: ms, iterations: Infinity, composite: "add" });
      });
    },
  };
  const unroll = el => { rows.get(el)?.(); rows.delete(el); };
  function loop(el) {
    const name = effect(el, "loop");
    return name ? looping[name](el, setting(el, "loop", "intensity"), setting(el, "loop", "duration")) : [];
  }

  // ---- tied to the scroll
  const moving = (distance, height) => `translateY(${distance}px)` + (height ? ` scale(${1 + 2 * Math.abs(distance) / height})` : "");
  function scroll(el) {
    const name = effect(el, "scroll"), n = setting(el, "scroll", "intensity");
    if (!name || !window.ViewTimeline) return [];
    const page = document.scrollingElement || root;
    let subject = el, scroller = page;
    for (let at = el.parentElement; at && at !== document.body && at !== root; at = at.parentElement) {
      const flow = getComputedStyle(at).overflowY;
      if (/auto|scroll/.test(flow) && at.scrollHeight > at.clientHeight + 1) { scroller = at; break; }
      // A frame that crops the piece: follow the frame.
      if (/auto|scroll|hidden/.test(flow)) subject = at;
    }
    const view = scroller === page ? innerHeight : scroller.clientHeight;
    const limit = scroller.scrollHeight - view;
    if (limit < 8) return [];
    if (name === "progress") {
      return [track(el, { transform: ["scaleX(.04)", "none"] }, { timeline: new ScrollTimeline({ source: scroller }), fill: "both", composite: "add" })];
    }
    // Share of its trip across the screen that the piece has done at both ends of the scroll. What is already in view
    // at the top of the page, or still is at the bottom, rests there in its own place.
    const box = subject.getBoundingClientRect();
    const top = box.top + scroller.scrollTop - (scroller === page ? 0 : scroller.getBoundingClientRect().top);
    const at = y => clamp((view - top + y) / (view + box.height), 0, 1);
    const first = at(0), last = at(limit);
    const timeline = new ViewTimeline({ subject });
    if (name === "grow") {
      const stop = Math.min(0.4, last), base = getComputedStyle(el).opacity;
      if (first > 0 || stop <= 0) return [];
      return [
        track(el, [{ opacity: base * 0.25, offset: 0 }, { opacity: base, offset: stop }, { opacity: base, offset: 1 }], { timeline }),
        track(el, [{ transform: `scale(${1 - n * 0.004})`, offset: 0 }, { transform: "none", offset: stop }, { transform: "none", offset: 1 }], { timeline, composite: "add" }),
      ];
    }
    if (first > 0 && last < 1) return [];
    const crop = subject === el ? 0 : el.offsetHeight, far = Math.min(n * 0.8, crop ? crop * 0.12 : Infinity);
    const path = first > 0 ? [[0, 0], [first, 0], [1, -2 * far * (1 - first)]]
      : last < 1 ? [[0, 2 * far * last], [last, 0], [1, 0]] : [[0, far], [0.5, 0], [1, -far]];
    return [track(el, path.map(([offset, y]) => ({ offset, transform: moving(y, crop) })), { timeline, composite: "add" })];
  }

  // ---- pointer and keyboard focus
  const back = animation => () => {
    // Leaving is a little quicker than arriving.
    animation.updatePlaybackRate(-1.3);
    animation.play();
    animation.finished.then(() => animation.cancel(), () => {});
  };
  const hovering = {
    lift(el, n, ms) {
      const style = getComputedStyle(el), timing = { duration: ms, easing: ease.enter, fill: "both", composite: "add" };
      const list = [track(el, { transform: ["none", `translateY(${-n * 0.16}px)`] }, timing)];
      const painted = el.matches("img,video") || style.backgroundImage !== "none" || !/^(transparent|rgba\(.*[, ]0\))$/.test(style.backgroundColor);
      // A filter would switch off the blur of a glass piece.
      if (painted && (style.backdropFilter || "none") === "none") {
        list.push(track(el, { filter: ["drop-shadow(0 0 0 rgb(15 23 42 / 0))",
          `drop-shadow(0 ${n * 0.28}px ${n * 0.4}px rgb(15 23 42 / .24))`] }, timing));
      }
      const leave = list.map(back);
      return () => leave.forEach(go => go());
    },
    press: (el, n, ms) => back(track(el, { transform: ["none", `scale(${1 - n * 0.0012})`] },
      { duration: ms, easing: ease.enter, fill: "both", composite: "add" })),
    tilt(el, n) {
      const box = el.getBoundingClientRect();
      const most = n * 0.28 * clamp(420 / Math.max(box.width, box.height), 0.25, 1);
      let x = 0, y = 0, toX = 0, toY = 0, leaving = false;
      const pose = () => { const t = `perspective(900px) rotateX(${-y * most}deg) rotateY(${x * most}deg)`; return { transform: [t, t] }; };
      const animation = track(el, pose(), { duration: 1000, fill: "both", composite: "add" });
      animation.pause();
      const follow = event => {
        toX = clamp((event.clientX - box.left) / box.width * 2 - 1, -1, 1);
        toY = clamp((event.clientY - box.top) / box.height * 2 - 1, -1, 1);
      };
      const step = () => {
        if (!running.has(animation)) return;
        x += (toX - x) * 0.16;
        y += (toY - y) * 0.16;
        if (leaving && Math.abs(x) + Math.abs(y) < 0.01) return animation.cancel();
        animation.effect.setKeyframes(pose());
        requestAnimationFrame(step);
      };
      el.addEventListener("pointermove", follow, { passive: true });
      requestAnimationFrame(step);
      return Object.assign(() => {
        leaving = true;
        toX = toY = 0;
        el.removeEventListener("pointermove", follow);
      }, { follow, box });
    },
    shine(el, n, ms) {
      if (el.matches(SVGISH)) return () => {};
      const ink = getComputedStyle(el).color.match(/^rgba?\((\d+)[, ]+(\d+)[, ]+(\d+)/);
      // Dark lettering means a light surface, where a white band would not show.
      const dark = ink && ink[1] * 0.3 + ink[2] * 0.6 + ink[3] * 0.1 < 130;
      const tone = dark ? `color-mix(in srgb, var(--vt-primary, var(--accent, #4f7cff)) ${n * 0.5}%, transparent)`
        : `rgb(255 255 255 / ${n * 0.008})`;
      const glint = document.createElement("span"), band = document.createElement("span");
      glint.setAttribute("aria-hidden", "true");
      glint.setAttribute("data-canvas-motion-glint", "");
      glint.style.cssText = "position:absolute;inset:0;overflow:hidden;border-radius:inherit;pointer-events:none;z-index:1";
      band.style.cssText = `position:absolute;inset:-20% auto -20% 0;width:45%;background:linear-gradient(90deg,transparent,${tone},transparent)`;
      glint.append(band);
      el.append(glint);
      const animation = track(band, { transform: ["translateX(-130%) skewX(-18deg)", "translateX(260%) skewX(-18deg)"] }, { duration: ms, easing: ease.move, fill: "backwards" });
      const done = () => glint.remove();
      animation.finished.then(done, done);
      return () => {};
    },
    underline: () => () => {},
  };
  const hover = el => hovering[effect(el, "hover")](el, setting(el, "hover", "intensity"), setting(el, "hover", "duration"));
  const chain = (node, test) => {
    const found = [];
    for (let at = node?.closest?.("[data-canvas-motion]"); at; at = at.parentElement?.closest("[data-canvas-motion]")) if (test(at)) found.push(at);
    return found;
  };
  function heat(node) {
    if (held || calm.matches) return;
    const now = chain(node, el => effect(el, "hover") || effect(el, "loop") === "marquee");
    for (const [el, leave] of hot) if (!now.includes(el)) { hot.delete(el); leave(); }
    for (const el of now) {
      if (hot.has(el)) continue;
      const name = effect(el, "hover"), row = effect(el, "loop") === "marquee" ? measured.get(el) || [] : [];
      const leave = name && name !== "press" ? hover(el) : () => {};
      // A moving row stops while it is being read.
      row.forEach(animation => animation.pause());
      hot.set(el, () => { leave(); row.forEach(animation => running.has(animation) && animation.play()); });
    }
  }
  const release = () => { for (const leave of pressed.values()) leave(); pressed.clear(); };
  addEventListener("pointerover", event => { if (event.pointerType !== "touch") heat(event.target); }, { passive: true });
  root.addEventListener("pointerleave", () => heat(null));
  addEventListener("focusin", event => { if (event.target.matches?.(":focus-visible")) heat(event.target); });
  addEventListener("focusout", () => heat(null));
  addEventListener("pointerdown", event => {
    if (held || calm.matches) return;
    for (const el of chain(event.target, at => effect(at, "hover") === "press")) if (!pressed.has(el)) pressed.set(el, hover(el));
  }, { passive: true });
  for (const type of ["pointerup", "pointercancel", "blur"]) addEventListener(type, release);

  // ---- start and stop
  function stop() {
    for (const animation of [...running]) animation.cancel();
    for (const map of [running, hot, pressed, waiting, measured]) map.clear();
    [...rows.keys()].forEach(unroll);
  }
  // These depend on sizes: they start again when the window or the page changes.
  function measure() {
    if (held || calm.matches) return;
    for (const [el, list] of measured) { list.forEach(animation => animation.cancel()); unroll(el); }
    measured.clear();
    for (const el of pieces()) {
      const row = effect(el, "loop") === "marquee";
      if (row || effect(el, "scroll")) measured.set(el, [...(row ? loop(el) : []), ...scroll(el)]);
    }
  }
  function hold(on) {
    held = Boolean(on);
    if (calm.matches) return;
    stop();
    root.setAttribute(STATE, held ? "held" : "on");
    for (const el of document.querySelectorAll(`[data-canvas-motion~=drift],[${GROUND}]`)) {
      el.removeAttribute(GROUND);
      const image = getComputedStyle(el).backgroundImage;
      if (effect(el, "loop") === "drift" && !image.includes("url(")) el.setAttribute(GROUND, image === "none" ? "tint" : "own");
    }
    if (held) return;
    if (!opened) { opened = true; open(); }
    for (const el of pieces()) if (effect(el, "loop") !== "marquee") loop(el);
    measure();
  }

  addEventListener("scroll", () => {
    if (!pending.size || held || calm.matches) return;
    if (!frame) frame = requestAnimationFrame(() => { frame = 0; look(true); });
    clearTimeout(idle);
    idle = setTimeout(rest, 600);
  }, { capture: true, passive: true });
  addEventListener("resize", () => {
    if (held || calm.matches) return;
    look(false);
    clearTimeout(sized);
    sized = setTimeout(measure, 200);
  });
  addEventListener("load", measure);
  matchMedia("print").addEventListener("change", event => (event.matches ? stop() : hold(held)));
  addEventListener("beforeprint", stop);
  calm.addEventListener("change", () => {
    if (calm.matches) { stop(); root.removeAttribute(STATE); } else hold(held);
  });
  const begin = () => hold(window.__canvasMotionHeld === true);
  if (!calm.matches) root.setAttribute(STATE, "boot");
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", begin);
  else begin();
  setTimeout(() => { if (root.getAttribute(STATE) === "boot") root.setAttribute(STATE, "held"); }, 3000);
  // `hold` keeps the page still for a capture or an editor; the rest lets an editor rehearse one piece.
  window.__canvasMotion = { hold, stop, effect, setting, track, entrance, loop, unroll, moving, hover };
})();
