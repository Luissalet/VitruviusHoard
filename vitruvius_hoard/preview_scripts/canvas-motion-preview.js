// Rehearses the motion of the selected pieces inside the editor, where the page is kept still so it can be edited.
// Loaded only into the owned preview, before the scripts of the project, never into an export.
(() => {
  if (window.parent === window || window.__canvasMotionPreview) return;
  const DEMO = "data-canvas-motion-demo";
  const wait = ms => new Promise(done => setTimeout(done, ms));
  const over = list => Promise.all(list.map(animation => animation.finished));
  let turn = 0, plays = 0, release = 0, still = null, interrupt = () => {};

  // The frame drawn around a change would cover the effect being shown.
  const clear = new CSSStyleSheet(), QUIET = "data-canvas-motion-rehearsal";
  clear.replaceSync(`html[${QUIET}] [data-v-live-layer]{display:none!important}`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, clear];

  // The runtime starts still and waits for the editor to say whether the person is editing or navigating.
  window.__canvasMotionHeld = true;
  function hold(on) {
    clearTimeout(release);
    if (!on && still === false) return;   // already running: a repeated greeting must not restart it
    still = on;
    turn++;
    interrupt();
    window.__canvasMotionHeld = on;
    document.querySelectorAll(`[${DEMO}]`).forEach(el => el.removeAttribute(DEMO));
    window.__canvasMotion?.hold(on);
  }
  // The mode usually follows the greeting at once; without it the page is simply being browsed.
  const settle = (on, ms = 300) => { clearTimeout(release); release = setTimeout(() => hold(on), ms); };
  addEventListener("vitruvius:preview-updated", () => { if (still === false) window.__canvasMotion?.hold(false); });
  addEventListener("load", () => { if (!release) settle(false, 1500); });

  // Resolves when the rehearsal ends or something else takes over; null when there is nothing to play.
  function play(pieces, family) {
    const motion = window.__canvasMotion;
    if (!motion || matchMedia("(prefers-reduced-motion: reduce)").matches) return null;
    const browsing = still === false;
    hold(true);
    const { effect, setting, track } = motion, mine = turn;
    const check = () => { if (mine !== turn) throw new Error("replaced"); };
    const acts = {
      enter: el => over(motion.entrance(el)),
      async hover(el) {
        const tilt = effect(el, "hover") === "tilt", ms = setting(el, "hover", "duration");
        el.setAttribute(DEMO, "");
        const leave = motion.hover(el);
        for (let i = 0; tilt && i <= 24; i++) {
          const angle = i / 24 * Math.PI * 2, { box, follow } = leave;
          follow({ clientX: box.left + box.width * (1 + Math.sin(angle)) / 2, clientY: box.top + box.height * (1 - Math.cos(angle)) / 2 });
          await wait(50);
          check();
        }
        await wait(ms + 450);
        check();
        el.removeAttribute(DEMO);
        leave();
        await wait(ms);
      },
      async loop(el) {
        const ms = setting(el, "loop", "duration");
        el.setAttribute(DEMO, "");
        const moves = motion.loop(el);
        await wait(Math.min(effect(el, "loop") === "pulse" ? ms * 2 : ms, 5000));
        check();
        moves.forEach(animation => animation.cancel());
        motion.unroll(el);
        el.removeAttribute(DEMO);
      },
      scroll(el) {
        const name = effect(el, "scroll"), n = setting(el, "scroll", "intensity");
        const from = { parallax: [0, n * 0.8, -n * 0.8, 0].map(y => motion.moving(y, 0)),
          grow: [`scale(${1 - n * 0.004})`, "none"], progress: ["scaleX(.04)", "none"] }[name];
        const timing = { duration: name === "parallax" ? 2000 : 1300, easing: "ease-in-out" };
        return over([track(el, { transform: from }, { ...timing, composite: "add" }),
          ...(name === "grow" ? [track(el, [{ opacity: 0.25 }, {}], timing)] : [])]);
      },
    };
    const taken = new Promise(done => { interrupt = done; });
    const shown = wait(1400), own = ++plays;
    document.documentElement.setAttribute(QUIET, "");
    return Promise.race([taken, Promise.allSettled(pieces.map(async el => {
      for (const act of ["enter", "hover", "loop", "scroll"]) {
        if ((family && family !== act) || !effect(el, act)) continue;
        await acts[act](el);
        check();
      }
    }))]).then(() => {
      shown.then(() => { if (own === plays) document.documentElement.removeAttribute(QUIET); });
      if (browsing && mine === turn) hold(false);
    });
  }
  window.__canvasMotionPreview = { hold, settle, play };
})();
