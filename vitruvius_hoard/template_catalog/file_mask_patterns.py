"""Editable file and input-mask patterns adapted from pinned examples."""

from .service_patterns import Pattern


FILEPOND = {
    "local-file-queue": Pattern(
        "Cola local de archivos", "herramientas",
        "Página para arrastrar o elegir archivos, revisar una cola de tres posiciones y retirar cualquiera.",
        "src/js/app/options.js", "maxFiles:",
        """<section id="file-queue" class="input-board" data-local-file-queue>
<header><h2>Preparar los anexos</h2><p>Elige hasta tres archivos para revisar el lote en esta página.</p></header>
<div id="file-drop" class="filepond--root input-entry">
<label for="queue-files">Arrastra aquí los archivos o elígelos</label>
<input id="queue-files" type="file" multiple aria-describedby="queue-help">
<p id="queue-help">La lista se prepara en el navegador.</p>
</div>
<ol id="file-slots" class="upload-slots" aria-label="Archivos seleccionados">
<li id="file-slot-one"><span data-file-caption>Sin archivo</span><button id="remove-file-one" type="button" disabled>Retirar 1</button></li>
<li id="file-slot-two"><span data-file-caption>Sin archivo</span><button id="remove-file-two" type="button" disabled>Retirar 2</button></li>
<li id="file-slot-three"><span data-file-caption>Sin archivo</span><button id="remove-file-three" type="button" disabled>Retirar 3</button></li></ol>
<output id="queue-status" aria-live="polite">0 de 3 posiciones ocupadas</output>
</section>""",
        """
const input = document.querySelector("#queue-files");
const drop = document.querySelector("#file-drop");
const positions = [...document.querySelectorAll("#file-slots li")];
const status = document.querySelector("#queue-status");
const files = positions.map(() => null);
const sizes = new Intl.NumberFormat("es-ES");
function draw() {
  positions.forEach((position, index) => {
    const file = files[index];
    position.querySelector("[data-file-caption]").textContent = file
      ? file.name + " · " + sizes.format(file.size) + " bytes"
      : "Sin archivo";
    position.querySelector("button").disabled = !file;
  });
}
function receive(selected) {
  let skipped = 0;
  for (const file of selected) {
    const index = files.indexOf(null);
    if (index < 0) skipped++;
    else files[index] = file;
  }
  draw();
  const taken = files.filter(Boolean).length;
  status.value = taken + " de " + files.length + " posiciones ocupadas"
    + (skipped ? ". Quedaron fuera " + skipped + " por falta de espacio." : "");
}
positions.forEach((position, index) => {
  position.querySelector("button").addEventListener("click", () => {
    files[index] = null;
    receive([]);
    input.focus();
  });
});
input.addEventListener("change", () => {
  receive(input.files);
  input.value = "";
});
drop.addEventListener("dragover", (event) => {
  event.preventDefault();
  drop.setAttribute("data-drag-active", "");
});
drop.addEventListener("dragleave", (event) => {
  if (!drop.contains(event.relatedTarget)) drop.removeAttribute("data-drag-active");
});
drop.addEventListener("drop", (event) => {
  event.preventDefault();
  drop.removeAttribute("data-drag-active");
  receive(event.dataTransfer.files);
});
""", kind="page"),
    "file-type-size-validation": Pattern(
        "Validación de archivos por tipo y tamaño", "formulario",
        "Bloque para comprobar que un archivo CSV o TSV pesa hasta 2 MiB antes de usarlo.",
        "src/js/app/options.js", "beforeAddFile:",
        """<section id="file-check" class="input-board input-compact" data-file-type-size-validation>
<h2>Revisar el archivo de medidas</h2>
<p id="file-check-help">Selecciona un archivo CSV o TSV de hasta 2 MiB.</p>
<div class="filepond--root input-entry">
<label for="file-check-input">Archivo de medidas</label>
<input id="file-check-input" type="file" accept=".csv,.tsv" aria-describedby="file-check-help file-check-status">
</div>
<output id="file-check-status" aria-live="polite">Ningún archivo seleccionado.</output>
</section>""",
        r"""
const input = document.querySelector("#file-check-input");
const status = document.querySelector("#file-check-status");
input.addEventListener("change", () => {
  const file = input.files[0];
  const typeOk = file && /\.(csv|tsv)$/i.test(file.name);
  const sizeOk = file && file.size <= 2 * 1024 * 1024;
  input.setAttribute("aria-invalid", String(Boolean(file) && (!typeOk || !sizeOk)));
  if (!file) status.value = "Ningún archivo seleccionado.";
  else if (!typeOk) status.value = "El archivo debe tener extensión CSV o TSV.";
  else if (!sizeOk) status.value = "El archivo supera el límite de 2 MiB.";
  else status.value = file.name + " cumple el tipo y el límite de tamaño.";
});
"""),
}


IMASK = {
    "masked-inventory-code": Pattern(
        "Código de inventario con máscara", "formulario",
        "Bloque que separa dos letras y cuatro cifras con un guion al escribir un código de inventario.",
        "packages/imask/src/masked/pattern.ts", "class MaskedPattern",
        """<section id="masked-code-panel" class="input-board input-compact" data-masked-inventory-code>
<h2>Localizar una muestra</h2><p id="inventory-code-help">Introduce dos letras y cuatro cifras. Por ejemplo, AR-0426.</p>
<form id="inventory-code-form">
<label for="inventory-code">Código de inventario</label>
<input id="inventory-code" type="text" placeholder="AR-0426" autocomplete="off" spellcheck="false"
required pattern="[A-Z]{2}-[0-9]{4}" aria-describedby="inventory-code-help">
<button id="inventory-code-apply" type="submit">Comprobar código</button>
<output id="inventory-code-status" aria-live="polite">El código se comprueba al enviarlo.</output>
</form></section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const field = document.querySelector("#inventory-code");
  const form = document.querySelector("#inventory-code-form");
  const status = document.querySelector("#inventory-code-status");
  const code = IMask(field, {
    mask: "AA-0000",
    definitions: {A: /[A-Z]/},
    prepare: (value) => value.toUpperCase(),
    skipInvalid: true
  });
  code.on("accept", () => { status.value = "El código se comprueba al enviarlo."; });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    status.value = "Código con formato correcto: " + code.value;
  });
});
""", script_file="imask.min.js"),
    "decimal-room-measurements": Pattern(
        "Medidas con máscara decimal", "herramientas",
        "Página que acepta punto o coma en dos medidas y calcula la superficie con hasta dos decimales.",
        "packages/imask/src/masked/number.ts", "mapToRadix",
        """<section id="room-measure-board" class="input-board" data-decimal-measurement-mask>
<header><h2>Superficie de una sala</h2><p id="measure-help">Introduce el largo y el ancho en metros. Puedes usar una coma o un punto.</p></header>
<div class="measure-layout">
<div id="measure-fields" class="input-entry">
<label for="room-length">Largo en metros</label>
<input id="room-length" inputmode="decimal" type="text" value="4,50" aria-describedby="measure-help">
<label for="room-width">Ancho en metros</label>
<input id="room-width" inputmode="decimal" type="text" value="3,20" aria-describedby="measure-help">
</div>
<aside id="room-area-panel" class="room-area" aria-labelledby="room-area-label">
<h3 id="room-area-label">Superficie</h3><output id="room-area" aria-live="polite">14,40 m²</output>
<p>Se actualiza al cambiar una medida.</p></aside>
</div></section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const config = {mask: Number, scale: 2, radix: ",", mapToRadix: ["."],
                  min: 0, max: 999, normalizeZeros: true, padFractionalZeros: true};
  const lengthMask = IMask(document.querySelector("#room-length"), config);
  const widthMask = IMask(document.querySelector("#room-width"), config);
  const area = document.querySelector("#room-area");
  const format = new Intl.NumberFormat("es-ES", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  function calculate() {
    area.value = lengthMask.typedValue > 0 && widthMask.typedValue > 0
      ? format.format(lengthMask.typedValue * widthMask.typedValue) + " m²"
      : "Introduce dos medidas mayores que cero.";
  }
  for (const measure of [lengthMask, widthMask]) measure.on("accept", calculate);
  calculate();
});
""", kind="page", script_file="imask.min.js"),
}


INPUT_STYLES = """
html:has(body:is(.reference-filepond,.reference-imask)){background:var(--vt-bg,#eef3f6);}
body:is(.reference-filepond,.reference-imask){background:var(--vt-bg,#eef3f6);color:var(--vt-fg,#1b3337);
font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);}
:is(.reference-filepond,.reference-imask) :is(h1,h2,h3){font-family:var(--vt-heading,Cambria,serif);color:inherit;}
:is(.reference-filepond,.reference-imask) h1{max-width:24ch;margin-bottom:1.5rem;}
.input-board{padding:clamp(1rem,4vw,2rem);background:var(--vt-panel,#f9fbfc);border:1px solid var(--vt-line,#bac9ce);
border-radius:var(--vt-radius,12px);}
.input-compact{max-width:36rem;}
.input-board h2,.input-board h3{margin:0 0 .5rem;}
.input-board p{margin:0 0 1rem;}
.input-board :is(input,button){font:inherit;}
.input-board button,.input-board input::file-selector-button{border:1px solid var(--vt-primary,#326058);
background:var(--vt-primary,#326058);color:var(--vt-on-primary,#f0faf8);
border-radius:var(--vt-radius,8px);padding:.5rem 1rem;cursor:pointer;}
.input-board button:disabled{opacity:.55;cursor:default;}
.input-board :is(button,input):focus-visible{outline:2px solid var(--vt-primary,#326058);outline-offset:3px;}
.input-board input[type=file]{width:100%;margin-top:.5rem;}
.input-board input::file-selector-button{min-height:44px;margin-inline-end:.5rem;}
.input-board input[type=text]{display:block;width:100%;margin:.5rem 0 1rem;padding:.5rem .75rem;color:inherit;
background:var(--vt-bg,#eef3f6);border:1px solid var(--vt-muted,#51666b);border-radius:var(--vt-radius,8px);}
.input-entry,.room-area{min-inline-size:0;padding:1rem;background:var(--vt-soft,#dcebe7);border-radius:var(--vt-radius,8px);}
.reference-filepond .filepond--root{margin:0;font:inherit;contain:layout style;}
.input-entry p,.room-area p{margin:.5rem 0 0;}
#file-drop{outline:1px dashed var(--vt-muted,#51666b);outline-offset:-1px;}
#file-drop[data-drag-active]{outline:3px solid var(--vt-primary,#326058);}
.upload-slots{display:grid;gap:.5rem;list-style-position:inside;margin:1rem 0;padding:0;}
.upload-slots button{background:transparent;color:inherit;border-color:var(--vt-line,#bac9ce);}
.upload-slots li{display:grid;grid-template-columns:minmax(0,1fr) max-content;gap:.75rem;align-items:center;
padding:.5rem;overflow-wrap:anywhere;border-bottom:1px solid var(--vt-line,#bac9ce);}
.measure-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1rem;align-items:start;}
.room-area output{font-size:clamp(1.25rem,3vw,2.25rem);font-weight:700;font-variant-numeric:tabular-nums;}
@media(max-width:36rem){.measure-layout{grid-template-columns:1fr;}}
"""
