import React, { useEffect, useRef, useState } from "react";
import { Icon } from "../components/ui.jsx";
import { usePaletteDrag } from "./paletteDrag.js";
import { colorName } from "./projectColors.js";
import { spacingValue } from "./spacing.js";
import { autoPlacement, canContainPiece } from "./canvasPanel.js";
import StyleBrush from "./StyleBrush.jsx";
import CanvasImage from "./CanvasImage.jsx";
import { MaterialPicker } from "./MaterialPicker.jsx";
import { MotionPicker, useMotionReplay } from "./MotionPicker.jsx";
const PIECES = [
  ["button", "Botón", "Button"],
  ["button-group", "Grupo de botones", "Button group"],
  ["topbar", "Barra superior", "Top bar"],
  ["sidebar", "Barra lateral", "Sidebar"],
  ["tabs", "Pestañas", "Tabs"],
  ["card", "Tarjeta", "Card"],
  ["list", "Lista", "List"],
  ["table", "Tabla", "Table"],
  ["form", "Formulario", "Form"],
  ["field", "Campo", "Field"],
  ["image", "Imagen", "Image"],
  ["icon", "Icono", "Icon"],
  ["text", "Texto", "Text"],
  ["scroll", "Zona con scroll", "Scroll area"],
  ["modal", "Diálogo", "Dialog"],
  ["divider", "Separador", "Divider"],
];
const SHAPES = [
  ["square", "Recta", "Square"],
  ["rounded", "Redonda", "Rounded"],
  ["pill", "Píldora", "Pill"],
  ["circle", "Círculo", "Circle"],
];
const EDGES = [
  ["left", "Izquierda", "Left"],
  ["right", "Derecha", "Right"],
  ["top", "Arriba", "Top"],
  ["bottom", "Abajo", "Bottom"],
];
const SIZES = [
  ["fixed", "Fijo", "Fixed"],
  ["flexible", "Flexible", "Flexible"],
  ["fill", "Llenar", "Fill"],
  ["content", "Contenido", "Content"],
];

function Range({ name, initial, min = 0, max, step = 1, unit = "px", reading, onPreview, endPreview, onCommit }) {
  const [value, setValue] = useState(initial);
  const [editing, setEditing] = useState(false);
  const draft = useRef(null);
  const end = useRef(endPreview);
  end.current = endPreview;
  useEffect(() => () => {
    if (draft.current !== null) end.current?.(true);
  }, []);
  useEffect(() => {
    if (draft.current === null) setValue(initial);
  }, [initial]);
  const display = !editing && reading ? reading : value + unit;
  const finish = () => {
    if (draft.current === null) return;
    const final = draft.current;
    draft.current = null;
    setEditing(false);
    endPreview?.(false);
    onCommit(final);
  };
  const cancel = () => {
    if (draft.current === null) return;
    draft.current = null;
    setEditing(false);
    endPreview?.(true);
    setValue(initial);
  };
  return (
    <label className="piece-range">
      <span>{name}</span>
      <output>{display}</output>
      <input
        type="range"
        data-range-editing={editing || undefined}
        aria-label={name}
        aria-valuetext={display}
        min={Math.min(min, initial)}
        max={Math.max(max, initial)}
        step={step}
        value={value}
        onChange={(event) => {
          const n = Number(event.target.value);
          draft.current = n;
          setEditing(true);
          setValue(n);
          onPreview?.(n);
        }}
        onPointerUp={finish}
        onPointerCancel={cancel}
        onKeyDown={event => {
          if (event.key === "Escape" && draft.current !== null) {
            event.preventDefault();
            event.stopPropagation();
            cancel();
          }
        }}
        onKeyUp={finish}
        onBlur={finish}
      />
    </label>
  );
}

const SPACING_CHOICES = [
  ["all", "Todos", "All", ""],
  ["top", "Superior", "Top", "M5 5h14"],
  ["right", "Derecho", "Right", "M19 5v14"],
  ["bottom", "Inferior", "Bottom", "M5 19h14"],
  ["left", "Izquierdo", "Left", "M5 5v14"],
];

function SpacingEditor({ selection, es, apply, preview, endPreview }) {
  const [side, setSide] = useState("all");
  const ix = es ? 1 : 2;
  const sideName = SPACING_CHOICES.find(choice => choice[0] === side)[ix];
  return <div className="piece-spacing">
    <div role="group" aria-label={es ? "Lados del espaciado" : "Spacing sides"} className="spacing-sides">
      {SPACING_CHOICES.map(choice => <button key={choice[0]} type="button" className="piece-button"
        aria-pressed={side === choice[0]} aria-label={choice[ix]} title={choice[ix]} onClick={() => setSide(choice[0])}>
        {choice[0] === "all" ? choice[ix] : <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
          <rect x="5" y="5" width="14" height="14" rx="1" stroke="currentColor" opacity=".45"/>
          <path d={choice[3]} stroke="currentColor" strokeWidth="3" strokeLinecap="round"/>
        </svg>}
      </button>)}
    </div>
    {["padding", "margin"].map(kind => {
      const label = kind === "padding" ? (es ? "Relleno interior" : "Padding") : (es ? "Margen" : "Margin");
      const prop = side === "all" ? kind : kind + "-" + side;
      const {initial, mixed, text} = spacingValue(selection, kind, side);
      return <Range key={prop} name={side === "all" ? label : label + " · " + sideName} initial={initial}
        reading={mixed ? (es ? "Varios" : "Mixed") : text} min={kind === "margin" ? -96 : 0} max={96}
        endPreview={endPreview} onPreview={n => preview({[prop]: n + "px"})} onCommit={n => apply({[prop]: n + "px"})} />;
    })}
  </div>;
}

let colorContext;
function colorValue(value, fallback) {
  if (!value || !CSS.supports("color", value)) return fallback;
  if (/^#[0-9a-f]{6}$/i.test(value)) return value;
  // Rasterising one pixel converts computed oklch(), color() and rgb() to input[type=color]'s sRGB.
  const context = colorContext ??= document.createElement("canvas").getContext("2d", {willReadFrequently:true});
  if (!context) return fallback;
  context.clearRect(0, 0, 1, 1);
  context.fillStyle = value;
  context.fillRect(0, 0, 1, 1);
  const rgb = context.getImageData(0, 0, 1, 1).data;
  if (!rgb[3]) return fallback;
  return "#" + Array.from(rgb.slice(0, 3), n => n.toString(16).padStart(2, "0")).join("");
}

export function ComponentPalette({ es, blankPage, onInsert, frameRef, send, selection, multiple }) {
  const ix = es ? 1 : 2;
  const drag = usePaletteDrag(frameRef, send);
  const [preferred, setPreferred] = useState("auto");
  const container = canContainPiece(selection?.tag);
  const placement = preferred === "inside" && !container ? "after" : preferred;
  const sendRef = useRef(send);
  sendRef.current = send;
  const hint = value => sendRef.current({ type: "inspect/insertion-hint", placement: value, revision: selection?.revision });
  useEffect(() => () => sendRef.current({ type: "inspect/insertion-hint", placement: null }),
    [selection?.selector, selection?.revision]);
  return (
    <div className="piece-palette">
      {selection ? <fieldset className="palette-placement"
        onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) hint(null); }}
        onPointerLeave={event => { if (event.pointerType === "mouse") hint(null); }}>
        <legend>{multiple
          ? (es ? "Insertar respecto a la primera pieza" : "Insert relative to the first piece")
          : (es ? "Insertar respecto a la selección" : "Insert relative to selection")}</legend>
        <div>{[["auto", "Auto", "Auto"], ["before", "Antes", "Before"], ["inside", "Dentro", "Inside"], ["after", "Después", "After"]].map(row =>
          <button type="button" key={row[0]} aria-pressed={placement === row[0]} disabled={row[0] === "inside" && !container}
            title={row[0] === "auto" ? (es ? "Botones y textos dentro; barras, tarjetas y listas debajo, nunca dentro de una barra"
              : "Buttons and text inside; bars, cards and lists below, never inside a bar") : undefined}
            onFocus={() => hint(row[0] === "auto" ? null : row[0])} onPointerEnter={event => {
              if (!event.currentTarget.disabled && event.pointerType === "mouse") hint(row[0] === "auto" ? null : row[0]);
            }} onClick={() => { setPreferred(row[0]); hint(row[0] === "auto" ? null : row[0]); }}>{row[ix]}</button>)}</div>
      </fieldset> : blankPage ? <p className="canvas-empty">{es ? "Pulsa una pieza para añadirla a la página." : "Choose a piece to add it to the page."}</p> : <p className="canvas-empty">{es
        ? "Elige una pieza y pulsa su destino en el lienzo, o arrástrala hasta allí."
        : "Choose a component and click its destination on the canvas, or drag it there."}</p>}
      <p className="palette-touch-help">{es ? "En pantalla táctil, arrastra desde el tirador de puntos." : "On a touch screen, drag from the dotted grip."}</p>
      <div className="piece-grid">
        {PIECES.map((row) => (
          <button
            type="button"
            className="piece-tile"
            key={row[0]}
            onPointerDown={(event) => drag.onPointerDown(event, row[0])}
            onPointerMove={drag.onPointerMove}
            onPointerUp={drag.onPointerUp}
            onPointerCancel={drag.cancel}
            onLostPointerCapture={drag.cancel}
            onClick={(event) => { if (drag.allowClick(event)) onInsert(row[0], placement); }}
          >
            <span className={"piece-sample sample-" + row[0]} aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            {row[ix]}
            <span className="palette-touch-grip" aria-hidden="true">⠿</span>
          </button>
        ))}
      </div>
    </div>
  );
}

// Computed gradients may contain commas inside colour functions.
function editableGradient(image) {
  const prefix = "linear-gradient(";
  if (!image?.startsWith(prefix) || !image.endsWith(")")) return null;
  const args = [];
  let depth = 0, start = prefix.length;
  for (let i = start; i < image.length - 1; i++) {
    if (image[i] === "(") depth++;
    if (image[i] === ")") depth--;
    if (!depth && image[i] === ",") {
      args.push(image.slice(start, i).trim());
      start = i + 1;
    }
  }
  args.push(image.slice(start, -1).trim());
  const direction = args.length === 3 ? args.shift() : "180deg";
  const directions = { "to top": 0, "to right": 90, "to bottom": 180, "to left": 270 };
  const degrees = /^-?[\d.]+deg$/.test(direction) ? Number.parseFloat(direction) : directions[direction];
  if (!Number.isFinite(degrees) || args.length !== 2) return null;
  const stops = args.map(arg => {
    if (CSS.supports("color", arg)) return { color: arg, position: "" };
    const tokens = arg.match(/^(.*?)(\s+-?[\d.]+(?:%|px|em|rem))$/);
    return tokens && CSS.supports("color", tokens[1]) ? { color: tokens[1], position: tokens[2] } : null;
  });
  return stops.every(Boolean) ? { direction, degrees: (degrees % 360 + 360) % 360, stops } : null;
}

function GradientEditor({ es, selection, apply, preview, endPreview }) {
  const tr = (spanish, english) => es ? spanish : english;
  const css = selection[0].computed || {};
  const source = css.backgroundImage || "none";
  const revision = selection[0].revision;
  const [draft, setDraft] = useState(null);
  const localRevisions = useRef(new Set());
  useEffect(() => {
    if (!draft?.saved || (revision !== draft.saved &&
        (revision === draft.base || localRevisions.current.has(revision)))) return;
    setDraft(null);
    localRevisions.current.clear();
  }, [revision, draft]);
  const image = draft?.image ?? source;
  const same = draft || selection.every(item => (item.computed?.backgroundImage || "none") === source);
  const gradient = same && editableGradient(image);
  const commit = async styles => {
    const next = {image: styles["background-image"], base: revision};
    setDraft(next);
    const result = await apply(styles);
    if (result?.changed) localRevisions.current.add(result.revision);
    setDraft(current => current !== next ? current : result?.changed ? {...next, saved: result.revision} : null);
  };
  const property = (direction, stops) => ({
    "background-image": "linear-gradient(" + [direction, ...stops.map(stop => stop.color + stop.position)].join(", ") + ")",
  });
  if (!gradient) {
    const label = !same ? tr("Aplicar un degradado común", "Apply a shared gradient")
      : image === "none" ? tr("Añadir degradado", "Add gradient") : tr("Cambiar a degradado de dos colores", "Replace with a two-colour gradient");
    return <button type="button" className="btn btn-sm" onClick={() => commit(property("135deg", [
      { color: colorValue(css.backgroundColor, "#456784"), position: "" }, { color: "#88acce", position: "" },
    ]))}>{label}</button>;
  }
  return <fieldset className="piece-gradient">
    <legend>{tr("Degradado", "Gradient")}</legend>
    <div className="piece-gradient-preview" style={{ backgroundImage: image }} aria-hidden="true" />
    <div className="piece-gradient-stops">{gradient.stops.map((stop, index) => {
      const label = index ? tr("Final del degradado", "Gradient end") : tr("Inicio del degradado", "Gradient start");
      return <label className="piece-field" key={index}>{label}
        <input type="color" aria-label={label} value={colorValue(stop.color, "#000000")} onChange={event => {
          const stops = gradient.stops.map((current, i) => i === index ? {...current, color: event.target.value} : current);
          commit(property(gradient.direction, stops));
        }} />
      </label>;
    })}</div>
    <Range name={tr("Ángulo del degradado", "Gradient angle")} initial={Math.round(gradient.degrees)} max={360} unit="°"
      endPreview={endPreview} onPreview={n => preview(property(n + "deg", gradient.stops))}
      onCommit={n => commit(property(n + "deg", gradient.stops))} />
    <button className="btn-link" type="button" onClick={() => commit({"background-image": "none"})}>
      {tr("Quitar degradado", "Remove gradient")}
    </button>
  </fieldset>;
}

function ProjectColors({ es, selection, onApply }) {
  const [property, setProperty] = useState("background");
  const colors = Object.entries(selection[0]?.color_tokens || {})
    .filter(([name]) => selection.every(item => item.color_tokens?.[name]));
  if (!colors.length) return null;
  const names = colors.map(([name]) => colorName(name, es));
  const title = es ? "Colores del proyecto" : "Project colours";
  return (
    <fieldset className="piece-colors">
      <legend>{title}</legend>
      <div className="piece-color-targets" role="group" aria-label={es ? "Aplicar color a" : "Apply colour to"}>
        {[
          ["background", "Relleno", "Fill"],
          ["border-color", "Borde", "Border"],
          ["color", "Texto", "Text"],
        ].map(([key, spanish, english]) => (
          <button type="button" key={key} aria-pressed={property === key} onClick={() => setProperty(key)}>
            {es ? spanish : english}
          </button>
        ))}
      </div>
      <div className="piece-color-chips">
        {colors.map(([name, value], index) => {
          const caption = names[index];
          const qualifier = name.match(/\d+$/)?.[0] || colorValue(value, value);
          const label = names.indexOf(caption) === index ? caption : caption + " · " + qualifier;
          return (
            <button type="button" key={name} title={label} aria-label={label}
              aria-pressed={selection.every(item => item.color_bindings?.[property] === name)}
              style={{ "--chip-color": value }} onClick={() => onApply({ [property]: "var(" + name + ")" })} />
          );
        })}
      </div>
    </fieldset>
  );
}

export function CanvasDesigner({ active, revision, es, selection, operate, send, section, onSection, layers, frameRef, blankPage }) {
  const live = selection.filter((item) => !item.expired),
    item = live[0],
    css = item?.computed || {};
  const [edge, setEdge] = useState("top"),
    [anchorTarget, setAnchorTarget] = useState("");
  const tr = (spanish, english) => (es ? spanish : english),
    ix = es ? 1 : 2;
  const style = (styles) => operate([{ op: "style", styles }]);
  const materials = new Set(live.map(piece => piece.material || null));
  const expectReplay = useMotionReplay(live, send);
  const preview = styles => send({ type: "inspect/style-preview", styles, phase: "hold" });
  const endPreview = cancel => send({ type: "inspect/style-preview", phase: cancel ? "cancel" : "release" });
  const dims = item?.box || {};
  const pixels = (prop, fallback = 0) => Math.max(0, Math.round(parseFloat(css[prop]) || fallback));
  const open = (name) => section === name;
  const change = (name) => onSection(section === name ? "" : name);
  const insert = (component, placement) => {
    if (!item && blankPage) {
      operate([{ op: "insert", component, placement: "inside", to: '[data-vid="canvas"]' }], []);
      return;
    }
    if (!item) {
      send({ type: "inspect/place-component", component });
      return;
    }
    operate([{ op: "insert", component, ...(placement === "auto" ? autoPlacement(component, item) : { placement }) }]);
  };
  const button = (label, fn) => (
    <button key={label} type="button" className="piece-button" onClick={fn}>
      {label}
    </button>
  );
  const group = (id, title, content) => (
    <section className="piece-section">
      <button type="button" className="piece-disclosure" aria-expanded={open(id)} onClick={() => change(id)}>
        {title}
        <Icon size={15} d={open(id) ? "m6 15 6-6 6 6" : "m6 9 6 6 6-6"} />
      </button>
      {open(id) && <div className="piece-fields">{content}</div>}
    </section>
  );
  const range = (label, prop, cssKey, max, initial = pixels(cssKey)) => (
    <Range
      name={label}
      initial={initial}
      max={max}
      endPreview={endPreview} onPreview={(n) => preview({ [prop]: n + "px" })}
      onCommit={(n) => style({ [prop]: n + "px" })}
    />
  );
  const color = (label, prop, key, fallback) => (
    <label className="piece-field">
      {label}
      <input
        type="color"
        aria-label={label}
        value={colorValue(css[key], fallback)}
        onChange={(e) => style({ [prop]: e.target.value })}
      />
    </label>
  );
  return (
    <div className="canvas-designer">
      <div className="piece-heading">
        <strong>
          {item
            ? live.length > 1
              ? tr(live.length + " elementos", live.length + " elements")
              : item.label || item.text || item.tag
            : tr("Editar lienzo", "Edit canvas")}
        </strong>
        {item && (
          <span>
            {Math.round(dims.w)} × {Math.round(dims.h)}
          </span>
        )}
      </div>
      {!item && (
        <p className="canvas-empty">
          {tr(
            "Selecciona una pieza en la vista previa para editarla.",
            "Select a component in the preview to edit it.",
          )}
        </p>
      )}
      <StyleBrush {...{ active, revision, es, selection, operate, send }} />
      {item && (
        <>
          {item.vgen && (
            <p className="canvas-empty">
              {tr(
                "Este contenido se genera con los datos del proyecto. Elige su contenedor para cambiar la disposición.",
                "Project data generates this content. Select its container to change the layout.",
              )}
            </p>
          )}
          <div className="piece-navigation">
            {button(tr("Padre", "Parent"), () => send({ type: "inspect/relative", direction: "parent" }))}
            {button(tr("Hijo", "Child"), () => send({ type: "inspect/relative", direction: "child" }))}
            {button(tr("Duplicar", "Duplicate"), () => operate([{ op: "duplicate" }]))}
            {button(tr("Borrar", "Delete"), () => operate([{ op: "delete" }]))}
          </div>
          {live.length === 1 && item.tag === "img" && item.image && item.own_vsrc && !item.vgen && group(
            "image", tr("Imagen y encuadre", "Image and framing"),
            <CanvasImage key={[item.revision, item.vsrc, item.selector].join("|")} {...{ active, es, item, frameRef, send, operate }} />,
          )}
          {group(
            "surface",
            tr("Aspecto y material", "Appearance and material"),
            <>
              <div className="material-heading">
                <strong>{materials.size > 1 ? tr("Materiales distintos", "Mixed materials") : tr("Material", "Material")}</strong>
                {live.some(piece => piece.material) && <button type="button" className="btn-link"
                  onClick={() => operate([{ op: "material", value: "none" }])}>{tr("Quitar material", "Remove material")}</button>}
              </div>
              <MaterialPicker es={es} live={live} operate={operate} preview={preview} endPreview={endPreview} Range={Range} />
              <ProjectColors es={es} selection={live} onApply={style} />
              <div className="piece-options">
                {SHAPES.map((row) =>
                  button(row[ix], () => operate([{ op: "shape", value: row[0] }])),
                )}
              </div>
              {range(tr("Radio", "Radius"), "border-radius", "borderRadius", 80)}
              {color(tr("Relleno", "Fill"), "background-color", "backgroundColor", "#4b77a2")}
              <GradientEditor key={live.map(s => s.selector).join("|")} es={es} selection={live} apply={style} preview={preview} endPreview={endPreview} />
              {color(tr("Borde", "Border"), "border-color", "borderColor", "#64748b")}
              <Range
                name={tr("Grosor del borde", "Border width")}
                initial={pixels("borderWidth")}
                max={12}
                onCommit={(n) => style({ "border-width": n + "px", "border-style": "solid" })}
              />
              <Range
                name={tr("Sombra", "Shadow")}
                initial={Number((css.boxShadow || "").match(/(-?[\d.]+)px/g)?.[2]?.replace("px", "")) || 0}
                max={32}
                onCommit={(n) =>
                  style({ "box-shadow": n ? "0 " + Math.round(n / 3) + "px " + n + "px #10182442" : "none" })
                }
              />
              <Range
                name={tr("Opacidad", "Opacity")}
                initial={Math.round(Number(css.opacity ?? 1) * 100)}
                max={100}
                unit="%"
                endPreview={endPreview} onPreview={(n) => preview({ opacity: String(n / 100) })}
                onCommit={(n) => style({ opacity: String(n / 100) })}
              />
            </>,
          )}
          {group(
            "motion",
            tr("Movimiento", "Motion"),
            <MotionPicker {...{ es, live, operate, send, expectReplay, Range }} />,
          )}
          {group(
            "layout",
            tr("Tamaño y posición", "Size and position"),
            <>
              {["width", "height"].map((axis, i) => (
                <React.Fragment key={axis}>
                  <Range
                    name={i ? tr("Alto", "Height") : tr("Ancho", "Width")}
                    initial={Math.round(dims[i ? "h" : "w"] || 0)}
                    max={i ? 600 : 1000}
                    endPreview={endPreview} onPreview={(n) => preview({ [axis]: n + "px" })}
                    onCommit={(n) => operate([{ op: "resize", [axis]: n }])}
                  />
                  <div
                    className="piece-options"
                    role="group"
                    aria-label={i ? tr("Modo de alto", "Height mode") : tr("Modo de ancho", "Width mode")}
                  >
                    {SIZES.map((row) =>
                      button(row[ix], () =>
                        operate([
                          {
                            op: "resize",
                            [axis]: row[0] === "fixed" ? Math.round(dims[i ? "h" : "w"]) : row[0],
                          },
                        ]),
                      ),
                    )}
                  </div>
                </React.Fragment>
              ))}
              <label className="piece-field">
                {tr("Posición", "Position")}
                <select
                  value={css.position || "static"}
                  onChange={(e) => operate([{ op: "position", value: e.target.value, edge: "top" }])}
                >
                  {[
                    ["static", "En el flujo", "In flow"],
                    ["relative", "Relativa", "Relative"],
                    ["absolute", "Absoluta", "Absolute"],
                    ["fixed", "Fija", "Fixed"],
                    ["sticky", "Pegada", "Sticky"],
                  ].map((row) => (
                    <option key={row[0]} value={row[0]}>
                      {row[ix]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="piece-field">
                {tr("Desplazamiento", "Scrolling")}
                <select
                  value={css.overflowY || "visible"}
                  onChange={(e) => operate([{ op: "scroll", value: e.target.value }])}
                >
                  {[
                    ["visible", "Visible", "Visible"],
                    ["auto", "Automático", "Auto"],
                    ["scroll", "Siempre", "Always"],
                    ["hidden", "Oculto", "Hidden"],
                  ].map((row) => (
                    <option key={row[0]} value={row[0]}>
                      {row[ix]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="piece-field">
                {tr("Anclar al borde", "Anchor edge")}
                <select value={edge} onChange={(e) => setEdge(e.target.value)}>
                  {EDGES.map((row) => (
                    <option value={row[0]} key={row[0]}>
                      {row[ix]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="piece-field">
                {tr("Referencia", "Relative to")}
                <select value={anchorTarget} onChange={(e) => setAnchorTarget(e.target.value)}>
                  <option value="">{tr("Ventana", "Viewport")}</option>
                  {(layers?.items || [])
                    .filter((n) => n.vsrc && !n.vgen && !n.selected)
                    .map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.text || n.tag}
                      </option>
                    ))}
                </select>
              </label>
              {button(tr("Anclar", "Anchor"), () => {
                const n = layers?.items?.find((n) => String(n.id) === anchorTarget);
                if (!n && css.position === "sticky") {
                  operate([{ op: "position", value: "sticky", edge }]);
                } else {
                  operate([{ op: "anchor", edge, ...(n ? { to: { ...n, revision: layers.revision } } : {}) }]);
                }
              })}
            </>,
          )}
          {group(
            "type",
            tr("Texto y espaciado", "Type and spacing"),
            <>
              {color(tr("Color del texto", "Text color"), "color", "color", "#1b2330")}
              <label className="piece-field">
                {tr("Familia", "Font")}
                <select
                  defaultValue="inherit"
                  key={item.selector}
                  onChange={(e) => style({ "font-family": e.target.value })}
                >
                  {[
                    ["inherit", "Del proyecto", "Project"],
                    ["system-ui, sans-serif", "Sans serif", "Sans serif"],
                    ["Georgia, serif", "Serif", "Serif"],
                    ["monospace", "Monoespaciada", "Monospace"],
                  ].map((row) => (
                    <option key={row[0]} value={row[0]}>
                      {row[ix]}
                    </option>
                  ))}
                </select>
              </label>
              {range(tr("Tamaño de letra", "Font size"), "font-size", "fontSize", 80)}
              <label className="piece-field">
                {tr("Peso", "Weight")}
                <select
                  value={css.fontWeight || "400"}
                  onChange={(e) => style({ "font-weight": e.target.value })}
                >
                  {[100, 200, 300, 400, 500, 600, 700, 800, 900].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <SpacingEditor key={live.map(s => s.selector).join("|")} selection={live} es={es} apply={style} preview={preview} endPreview={endPreview} />
              {range(tr("Separación", "Gap"), "gap", "gap", 96)}
            </>,
          )}
          {live.length > 1 &&
            group(
              "align",
              tr("Alinear y distribuir", "Align and distribute"),
              <div className="piece-options">
                {[...EDGES, ["center-x", "Centro X", "Center X"], ["center-y", "Centro Y", "Center Y"]].map(
                  (row) => button(row[ix], () => operate([{ op: "align", edge: row[0] }])),
                )}
                {live.length > 2 &&
                  ["x", "y"].map((axis) =>
                    button(tr("Distribuir ", "Distribute ") + axis.toUpperCase(), () =>
                      operate([{ op: "distribute", axis }]),
                    ),
                  )}
              </div>,
            )}
        </>
      )}
      {group(
        "pieces",
        tr("Insertar componente", "Insert component"),
        <ComponentPalette
          blankPage={blankPage}
          es={es}
          selection={item}
          multiple={live.length > 1}
          onInsert={insert}
          send={send}
          frameRef={frameRef}
        />,
      )}
    </div>
  );
}
