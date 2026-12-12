"""An editable ceramic shop with local artwork and a take-away basket."""
from pathlib import Path

from .stoneware import artwork

HERE = Path(__file__).parent
ID = "oficio"

PIECES = (
    ("cal", "Taza Cal", "Gres marfil", 22, "280 ml", "Taza moteada con asa redonda y dos bandas de arcilla."),
    ("pizarra", "Cuenco Pizarra", "Gres azul", 32, "Ø 16 cm", "Cuenco azul verdoso de paredes estriadas y borde de arcilla."),
    ("arcilla", "Plato Arcilla", "Gres ocre", 38, "Ø 24 cm", "Plato de color terracota con anillos concéntricos."),
)


def _piece(key, title, finish, euros, size, alt):
    return f"""<article data-piece="{key}">
  <button type="button" class="view" aria-haspopup="dialog" aria-labelledby="{key}-action {key}-name">
    <img src="/assets/{key}.svg" alt="{alt}" width="600" height="480">
    <span id="{key}-action">Ver ficha</span>
  </button>
  <div class="caption"><h3 id="{key}-name">{title}</h3><span class="price">{euros} €</span></div>
  <p class="finish">{finish} · {size}</p>
  <button type="button" class="add" data-cart aria-labelledby="{key}-buy {key}-name">
    <span id="{key}-buy">Añadir a la cesta</span><span aria-hidden="true">+</span>
  </button>
</article>"""


def shop():
    return """<header>
  <a class="wordmark" href="#inicio"><span aria-hidden="true"></span>Oficio</a>
  <nav aria-label="Tienda"><a href="#coleccion">Colección</a><a href="#taller">El taller</a></nav>
  <button type="button" id="basket" aria-haspopup="dialog">
    <svg aria-hidden="true" width="21" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
      <path d="M4.6 7.5h14.8l1.5 14h-18zM8 10V6a4 4 0 0 1 8 0v4"/>
    </svg>
    <span id="cart" aria-live="polite">Cesta (0)</span>
  </button>
</header>
<main id="inicio">
  <section class="campaign">
    <div class="intro">
      <p class="eyebrow">Cerámica de taller</p>
      <h1>Piezas de mesa</h1>
      <p>Gres esmaltado en series cortas.</p>
      <a href="#coleccion">Ver colección <span aria-hidden="true">↓</span></a>
    </div>
    <img src="/assets/mesa.svg" width="900" height="555" alt="Bodegón con un cuenco azul, una taza de gres y un plato de arcilla.">
  </section>
  <section id="coleccion" aria-labelledby="collection">
    <div class="caption">
      <h2 id="collection">La colección</h2>
      <select aria-label="Ordenar piezas" id="order">
        <option value="studio">Destacadas</option>
        <option value="low">Menor precio</option>
        <option value="high">Mayor precio</option>
      </select>
    </div>
    <div class="pieces">
""" + "\n".join(_piece(*piece) for piece in PIECES) + """
    </div>
    <p id="warning" role="status"></p>
  </section>
  <section id="taller">
    <h2>El taller</h2>
    <div>
      <p>Levantamos cada pieza en el torno y la esmaltamos a mano. El fuego deja pequeñas variaciones de tono en cada hornada.</p>
      <details><summary>Cómo cuidar el gres</summary>
        <p>Deja enfriar la pieza antes de lavarla. Usa una esponja suave y evita los cambios bruscos de temperatura.</p>
      </details>
    </div>
  </section>
</main>
<dialog id="detail" aria-labelledby="item">
  <button type="button" class="close" aria-label="Cerrar ficha">×</button>
  <div id="photo"></div>
  <div class="info">
    <div class="caption"><h2 id="item"></h2><span class="cost"></span></div>
    <p class="finish"></p>
    <p>Pieza torneada a mano. El tono del esmalte puede variar ligeramente.</p>
    <p class="problem" role="status"></p>
    <button class="add" type="button">Añadir a la cesta</button>
  </div>
</dialog>
<dialog id="bag" aria-labelledby="bag-title">
  <div class="caption"><h2 id="bag-title">Tu cesta</h2>
    <button type="button" class="close" aria-label="Cerrar cesta">×</button>
  </div>
  <ul id="items"></ul>
  <p id="message" role="status"></p>
  <button id="recover" type="button" hidden>Deshacer retirada</button>
  <div class="caption subtotal"><strong>Total</strong><output id="total">0,00 €</output></div>
  <button type="button" class="add" id="download" disabled>Descargar resumen</button>
  <p class="note">El resumen no tramita pedidos ni pagos.</p>
  <button type="button" class="more">Seguir mirando</button>
</dialog>"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Oficio · Cerámica de taller</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/oficio.css">
<script defer src="/assets/oficio.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        "assets/oficio.css": (HERE / "oficio.css").read_text(encoding="utf-8"),
        "assets/oficio.js": (HERE / "oficio.js").read_text(encoding="utf-8"),
        **artwork(),
    }
