import React, { useEffect, useRef } from "react";
import { Icon } from "../components/ui.jsx";
import "./motion.css";

// [family, es, en, effects: [id, es, en, what it does in es, in en]].
const FAMILIES = [
  ["enter", "Al aparecer", "On entrance", [
    ["fade", "Aparecer", "Fade", "Aparece poco a poco", "Fades in"],
    ["rise", "Subir", "Rise", "Entra subiendo", "Comes up into place"],
    ["from-left", "Izquierda", "Left", "Entra desde la izquierda", "Comes in from the left"],
    ["from-right", "Derecha", "Right", "Entra desde la derecha", "Comes in from the right"],
    ["zoom", "Acercar", "Zoom", "Entra creciendo", "Grows into place"],
    ["focus", "Enfocar", "Focus", "Entra desenfocada y se aclara", "Starts blurred and comes into focus"],
    ["wipe", "Destapar", "Uncover", "Se destapa de izquierda a derecha", "Is uncovered from left to right"],
    ["cascade", "Cascada", "Cascade", "Lo de dentro entra pieza a pieza", "What is inside enters one by one"],
  ]],
  ["hover", "Al pasar el ratón", "On hover", [
    ["lift", "Levantar", "Lift", "Se levanta con sombra", "Lifts with a shadow"],
    ["tilt", "Inclinar", "Tilt", "Se inclina en 3D hacia el puntero", "Tilts in 3D towards the pointer"],
    ["shine", "Brillo", "Shine", "Un brillo la cruza", "A glint crosses it"],
    ["press", "Hundir", "Press", "Se hunde al pulsarla", "Sinks when pressed"],
    ["underline", "Subrayar", "Underline", "El subrayado crece en los enlaces", "The underline grows on links"],
  ]],
  ["loop", "Sin parar", "Continuous", [
    ["float", "Flotar", "Float", "Sube y baja despacio", "Drifts up and down"],
    ["pulse", "Latido", "Heartbeat", "Late como un corazón", "Beats like a heart"],
    ["marquee", "Marquesina", "Marquee", "Una fila de logos o un texto que pasa; se para con el ratón encima", "A row of logos or a text going by; it stops under the pointer"],
    ["drift", "Degradado", "Gradient", "El degradado del fondo se desplaza", "The background gradient slides"],
  ]],
  ["scroll", "Con el scroll", "With the scroll", [
    ["parallax", "Paralaje", "Parallax", "Va a otro ritmo que la página", "Moves at its own pace as the page scrolls"],
    ["grow", "Crecer", "Grow", "Crece y se aclara al entrar en pantalla", "Grows and brightens as it enters the screen"],
    ["progress", "Avance", "Progress", "Barra que se llena según se baja", "A bar that fills as the page scrolls"],
  ]],
];
// [setting, es, en, min, max, step] in the units of the saved value (ms, or 0-100).
const SLIDERS = {
  enter: [["duration", "Duración", "Duration", 300, 1200, 50], ["delay", "Retardo", "Delay", 0, 2000, 50],
    ["stagger", "Entre pieza y pieza", "Between pieces", 30, 400, 10], ["intensity", "Intensidad", "Intensity", 0, 100, 5]],
  hover: [["duration", "Duración", "Duration", 80, 1200, 10], ["intensity", "Intensidad", "Intensity", 0, 100, 5]],
  loop: [["duration", "Duración del ciclo", "Cycle length", 800, 60000, 200], ["intensity", "Intensidad", "Intensity", 0, 100, 5]],
  scroll: [["intensity", "Intensidad", "Intensity", 0, 100, 5]],
};
const NO_CHILDREN = new Set(["img", "video", "canvas", "svg", "iframe", "picture", "input", "select", "textarea", "hr"]);
const FAMILY_IDS = FAMILIES.map(([id]) => id);
const familyOf = (piece, family) => JSON.stringify([piece.motion?.[family] || null, piece.motion?.params?.[family] || null,
  family === "enter" && Boolean(piece.motion?.cascade)]);

/** Play the motion of the selection when it changes in the saved page: from this panel, from the conversation or with
 * undo. It waits for the preview to show the new revision, also after the frame is replaced. */
export function useMotionReplay(live, send) {
  const before = useRef(null);
  const expected = useRef(null);
  useEffect(() => {
    const prior = before.current;
    const revision = live[0]?.revision;
    if (!live.length) return;
    before.current = { revision, pieces: live };
    if (!prior || prior.revision === revision || prior.pieces.length !== live.length) return;
    const same = live.every((piece, i) => piece.selector === prior.pieces[i].selector);
    if (!same && expected.current !== live.length) return;
    expected.current = null;
    const changed = FAMILY_IDS.filter((family) => live.some((piece, i) =>
      piece.motion?.[family] && familyOf(piece, family) !== familyOf(prior.pieces[i], family)));
    if (changed.length) send({ type: "inspect/motion-play", ...(changed.length === 1 ? { family: changed[0] } : {}) });
  }, [live.map((piece) => piece.selector + piece.revision).join("|")]);
  return () => { expected.current = live.length; };
}

export function MotionPicker({ es, live, operate, send, expectReplay, Range }) {
  const tr = (spanish, english) => (es ? spanish : english);
  const ix = es ? 1 : 2;
  const moving = live.filter((piece) => piece.motion);
  const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const apply = (operation, targets) => {
    expectReplay();
    return operate([{ op: "motion", ...operation }], targets);
  };
  const boxed = live.every((piece) => !NO_CHILDREN.has(piece.tag));
  const nested = boxed && live.some((piece) => /^<[^>]*>[\s\S]*<[a-z]/i.test(piece.html || ""));
  return (
    <div className="motion-picker">
      <div className="material-heading">
        <button type="button" className="btn btn-sm" disabled={!moving.length || still}
          onClick={() => send({ type: "inspect/motion-play" })}>
          <Icon size={13} d="M7 5v14l11-7z" /> {tr("Reproducir", "Play")}
        </button>
        {moving.length > 0 && <button type="button" className="btn-link" onClick={() => apply({ value: "none" })}>
          {tr("Quitar movimiento", "Remove motion")}
        </button>}
      </div>
      {still && <p className="piece-status">{tr("Tu sistema pide menos movimiento: aquí la página se ve quieta, como la verá quien tenga ese ajuste.",
        "Your system asks for less motion, so the page stays still here, as it will for anyone with that setting.")}</p>}
      {FAMILIES.map(([family, spanish, english, effects]) => {
        const chosen = new Set(live.map((piece) => piece.motion?.[family] || null));
        const owners = live.filter((piece) => piece.motion?.[family]);
        const first = owners[0];
        const params = first?.motion.params?.[family] || {};
        return (
          <div key={family} className="motion-family" role="group" aria-label={es ? spanish : english}>
            <span className="material-family-name">{es ? spanish : english}</span>
            <div className="material-grid">
              {effects.map((row) => {
                const inTurn = row[0] === "cascade";
                const on = inTurn ? owners.some((piece) => piece.motion.cascade) : chosen.has(row[0]);
                const mark = on ? ((inTurn ? live.every((piece) => piece.motion?.cascade) : chosen.size === 1) ? true : "mixed") : false;
                const unfit = inTurn ? !nested && !on : ["shine", "underline", "marquee", "drift"].includes(row[0]) && !boxed;
                const remove = { value: "none", variant: inTurn ? "cascade" : family };
                return (
                  <button key={row[0]} type="button" className="material-choice motion-choice" aria-pressed={mark} disabled={unfit}
                    title={unfit ? tr("Elige el contenedor: este efecto necesita algo dentro", "Select the container: this effect needs something inside")
                      : row[ix + 2] + (mark === true ? tr(". Pulsa otra vez para quitarlo", ". Click again to remove it") : "")}
                    onClick={() => apply(mark === true ? remove : { value: row[0] })}>
                    <span className={"material-sample motion-sample motion-" + row[0]} aria-hidden="true">
                      <i /><i /><i />
                      {on && <span className="material-mark">{mark === true ? "✓" : "−"}</span>}
                    </span>
                    {row[ix]}
                  </button>
                );
              })}
            </div>
            {first && chosen.size === 1 && SLIDERS[family].some(([key]) => params[key] !== undefined) && (
              <div className="material-tuning" key={live.map((piece) => piece.selector).join("|") + first.motion[family]}>
                {SLIDERS[family].filter(([key]) => params[key] !== undefined).map(([key, name, label, min, max, step]) => (
                  <Range key={key} name={es ? name : label} initial={params[key]} min={min} max={max} step={step}
                    unit={key === "intensity" ? "%" : " ms"}
                    onCommit={(n) => apply({ variant: family, params: { [key]: n } }, owners)} />
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
