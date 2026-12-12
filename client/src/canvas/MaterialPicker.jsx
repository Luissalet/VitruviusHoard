import React, { useMemo } from "react";
import "./materials.css";
import { TexturePicker } from "./TexturePicker.jsx";

const GLASS = [
  ["frosted", "Esmerilado", "Frosted"],
  ["clear", "Transparente", "Clear"],
  ["lens", "Lente", "Lens"],
  ["glare", "Con reflejos", "Glare"],
  ["tinted", "Tintado", "Tinted"],
];
const OTHERS = [
  ["matte", "Mate", "Matte"],
  ["metal", "Metal", "Metal"],
  ["paper", "Papel", "Paper"],
  ["neon", "Neón", "Neon"],
  ["soft", "Relieve", "Soft relief"],
  ["outline", "Contorno", "Outline"],
  ["aurora", "Aurora", "Aurora"],
];
const SLIDERS = [
  ["blur", "Desenfoque", "Blur", 40, "px"],
  ["opacity", "Velo", "Veil", 95, "%"],
  ["glare", "Reflejo", "Glare", 100, "%"],
  ["refraction", "Refracción", "Refraction", 100, "%"],
];
const DEFAULTS = {
  frosted: { blur: 18, opacity: 55, glare: 25, refraction: 0 },
  clear: { blur: 1, opacity: 4, glare: 35, refraction: 0 },
  lens: { blur: 1, opacity: 8, glare: 55, refraction: 60 },
  glare: { blur: 6, opacity: 18, glare: 75, refraction: 0 },
  tinted: { blur: 14, opacity: 50, glare: 30, refraction: 0 },
};

/** A small lens displacement map for the thumbnail, drawn the same way as the one written into the project. */
function lensMap(w, h, radius, bezel) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return "";
  const data = ctx.createImageData(w, h);
  const hx = w / 2, hy = h / 2, r = Math.min(radius, hx, hy);
  for (let j = 0; j < h; j++) {
    for (let i = 0; i < w; i++) {
      const px = i + 0.5 - hx, py = j + 0.5 - hy;
      const qx = Math.abs(px) - (hx - r), qy = Math.abs(py) - (hy - r);
      let inside, nx, ny;
      if (qx > 0 && qy > 0) {
        const l = Math.hypot(qx, qy);
        inside = r - l; nx = qx / l; ny = qy / l;
      } else if (qx > qy) {
        inside = r - qx; nx = 1; ny = 0;
      } else {
        inside = r - qy; nx = 0; ny = 1;
      }
      const s = inside >= bezel ? 0 : inside <= 0 ? 1 : (1 - inside / bezel) ** 2;
      const o = (j * w + i) * 4;
      data.data[o] = 128 - Math.sign(px) * nx * s * 127;
      data.data[o + 1] = 128 - Math.sign(py) * ny * s * 127;
      data.data[o + 2] = 128;
      data.data[o + 3] = 255;
    }
  }
  ctx.putImageData(data, 0, 0);
  return canvas.toDataURL();
}

export function MaterialPicker({ es, live, operate, preview, endPreview, Range }) {
  const tr = (spanish, english) => (es ? spanish : english);
  const ix = es ? 1 : 2;
  const map = useMemo(() => (typeof document === "undefined" ? "" : lensMap(60, 18, 6, 7)), []);
  const looks = new Set(live.map((piece) => (piece.material === "glass" ? "glass:" + (piece.material_variant || "frosted") : piece.material || null)));
  const pressed = (key) => (looks.has(key) ? (looks.size === 1 ? true : "mixed") : false);
  const glassPieces = live.filter((piece) => piece.material === "glass");
  const first = glassPieces[0];
  const variant = first?.material_variant || "frosted";
  const params = { ...DEFAULTS[variant], ...(first?.material_params || {}) };
  const lit = live.length > 0 && live.every((piece) => piece.light);
  const mark = (key) => looks.has(key) && <span className="material-mark">{looks.size === 1 ? "✓" : "−"}</span>;
  const choice = (key, label, onClick, sample) => (
    <button key={key} className="material-choice" type="button" aria-pressed={pressed(key)} onClick={onClick}>
      {sample}
      {label}
    </button>
  );
  return (
    <div className="material-picker" role="group" aria-label={tr("Material de la selección", "Selection material")}>
      <svg className="material-defs" aria-hidden="true" width="0" height="0">
        <filter id="vt-lens-thumb" x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
          <feImage href={map} x="0" y="0" width="60" height="18" preserveAspectRatio="none" result="map" />
          <feDisplacementMap in="SourceGraphic" in2="map" scale="22" xChannelSelector="R" yChannelSelector="G" />
        </filter>
      </svg>
      <span className="material-family-name">{tr("Cristal", "Glass")}</span>
      <div className="material-grid">
        {GLASS.map((row) =>
          choice("glass:" + row[0], row[ix], () => operate([{ op: "material", value: "glass", variant: row[0] }]),
            <span className={"material-sample glass-sample glass-" + row[0]} aria-hidden="true">
              <i />
              {mark("glass:" + row[0])}
            </span>),
        )}
      </div>
      {first && (
        <div className="material-tuning" key={live.map((piece) => piece.selector).join("|") + variant}>
          {SLIDERS.filter(([key]) => key !== "refraction" || variant === "lens").map(([key, spanish, english, max, unit]) => (
            <Range
              key={key}
              name={tr(spanish, english)}
              initial={Math.round(params[key] ?? 0)}
              max={max}
              unit={unit}
              onPreview={key === "blur" ? (n) => preview({ "backdrop-filter": `blur(${n}px) saturate(150%)` }) : undefined}
              endPreview={key === "blur" ? endPreview : undefined}
              onCommit={(n) => operate([{ op: "material", value: "glass", variant, params: { [key]: n } }], glassPieces)}
            />
          ))}
        </div>
      )}
      <span className="material-family-name">{tr("Otros", "Other")}</span>
      <div className="material-grid">
        {OTHERS.map((row) =>
          choice(row[0], row[ix], () => operate([{ op: "material", value: row[0] }]),
            <span className={"material-sample material-" + row[0]} aria-hidden="true">{mark(row[0])}</span>),
        )}
      </div>
      <TexturePicker es={es} live={live} operate={operate} Range={Range} />
      <label className="material-light">
        <input type="checkbox" checked={lit} onChange={(event) => operate([{ op: "light", value: event.target.checked ? "pointer" : "none" }])} />
        {tr("Brillo que sigue al puntero", "Light that follows the pointer")}
      </label>
    </div>
  );
}
