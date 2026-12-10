"""Editable color controls and keyboards adapted from pinned examples."""

from .service_patterns import Pattern


PICKR = {
    "color-opacity-sample": Pattern(
        "Selector de color con opacidad", "ajustes",
        "Bloque para elegir un color y su opacidad y ver el resultado sobre dos superficies.",
        "src/js/pickr.js", "opacity",
        """<section class="work-surface" data-color-opacity>
<h2>Tinta de prueba</h2><p>Compara el mismo acabado sobre fondo claro y oscuro.</p>
<div class="paint-fields">
<label for="sample-ink">Color de tinta</label><input id="sample-ink" type="color" value="#287f81">
<label for="sample-alpha">Opacidad</label><input id="sample-alpha" type="range" min="0" max="100" step="5" value="65">
</div>
<div class="opacity-pair" id="ink-surfaces">
<div><span>Claro</span><div class="opacity-swatch" aria-hidden="true"></div></div>
<div><span>Oscuro</span><div class="opacity-swatch" aria-hidden="true"></div></div>
</div><output id="ink-settings" aria-live="polite">#287F81 · 65 %</output></section>""",
        """
const color = document.querySelector("#sample-ink");
const alpha = document.querySelector("#sample-alpha");
const surfaces = document.querySelector("#ink-surfaces");
const output = document.querySelector("#ink-settings");
function updateInk() {
  surfaces.style.setProperty("--sample-ink", color.value);
  surfaces.style.setProperty("--sample-alpha", alpha.valueAsNumber / 100);
  output.value = color.value.toUpperCase() + " · " + alpha.value + " %";
}
color.addEventListener("input", updateInk);
alpha.addEventListener("input", updateInk);
"""),
    "gradient-angle-workbench": Pattern(
        "Degradado con dos paradas y ángulo", "ajustes",
        "Página con un degradado editable, dos controles de color y un deslizador para el ángulo.",
        "README.md", "swatches",
        """<section class="work-surface" id="gradient-workbench" data-editable-gradient>
<h2>Fondo de cubierta</h2><p>Ajusta los extremos del color y la dirección de la transición.</p>
<div id="gradient-sample" class="gradient-sample" role="img" aria-label="Muestra del degradado"></div>
<div class="paint-fields gradient-fields">
<label for="gradient-start">Primer color</label><input id="gradient-start" type="color" value="#2b658d">
<label for="gradient-end">Segundo color</label><input id="gradient-end" type="color" value="#d79352">
<label for="gradient-angle">Ángulo</label><input id="gradient-angle" type="range" min="0" max="360" step="15" value="90">
</div><output id="gradient-receipt" aria-live="polite">90° · #2B658D → #D79352</output></section>""",
        """
const preview = document.querySelector("#gradient-sample");
const start = document.querySelector("#gradient-start");
const end = document.querySelector("#gradient-end");
const angle = document.querySelector("#gradient-angle");
const receipt = document.querySelector("#gradient-receipt");
function updateSample() {
  preview.style.setProperty("--sample-start", start.value);
  preview.style.setProperty("--sample-end", end.value);
  preview.style.setProperty("--sample-angle", angle.value + "deg");
  receipt.value = angle.value + "° · " + start.value.toUpperCase() + " → " + end.value.toUpperCase();
}
for (const input of [start, end, angle]) input.addEventListener("input", updateSample);
""", kind="page"),
}


def number_keys():
    return "\n".join(
        f'<button type="button" class="hg-button" id="pad-key-{digit}" data-digit="{digit}">{digit}</button>'
        for digit in "1234567890"
    )


KEYBOARD = {
    "special-character-keyboard": Pattern(
        "Teclado de caracteres especiales", "herramientas",
        "Bloque con teclas en pantalla que insertan signos, tildes y símbolos en la posición del cursor.",
        "src/lib/components/Keyboard.ts", "caretPosition",
        """<section class="work-surface" data-symbol-keyboard>
<h2>Rotular una muestra</h2><p>Inserta signos donde esté el cursor o sustituye el texto seleccionado.</p>
<label for="sample-label">Rótulo</label>
<input id="sample-label" type="text" value="Papel" maxlength="24" autocomplete="off">
<div id="label-keys" class="sample-keyboard simple-keyboard hg-theme-default" role="group" aria-label="Caracteres especiales">
<button type="button" class="hg-button" id="glyph-enye" data-glyph="ñ">ñ</button>
<button type="button" class="hg-button" id="glyph-accent" data-glyph="é">é</button>
<button type="button" class="hg-button" id="glyph-question" data-glyph="¿" aria-label="Abrir interrogación">¿</button>
<button type="button" class="hg-button" id="glyph-section" data-glyph="§" aria-label="Signo de sección">§</button>
</div><output id="label-count" for="sample-label" aria-live="polite">5 de 24 caracteres</output></section>""",
        """
const text = document.querySelector("#sample-label");
const count = document.querySelector("#label-count");
function updateCount() {
  count.value = text.value.length + " de " + text.maxLength + " caracteres";
}
document.querySelector("#label-keys").addEventListener("click", event => {
  const button = event.target.closest("[data-glyph]");
  if (!button) return;
  const {selectionStart, selectionEnd} = text;
  if (text.value.length - selectionEnd + selectionStart + button.dataset.glyph.length <= text.maxLength) {
    text.setRangeText(button.dataset.glyph, selectionStart, selectionEnd, "end");
    updateCount();
  }
  text.focus();
});
text.addEventListener("input", updateCount);
"""),
    "numeric-count-keypad": Pattern(
        "Teclado numérico con borrado", "herramientas",
        "Página con teclas numéricas, borrado del último dígito y un recuento editable por teclado.",
        "src/lib/components/Keyboard.ts", "onKeyPress",
        """<section class="work-surface number-pad" data-numeric-keypad>
<h2>Recuento de material</h2><p>Introduce hasta tres dígitos en la caja de recuento.</p>
<label for="pieces-count">Piezas</label>
<input id="pieces-count" type="text" inputmode="numeric" maxlength="3" value="24" autocomplete="off">
<div id="pieces-keys" class="sample-keyboard simple-keyboard hg-theme-default" role="group" aria-label="Teclado de recuento">
""" + number_keys() + """
<button type="button" class="hg-button" id="pad-back" aria-label="Borrar último dígito">⌫</button>
<button type="button" class="hg-button" id="pad-clear" aria-label="Borrar todo">C</button>
</div><output id="pieces-summary" for="pieces-count" aria-live="polite">24 piezas</output></section>""",
        """
const count = document.querySelector("#pieces-count");
const output = document.querySelector("#pieces-summary");
function showCount() {
  count.value = count.value.replace(/\\D/g, "").slice(0, 3);
  const number = Number(count.value);
  output.value = count.value ? number + (number === 1 ? " pieza" : " piezas") : "Introduce una cantidad.";
}
document.querySelector("#pieces-keys").addEventListener("click", event => {
  const key = event.target.closest("button");
  if (!key) return;
  if (key.id === "pad-clear") count.value = "";
  else if (key.id === "pad-back") count.value = count.value.slice(0, -1);
  else if (count.value.length < count.maxLength) count.value += key.dataset.digit;
  showCount();
});
count.addEventListener("input", showCount);
""", kind="page"),
}


INPUT_WORKBENCH_SCOPE = """
<style>
html:has(body.reference-pickr) {background:var(--vt-bg,#eef0f8);}
html:has(body.reference-simple-keyboard) {background:var(--vt-bg,#eaf3f1);}
html body.reference-pickr,html body.reference-simple-keyboard {
  margin:0;color:var(--vt-fg,#23344a);background:var(--vt-bg,#eef0f8);
  font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);
}
html body.reference-simple-keyboard {background:var(--vt-bg,#eaf3f1);}
.reference-pattern main {
  --work-surface:var(--vt-panel,#f8fbff);--work-line:var(--vt-line,#a6b6c8);
  --work-ink:var(--vt-primary,#385584);--work-soft:var(--vt-soft,#dce7f5);
}
.reference-pattern.reference-simple-keyboard main {
  --work-surface:var(--vt-panel,#f7fcfa);--work-line:var(--vt-line,#a2bdb2);
  --work-ink:var(--vt-primary,#275c4a);--work-soft:var(--vt-soft,#dceae3);
}
.reference-pattern main :is(h1,h2) {color:inherit;font-family:var(--vt-heading,Cambria,Georgia,serif);}
.reference-pattern main h2 {margin:0 0 .5rem;font-size:clamp(1.35rem,3vw,1.8rem);}
.reference-pattern main p {margin:.25rem 0 1rem;color:inherit;}
.reference-pattern .work-surface {
  inline-size:min(100%,42rem);padding:1.25rem;border:1px solid var(--work-line);
  border-radius:var(--vt-radius,10px);background:var(--work-surface);
}
.reference-pattern .work-surface :is(button,input):focus-visible {
  outline:2px solid currentColor;outline-offset:3px;
}
.reference-pattern .work-surface label {font-weight:650;}
.reference-pattern .work-surface input[type=range] {inline-size:100%;margin:0;accent-color:var(--work-ink);}
.reference-pattern .paint-fields {
  display:grid;grid-template-columns:6.25rem minmax(0,1fr);align-items:center;gap:.5rem;
}
.reference-pattern .paint-fields input[type=color] {
  inline-size:4rem;padding:.25rem;border:1px solid var(--work-line);border-radius:8px;background:var(--work-soft);
}
.reference-pattern .opacity-pair {
  display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem;margin-block:1rem;
}
.reference-pattern .opacity-pair>div {border:1px solid var(--work-line);border-radius:8px;overflow:hidden;}
.reference-pattern .opacity-pair span {display:block;padding:.25rem .5rem;}
.reference-pattern .opacity-swatch {block-size:5rem;background-color:#edf5f2;position:relative;}
.reference-pattern .opacity-pair>div+div .opacity-swatch {background-color:#223845;}
.reference-pattern .opacity-swatch::before {
  content:"";position:absolute;inset:0;background:var(--sample-ink,#287f81);opacity:var(--sample-alpha,.65);
}
.reference-pattern .gradient-sample {
  block-size:clamp(7rem,22vw,14rem);margin-block:1rem;border:1px solid var(--work-line);
  border-radius:var(--vt-radius,8px);background-color:var(--work-soft);
  background-image:linear-gradient(var(--sample-angle,90deg),var(--sample-start,#2b658d),var(--sample-end,#d79352));
}
.reference-pattern .work-surface input[type=text] {
  display:block;inline-size:100%;border:1px solid var(--work-line);border-radius:8px;
  padding:.5rem .75rem;margin:.5rem 0 1rem;color:inherit;background:var(--work-surface);font:inherit;
}
.reference-pattern .sample-keyboard {
  display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.5rem;
  padding:.75rem;border-radius:var(--vt-radius,8px);background:var(--work-soft);
}
.reference-pattern .number-pad .sample-keyboard {grid-template-columns:repeat(3,minmax(0,1fr));max-inline-size:26rem;}
.reference-pattern .sample-keyboard button {
  min-height:44px;padding:.25rem;border:1px solid var(--work-line);border-radius:8px;
  color:inherit;background:var(--work-surface);font:inherit;box-shadow:none;cursor:pointer;
}
</style>
"""
