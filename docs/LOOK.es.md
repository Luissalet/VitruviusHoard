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

Desde una terminal: `python -m vitruvius_hoard.look URL --out carpeta`.

## Corregirla

`design_look_fix` trabaja sobre una aplicación hecha aquí. Para cada fallo que se corrige en una línea busca la declaración que escribe el valor medido, también a través de variables, y propone cambiar esa línea: color liso en vez de degradado, el radio del sistema en vez de una píldora, tinta que se lea, sin resplandor, sin levantarse al pasar el ratón, minúsculas, movimiento quieto, zonas más grandes. Los cambios esperan en el lienzo, cada uno sobre su elemento y con su medida. Lo que pide criterio vuelve en `by_hand`.

## El sistema de diseño de la familia

**Sistemas de diseño → Hoard**, o `design_house_system`. Se lee del archivo del tema que usan todas las apps de la familia, así que no puede separarse de él: superficies, tintas, señales y letra en oscuro y claro, radios, alturas, movimiento, cristal, el tono de cada app, las reglas, 18 piezas en HTML y cuatro pantallas de partida (lista y detalle, editor con propuestas, tablero de cosas y visor).

`design_house_apply` crea una aplicación desde una de esas pantallas o le pone el tema a una que ya existe: el tema entra con sus letras y responde a los nombres de color que la aplicación ya usa, sin tocar sus páginas.
