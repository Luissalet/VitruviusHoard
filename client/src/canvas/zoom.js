// Pure helpers of the canvas zoom (no DOM or React: they run under `node --test`).

export const ZOOM_CHOICES = [50, 75, 100, 125, 150, 200];
const STOPS = [.25, .33, .5, .67, .75, .9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4];

export const clampZoom = (zoom) => Math.min(STOPS.at(-1), Math.max(STOPS[0], zoom));

/** The next fixed stop in a direction, from any value (a wheel gesture leaves it between stops). */
export function stepZoom(zoom, direction) {
  const next = direction > 0 ? STOPS.find((stop) => stop > zoom + .005) : STOPS.findLast((stop) => stop < zoom - .005);
  return next ?? clampZoom(zoom);
}

/** Ctrl+wheel and trackpad pinch: a mouse notch moves about a fifth, a pinch moves in fine steps. */
export function wheelZoom(zoom, delta) {
  return clampZoom(zoom * Math.exp(-Math.max(-40, Math.min(40, delta)) * .005));
}

export const wheelDelta = ({ deltaY, deltaMode }) => deltaY * (deltaMode === 1 ? 16 : deltaMode === 2 ? 400 : 1);

/** Which zoom a key asks for: 1 in, -1 out, 0 fit, or null. Ctrl or Cmd, with the main row or the number pad. */
export function zoomKey({ ctrlKey, metaKey, altKey, key, code }) {
  if (!(ctrlKey || metaKey) || altKey) return null;
  if (key === "+" || key === "=" || code === "NumpadAdd") return 1;
  if (key === "-" || key === "_" || code === "NumpadSubtract") return -1;
  return key === "0" || code === "Numpad0" ? 0 : null;
}

/**
 * The page width and the scale of the desk. A chosen width is exact. Auto follows the desk but keeps a desktop layout
 * (`minimum`) when the side panels leave less room. `fit` only shrinks: a narrow page stays at its real size.
 */
export function deskLayout({ choice, stage, chosen, minimum, enabled }) {
  const page = chosen || Math.max(stage, enabled ? minimum : 0);
  const fit = page > stage && stage > 0 ? Math.max(STOPS[0], stage / page) : 1;
  return { page, zoom: !enabled ? 1 : choice === "fit" ? fit : choice };
}

/** Scroll that keeps the page point under the pointer after the scale changes. `x` is the pointer inside the desk. */
export function zoomedScroll({ stage, page, from, to, scroll, x }) {
  const margin = (scale) => Math.max(0, (stage - page * scale) / 2);
  const point = (scroll + x - margin(from)) / from;
  return Math.max(0, margin(to) + point * to - x);
}

/** Scroll that shows a span of the page (`x`, `w` in page pixels), its start first when it does not fit. */
export function revealSpan({ stage, page, zoom, scroll, x, w, gap = 16 }) {
  const start = Math.max(0, (stage - page * zoom) / 2) + x * zoom;
  const latest = start - gap, earliest = start + w * zoom + gap - stage;
  return Math.max(0, Math.min(latest, Math.max(scroll, earliest)));
}
