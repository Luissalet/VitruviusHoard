import React from "react";
import "./textures.css";

const patterns = [
  ["blueprint", "Plano", "Blueprint"],
  ["waves", "Ondas", "Waves"],
  ["contour", "Curvas de nivel", "Contours"],
  ["graphite", "Grafito", "Graphite"],
];

export function TexturePicker({ es, live, operate, Range }) {
  const tr = (spanish, english) => (es ? spanish : english);
  const applied = live.filter((item) => item.texture);
  const blocked = live.some((item) => ["img", "video", "canvas", "svg", "iframe", "picture"].includes(item.tag) ||
    (!item.texture && item.computed?.backgroundImage && item.computed.backgroundImage !== "none"));
  const values = new Set(live.map((item) => item.texture?.name));
  const first = applied[0]?.texture;
  const mixed = live.some(({ texture }) => texture?.name !== first?.name ||
    texture?.opacity !== first?.opacity || texture?.ink !== first?.ink);
  const opacity = first?.opacity || 12;
  const channels = live[0]?.computed?.backgroundColor?.match(/[\d.]+/g)?.map(Number);
  const dark = channels && channels[3] !== 0 && channels[0] * .3 + channels[1] * .6 + channels[2] * .1 < 135;
  const ink = first?.ink || (dark ? "light" : "dark");
  const apply = (value, variant = ink, amount = opacity) =>
    operate([{ op: "texture", value, variant, params: { opacity: amount } }]);
  return (
    <div className="canvas-textures" role="group" aria-label={tr("Textura del fondo", "Background texture")}>
      <div className="texture-heading">
        <span className="material-family-name">{mixed ? tr("Texturas distintas", "Mixed textures") : tr("Textura", "Texture")}</span>
        {first && <button type="button" onClick={() => operate([{ op: "texture", value: "none" }])}>
          {tr("Quitar textura", "Remove texture")}
        </button>}
      </div>
      {blocked ? <p className="piece-status">{tr("Elige una pieza con fondo liso, sin imagen ni degradado.",
        "Select a flat fill without an image or gradient.")}</p> : <>
        <div className="material-grid">
          {patterns.map(([id, spanish, english]) => (
            <button type="button" key={id} className="material-choice"
              aria-pressed={values.has(id) ? (mixed ? "mixed" : true) : false} onClick={() => apply(id)}>
              <span className={"material-sample texture-" + id} aria-hidden="true">
                {values.has(id) && <span className="material-mark">{mixed ? "−" : "✓"}</span>}
              </span>
              {tr(spanish, english)}
            </button>
          ))}
        </div>
        {first && !mixed && <div className="material-tuning">
          <Range key={live.map((s) => s.selector).join("|") + first.name} initial={opacity} min={1} max={25} unit="%"
            name={tr("Intensidad", "Intensity")} onCommit={(n) => apply(first.name, ink, n)} />
          <label className="material-light">
            <input type="checkbox" checked={ink === "light"}
              onChange={(event) => apply(first.name, event.target.checked ? "light" : "dark")} />
            {tr("Tinta clara", "Light ink")}
          </label>
        </div>}
      </>}
      {applied.some((item) => !item.texture.active) && <p className="piece-status" role="status">
        {tr("Otro estilo oculta la textura en la vista previa.", "Another style overrides the texture in the preview.")}
      </p>}
    </div>
  );
}
