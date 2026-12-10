const sides = ["top", "right", "bottom", "left"];

// Older previews report only the computed shorthand.
function fourSides(css, kind) {
  const [top, right = top, bottom = top, left = right] = (css[kind] || "").trim().split(/\s+/);
  const fallback = [top, right, bottom, left];
  return sides.map((side, index) => css[kind + side[0].toUpperCase() + side.slice(1)] || fallback[index]);
}

export function spacingValue(selection, kind, side) {
  const values = selection.flatMap(piece => {
    const edges = fourSides(piece.computed || {}, kind);
    return side === "all" ? edges : [edges[sides.indexOf(side)]];
  });
  const first = values[0] || "";
  const pixels = /^-?(?:\d+|\d*\.\d+)px$/.test(first) || first === "0";
  return {
    initial: pixels ? Math.round(parseFloat(first)) : 0,
    mixed: new Set(values).size > 1,
    text: first || "—",
  };
}
