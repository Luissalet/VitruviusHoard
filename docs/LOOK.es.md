# Aspecto

[English](LOOK.md)

Dos cosas que van juntas: una revisión que dice, con medidas, por qué una pantalla parece generada o está mal rematada, y el sistema de diseño de la familia para hacerla bien.

## Revisar una pantalla

**Crítica → Aspecto**, o `design_look_check`. Abre la página en un navegador a 1440 y 390 px (o las anchuras y temas que pidas), mide los elementos en el DOM y los colores en la imagen, y no usa modelo.

Mira degradados, resplandores, píldoras, filas de tarjetas iguales, cifras en cajas, cajas dentro de cajas, letra enorme, mayúsculas decorativas, subtítulos que explican la pantalla, frases de folleto, emojis, acentos de más, movimiento sin fin, tarjetas que se levantan, contraste sobre lo que de verdad se pinta, texto cortado o encimado, desplazamiento lateral, zonas táctiles pequeñas y texto sin traducir o con restos de código. Cada fallo lleva la regla, el selector, el texto, la caja, la medida y el arreglo, y sale enmarcado en la captura.

| Entrada | Para qué |
|---|---|
| `url`, `path`, `html` | Una página, un archivo local o un trozo de HTML |
| `project_id`, `page` | Una aplicación hecha aquí |
| `render_id` | Una captura ya hecha, si no hay página que abrir |
| `click`, `root`, `ignore` | Llegar a una pantalla, medir solo una parte, dejar partes fuera |
| `press` | Pulsar todos los botones y decir cuáles no hacen nada; se cortan las peticiones que escriben |
| `profile` | `hoard` para una app de la familia, `app` para cualquier aplicación, `page` para una web |

Marca el contenido de la persona con `data-look="content"` y los colores que son datos con `data-look="data"`. Las revisiones se guardan: `design_look_reports` con `source` compara la misma pantalla antes y después.

Desde una terminal: `python -m vitruvius_hoard.look URL --out carpeta`; con `--sections 8` recorre también las páginas de su menú.

## Revisar la familia

**Crítica → Familia**, o `design_look_family`. Pide al Hub las aplicaciones abiertas y abre cada una; con **Con sus secciones** (`sections`) entra también en las páginas de su menú, sin pulsar nada que cree o borre. Trabaja en segundo plano y se puede parar.

Cada aplicación queda con su captura, su puntuación, la que tenía antes y su peor sección, en lista o como un muro de pantallas. **Se repiten** reúne el mismo fallo sobre la misma pieza en dos aplicaciones o más: suele venir del paquete común, así que un solo cambio lo arregla en todas. Al pulsarlo quedan a la vista solo las aplicaciones que lo tienen.

`action` es `start`, `read` o `stop`; `apps` limita la revisión a unas cuantas y abre las que estén cerradas. Al terminar se emite `vitruvius.look.family`, que una regla del Hub puede recoger.

## Corregirla

`design_look_fix` trabaja sobre una aplicación hecha aquí. Para cada fallo que se corrige en una línea busca la declaración que escribe el valor medido, también a través de variables, y propone cambiar esa línea: color liso en vez de degradado, el radio del sistema en vez de una píldora, tinta que se lea, sin resplandor, sin levantarse al pasar el ratón, minúsculas, movimiento quieto, zonas más grandes. Los cambios esperan en el lienzo, cada uno sobre su elemento y con su medida. Lo que pide criterio vuelve en `by_hand`.

## El sistema de diseño de la familia

**Sistemas de diseño → Hoard**, o `design_house_system`. Se lee del archivo del tema que usan todas las apps de la familia, así que no puede separarse de él: superficies, tintas, señales y letra en oscuro y claro, radios, alturas, movimiento, cristal, el tono de cada app, las reglas, 18 piezas en HTML y cuatro pantallas de partida (lista y detalle, editor con propuestas, tablero de cosas y visor).

`design_house_apply` crea una aplicación desde una de esas pantallas o viste con el tema una que ya existe; también desde el lienzo, en **Proyecto → Vestir con el tema Hoard**. El tema entra con sus letras y las hojas de estilo de la aplicación pasan a decirse con él: cada superficie, tinta, línea, tamaño, esquina, sombra y control toma la variable que hace ese mismo trabajo. Los textos, la disposición, las fotos, los dibujos (rayas, cuadrículas, un paisaje hecho con degradados) y los colores que son un dato se quedan, con la tinta que llevan encima. Vestirla dos veces no cambia nada, y se deshace de una vez. Cuando lo hace un agente en una conversación, el lienzo enseña la página ya vestida y cada hoja de estilo es un solo cambio que se conserva o se descarta.

Cuatro de los cinco iniciadores (falta el de reservas) y las 31 plantillas propias, medidos en oscuro con `design_look_check` antes y después de vestirse, bajan de 7-51 puntos a 0-23. El único texto con poco contraste es uno dibujado sobre un cartel. Lo demás pide criterio: tarjetas iguales, un subtítulo que explica, varias acciones principales, o es el propio dibujo de la aplicación.
