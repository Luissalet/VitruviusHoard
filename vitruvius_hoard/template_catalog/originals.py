"""Original Spanish-language layouts for the editable canvas."""

from . import festival
from .content_signals import describe_markup
from .markup import annotate

ORIGINALS = {}


def add(id, name, category, kind, tone, density, mode, preset, description, tags, html, css=""):
    body = annotate(html.strip())
    features, headings = describe_markup({"pages/index.html": body})
    record = dict(id=id, name=name, category=category, kind=kind, tone=tone, density=density, mode=mode,
                  preset=preset, description=description, tags=tags.split(", "), origin="original",
                  features=features, headings=headings,
                  provenance={"origin": "Catálogo original", "author": "Vitruvius", "license": "MIT",
                              "license_status": "verified", "url": None, "version": "1"})
    ORIGINALS[id] = record, body, css.strip()


add(festival.ID, "Fase", "festival de música", "application", "gráfico", "media", "dark", "workshop",
    "Cartel de festival con programación por día, conciertos favoritos, avisos de solapes y descarga de la ruta.",
    "festival, música, music, conciertos, concerts, cartel, horario, lineup, favoritos, programa, agenda, schedule, eventos",
    festival.programme())

add("cuenca", "Cuenca", "panel de datos", "application", "técnico", "compacta", "light", "harbor",
    "Indicadores ambientales, series mensuales y estaciones de medida.",
    "dashboard, analytics, datos, gráficas, indicadores, panel, medio ambiente", """
<main><h1>Nivel de embalses</h1><p>Seguimiento de seis puntos de la cuenca sur.</p>
<section class="metrics" aria-label="Indicadores"><p>Capacidad media<strong>68,4 %</strong></p><p>Reservas<strong>842 hm³</strong></p><p>Precipitación<strong>186 mm</strong></p></section>
<section class="panel"><h2>Volumen acumulado</h2><div class="bars" aria-label="Volumen mensual de enero a junio: 52, 65, 77, 59, 72 y 83 por ciento" role="img"><i style="--level:52%">Ene</i><i style="--level:65%">Feb</i><i style="--level:77%">Mar</i><i style="--level:59%">Abr</i><i style="--level:72%">May</i><i style="--level:83%">Jun</i></div></section>
<section id="stations"><h2>Estaciones</h2><table><thead><tr><th>Ubicación</th><th>Nivel</th><th>Lectura</th></tr></thead><tbody><tr><td>Arroyo Blanco</td><td>72 %</td><td>06:00</td></tr><tr><td>Puerto Chico</td><td>64 %</td><td>06:15</td></tr></tbody></table></section></main>
""")

add("margen", "Margen", "banca y finanzas", "application", "sobrio", "compacta", "light", "ledger-ink",
    "Cuenta bancaria ficticia con saldo, presupuesto y extracto filtrable.",
    "banca, bank, finanzas, finance, presupuesto, ahorro, cuenta, transferencias, gastos", """
<main><h1>Tu cuenta</h1><div class="split"><section class="balance"><p>Saldo disponible</p><strong>4.285,90 €</strong><p>Cuenta diaria · 0361</p></section><section class="panel"><h2>Presupuesto de junio</h2><p>670 € de 1.200 €</p><progress value="670" max="1200" aria-label="Presupuesto utilizado"></progress><p>530 € disponibles hasta fin de mes.</p></section></div>
<section><div class="spread"><h2>Últimos movimientos</h2><label>Buscar <input data-filter="transactions" type="search" placeholder="Concepto o fecha"></label></div>
<table id="transactions"><thead><tr><th>Concepto</th><th>Fecha</th><th>Importe</th></tr></thead><tbody><tr><td>Tren regional</td><td>18 jun</td><td>−28,60 €</td></tr><tr><td>Cuota del taller</td><td>16 jun</td><td>−45,00 €</td></tr><tr><td>Abono de julio</td><td>15 jun</td><td>+980,00 €</td></tr></tbody></table></section></main>
""", ".balance{padding:2rem;background:var(--vt-primary);color:var(--vt-on-primary);border-radius:var(--vt-radius)}.balance strong{font:650 clamp(2rem,7vw,4rem)/1.2 var(--vt-heading)}")

add("oficio", "Oficio", "tienda", "application", "editorial", "media", "light", "orchard",
    "Tienda de cerámica con fichas de productos, precios y cesta de demostración.",
    "tienda, ecommerce, store, catálogo, productos, compras, cesta", """
<main><div class="spread"><div><h1>Piezas de mesa</h1><p>Gres esmaltado de producción corta.</p></div><output id="cart" aria-live="polite">Cesta (0)</output></div>
<section class="tiles" aria-label="Colección">
<article><div class="vessel cup" aria-hidden="true"></div><h2>Taza Cal</h2><p>Gres marfil · 22 €</p><button data-cart>Añadir a la cesta</button></article>
<article><div class="vessel bowl" aria-hidden="true"></div><h2>Cuenco Pizarra</h2><p>Gres azul · 32 €</p><button data-cart>Añadir a la cesta</button></article>
<article><div class="vessel plate" aria-hidden="true"></div><h2>Plato Arcilla</h2><p>Gres ocre · 38 €</p><button data-cart>Añadir a la cesta</button></article></section></main>
""", ".vessel{height:13rem;display:grid;place-items:center;background:var(--vt-soft)}.vessel::before{content:'';width:54%;height:47%;border-radius:14% 14% 46% 46%;background:linear-gradient(130deg,#fff3d4,#bc9a6b);box-shadow:10px 24px 24px #46341e50}.bowl::before{background:linear-gradient(135deg,#a1bbc1,#345862);border-radius:10% 12% 65% 65%;height:34%}.plate::before{background:radial-gradient(ellipse,#d9a176 20%,#9f5435 65%,#e0ad85 67%);border-radius:50%;height:35%}")

add("parada", "Parada", "reserva", "application", "sereno", "media", "light", "clinic-calm",
    "Reserva de estancias con fechas, tipo de habitación y confirmación de ejemplo.",
    "reserva, booking, hotel, alojamiento, fechas, cita, disponibilidad", """
<main class="split"><section><h1>Estancia en la sierra</h1><p>Cuatro habitaciones junto a los senderos del Alto del Viento.</p><div class="landscape" aria-hidden="true"></div><h2>Información de la estancia</h2><p>Entrada desde las 15:00. Desayuno servido en el comedor.</p></section>
<form class="panel stack" data-response="Solicitud de reserva preparada."><h2>Consultar fechas</h2><label>Entrada <input required type="date" name="arrival"></label><label>Salida <input required type="date" name="departure"></label><label>Habitación <select name="room"><option>Doble con terraza</option><option>Doble interior</option><option>Individual</option></select></label><button>Consultar disponibilidad</button><output aria-live="polite"></output></form></main>
""", ".landscape{height:16rem;border-radius:var(--vt-radius);background:linear-gradient(155deg,#d9e2d4 45%,#839788 45% 59%,#496b60 59% 71%,#263d37 71%)}")

add("cimbra", "Cimbra", "landing de producto", "page", "técnico", "amplia", "dark", "workshop",
    "Presentación de un sensor de taller con una pieza gráfica y especificaciones.",
    "landing, producto, product, lanzamiento, presentación, hardware", """
<main><section class="split hero"><div><h1>Sensor de vibración M4</h1><p>Mide aceleración y temperatura en bancos de ensayo y máquinas de taller.</p><a class="button" href="#specs">Ver ficha técnica</a></div><div class="device" aria-label="Ilustración frontal del sensor M4" role="img"><div><b>M4</b><span>±16 g</span></div></div></section>
<section id="specs"><h2>Especificaciones</h2><dl class="spec"><div><dt>Muestreo</dt><dd>400 Hz</dd></div><div><dt>Conexión</dt><dd>USB-C</dd></div><div><dt>Protección</dt><dd>IP54</dd></div></dl></section></main>
""", ".hero{min-height:26rem;align-items:center}.device{background:repeating-linear-gradient(90deg,transparent 0 23px,var(--vt-line) 23px 24px),repeating-linear-gradient(transparent 0 23px,var(--vt-line) 23px 24px);min-height:23rem;display:grid;place-items:center}.device div{width:53%;aspect-ratio:1;border:8px ridge #747773;border-radius:24px;padding:20px;box-shadow:16px 21px 0 #0005;background:#242a27;color:#fff;display:flex;flex-direction:column;justify-content:space-between}.device b{font:700 clamp(2.4rem,7vw,5rem)/1 var(--vt-heading)}")

add("alzado", "Alzado", "portfolio", "page", "editorial", "amplia", "light", "field-notes",
    "Portfolio de diseño espacial con una pieza principal e índice de proyectos.",
    "portfolio, obras, proyectos, diseño, arquitectura, galería", """
<main><section class="split hero"><div><h1>Espacios expositivos</h1><p>Diseño de recorridos, soportes y señalética para exposiciones temporales.</p></div><div class="drawing" role="img" aria-label="Diagrama en perspectiva de un pabellón"></div></section>
<section><h2>Obra seleccionada</h2><details open><summary>Pabellón de luz · Exposición</summary><p>Estructura modular, cuatro salas y un lucernario orientado al norte.</p></details><details><summary>Umbral · Señalética</summary><p>Mapa mural y sistema de orientación para un recinto ferial.</p></details><details><summary>Plano Sur · Montaje</summary><p>Exhibición de maquetas sobre soportes reutilizables.</p></details></section></main>
""", ".drawing{min-height:18rem;background:repeating-linear-gradient(60deg,transparent 0 25px,var(--vt-line) 25px 26px),var(--vt-soft);display:grid;place-items:center}.drawing::before{content:'';height:55%;width:58%;border:5px solid var(--vt-primary);transform:skewY(-18deg);box-shadow:16px 16px 0 var(--vt-primary)}")

add("trama-docs", "Trama", "documentación", "page", "técnico", "compacta", "light", "civic",
    "Manual de API con índice persistente, ejemplos de código y referencia de respuestas.",
    "documentación, docs, manual, api, referencia, código, guía", """
<main class="sidebar-layout"><nav class="rail" aria-label="Índice"><a href="#start">Primeros pasos</a><a href="#query">Consultar informes</a><a href="#errors">Respuestas</a></nav>
<article id="start"><h1>Informes de inventario</h1><p>Consulta las unidades y ubicaciones registradas para un artículo.</p><section id="query"><h2>Consultar informes</h2><p>Envía el identificador de artículo como parte de la ruta.</p><pre><code>GET /v1/inventory/az-124
Accept: application/json</code></pre><pre><code>{ "item": "az-124", "units": 18, "location": "Norte" }</code></pre></section><section id="errors"><h2>Respuestas</h2><dl><dt>200</dt><dd>Artículo encontrado.</dd><dt>404</dt><dd>Identificador desconocido.</dd></dl></section></article></main>
""")

add("relevo", "Relevo", "chat", "application", "cercano", "media", "light", "clinic-calm",
    "Chat de equipo con conversaciones y un compositor que añade mensajes al hilo.",
    "chat, conversación, mensajería, equipo, mensajes, inbox", """
<main class="sidebar-layout"><aside class="rail"><h2>Canales</h2><a href="#thread">Montaje</a><a href="#schedule-note">Turnos</a><a href="#delivery-note">Entregas</a></aside>
<section id="thread"><h1>Montaje</h1><div id="messages" class="thread" aria-live="polite"><p id="schedule-note"><strong>Equipo de sala</strong><br>El turno de mañana empieza a las ocho.</p><p id="delivery-note"><strong>Producción</strong><br>Las dos cajas estarán en recepción.</p><p><strong>Equipo de sala</strong><br>Dejaremos libre el acceso lateral.</p></div>
<form data-message class="spread"><label>Mensaje <input required name="message" autocomplete="off"></label><button>Enviar</button></form></section></main>
""")


add("controles", "Controles", "ajustes", "application", "sobrio", "media", "light", "civic",
    "Ajustes personales de pantalla y avisos, con guardado local.",
    "ajustes, settings, preferencias, notificaciones, cuenta, configuración", """
<main class="sidebar-layout"><nav class="rail" aria-label="Ajustes"><a href="#display">Pantalla</a><a href="#notifications">Avisos</a></nav>
<form class="stack" data-settings><h1>Preferencias</h1><fieldset id="display"><legend>Pantalla</legend><label>Tamaño de texto <select name="size"><option>Estándar</option><option>Grande</option></select></label><label class="inline"><input name="reduce" type="checkbox"> Reducir el movimiento</label></fieldset>
<fieldset id="notifications"><legend>Avisos</legend><label class="inline"><input name="summary" type="checkbox" checked> Resumen semanal</label><label class="inline"><input name="mentions" type="checkbox" checked> Menciones directas</label></fieldset><button>Guardar cambios</button><output aria-live="polite"></output></form></main>
""")

add("inscripcion", "Inscripción", "formulario largo", "page", "institucional", "media", "light", "civic",
    "Solicitud en tres secciones con campos validados y resumen de envío.",
    "formulario, form, registro, solicitud, inscripción, campos, varios pasos", """
<main class="narrow"><h1>Solicita una plaza</h1><p>Completa las tres secciones. Los campos indicados son obligatorios.</p>
<form class="stack" data-response="Solicitud de ejemplo completada."><fieldset><legend>Datos de contacto</legend><div class="split"><label>Nombre (obligatorio)<input name="first_name" autocomplete="given-name" required></label><label>Correo (obligatorio)<input name="email" type="email" autocomplete="email" required></label></div></fieldset>
<fieldset><legend>Elección del taller</legend><label>Especialidad<select name="course"><option>Encuadernación</option><option>Grabado</option><option>Serigrafía</option></select></label><label>Fecha preferida<input name="date" type="date"></label></fieldset>
<fieldset><legend>Accesibilidad y comentarios</legend><label>Información adicional<textarea name="notes" rows="4"></textarea></label><label class="inline"><input name="copy" type="checkbox"> Incluir copia en el resumen</label></fieldset><button>Preparar solicitud</button><output aria-live="polite"></output></form></main>
""")

DAYS = "".join(f'<button data-day="{day}" aria-pressed="{str(day == 10).lower()}">{day}</button>' for day in range(1, 31))
add("intervalo", "Intervalo", "calendario", "application", "sobrio", "compacta", "light", "ledger-ink",
    "Calendario mensual con días seleccionables y agenda de eventos.",
    "calendario, calendar, agenda, eventos, planificación, fecha", f"""
<main><div class="spread"><h1>Junio 2026</h1><p>Equipo de proyectos</p></div><div class="split calendar"><section aria-label="Calendario de junio" class="month"><span>Lun</span><span>Mar</span><span>Mié</span><span>Jue</span><span>Vie</span><span>Sáb</span><span>Dom</span>{DAYS}</section>
<section class="panel"><h2 id="agenda-title">10 de junio</h2><p id="agenda-detail">10:00 · Revisión de planos</p></section></div></main>
""", ".calendar{grid-template-columns:2fr 1fr}.month{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;text-align:center}.month button{padding:0;background:var(--vt-panel);color:var(--vt-fg)}.month [aria-pressed=true]{background:var(--vt-primary);color:var(--vt-on-primary)}")

add("tablones", "Tablones", "kanban", "application", "sobrio", "compacta", "light", "harbor",
    "Tablero de tareas por estado con tarjetas movibles mediante controles accesibles.",
    "kanban, board, tareas, tarjetas, flujo, gestión, proyectos", """
<main><h1>Montaje de primavera</h1><div class="tiles board">
<section class="panel" id="todo"><h2>Por hacer</h2><article><h3>Imprimir señalética</h3><p>Producción · jueves</p><button data-move="doing">Empezar</button></article><article><h3>Validar medidas</h3><p>Montaje · viernes</p><button data-move="doing">Empezar</button></article></section>
<section class="panel" id="doing"><h2>En curso</h2><article><h3>Preparar soportes</h3><p>Taller · hoy</p><button data-move="done">Completar</button></article></section><section class="panel" id="done"><h2>Hecho</h2><article><h3>Revisar el recorrido</h3><p>Diseño · ayer</p></article></section></div></main>
""", ".board article{margin-top:1rem;padding:1rem;background:var(--vt-panel);border-bottom:1px solid var(--vt-line)}.board>section{min-height:18rem;background:var(--vt-soft)}")

add("onda", "Onda", "reproductor", "application", "atmosférico", "media", "dark", "nocturne",
    "Reproductor de audio con portada geométrica, tres pistas locales y controles nativos.",
    "reproductor, player, música, audio, álbum, playlist, radio", """
<main class="split"><div class="record" aria-hidden="true"></div><section><h1>Señales del puerto</h1><p>Estudios de síntesis · Volumen 2</p><h2 id="track-title">Baliza</h2><audio controls id="audio" preload="none" aria-label="Reproductor"></audio>
<ol class="tracklist"><li><button data-track="196">Baliza</button></li><li><button data-track="246.94">Mareas</button></li><li><button data-track="329.63">Luz de paso</button></li></ol></section></main>
""", ".record{min-height:22rem;aspect-ratio:1;max-width:100%;background:repeating-radial-gradient(circle at 54% 46%,var(--vt-primary) 0 1px,transparent 1px 14px),var(--vt-soft)}.tracklist button{width:100%;text-align:left;background:transparent;color:var(--vt-fg);border-bottom:1px solid var(--vt-line)}audio{width:100%;margin-bottom:1rem}")

add("veredas", "Veredas", "mapa con lista", "application", "editorial", "media", "light", "orchard",
    "Mapa esquemático de senderos ficticios vinculado a una lista de rutas.",
    "mapa, map, lista, rutas, geografía, marcadores, direcciones", """
<main><h1>Senderos del valle</h1><div class="split"><section class="map" aria-label="Mapa esquemático"><button class="pin north" data-pin="Mirador Alto" aria-label="Mirador Alto">A</button><button class="pin east" data-pin="La Acequia" aria-label="La Acequia">B</button><button class="pin south" data-pin="Bosque del Molino" aria-label="Bosque del Molino">C</button></section>
<section><h2>Rutas</h2><output id="map-selection" aria-live="polite">Elige una ruta en el mapa o en la lista.</output><ul class="plain"><li><button data-pin="Mirador Alto">Mirador Alto · 4,2 km</button></li><li><button data-pin="La Acequia">La Acequia · 3,1 km</button></li><li><button data-pin="Bosque del Molino">Bosque del Molino · 5,0 km</button></li></ul></section></div></main>
""", ".map{min-height:24rem;position:relative;background:linear-gradient(33deg,transparent 39%,#8fb7bc 40% 43%,transparent 44%),repeating-linear-gradient(120deg,#d4dcc1 0 30px,#bdcfb2 30px 54px);border:1px solid var(--vt-line)}.pin{position:absolute;border-radius:50%;width:44px;padding:0}.north{inset:20% auto auto 34%}.east{inset:48% 20% auto auto}.south{inset:auto auto 17% 39%}")

add("perfil-nogal", "Nogal", "perfil", "page", "cercano", "amplia", "light", "orchard",
    "Perfil profesional con cabecera, biografía, experiencia y disponibilidad.",
    "perfil, profile, bio, identidad, experiencia, contacto", """
<main class="narrow"><section class="portrait"><div aria-hidden="true">LV</div><h1>Lucía Vega</h1><p>Restauración de papel y encuadernación</p></section>
<section><h2>Trayectoria</h2><dl><dt>Taller Nogal</dt><dd>Conservación de álbumes, planos y libros de pequeño formato.</dd><dt>Aula de artes gráficas</dt><dd>Docencia en reparación de lomos y guardas.</dd></dl></section>
<details><summary>Disponibilidad</summary><p>Recepción de piezas los martes y jueves, de 10 a 14 h.</p></details></main>
""", ".portrait{display:grid;justify-items:center;text-align:center;padding:3rem;background:var(--vt-soft);border-radius:var(--vt-radius)}.portrait div{display:grid;place-items:center;border-radius:50%;width:104px;aspect-ratio:1;background:var(--vt-primary);color:var(--vt-on-primary);font:2rem var(--vt-heading)}")

add("primera-sesion", "Primera sesión", "onboarding", "application", "cercano", "amplia", "light", "clinic-calm",
    "Configuración inicial en tres pasos con navegación y vista de finalización.",
    "onboarding, bienvenida, asistente, inicio, primeros pasos, wizard", """
<main class="narrow"><h1>Configura tu espacio</h1><form class="panel stack" data-wizard data-response="Espacio de ejemplo configurado."><p id="step-label" aria-live="polite">Paso 1 de 3</p><fieldset><legend>Nombre del espacio</legend><label>Nombre <input name="workspace" required value="Mi taller"></label></fieldset><fieldset hidden><legend>Preferencias</legend><label>Vista inicial <select name="view"><option>Calendario</option><option>Tablero</option></select></label></fieldset><fieldset hidden><legend>Resumen</legend><p>Puedes volver a cualquier paso antes de terminar.</p></fieldset><div class="actions"><button type="button" data-step="-1" hidden>Atrás</button><button type="button" data-step="1">Continuar</button><button type="submit" hidden>Terminar</button></div><output aria-live="polite"></output></form></main>
""")


add("registro-galeria", "Registro", "tabla de administración", "application", "técnico", "compacta", "light", "harbor",
    "Inventario de material con búsqueda y tabla ordenable.",
    "admin, administración, data table, tabla, registros, inventario, filtro", """
<main><div class="spread"><div><h1>Material en depósito</h1><p>Inventario de embalajes reutilizables.</p></div><label>Buscar material <input data-filter="inventory" type="search"></label></div>
<table id="inventory"><thead><tr><th><button data-sort="inventory">Material</button></th><th>Referencia</th><th>Unidades</th><th>Estado</th></tr></thead><tbody><tr><td>Módulo de espuma</td><td>EM-24</td><td>18</td><td>Disponible</td></tr><tr><td>Caja plegable</td><td>EM-19</td><td>26</td><td>Disponible</td></tr><tr><td>Funda textil</td><td>EM-71</td><td>8</td><td>En limpieza</td></tr><tr><td>Bastidor</td><td>EM-05</td><td>4</td><td>Reservado</td></tr></tbody></table></main>
""")

add("papel-de-campo", "Papel de Campo", "blog", "page", "editorial", "amplia", "light", "field-notes",
    "Revista de campo con artículo destacado, sumario y entradas desplegables.",
    "blog, revista, editorial, artículos, noticias, magazine", """
<main class="narrow"><article class="feature"><p><time datetime="2026-06-08">8 de junio</time> · Cuaderno de campo</p><h1>Las acequias del valle</h1><p>Un recorrido a pie documenta los trazados que todavía reparten el agua entre los huertos.</p><p>Al este del molino, la acequia pierde su muro de piedra y atraviesa el borde de un antiguo bancal. Es ahí donde los vecinos abren las compuertas al comenzar la jornada.</p></article>
<section><h2>En este número</h2><details><summary>El camino de la cal</summary><p>El trazado antiguo conserva seis hornos junto a la ladera.</p></details><details><summary>Cuaderno de botánica</summary><p>Notas de primavera sobre plantas de lindero.</p></details></section></main>
""", ".feature{border-top:5px double var(--vt-primary);padding:2rem 0}.feature>p:nth-of-type(2){font:1.55rem/1.35 var(--vt-heading)}")

add("cubierta", "Cubierta", "estudio creativo", "page", "editorial", "amplia", "dark", "nocturne",
    "Estudio editorial con muestras tipográficas y proyectos de identidad gráfica.",
    "estudio, studio, creativo, tipografía, agencia, diseño, identidad", """
<main><section class="studio"><h1>Diseño editorial</h1><p>Identidad gráfica y producción impresa para exposiciones y publicaciones.</p></section>
<section><h2>Encargos seleccionados</h2><div class="split"><article><div class="poster" aria-hidden="true">A</div><h3>Atlas de materiales</h3><p>Catálogo técnico</p></article><article><div class="poster alternate" aria-hidden="true">R</div><h3>Ritmo nocturno</h3><p>Cartelería de un ciclo sonoro</p></article></div></section></main>
""", ".studio{border-bottom:1px solid var(--vt-line);padding:3rem 0}.studio h1{font-size:clamp(3rem,10vw,8rem);letter-spacing:-.08em}.poster{height:14rem;background:var(--vt-primary);color:var(--vt-on-primary);display:grid;place-items:center;font:700 8rem/1 var(--vt-heading)}.alternate{background:var(--vt-soft);color:var(--vt-fg);font-style:italic}")

add("salmuera", "Salmuera", "restaurante", "page", "editorial", "amplia", "light", "orchard",
    "Carta de un restaurante ficticio con platos de temporada, precios y horarios.",
    "restaurante, restaurant, carta, menú, comida, mesa, gastronomía", """
<main class="narrow"><div class="menu-title"><h1>Carta de junio</h1><p>Comedor de temporada · Almuerzos y cenas</p></div>
<section><h2>Para compartir</h2><dl class="menu"><div><dt>Tomates asados y pan de masa madre</dt><dd>12 €</dd></div><div><dt>Alcachofas con crema de almendra</dt><dd>14 €</dd></div></dl></section>
<section><h2>Platos principales</h2><dl class="menu"><div><dt>Arroz de verduras del día</dt><dd>19 €</dd></div><div><dt>Merluza y patata rota</dt><dd>22 €</dd></div></dl></section>
<section><h2>Horarios</h2><p>De miércoles a domingo, 13:30–16:00 y 20:30–23:00.</p></section></main>
""", ".menu-title{text-align:center;border-bottom:3px double var(--vt-line);padding:2.5rem 0}.menu>div{display:grid;grid-template-columns:1fr auto;gap:1rem;padding:.7rem 0;border-bottom:1px solid var(--vt-line)}")

add("turno-salud", "Turno", "salud", "application", "sereno", "media", "light", "clinic-calm",
    "Portal sanitario ficticio con una cita próxima y preparación de una solicitud.",
    "salud, health, clinic, citas, consulta, atención, paciente", """
<main><h1>Mis citas</h1><div class="split"><section class="panel"><h2>Próxima cita</h2><p><strong>Fisioterapia</strong></p><p><time datetime="2026-06-18T10:30">18 de junio · 10:30</time><br>Consulta 3 · Planta baja</p><details><summary>Preparar la visita</summary><p>Llega diez minutos antes para pasar por recepción.</p></details></section>
<form class="panel stack" data-response="Solicitud de ejemplo preparada."><h2>Solicitar una cita</h2><label>Servicio <select name="service"><option>Revisión</option><option>Fisioterapia</option></select></label><label>Fecha preferida <input name="date" type="date" required></label><button>Preparar solicitud</button><output aria-live="polite"></output></form></div></main>
""")

add("aula-abierta", "Aula Abierta", "educación", "application", "cercano", "media", "light", "field-notes",
    "Aula de ejemplo con lecciones desplegables, ejercicios y progreso de lectura.",
    "educación, education, cursos, aula, clases, e-learning, lecciones", """
<main class="split"><section><h1>Introducción al grabado</h1><p>Practica tres técnicas de impresión con materiales de taller.</p><h2>Tu progreso</h2><progress max="3" value="0" id="lesson-progress" aria-label="Lecciones completadas"></progress></section>
<section><h2>Lecciones</h2><details open><summary>Materiales y herramientas</summary><p>Prepara una plancha, un rodillo y papel absorbente.</p><label class="inline"><input type="checkbox" data-lesson> Completada</label></details><details><summary>Entintado</summary><p>Comprueba primero la carga de tinta en un recorte.</p><label class="inline"><input type="checkbox" data-lesson> Completada</label></details><details><summary>Prueba de impresión</summary><p>Anota la presión y el tipo de papel junto a cada prueba.</p><label class="inline"><input type="checkbox" data-lesson> Completada</label></details></section></main>
""")

CELLS = "".join(f'<button data-cell="{cell}" aria-label="Fila {cell // 3 + 1}, columna {cell % 3 + 1}"></button>'
                for cell in range(9))
add("casillas", "Casillas", "juego", "application", "lúdico", "media", "dark", "workshop",
    "Juego de lógica con una cuadrícula de luces, contador y reinicio.",
    "juego, game, puzzle, lógica, cuadrícula, tablero", f"""
<main class="split"><section><h1>Cuadrícula de luces</h1><p>Cada pulsación cambia la luz elegida y las vecinas de arriba, abajo y a los lados. Apaga todas.</p><button id="reset-game" type="button">Reiniciar</button><output id="game-status" aria-live="polite">0 movimientos</output></section>
<section class="game" aria-label="Cuadrícula de luces">{CELLS}</section></main>
""", ".game{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:26rem}.game button{aspect-ratio:1;background:var(--vt-panel);border:1px solid var(--vt-line)}.game [aria-pressed=true]{background:var(--vt-primary);box-shadow:inset 0 0 0 5px var(--vt-soft)}")

add("mesa-texto", "Mesa de Texto", "herramienta de escritorio", "application", "técnico", "compacta", "dark", "workshop",
    "Editor local con recuento en directo y copia al portapapeles.",
    "escritorio, desktop, herramienta, utilidades, editor, productividad, texto", """
<main><div class="spread"><h1>Editor de texto</h1><button data-copy="text-editor" type="button">Copiar texto</button></div><div class="sidebar-layout editor"><aside class="rail"><h2>Documento</h2><output id="text-stats" aria-live="polite"></output></aside><label>Texto <textarea id="text-editor" rows="16" spellcheck="false">El informe reúne las mediciones de cuatro jornadas de trabajo. Cada lectura conserva su hora y procedencia.</textarea></label></div></main>
""", ".editor textarea,.editor output{font-family:var(--vt-mono)}.editor textarea{background:var(--vt-panel);padding:1rem;color:var(--vt-fg)}")

add("precio-claro", "Precio Claro", "planes y precios", "page", "sobrio", "media", "light", "civic",
    "Comparación de planes con precios mensuales o anuales y una tabla de funciones.",
    "precios, pricing, planes, suscripción, comparativa, tarifas", """
<main><div class="spread"><div><h1>Planes de almacenamiento</h1><p>Compara espacio y opciones de colaboración.</p></div><label>Periodo <select data-pricing><option value="month">Mensual</option><option value="year">Anual</option></select></label></div>
<table><thead><tr><th>Prestación</th><th>Individual</th><th>Equipo</th></tr></thead><tbody><tr><td>Precio</td><td data-month="8 € / mes" data-year="84 € / año">8 € / mes</td><td data-month="24 € / mes" data-year="252 € / año">24 € / mes</td></tr><tr><td>Capacidad</td><td>250 GB</td><td>2 TB</td></tr><tr><td>Espacios compartidos</td><td>1</td><td>10</td></tr><tr><td>Historial de archivos</td><td>30 días</td><td>90 días</td></tr></tbody></table></main>
""")

add("punto-entrega", "Punto de Entrega", "seguimiento", "page", "sobrio", "media", "light", "harbor",
    "Seguimiento de un envío ficticio con estados y datos de recogida.",
    "seguimiento, tracking, entrega, envío, logística, estado", """
<main class="split"><section><h1>Envío AL-4258</h1><p>Recogida prevista el 18 de junio.</p><ol class="timeline"><li><strong>Preparado</strong><p>16 de junio · Taller</p></li><li><strong>En tránsito</strong><p>17 de junio · Almacén regional</p></li><li><strong>Pendiente de recogida</strong><p>Previsión: 18 de junio</p></li></ol></section><section class="panel"><h2>Punto de recogida</h2><p>Mostrador de paquetería<br>De 09:00 a 19:00</p><details><summary>Qué llevar</summary><p>Ten preparada la referencia del envío.</p></details></section></main>
""", ".timeline{border-left:3px solid var(--vt-primary);padding-left:2rem;margin:2rem 0}.timeline li{padding:.35rem 0 1.2rem}")
