"""Editable analytical examples adapted from Charts.css and Tabulator."""

from .service_patterns import Pattern


CHARTS = {
    "chart-series-toggle": Pattern(
        "Gráfica con series seleccionables", "datos",
        "Página con columnas comparativas. Permite mostrar y ocultar cada serie desde su leyenda.",
        "src/charts/_column.scss", ":not(.stacked)",
        """<section class="analysis-card" data-switchable-series>
<h2>Pruebas de secado</h2><p>Minutos por acabado en cada mesa.</p>
<fieldset id="dry-series" class="chart-controls"><legend>Series de la gráfica</legend>
<label><input type="checkbox" value="matte" checked> Mate</label>
<label><input type="checkbox" value="gloss" checked> Brillo</label></fieldset>
<table id="dry-chart" data-chart="series" class="charts-css column multiple show-labels show-primary-axis">
<caption>Minutos de secado por mesa</caption>
<thead><tr><th scope="col">Mesa</th><th scope="col" data-series="matte">Mate</th><th scope="col" data-series="gloss">Brillo</th></tr></thead>
<tbody><tr><th scope="row">Norte</th><td data-series="matte" style="--size:.53">16</td><td data-series="gloss" style="--size:.73">22</td></tr>
<tr><th scope="row">Centro</th><td data-series="matte" style="--size:.6">18</td><td data-series="gloss" style="--size:.87">26</td></tr>
<tr><th scope="row">Sur</th><td data-series="matte" style="--size:.47">14</td><td data-series="gloss" style="--size:.77">23</td></tr></tbody></table>
<output id="series-count" aria-live="polite">2 series visibles</output></section>""",
        """
const controls = [...document.querySelectorAll("#dry-series input")];
const chart = document.querySelector("#dry-chart");
for (const control of controls) control.addEventListener("change", () => {
  for (const cell of chart.querySelectorAll("[data-series]")) {
    if (cell.dataset.series === control.value) cell.hidden = !control.checked;
  }
  const visible = controls.filter(input => input.checked).length;
  chart.hidden = visible === 0;
  document.querySelector("#series-count").value = visible === 1 ? "1 serie visible" : visible + " series visibles";
});
""", kind="page"),
    "chart-value-share": Pattern(
        "Gráfica de unidades y porcentajes", "datos",
        "Bloque con barras apiladas que permite alternar entre las cantidades y el porcentaje de cada grupo.",
        "src/charts/_bar.scss", ".stacked",
        """<section class="analysis-card" data-chart-value-share>
<h2>Lotes de encuadernación</h2><p>Compara los cuadernos terminados con los que están en revisión.</p>
<fieldset class="chart-controls" id="binding-mode"><legend>Medida</legend>
<label><input type="radio" name="measure" value="absolute" checked> Unidades</label>
<label><input type="radio" name="measure" value="relative"> Porcentaje</label></fieldset>
<div class="data-key"><span>Terminados</span><span>En revisión</span></div>
<table id="binding-chart" data-chart="share" class="charts-css bar stacked show-labels show-primary-axis">
<caption>Estado de los cuadernos por lote</caption>
<thead><tr><th scope="col">Lote</th><th scope="col">Terminados</th><th scope="col">En revisión</th></tr></thead>
<tbody><tr><th scope="row">Junco</th><td data-count="24" style="--size:.6">24</td><td data-count="6" style="--size:.15">6</td></tr>
<tr><th scope="row">Brezo</th><td data-count="20" style="--size:.5">20</td><td data-count="20" style="--size:.5">20</td></tr>
<tr><th scope="row">Sauce</th><td data-count="14" style="--size:.35">14</td><td data-count="6" style="--size:.15">6</td></tr></tbody></table>
<output id="measure-tip" aria-live="polite">Cantidad de cuadernos</output></section>""",
        """
const rows = [...document.querySelectorAll("#binding-chart tbody tr")];
const rowTotals = rows.map(row => [...row.cells].slice(1).reduce((sum, cell) => sum + Number(cell.dataset.count), 0));
const maxTotal = Math.max(...rowTotals);
const percent = new Intl.NumberFormat("es", {style:"percent",maximumFractionDigits:1});
for (const choice of document.querySelectorAll("#binding-mode input")) choice.addEventListener("change", () => {
  const relative = choice.value === "relative";
  for (const [index, row] of rows.entries()) {
    const denominator = (relative ? rowTotals[index] : maxTotal) || 1;
    for (const cell of [...row.cells].slice(1)) {
      const amount = Number(cell.dataset.count);
      cell.style.setProperty("--size", amount / denominator);
      cell.textContent = relative ? percent.format(amount / denominator) : amount;
    }
  }
  document.querySelector("#measure-tip").value = relative ? "Porcentaje dentro de cada lote" : "Cantidad de cuadernos";
});
"""),
}


TABULATOR = {
    "table-live-total": Pattern(
        "Tabla editable con totales", "administración",
        "Página para editar cantidades en las celdas y calcular el total de la columna sin salir de la tabla.",
        "src/js/modules/ColumnCalcs/ColumnCalcs.js", "bottomCalc",
        """<section class="analysis-card" data-table-live-total>
<h2>Recuento de vitrinas</h2><p>Ajusta las piezas preparadas para el montaje. Cada recuento admite de 0 a 99.</p>
<table class="inspection-table" id="sample-ledger">
<thead><tr><th scope="col">Vitrina</th><th scope="col">Piezas</th></tr></thead>
<tbody>
<tr id="ledge-row"><th scope="row">Borde</th><td><input id="ledge-count" type="number" aria-label="Piezas de Borde" min="0" max="99" step="1" value="8" required></td></tr>
<tr id="shell-row"><th scope="row">Concha</th><td><input id="shell-count" type="number" aria-label="Piezas de Concha" min="0" max="99" step="1" value="12" required></td></tr>
<tr id="fibre-row"><th scope="row">Fibra</th><td><input id="fibre-count" type="number" aria-label="Piezas de Fibra" min="0" max="99" step="1" value="6" required></td></tr>
</tbody><tfoot><tr><th scope="row">Total de piezas</th><td><output id="piece-total" aria-live="polite">26</output></td></tr></tfoot>
</table></section>""",
        """
const ledger = document.querySelector("#sample-ledger");
const total = document.querySelector("#piece-total");
ledger.addEventListener("input", () => {
  const quantities = [...ledger.querySelectorAll("input[type=number]")];
  const invalid = quantities.filter(input => !input.validity.valid);
  for (const input of quantities) input.setAttribute("aria-invalid", String(invalid.includes(input)));
  total.value = invalid.length ? "Revisa las cantidades." : quantities.reduce((sum, input) => sum + input.valueAsNumber, 0);
});
""", kind="page"),
    "table-collapse-groups": Pattern(
        "Tabla con grupos de filas plegables", "administración",
        "Bloque que agrupa las filas por procedencia y permite abrir y cerrar cada grupo de forma independiente.",
        "src/js/modules/GroupRows/GroupRows.js", "groupBy",
        """<section class="analysis-card" data-table-collapsible-groups>
<h2>Entradas del almacén</h2><p>Las filas se agrupan por la zona de recepción.</p>
<table class="inspection-table" id="arrival-groups">
<thead><tr><th scope="col">Referencia</th><th scope="col">Piezas</th></tr></thead>
<tbody><tr class="group-row"><th colspan="2"><button type="button" aria-controls="arrivals-east" aria-expanded="true">Zona este</button></th></tr></tbody>
<tbody id="arrivals-east"><tr><th scope="row">Fibra fina</th><td>12</td></tr><tr><th scope="row">Cartón mate</th><td>5</td></tr></tbody>
<tbody><tr class="group-row"><th colspan="2"><button type="button" aria-controls="arrivals-west" aria-expanded="true">Zona oeste</button></th></tr></tbody>
<tbody id="arrivals-west"><tr><th scope="row">Lino crudo</th><td>8</td></tr><tr><th scope="row">Papel ahumado</th><td>10</td></tr></tbody>
</table><output id="group-count" aria-live="polite">4 filas visibles</output></section>""",
        """
const arrivals = document.querySelector("#arrival-groups");
const toggleButtons = [...arrivals.querySelectorAll("[aria-controls]")];
for (const button of toggleButtons) button.addEventListener("click", () => {
  const group = document.getElementById(button.getAttribute("aria-controls"));
  group.hidden = !group.hidden;
  button.setAttribute("aria-expanded", String(!group.hidden));
  const visibleRows = toggleButtons.reduce((sum, toggle) => {
    const target = document.getElementById(toggle.getAttribute("aria-controls"));
    return target.hidden ? sum : sum + target.rows.length;
  }, 0);
  document.querySelector("#group-count").value = visibleRows + " filas visibles";
});
"""),
}


ANALYSIS_SCOPE = """
<style>
html:has(body.reference-charts-css) {background:var(--vt-bg,#e8f2f1);}
html:has(body.reference-tabulator) {background:var(--vt-bg,#ecf0f8);}
html body.reference-charts-css,html body.reference-tabulator {
  margin:0;color:var(--vt-fg,#1b3440);background:var(--vt-bg,#e8f2f1);
  font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);
}
html body.reference-tabulator {background:var(--vt-bg,#ecf0f8);}
.reference-pattern main {
  --analysis-paper:var(--vt-panel,#f6fcfb);--analysis-rule:var(--vt-line,#a6bebc);
  --analysis-soft:var(--vt-soft,#dcece9);--analysis-ink:var(--vt-primary,#176358);
  --analysis-alt:var(--vt-muted,#355a64);
}
.reference-pattern.reference-tabulator main {
  --analysis-paper:var(--vt-panel,#f9fbff);--analysis-soft:var(--vt-soft,#e3eaf5);
  --analysis-rule:var(--vt-line,#a7b3c5);--analysis-ink:var(--vt-primary,#355777);
}
.reference-pattern main :is(h1,h2) {color:inherit;font-family:var(--vt-heading,Cambria,Georgia,serif);}
.reference-pattern main h2 {margin:0 0 .5rem;font-size:clamp(1.35rem,3vw,1.8rem);}
.reference-pattern main p {margin:.25rem 0 1rem;color:inherit;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern .analysis-card {
  padding:1.25rem;border:1px solid var(--analysis-rule);background:var(--analysis-paper);
  border-radius:var(--vt-radius,12px);max-inline-size:45rem;
}
.reference-pattern .analysis-card :is(button,input[type=number]){
  min-height:44px;font:inherit;color:inherit;background:var(--analysis-paper);
  border:1px solid var(--analysis-rule);border-radius:8px;
}
.reference-pattern .analysis-card :is(button,input):focus-visible {
  outline:2px solid currentColor;outline-offset:3px;
}
.reference-pattern .analysis-card output {display:block;margin:1rem 0 0;font-weight:650;}
.reference-pattern .chart-controls {
  display:flex;flex-wrap:wrap;gap:.5rem 1rem;margin:0 0 1.25rem;padding:0;
  border:0;border-bottom:1px solid var(--analysis-rule);
}
.reference-pattern .chart-controls legend {font-weight:650;}
.reference-pattern .chart-controls label {display:flex;align-items:center;gap:.5rem;min-height:44px;}
.reference-pattern .chart-controls input {accent-color:var(--analysis-ink);margin:0;}
.reference-pattern .charts-css {
  --color:var(--analysis-ink);--primary-axis-color:var(--analysis-rule);
  --labels-size:4.5rem;--heading-size:2rem;
  inline-size:100%;margin-bottom:1rem;
}
.reference-pattern #dry-chart {--labels-size:1.75rem;}
.reference-pattern #dry-chart tbody {block-size:184px;aspect-ratio:auto;}
.reference-pattern #binding-chart {block-size:156px;}
.reference-pattern .charts-css thead {clip-path:inset(50%);pointer-events:none;}
.reference-pattern :is(#dry-chart,#binding-chart) td {
  --color:var(--analysis-ink);color:var(--vt-on-primary,#f0faf7);font-variant-numeric:tabular-nums;
  font-size:clamp(.75rem,2.4vw,.95rem);padding-inline:.25rem;
}
.reference-pattern #dry-chart td[data-series=gloss],.reference-pattern #binding-chart td:nth-of-type(2) {
  --color:var(--analysis-alt);color:var(--vt-bg,#f0faf7);
}
.reference-pattern .data-key {display:flex;flex-wrap:wrap;gap:1rem;margin:0 0 .75rem;}
.reference-pattern .data-key span {display:flex;align-items:center;gap:.5rem;}
.reference-pattern .data-key span::before {
  content:"";inline-size:1rem;block-size:.6rem;background:var(--analysis-ink);border:1px solid var(--analysis-rule);
}
.reference-pattern .data-key span+span::before {background:var(--analysis-alt);}
.reference-pattern .inspection-table {inline-size:100%;border-collapse:collapse;text-align:start;}
.reference-pattern .inspection-table :is(th,td) {
  padding:.75rem .5rem;text-align:start;border-block-end:1px solid var(--analysis-rule);
}
.reference-pattern .inspection-table thead th {font-size:.875rem;}
.reference-pattern .inspection-table th:first-child {inline-size:58%;}
.reference-pattern .inspection-table :is(tfoot,.group-row) {background:var(--analysis-soft);}
.reference-pattern .inspection-table input {
  inline-size:min(100%,6rem);padding:.5rem;font-variant-numeric:tabular-nums;
}
.reference-pattern .inspection-table input[aria-invalid=true]{border:2px solid var(--analysis-ink);}
.reference-pattern .inspection-table tfoot output {margin:0;overflow-wrap:anywhere;}
.reference-pattern .inspection-table .group-row th {padding:.25rem .5rem;}
.reference-pattern .inspection-table .group-row button {padding:.5rem .75rem;cursor:pointer;}
.reference-pattern .inspection-table .group-row button::before {content:"+ ";font-weight:700;}
.reference-pattern .inspection-table .group-row button[aria-expanded=true]::before {content:"− ";}
</style>
"""
