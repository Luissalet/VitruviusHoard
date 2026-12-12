// The canvas checks 320, 390, 768 and 1440. Use a single bounded interpolation.
export function fluidSize(start, end) {
  const valid = value => /^\d{1,3}$/.test(String(value)) && Number(value) >= 12 && Number(value) <= 320;
  if (!valid(start) || !valid(end) || Number(start) > Number(end)) return null;
  const low = Number(start);
  const high = Number(end);
  if (low === high) return low + "px";
  const slope = (high - low) / (1440 - 320);
  return "clamp(" + low + "px, calc(" + (low - 320 * slope).toFixed(6) +
    "px + " + (100 * slope).toFixed(6) + "vw), " + high + "px)";
}

// Read only this editor's exact inline formula from the inspector's serialized opening tag.
export function savedSize(html) {
  const style = /^<[\w-]+(?:\s+[\w:.-]+="[^"]*")*?\s+style="([^"]*)"/.exec(html || "")?.[1];
  if (!style) return null;
  const declarations = style.split(";").filter(rule => /^\s*font(-size)?\s*:/i.test(rule));
  const size = declarations.at(-1)?.replace(/^\s*font-size\s*:/i, "").trim();
  const match = /^clamp\((\d{2,3})px, calc\(.+\), (\d{2,3})px\)$/.exec(size);
  if (!match || fluidSize(match[1], match[2]) !== size) return null;
  return { from_px: Number(match[1]), to_px: Number(match[2]) };
}

export function pixelsAt(start, end, width) {
  const t = Math.min(1, Math.max(0, (width - 320) / (1440 - 320)));
  return Math.round((Number(start) + (Number(end) - Number(start)) * t) * 10) / 10;
}
