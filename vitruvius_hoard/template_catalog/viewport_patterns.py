"""Editable zoom and split-panel workspaces from pinned open patterns."""

from .service_patterns import Pattern


PANZOOM = {
    "workspace-plan": Pattern(
        "Plano con zoom y desplazamiento", "herramientas",
        "Página con un plano editable que se amplía y se desplaza mediante arrastre o teclas de flecha.",
        "src/panzoom.ts", "function zoomWithWheel",
        """<section id="workspace-plan" class="view-card" data-pannable-floor-plan>
<h2>Distribución del taller</h2>
<p id="plan-help">Amplía el plano y arrastra o usa las flechas para recorrerlo. Mantén Mayús al usar la rueda para cambiar el aumento.</p>
<div class="ref-actions" aria-label="Controles del plano">
<button id="plan-zoom-in" type="button" aria-controls="plan-viewport">Ampliar</button>
<button id="plan-zoom-out" type="button" aria-controls="plan-viewport">Reducir</button>
<button id="plan-reset" type="button" aria-controls="plan-viewport">Restablecer</button>
</div>
<output id="plan-scale" aria-live="polite">Aumento 100 %</output>
<div id="plan-viewport" class="plan-viewport" role="region" aria-label="Plano del taller"
tabindex="0" aria-describedby="plan-help" aria-keyshortcuts="ArrowLeft ArrowRight ArrowUp ArrowDown">
<div id="plan-surface" class="plan-surface">
<div id="plan-press" class="plan-room"><strong>Prensa</strong><span>Impresión</span></div>
<div id="plan-stock" class="plan-room"><strong>Almacén</strong><span>Papel y tintas</span></div>
<div id="plan-drying" class="plan-room"><strong>Secado</strong><span>Estante abierto</span></div>
<div id="plan-entry" class="plan-room"><strong>Entrada</strong><span>Recepción</span></div>
</div></div></section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const viewport = document.querySelector("#plan-viewport");
  const surface = document.querySelector("#plan-surface");
  const status = document.querySelector("#plan-scale");
  const camera = Panzoom(surface, {minScale:1, maxScale:3, contain:"outside", animate:false});
  document.querySelector("#plan-zoom-in").addEventListener("click", () => camera.zoomIn());
  document.querySelector("#plan-zoom-out").addEventListener("click", () => camera.zoomOut());
  document.querySelector("#plan-reset").addEventListener("click", () => camera.reset());
  viewport.addEventListener("wheel", (event) => {
    if (event.shiftKey) camera.zoomWithWheel(event);
  }, {passive:false});
  viewport.addEventListener("keydown", (event) => {
    const steps = {ArrowLeft:[-24,0], ArrowRight:[24,0], ArrowUp:[0,-24], ArrowDown:[0,24]};
    if (!Object.hasOwn(steps, event.key)) return;
    event.preventDefault();
    const [x,y] = steps[event.key];
    const scale = camera.getScale();
    camera.pan(x / scale, y / scale, {relative:true});
  });
  surface.addEventListener("panzoomchange", ({detail}) => {
    const label = "Aumento " + Math.round(detail.scale * 100) + " %";
    if (status.value !== label) status.value = label;
  });
});
""", kind="page", script_file="panzoom.min.js"),
    "synchronized-detail-zoom": Pattern(
        "Aumento sincronizado de dos vistas", "herramientas",
        "Bloque para comparar dos acabados y cambiar su aumento a la vez con el mismo control.",
        "src/panzoom.ts", "function zoom(",
        """<section id="finish-comparison-board" class="view-card compare-board" data-synchronized-detail-zoom>
<h2>Comparar dos acabados</h2><p>Ajusta el aumento para comparar el tamaño de las tramas.</p>
<label for="finish-zoom">Aumento de las dos muestras</label>
<input id="finish-zoom" type="range" min="100" max="200" step="25" value="100" aria-controls="finish-relief finish-grid">
<output id="finish-zoom-output" for="finish-zoom" aria-live="polite">100 %</output>
<div class="compare-grid">
<figure id="finish-relief-card"><div class="detail-window"><div id="finish-relief" class="detail-sample detail-relief"></div></div>
<figcaption>Rayado en diagonal</figcaption></figure>
<figure id="finish-grid-card"><div class="detail-window"><div id="finish-grid" class="detail-sample detail-grid"></div></div>
<figcaption>Cuadrícula tejida</figcaption></figure>
</div></section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const control = document.querySelector("#finish-zoom");
  const output = document.querySelector("#finish-zoom-output");
  const views = ["#finish-relief", "#finish-grid"].map((selector) => Panzoom(
    document.querySelector(selector), {minScale:1, maxScale:2, noBind:true, animate:false, touchAction:"auto"}
  ));
  control.addEventListener("input", () => {
    for (const view of views) view.zoom(control.valueAsNumber / 100);
    output.value = control.value + " %";
  });
});
""", script_file="panzoom.min.js"),
}


SPLIT_WORKSPACE = """
document.addEventListener("DOMContentLoaded", () => {
  const layout = document.querySelector("[data-split-axis]");
  const panes = [...layout.querySelectorAll(".viewport-pane")];
  const handles = [...layout.querySelectorAll("[role=separator]")];
  const direction = layout.dataset.splitAxis;
  const vertical = direction === "vertical";
  const minimum = layout.dataset.splitMinimum.split(" ").map(Number);
  const initial = layout.dataset.splitSizes.split(" ").map(Number);
  const gutterSize = 24;
  const status = document.getElementById(layout.dataset.splitStatus);
  const split = Split(panes, {
    direction, sizes:initial, minSize:minimum, gutterSize, snapOffset:0,
    gutter: (index) => handles[index - 1], onDrag:update, onDragEnd:update
  });

  function bounds(index, sizes) {
    const span = vertical ? layout.clientHeight : layout.clientWidth;
    function floor(position) {
      const edge = position === 0 || position === panes.length - 1;
      const gutter = edge ? gutterSize / 2 : gutterSize;
      return 100 * (minimum[position] + gutter) / span;
    }
    const lower = Math.min(sizes[index], floor(index));
    const sum = sizes[index] + sizes[index + 1];
    const upper = Math.max(sizes[index], sum - floor(index + 1));
    return {lower, upper, sum};
  }

  function update(sizes = split.getSizes()) {
    handles.forEach((handle, index) => {
      const current = Math.round(sizes[index]);
      const {lower, upper} = bounds(index, sizes);
      handle.setAttribute("aria-valuemin", String(Math.round(lower)));
      handle.setAttribute("aria-valuemax", String(Math.round(upper)));
      handle.setAttribute("aria-valuenow", String(current));
      handle.setAttribute("aria-valuetext", current + " % para " + panes[index].dataset.paneLabel);
    });
    const text = sizes.map((size) => Math.round(size) + " %").join(" · ");
    if (status.value !== text) status.value = text;
  }

  handles.forEach((handle, index) => {
    handle.addEventListener("keydown", (event) => {
      const previous = vertical ? "ArrowUp" : "ArrowLeft";
      const next = vertical ? "ArrowDown" : "ArrowRight";
      if (![previous, next, "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const sizes = split.getSizes();
      const {lower, upper, sum} = bounds(index, sizes);
      const positions = {[previous]:sizes[index]-5, [next]:sizes[index]+5, Home:lower, End:upper};
      const value = Math.max(lower, Math.min(upper, positions[event.key]));
      sizes[index] = value;
      sizes[index + 1] = sum - value;
      split.setSizes(sizes);
      update();
    });
  });
  new ResizeObserver(() => update()).observe(layout);
  update();
});
"""


SPLIT = {
    "three-pane-workspace": Pattern(
        "Tres paneles con separadores ajustables", "herramientas",
        "Página con tres paneles cuyo ancho se reparte mediante dos separadores arrastrables con flechas.",
        "packages/splitjs/README.md", "instance.setSizes([",
        """<section id="receiving-workspace" class="view-card" data-three-pane-dividers>
<h2>Recepción de lotes</h2><p>Arrastra los separadores o usa las flechas para repartir el ancho de los tres paneles.</p>
<div id="receiving-panes" class="viewport-split" data-split-axis="horizontal" data-split-minimum="64 72 64"
data-split-sizes="33 34 33" data-split-status="receiving-ratio">
<section id="receiving-in" class="viewport-pane" data-pane-label="Entrada"><h3>Entrada</h3><span class="pane-id">Lote B-14</span><p>9 piezas</p></section>
<div id="receiving-first-handle" class="pane-handle" tabindex="0" role="separator" aria-orientation="vertical"
aria-label="Ancho de Entrada" aria-controls="receiving-in receiving-check" aria-valuenow="33" aria-keyshortcuts="ArrowLeft ArrowRight Home End"></div>
<section id="receiving-check" class="viewport-pane" data-pane-label="Revisión"><h3>Revisión</h3><span class="pane-id">Lote C-02</span><p>4 piezas</p></section>
<div id="receiving-second-handle" class="pane-handle" tabindex="0" role="separator" aria-orientation="vertical"
aria-label="Ancho de Revisión" aria-controls="receiving-check receiving-out" aria-valuenow="34" aria-keyshortcuts="ArrowLeft ArrowRight Home End"></div>
<section id="receiving-out" class="viewport-pane" data-pane-label="Salida"><h3>Salida</h3><span class="pane-id">Lote C-01</span><p>6 piezas</p></section>
</div><output id="receiving-ratio" aria-live="polite">33 % · 34 % · 33 %</output></section>""",
        SPLIT_WORKSPACE, kind="page", script_file="split.min.js"),
    "stacked-note-panes": Pattern(
        "Paneles apilados con altura ajustable", "herramientas",
        "Bloque de edición y vista previa con un separador que cambia la altura de los dos paneles.",
        "packages/splitjs/README.md", "direction: 'vertical'",
        """<section id="note-workspace" class="view-card note-board" data-stacked-height-divider>
<h2>Probar una nota de sala</h2><p>Arrastra el separador o usa las flechas arriba y abajo para ajustar la altura.</p>
<div id="note-panes" class="viewport-split" data-split-axis="vertical" data-split-minimum="92 70"
data-split-sizes="55 45" data-split-status="note-ratio">
<section id="note-edit-pane" class="viewport-pane" data-pane-label="Edición">
<label for="note-text">Texto de la nota</label><textarea id="note-text" rows="2" maxlength="160">La sala abre a las diez.</textarea></section>
<div id="note-divider" class="pane-handle" tabindex="0" role="separator" aria-orientation="horizontal"
aria-label="Altura de Edición" aria-controls="note-edit-pane note-preview-pane" aria-valuenow="55"
aria-keyshortcuts="ArrowUp ArrowDown Home End"></div>
<section id="note-preview-pane" class="viewport-pane" data-pane-label="Vista previa"><h3>Vista previa</h3><p id="note-preview">La sala abre a las diez.</p></section>
</div><output id="note-ratio" aria-live="polite">55 % · 45 %</output></section>""",
        SPLIT_WORKSPACE + """
document.addEventListener("DOMContentLoaded", () => {
  const field = document.querySelector("#note-text");
  const preview = document.querySelector("#note-preview");
  field.addEventListener("input", () => {
    preview.textContent = field.value.trim() || "Escribe el texto de la nota.";
  });
});
""", script_file="split.min.js"),
}


VIEWPORT_STYLES = """
html:has(body:is(.reference-panzoom,.reference-split-js)){background:var(--vt-bg,#eef3f6);}
body:is(.reference-panzoom,.reference-split-js){background:var(--vt-bg,#eef3f6);color:var(--vt-fg,#172f3a);
font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);}
:is(.reference-panzoom,.reference-split-js) :is(h1,h2,h3){font-family:var(--vt-heading,Cambria,serif);color:inherit;}
:is(.reference-panzoom,.reference-split-js) h1{max-width:24ch;margin-bottom:1.5rem;}
.view-card{padding:clamp(1rem,3vw,2rem);background:var(--vt-panel,#f9fbfc);border:1px solid var(--vt-line,#a6bbc3);
border-radius:var(--vt-radius,12px);}
.view-card :is(h2,h3,p){margin:0 0 .75rem;}
.view-card :is(input,textarea,button){font:inherit;}
.view-card :is(button,input,textarea,[tabindex]):focus-visible{outline:2px solid var(--vt-primary,#245e67);outline-offset:3px;}
.view-card button{padding:.5rem 1rem;border:1px solid var(--vt-primary,#245e67);border-radius:var(--vt-radius,6px);
background:transparent;color:inherit;cursor:pointer;}
.view-card button:first-child{background:var(--vt-primary,#245e67);color:var(--vt-on-primary,#f0faf8);}
.view-card .ref-actions{gap:.75rem;}
.plan-viewport,.detail-window{overflow:hidden;background:var(--vt-bg,#eef3f6);border:1px solid var(--vt-line,#a6bbc3);
border-radius:var(--vt-radius,8px);}
.plan-viewport{height:clamp(13rem,40vw,22rem);}
.plan-surface{width:100%;height:100%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:1fr 1fr;
gap:0;padding:0;background:var(--vt-bg,#eef3f6);}
.plan-room{padding:.75rem;min-width:0;display:grid;align-content:center;overflow-wrap:anywhere;
background:var(--vt-panel,#f9fbfc);border-inline-end:1px solid var(--vt-muted,#51666b);border-block-end:1px solid var(--vt-muted,#51666b);text-align:center;}
.plan-room:nth-child(2n){border-inline-end:0;}.plan-room:nth-last-child(-n+2){border-block-end:0;}
.plan-room:nth-child(3n+1){background:var(--vt-soft,#dceae8);}
.plan-room span{font-size:.875rem;}
.compare-board{max-width:42rem;}
.compare-board input{width:100%;accent-color:var(--vt-primary,#245e67);}
.compare-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.75rem;}
.compare-grid figure{margin:0;min-width:0;}
.compare-grid figcaption{padding-top:.5rem;font-size:.875rem;}
.detail-window{height:8rem;}
.detail-sample{height:100%;background-color:var(--vt-soft,#dceae8);}
.detail-relief{background-image:repeating-linear-gradient(45deg,transparent 0 7px,var(--vt-primary,#245e67) 7px 9px);}
.detail-grid{background-image:linear-gradient(90deg,var(--vt-primary,#245e67) 1px,transparent 1px),
linear-gradient(var(--vt-primary,#245e67) 1px,transparent 1px);background-size:12px 12px;}
.viewport-split{display:flex;align-items:stretch;}
.viewport-split[data-split-axis=vertical]{height:17rem;flex-direction:column;}
.viewport-pane{min-width:0;min-height:0;overflow:auto;overflow-wrap:anywhere;padding:.75rem;
background:var(--vt-bg,#eef3f6);border:1px solid var(--vt-line,#a6bbc3);border-radius:var(--vt-radius,8px);}
.viewport-pane h3{font-size:clamp(.875rem,2vw,1.3rem);}
.viewport-pane p{margin:.5rem 0 0;}
.pane-id{font-size:.875rem;font-weight:650;}
.pane-handle{flex:none;display:grid;place-items:center;cursor:col-resize;touch-action:none;}
.pane-handle::after{content:"";height:2.5rem;width:.25rem;border-radius:.25rem;background:var(--vt-muted,#51666b);}
[data-split-axis=vertical] .pane-handle{cursor:row-resize;}
[data-split-axis=vertical] .pane-handle::after{width:2.5rem;height:.25rem;}
.note-board{max-width:38rem;}
.note-board textarea{display:block;width:100%;resize:none;margin-top:.25rem;padding:.5rem;color:inherit;
background:var(--vt-panel,#f9fbfc);border:1px solid var(--vt-muted,#51666b);border-radius:var(--vt-radius,6px);}
"""
