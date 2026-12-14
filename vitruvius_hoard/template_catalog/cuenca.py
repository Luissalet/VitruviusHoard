"""An editable reservoir dashboard. The source table owns each measurement."""
from pathlib import Path

HERE = Path(__file__).parent
ID = "cuenca"
MONTHS = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio")
# Capacity (hm³), local reading time, monthly levels (%) and rainfall (mm).
STATIONS = (
    ("Arroyo Blanco", 250, "06:00", (48, 62, 70, 59, 66, 72), (24, 32, 54, 18, 31, 26)),
    ("Puerto Chico", 218, "06:15", (41, 54, 69, 49, 55, 64), (20, 35, 44, 21, 33, 24)),
    ("Las Jaras", 156, "06:30", (58, 68, 87, 67, 82, 78), (26, 34, 52, 16, 29, 33)),
    ("Sierra Clara", 246, "06:45", (34, 48, 61, 43, 52, 56), (19, 38, 48, 12, 31, 23)),
    ("Valdeolmo", 200, "07:00", (56, 71, 84, 66, 74, 81), (34, 36, 57, 16, 38, 31)),
    ("La Umbría", 161, "07:15", (46, 60, 75, 58, 69, 63), (24, 36, 49, 19, 29, 24)),
)


def station(row):
    name, capacity, time, levels, rain = row
    cells = "".join(f'<td data-rain="{mm}"><span>{level} %</span></td>' for level, mm in zip(levels, rain))
    return (f'<tr><th scope="row"><button type="button" class="site" aria-pressed="false">{name}</button></th>'
            f'<td class="capacity">{capacity}</td>{cells}<td class="reading">{time}</td></tr>')


def dashboard():
    columns = "".join(f'<th scope="col" abbr="{month}">{month[:3]}</th>' for month in MONTHS)
    rows = "\n".join(station(row) for row in STATIONS)
    return f"""
<header>
  <div class="brand"><svg width="35" height="32" viewBox="0 0 35 32" aria-hidden="true">
    <path d="M1 17 17 1l17 16-9 5-8-4-8 4Z M1 22l8 4 8-4 8 4 9-4v5l-9 5-8-4-8 4-8-5Z" fill="currentColor"/>
  </svg>Cuenca</div>
  <span class="sample">Datos de ejemplo</span>
  <button type="button" class="export" id="download"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
    <path d="M10 1v11m-5-5 5 5 5-5M2 12v5h16v-5"/></svg>Descargar CSV</button>
</header>
<main>
  <div class="title"><h1>Nivel de embalses</h1>
    <label class="picker">Estación<select id="station" aria-label="Estación"></select></label>
  </div>
  <p id="error" role="alert" hidden></p>
  <section class="overview" data-switchable-series aria-label="Estado mensual">
    <div class="readout">
      <div class="eyebrow"><span id="period"></span> · Capacidad ocupada</div>
      <div class="headline" aria-live="polite" aria-atomic="true">
        <strong id="level"></strong><span id="delta"></span>
      </div>
      <dl>
        <div><dt>Agua almacenada</dt><dd id="stored"></dd></div>
        <div><dt>Lluvia acumulada</dt><dd id="rain"></dd></div>
      </dl>
    </div>
    <figure class="model">
      <canvas id="terrain" width="1160" height="900" role="img"></canvas>
      <figcaption>Relieve ilustrativo · Sin escala</figcaption>
      <button type="button" id="rotate" aria-label="Girar relieve 90 grados" title="Girar relieve">
        <svg width="20" height="20" viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
          <path d="M18 10a7.5 7.5 0 1 0-2 6M18 4v6h-6"/></svg>
      </button>
    </figure>
    <div class="history">
      <h2>Evolución del nivel</h2>
      <div class="chart">
        <svg role="img" id="plot" viewBox="0 0 500 100" preserveAspectRatio="none">
          <defs><linearGradient id="wash" x1="0" x2="0" y1="0" y2="1">
            <stop stop-color="currentColor" stop-opacity=".24"/><stop offset="1" stop-color="currentColor" stop-opacity=".01"/>
          </linearGradient></defs>
          <path id="area" fill="url(#wash)"/>
          <path id="line" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" fill="none" vector-effect="non-scaling-stroke"/>
        </svg>
        <div id="months" role="group" aria-label="Elegir mes"></div>
      </div>
    </div>
  </section>
  <section id="stations">
    <div class="title"><h2>Estaciones</h2>
      <select id="when" aria-label="Mes de la tabla"></select>
      <button class="reset" id="reset" type="button">Ver toda la cuenca</button>
    </div>
    <p class="help">Elige una estación para ver su evolución. La capacidad se expresa en hm³.</p>
    <div class="scroll" role="region" aria-label="Niveles por estación" tabindex="0">
      <table>
        <thead><tr><th scope="col">Ubicación</th><th scope="col">hm³</th>{columns}<th scope="col">Lectura</th></tr></thead>
        <tbody>
{rows}
        </tbody>
      </table>
    </div>
    <details>
      <summary>Cómo se calculan los indicadores</summary>
      <p>El nivel de la cuenca es el volumen total dividido por la capacidad total.
      La variación en puntos porcentuales (pp) compara el nivel con el mes anterior.
      La lluvia se acumula desde enero y se promedia entre las estaciones elegidas.</p>
    </details>
  </section>
</main>"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cuenca · Nivel de embalses</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/cuenca.css">
<script defer src="/assets/basin.js"></script>
<script defer src="/assets/cuenca.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        **{f"assets/{name}": (HERE / name).read_text(encoding="utf-8")
           for name in ("cuenca.css", "basin.js", "cuenca.js")},
    }
