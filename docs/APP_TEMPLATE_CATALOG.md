# Plantillas y bloques de Aplicaciones

El catálogo contiene aplicaciones, páginas y bloques para empezar un proyecto editable. Cada entrada ofrece una miniatura renderizada por Vitruvius, una descripción y etiquetas de tema, tipo, tono, densidad y modo claro u oscuro. Las variantes usan las paletas, familias tipográficas y tokens de los estilos de Diseño. La creación guarda HTML, CSS y JavaScript en la primera revisión del proyecto. Los elementos llevan identificadores `data-vid` persistentes para el lienzo.

## Uso por HTTP y MCP

| Operación | HTTP | MCP |
| --- | --- | --- |
| Listar o buscar | `GET /design/api/app-template-catalog` | `app_template_catalog_search` |
| Ver entrada | `GET /design/api/app-template-catalog/{id}` | `app_template_catalog_get` |
| Elegir por descripción | `POST /design/api/app-template-catalog/recommend` | `app_template_catalog_recommend` |
| Crear proyecto | `POST /design/api/app-template-catalog/{id}/projects` | `app_template_catalog_create` |

La lista acepta `q`, `kind` (`application`, `page`, `block`), `mode` (`light`, `dark`), `origin` (`original`, `imported`), `group`, `offset` y `limit`. `group` agrupa las más de setenta categorías sueltas en familias de uso diario: `dashboard`, `shop`, `account`, `editorial`, `landing`, `forms`, `navigation`, `cards`, `media`, `feedback`, `schedule`, `tools` y `other`. La respuesta incluye `groups` con el nombre en castellano y en inglés y el número de plantillas de cada una para la búsqueda actual (sin aplicar `group`), y cada ficha lleva su `group`. Sin búsqueda, el orden pone primero las originales y las de mejor puntuación, alternando familias. En código, `vitruvius_hoard/template_catalog/groups.py` expone `GROUPS` y `group_of(record)`, que también arregla categorías guardadas con caracteres rotos. Cada ficha indica el número de páginas en `page_count` y las funciones detectadas en `features`, con sus nombres en inglés en `features_en`. El detalle admite `include_files` y enumera en `pages` las rutas, los títulos y las dos miniaturas de cada página. La URL `thumbnail` devuelve una imagen WebP de escritorio. `thumbnail_mobile` solicita la vista de 390 píxeles. Ambas aceptan `style` y la ruta admite `width=390`, `width=1180` y `page` con una de las rutas del detalle. El campo `styles` contiene los IDs que se pueden enviar al crear.

Envía `{"description":"Un sitio de empresa con páginas de servicios y contacto"}` para recibir hasta tres opciones con el motivo en castellano (`reason`), el motivo en inglés (`reason_en`) y el tipo de coincidencia (`match`). La búsqueda incluye encabezados y detecta páginas enlazadas, formularios y controles presentes en el HTML, como diálogos desplazables, tablas con ordenación o filtros, campos de código de un solo uso, validación de campos, interruptores, indicadores de pasos y botones para copiar código. La recomendación usa esas coincidencias junto con el buscador de texto de la biblioteca y, cuando está disponible, los embeddings configurados. Si hay opciones con puntuaciones próximas, alterna tipos y familias de plantillas. `suggested_style` recomienda una variante válida de `styles` para el tono o modo pedido. Con `kind` puedes restringir las propuestas a aplicaciones, páginas o bloques.

Para crear, envía `{"name":"Mi sitio","style":"ledger-ink"}` y el identificador de la plantilla en la ruta o en el argumento MCP `id`. Puedes proporcionar una descripción propia y solicitar los archivos generados con `include_files`. La respuesta conserva el identificador, la revisión y el contrato habitual de los proyectos del lienzo. El campo opcional `lang` acepta `es` o `en` y declara el idioma del documento en la vista previa y la exportación. La copia de muestra conserva su idioma. Si omites el campo, se usa el idioma original de la plantilla. Los sitios enlazados se guardan en archivos independientes bajo `pages/`. El prefijo de ruta hace que cada `data-vid` se pueda usar para localizar un elemento único del proyecto.

## Buscar en la galería

En **Lienzo → Elegir una plantilla**, la fila de categorías filtra por familia y muestra cuántas plantillas hay en cada una. La lista carga de 24 en 24 al bajar; **Ver más** hace lo mismo con el teclado. Filtrar o buscar no descarta la plantilla elegida ni su estilo. En pantallas de 1100 px o más, un panel fijo a la derecha muestra la vista grande (escritorio y móvil), los estilos, el color de marca, el nombre, el idioma y **Crear y abrir en el lienzo**. En pantallas estrechas ese contenido sigue bajo la cuadrícula. Un doble clic en una ficha crea el proyecto con el nombre por defecto y lo abre.

Las miniaturas de las plantillas originales se preparan en segundo plano al arrancar la aplicación y al abrir la galería (`POST /design/api/app-template-catalog/warm`). Mientras una miniatura se renderiza, la ficha muestra su tipo sobre un fondo animado y reintenta si falla.

## Comparar el aspecto de una plantilla

En **Lienzo → Elegir una plantilla**, selecciona una entrada disponible y pulsa **Comparar estilos**. La opción A conserva el estilo elegido. En B puedes probar los demás estilos sobre la misma página. Cambia entre las capturas de escritorio (1180 px) y móvil (390 px). En pantallas estrechas alterna las pestañas A y B. **Usar A** o **Usar B** selecciona el estilo para la creación. Cerrar el diálogo conserva la elección anterior. La comparación emplea miniaturas de la primera pantalla y no guarda proyectos.

Mientras sigas en **Elegir una plantilla**, puedes cambiar de búsqueda, filtro o página y volver a una plantilla con el estilo y color que aplicaste. Cada plantilla conserva su propia elección. Al salir de la galería se descartan esas preferencias temporales.

Por HTTP y MCP, el detalle de una entrada con licencia verificada ofrece en cada elemento de `styles` las rutas `thumbnail` y `thumbnail_mobile` de la portada con ese estilo. En sitios con varias páginas también puedes añadir el parámetro `style` a las miniaturas de cada página. Usa el identificador de la variante elegida como valor de `style` al crear el proyecto.

### Color de marca

En **Describir lo que quiero** puedes escribir «Una caja de ritmos en modo claro, con color de marca #69fbd3, sin tablas». Al pulsar **Elegir según la descripción**, las miniaturas de las plantillas originales muestran la variante clara. La flecha conecta el color pedido con el acento aplicado si cambia por contraste. En este ejemplo, Pulso usa `#007959` en claro y conserva `#69fbd3` en oscuro. Con **Comparar estilos** puedes ver ambos resultados antes de elegir.

También puedes escribir «Planificador de interiores en modo oscuro con colores de marca #f90 y #49f». Con varios colores distintos, elige una muestra bajo **Elige un color de la descripción**. Puedes probar un estilo diferente en cada propuesta y volver a él mientras recorres la lista. Editar la descripción descarta las propuestas y sus elecciones.

En HTTP y MCP, `app_template_catalog_recommend` devuelve en `brand_colors` los HEX normalizados en orden de aparición, sin duplicados. Usa una indicación explícita como «color de marca», «acento» o «brand colour» junto a `#RGB` o `#RRGGBB`. Con un solo color, cada propuesta original incluye las dos variantes en `styles` y elige una en `suggested_style`. Con varios, consulta dos a la vez con `color` y `compare_color`. Pasa el identificador de estilo a la creación para reproducir la miniatura.

En una plantilla original, introduce un color HEX de tres o seis cifras o pulsa **Referencias** y elige una muestra de tu galería. **Usar color** genera las variantes clara y oscura y respeta el modo que tenías seleccionado. Puedes elegir otra variante en las muestras, volver a **Original** o abrir **Comparar estilos** para ver la aplicación en los dos modos. La creación usa el valor de **Estilo de la plantilla**. Escribir otro color en el campo solo cambia la propuesta cuando pulsas **Usar color**.

En **Comparar colores**, A y B muestran la misma página en el mismo modo. Si la descripción contiene dos colores, puedes compararlos sin aplicar ninguno. También puedes escribir dos HEX en el diálogo o probar una muestra de **Referencias** frente al color actual. Cambia entre **Claro** y **Oscuro**, y entre **Escritorio** y **Móvil**. En una pantalla pequeña pulsa A o B para alternar las capturas. Cada muestra distingue el color solicitado del acento aplicado y mide el contraste de la etiqueta del botón. **Cerrar** o Esc conserva la elección anterior. **Usar A** o **Usar B** selecciona el color y el modo sin crear aún el proyecto.

Las muestras indican el acento aplicado y los contrastes del texto sobre el fondo y de la etiqueta del botón sobre el acento. El generador conserva el color exacto si alcanza 4,5∶1 frente al fondo, al panel, al fondo suave y al texto del botón. En caso contrario, ajusta la luminosidad en OKLCH. Son medidas de la paleta. Para revisar las combinaciones que aparecen en la interfaz, comprueba los elementos del lienzo. La plantilla conserva sus fuentes y su geometría. **Paleta** permite seguir editando los colores tras crearla.

Por MCP consulta `app_template_catalog_get` con `{"id":"fase","color":"#f90"}`. En HTTP usa `GET /design/api/app-template-catalog/fase?color=%23f90`. Las dos entradas adicionales de `styles` incluyen `seed`, `mode`, `colors`, `adjusted`, `ratios` y ambas miniaturas. El campo `include_files` de la ficha sigue mostrando la plantilla original. Para generar la aplicación con el color elegido, envía `{"id":"fase","style":"color-ff9900-dark"}` a `app_template_catalog_create` o usa `POST /design/api/app-template-catalog/fase/projects` con `{"style":"color-ff9900-dark"}`. El identificador del estilo permite reproducir la elección sin conservar la referencia. Las plantillas importadas mantienen sus estilos de catálogo.

Para comparar, pide `app_template_catalog_get` con `{"id":"fase","color":"#f90","compare_color":"#49f"}` o usa `GET /design/api/app-template-catalog/fase?color=%23f90&compare_color=%2349f`. Los HEX deben ser distintos tras normalizarlos. En `styles` hay cuatro variantes de marca. Empareja las dos con el mismo `mode` usando `seed` para identificar cada color. La consulta no crea proyectos.

### Inicio de la app

En aplicaciones nuevas de Pulso y Estancia puedes definir qué verá una persona al abrir el proyecto o el ZIP. En **Navegar**, modifica la mezcla o la sala. También puedes abrir un WAV de Pulso o un SVG de Estancia desde la propia aplicación.

1. Abre **Inicio de la app** junto a **Exportar**. En móvil despliega antes **Proyecto**. Mantén una única vista previa del proyecto abierta.
2. Compara los pasos y el tempo o las plantas de la habitación. **Cancelar** conserva la sesión sin cambiar el proyecto.
3. Pulsa **Usar sesión actual**. El lienzo guarda una revisión y recarga la aplicación. La sesión nueva parte de la mezcla o la sala elegida. Se reinicia el historial interno de la aplicación.
4. Usa **Deshacer** o **Rehacer** en la barra del lienzo para cambiar de revisión. **Restaurar ejemplo** vuelve a usar el inicio de la plantilla y conserva las demás ediciones del proyecto.

La captura de sesión requiere una versión de la plantilla que la ofrezca. En proyectos anteriores puedes abrir el WAV o el SVG en un proyecto nuevo o editar el bloque de datos de `layout.html` como se indica más abajo.

Por MCP llama a `app_project_canvas_view` con `id` y `scope="start"`. Compara `saved_settings` con `start_settings`. Para guardar, llama a `app_project_edit_template_data` con el mismo `id`, `expected_revision` igual a la `revision` leída y `start_settings` con los datos elegidos. Envía los cambios de nombre o descripción en una llamada separada. Puedes proporcionar los datos directamente sin tener el lienzo abierto. El objeto vacío `{}` restaura el ejemplo.

Por HTTP, `GET /design/api/app-projects/{id}/start-settings` lee la sesión y `POST` sobre esa misma ruta guarda `expected_revision` y `start_settings`. El servidor valida las medidas y los solapes o los valores del patrón antes de guardar. Si la revisión ha cambiado, vuelve a comparar.

### Platea, selección de butacas

Busca «Platea», «selector de butacas» o «seat map» en **Lienzo → Nueva aplicación**. La aplicación muestra una obra de ejemplo con un cartel vectorial y una sala de 80 butacas. Cada función tiene su propia disponibilidad y su propio historial mientras la página esté abierta. Es una simulación local sin reservas ni cobros.

- En la primera función, la propuesta inicial es C5 y C6, con un total de 96 €. Pulsa una butaca para añadirla o quitarla. Las flechas saltan las ocupadas y la barra espaciadora cambia la selección. Los botones de **Tu selección** también permiten retirar butacas.
- En **Buscar juntas**, elige de una a seis personas y, si quieres, un tramo de filas. **Proponer butacas** sustituye la selección por un grupo contiguo en la misma fila. Respeta los pasillos entre las columnas 2 y 3 y entre la 8 y la 9. Pulsa de nuevo para recorrer las alternativas. Si no queda sitio suficiente, se mantiene la selección anterior.
- Usa las flechas de **Butacas** para deshacer y rehacer dentro de la función. **Guardar plano SVG** descarga la sala, la obra, la función, las localidades elegidas y el total. La descarga refleja la selección actual. **Exportar** en el lienzo guarda en el ZIP la aplicación con los datos iniciales del proyecto.
- En **Seleccionar**, haz doble clic en «Eclipse» o en «Teatro Arco · Sala principal» para cambiar los textos del cartel y del plano. El botón **Deshacer** del lienzo restaura la revisión del proyecto.

#### Funciones y precios

En la barra del lienzo, abre **Funciones y precios**. En móvil está dentro de **Proyecto**. Los cambios se guardan en la aplicación y en su ZIP. La selección de un visitante solo dura durante la sesión.

1. Escribe el precio en euros para cada tramo de filas. Elige una función o añade una nueva. Edita **Nombre y horario** y usa **Poner primera** para que se muestre al abrir la aplicación.
2. En el plano, marca las butacas ocupadas de esa función. Pulsa una letra para ocupar o liberar toda la fila. Para simular una función agotada usa **Completar sala**.
3. En **Comparar con lo guardado**, revisa los precios, el orden y las localidades que cambian. **Deshacer cambio** revierte el último ajuste del borrador. **Cargar ejemplo** coloca la programación de muestra en el borrador. **Cancelar** cierra sin guardar.
4. **Guardar programación** aplica los cambios en una sola revisión y reinicia la vista previa. Usa **Deshacer** en el lienzo para recuperar la versión anterior. Si otra edición ha cambiado la revisión, el borrador sigue visible para poder consultarlo antes de descartarlo y recargar.

También puedes usar **Editar archivos** y cambiar el JSON de `platea-v1` en `layout.html`. Los tres enteros de `prices` son precios en euros entre 0 y 9999 para las filas A–C, D–F y G–H. Define de una a ocho funciones con un `label` único de hasta 48 caracteres. Escribe las butacas ocupadas en `taken`, separadas por espacios. Usa una cadena vacía para una sala libre.

```json
{
  "prices": [40, 30, 18],
  "performances": [
    {"label": "Matinal · 12:00", "taken": "B3 B4 F10"},
    {"label": "Tarde · 18:00", "taken": ""}
  ]
}
```

Por HTTP usa `POST /design/api/app-template-catalog/platea/projects`. Por MCP usa `app_template_catalog_create` con `id="platea"` y `include_files=true`. Lee la programación con `GET /design/api/app-projects/{id}/start-settings` o `app_project_canvas_view` con `scope="start"`. En Platea se lee el proyecto guardado aunque la vista previa esté cerrada. La respuesta incluye la programación en `start_settings`, el ejemplo en `example_settings` y la revisión en `revision`.

Guarda el objeto completo del ejemplo anterior en `start_settings` y la revisión que leíste en `expected_revision` mediante `POST /design/api/app-projects/{id}/start-settings` o `app_project_edit_template_data`. Envía `start_settings={}` para restaurar el ejemplo. La respuesta de una edición incluye la operación para deshacerla. Si el bloque tiene campos personalizados o repetidos, edítalo directamente en **Editar archivos**.

### Pulso, caja de ritmos

Busca «Pulso», «caja de ritmos» o «drum machine» en **Lienzo → Nueva aplicación**. Compara los estilos y abre el lienzo. En **Navegar**, pulsa **Reproducir** para escuchar un compás en bucle. La onda, la escucha y el archivo usan las mismas muestras de sonido. El sintetizador funciona sin descargar audio.

- Elige **Andén**, **Bruma** o **Salitre**. Ajusta el tempo entre 60 y 180 BPM. El *swing* retrasa la segunda semicorchea de cada par hasta un 60 % de su duración.
- Pulsa un paso para poner o quitar un golpe. Con **Acento** activo, púlsalo para destacarlo y vuelve a pulsar para dejarlo a intensidad normal. Las flechas mueven el foco entre pasos y pistas. Usa espacio para tocar el paso seleccionado.
- Pulsa el nombre de una pista para silenciarla o volver a escucharla. **Vaciar** borra los golpes. Las flechas junto a **Acento** deshacen y rehacen los cambios del patrón en esta sesión.
- **Guardar WAV** descarga un compás de audio PCM mono de 16 bits a 44,1 kHz. **Abrir WAV** recupera los ajustes y golpes del bloque `plso` que Pulso incluye tras el audio. Conserva el WAV original. Otros editores pueden eliminar ese bloque y los retoques externos del audio no se incorporan al patrón.
- **Exportar** en la barra del lienzo crea el ZIP con el patrón inicial del proyecto. Para usar tu mezcla, elige **Inicio de la app → Usar sesión actual** antes de exportar. Para editar el archivo a mano, abre **Ver patrón en JSON**, copia los datos y sustituye el `{}` del bloque `<script type="application/json" id="pulso-v1">` en `layout.html` desde **Editar archivos**. Si los datos no son válidos, Pulso muestra un aviso y carga Andén.

Por MCP crea con `app_template_catalog_create` e `id="pulso"`. Por HTTP usa `POST /design/api/app-template-catalog/pulso/projects`. En `app_project_patch` indica `file="layout.html"`, la revisión en `expected_revision` y el bloque de datos anterior y nuevo en `old` y `new`. Este ejemplo marca cuatro golpes de bombo por compás.

```json
{"bpm":120,"swing":0,"rows":["2000100010001000","0000000000000000","0000000000000000","0000000000000000"],"mute":"0000"}
```

Cada cadena de `rows` contiene 16 pasos para bombo, caja, charles y clave, en ese orden. Un 0 indica silencio, un 1 un golpe normal y un 2 un acento. Cada 1 en `mute` silencia la pista correspondiente.

### Estancia, planificador de interiores

Busca «Estancia» o «interiorismo» en **Lienzo → Nueva aplicación**. Elige un estilo y crea la aplicación. La paleta cambia el editor y conserva los acabados de los muebles.

En **Navegar**, alterna **Volumen** y **Planta** para ver la misma sala desde dos ángulos. Selecciona un mueble en el dibujo o en la lista. Arrástralo, usa las flechas con el dibujo enfocado o introduce las coordenadas X e Y. En planta se miden desde la esquina superior izquierda hasta la esquina superior izquierda del espacio que ocupa la pieza. En volumen el origen coincide con la unión de las dos paredes.

- Cambia el acabado, gira 90° o quita la pieza. **Añadir muebles** busca el primer hueco disponible. Si hace falta prueba también la otra orientación. Caben hasta 18 piezas.
- Ajusta el ancho y el fondo de 300 a 700 cm. Las medidas se redondean a pasos de 10 cm. El editor rechaza los solapes entre las bases rectangulares y las piezas que salen de la sala. La alfombra es decorativa. Las cotas son orientativas.
- **Vaciar sala** deja la habitación sin muebles. **Restablecer** recupera la distribución inicial. Las flechas de Estancia deshacen y rehacen los cambios en la distribución de la sesión.
- **Guardar SVG** descarga la vista elegida con sus medidas. **Abrir** recupera muebles, acabados, vista y cuadrícula desde los datos de Estancia incluidos en ese SVG. Los retoques externos del dibujo se descartan al importar.
- **Exportar** en la barra del lienzo crea el ZIP del planificador con su distribución inicial. Guarda también el SVG para llevarte la sesión.

Para personalizar la portada activa **Seleccionar** y haz doble clic en «Salón de lectura». Para iniciar el proyecto con la distribución actual usa **Inicio de la app → Usar sesión actual**. Para editar el archivo a mano, abre el SVG como texto y copia solo el JSON de `<metadata id="estancia-v1">`. En **Editar archivos**, sustituye el `{}` del bloque `<script type="application/json" id="estancia-v1">` en `layout.html` por esos datos. Guarda y comprueba la distribución. Si las medidas o los muebles son incompatibles, se muestra un aviso y se carga el ejemplo.

Por MCP crea el proyecto con `app_template_catalog_create` e `id="estancia"`. Por HTTP usa `POST /design/api/app-template-catalog/estancia/projects`. Para cambiar la distribución inicial con `app_project_patch`, usa `file="layout.html"`, la revisión en `expected_revision` y una sustitución literal del bloque de datos con `old` y `new`. Conserva solo los datos del plano, sin insertar el marcado SVG.

### Pliego, un taller de carteles

Busca «Pliego» o «arte generativo» en **Lienzo → Nueva aplicación**. Puedes comparar el taller claro con Nocturno y elegir uno. Los estilos cambian el editor y conservan las tintas de las láminas.

En **Navegar**, prueba Órbita, Oleaje o Mosaico. Elige una de las cinco combinaciones de tintas, una variación del 1 al 99 y un nivel de densidad del 1 al 9. Escribe el título y el pie, y elige formato vertical o cuadrado. El mismo conjunto de valores produce la misma geometría. **Usar cartel** carga un ejemplo. Las flechas de Pliego deshacen y rehacen los cambios de la sesión. **Restablecer** recupera el primer ejemplo.

- **Descargar → SVG** conserva los parámetros en el archivo. Usa **Abrir SVG** en Pliego para reconstruirlo. Se leen únicamente los ajustes de Pliego, de modo que los cambios que hagas en otro editor sobre las formas no se importan. La tipografía puede variar según las fuentes disponibles.
- **Descargar → PNG** genera una imagen de 1600 × 2000 píxeles o 1600 × 1600 en formato cuadrado. Para conservar una edición al cerrar la página, guarda también el SVG.
- **Exportar** en la barra del lienzo empaqueta el taller y sus ejemplos en un ZIP independiente. Los ajustes de una sesión de Pliego viajan en el SVG.

Para cambiar el cartel inicial del proyecto, activa **Seleccionar** y haz doble clic en «Resonancia» debajo de la primera lámina de **Carteles de ejemplo**. El lienzo guarda el nuevo título en la revisión. Si tenías una composición en curso, pulsa **Restablecer** para ver el nuevo original. Edita el pie de la misma manera. El taller usa hasta 24 caracteres de título y 58 de pie.

Por MCP crea el proyecto con `app_template_catalog_create` e `id="pliego"`. Por HTTP usa `POST /design/api/app-template-catalog/pliego/projects`. En `pages/index.html`, cada ejemplo tiene un `h3`, un párrafo y los atributos `data-pattern`, `data-inks`, `data-version` y `data-density`. Para cambiar el primer título con `app_project_patch`, indica el identificador de proyecto, su revisión en `expected_revision`, el archivo en `file`, `old="Resonancia"` y `new="Armonía"`.

### Cuenca, un panel de datos

Busca «Cuenca» o «embalses» y crea la aplicación desde la galería. En **Navegar**, elige una estación o toda la cuenca. Pulsa un mes de la gráfica para consultar el porcentaje de capacidad ocupada, el volumen y la lluvia acumulada desde enero. En móvil también puedes cambiar de mes junto a la tabla. El botón de giro cambia la orientación del relieve ilustrativo. Los datos son ficticios y el terreno se dibuja localmente.

En **Seleccionar**, haz doble clic en una medición de la tabla. Al cambiar el nivel de junio de Arroyo Blanco de `72 %` a `80 %`, su reserva pasa de 180 a 200 hm³. La cuenca suma los volúmenes y los divide por la capacidad total. La lluvia de la cuenca es la media de los acumulados de sus estaciones. **Deshacer** recupera los datos anteriores.

El proyecto conserva los datos en `pages/index.html`. Cada fila contiene nombre, capacidad en hm³, niveles mensuales y hora de lectura. Cada celda mensual guarda también la precipitación en milímetros en `data-rain`. Usa un porcentaje entre 0 y 100, una capacidad positiva, lluvia no negativa y la hora en formato de 24 horas. Los decimales admiten coma o punto. Si una fila contiene valores inválidos, la aplicación indica qué estación revisar y evita descargar resultados obsoletos.

**Descargar CSV** guarda los seis meses de la estación seleccionada o de todas las estaciones. El archivo usa UTF-8, punto y coma como separador y coma decimal. Tanto el CSV como el gráfico y el relieve funcionan en el ZIP autónomo.

En MCP usa `app_template_catalog_create` con `id="cuenca"` o en HTTP `POST /design/api/app-template-catalog/cuenca/projects`. Para editar por MCP, usa `app_project_patch` con la revisión actual y la coincidencia literal en la tabla. La ficha de la plantilla contiene los estilos y sus miniaturas.

### Veredas, un mapa de rutas

Busca «Veredas» o «senderismo» en el lienzo. Compara los estilos y crea la guía. El valle es ficticio y el dibujo carece de escala. El proyecto guarda el paisaje en `assets/valle.svg`, los trazados en `pages/index.html` y la interacción en `assets/veredas.js`. Las guías ya creadas conservan sus propios archivos.

En **Navegar**, pulsa un marcador, un trazado o una fila de la lista. **Acercar ruta** amplía el recorrido activo. Arrastra el control sobre el perfil de elevación o muévelo con las flechas. La posición cambia en el mapa y el perfil muestra la distancia desde el inicio y la altitud interpolada. Los valores proceden de las muestras equidistantes de `data-heights`, en metros. El desnivel positivo suma las subidas entre muestras.

En **Seleccionar**, haz doble clic en `4,2 km`, escribe `4,8 km` y pulsa Intro. Vuelve a **Navegar** y añade Mirador Alto y La Acequia a **Mi cuaderno**. Suman 7,9 km, 2 h 30 min y 314 m de subida. Puedes quitar una ruta, deshacer la retirada y descargar `itinerario.txt` con las descripciones y los totales. El cuaderno guarda la selección en la sesión de la pestaña cuando el navegador lo permite. El ZIP incluye la guía interactiva, con un cuaderno independiente.

La distancia en `.distance` se expresa en km con hasta un decimal y la duración en `.time` en minutos enteros seguidos de `min`. Si faltan datos en una ruta del cuaderno, corrígelos o quita esa ruta antes de descargar.

Por HTTP consulta `GET /api/app-template-catalog/veredas?include_files=true` y crea el proyecto con `POST /api/app-template-catalog/veredas/projects`. En MCP usa `app_template_catalog_get` con `{"id":"veredas"}` y `app_template_catalog_create` con `{"id":"veredas","name":"Veredas","style":"original","lang":"es"}`. Para modificar una distancia, aplica `app_project_patch` sobre `pages/index.html` con la revisión esperada. La respuesta incluye la acción para deshacer.

### Oficio, una tienda de cerámica

Busca «Oficio» en el lienzo y compara sus estilos. La portada y las tres fichas usan cuatro ilustraciones SVG locales. El proyecto incluye las imágenes, el HTML, los estilos y el comportamiento de la cesta. Los proyectos ya guardados conservan su versión.

En **Seleccionar**, haz doble clic en el precio de la taza, escribe `21,35 €` y pulsa Intro. Vuelve a **Navegar**, abre la ficha de la taza y añade dos unidades. La cesta calcula `42,70 €`. Puedes ordenar por precio, sumar o restar unidades, quitar una pieza y deshacer la última retirada. **Descargar resumen** genera un archivo `cesta.txt` con los precios, cantidades, subtotales y total. El ejemplo funciona también en el ZIP, sin tramitar pedidos ni pagos. La cesta admite hasta 99 unidades de cada pieza y guarda las cantidades en la sesión de la pestaña cuando el navegador lo permite.

El catálogo de piezas está en `pages/index.html`. Cada `article` necesita un valor único de `data-piece`, un nombre en `h3` y un precio positivo en `.price` con hasta seis cifras enteras, hasta dos decimales y el símbolo €. La ficha y la cesta leen esos valores. Si un precio de la cesta deja de ser válido, se bloquea la descarga hasta corregirlo o retirar la pieza.

En la API usa `GET /api/app-template-catalog/oficio?include_files=true` y `POST /api/app-template-catalog/oficio/projects`. En MCP consulta `app_template_catalog_get` con `{"id":"oficio"}` y crea el proyecto con `app_template_catalog_create` y `{"id":"oficio","name":"Oficio","style":"nocturne","lang":"es"}`. Para editar por MCP, aplica `app_project_patch` sobre el HTML indicando la revisión esperada. La respuesta incluye la acción para deshacer.

### Fase, un programa de conciertos

Busca «Fase» o «festival de música». Por MCP puedes consultar `app_template_catalog_get` con `{"id":"fase"}` y crear, por ejemplo, con `app_template_catalog_create` y `{"id":"fase","style":"nocturne","name":"Fase","lang":"es"}`. El cartel incluye una ilustración vectorial local que se genera con los colores del estilo.

Edita en el lienzo los nombres, horarios y escenarios del programa de ejemplo. El texto se guarda en `pages/index.html`. En cada actuación los dos elementos `time` indican inicio y fin dentro del mismo día, en formato `HH:MM`. Las fechas del cartel y los rótulos del filtro se editan por separado. El ZIP incluye la ilustración, el programa y sus controles.

En la vista de navegación, filtra por día, pulsa **Guardar** en los conciertos y abre **Mi ruta**. Si dos actuaciones guardadas se solapan, cada una señala la otra. **Quitar** retira una actuación. **Descargar ruta** genera un archivo de texto ordenado por día y hora con los escenarios y avisos. La selección se conserva en la pestaña mientras el navegador permita guardar la sesión y se mantenga el reparto de artistas. Los visitantes eligen su propia ruta al abrir la aplicación exportada.

## Importar colecciones

Desde la raíz, ejecuta el importador con una carpeta de datos del módulo Diseño.

```powershell
python scripts/ingest_templates.py --data-dir data/design
```

El registro `vitruvius_hoard/template_catalog/sources.json` fija versiones y huellas SHA-256 de las colecciones y dependencias locales. El importador admite `--cache`, `--source`, `--originals-only`, `--skip-originals` y `--rebuild`. Reutiliza las entradas vigentes y vuelve a renderizar las que tienen una adaptación registrada más reciente. Si una descarga falla, las colecciones independientes se siguen procesando. El informe `app-template-catalog/import-report.json` conserva las importaciones completadas y señala la colección y la descarga que fallaron. Al terminar el lote en ese estado, el comando devuelve un código de error. Las fuentes y miniaturas del mismo Chromium headless que usa Diseño se guardan bajo `app-template-catalog` dentro de los datos.

La adaptación preserva el diseño y los controles disponibles en cada ejemplo, sustituye las imágenes remotas por una ilustración neutra y localiza las hojas de estilo y dependencias registradas. El filtro identifica duplicados exactos aunque cambien los identificadores de Canvas o el orden de las clases. La comparación cruza categorías y conserva los ejemplos de aspecto similar cuando sus scripts, enlaces o controles nativos tienen acciones diferentes. El orden de los atributos de un script no afecta a la huella y las etiquetas que solo aparecen en comentarios se ignoran. En bloques con la misma estructura contrasta texto y miniaturas. Para considerar duplicadas dos páginas individuales exige imágenes próximas tanto en escritorio como en móvil y una coincidencia de texto más alta. Solo incorpora los ejemplos que superan el lint de Diseño y las comprobaciones en escritorio y móvil. El informe indica la entrada que se conserva cuando se detecta un duplicado. El detalle conserva autoría, licencia, origen y versión. Los proyectos importados incluyen los avisos de licencia y atribución junto a su código. Una entrada con licencia por comprobar conserva su ficha y procedencia para revisión.

Los sitios de PageHaus, Novpix y HTML5 UP se adaptan con rutas internas, datos de ejemplo y recursos locales. El importador compara todas sus páginas al buscar duplicados y toma la puntuación más baja de cada sitio. El detalle conserva el desglose en `quality.page_scores`. Los formularios de muestra validan la entrada y muestran una confirmación local.

La lista, el detalle y la recomendación consultan la misma biblioteca. Las variantes importadas adaptan las familias tipográficas y las variables compatibles con su hoja de estilo. Los ejemplos adaptados de Bulma y los sitios con colores preparados para ambos temas indican en `styles[].mode` el modo de cada variante.

Los bloques de Colorlib se importan como ejemplos independientes. Sus fuentes incluyen las hojas de estilo, el módulo de entrada y sus dependencias JavaScript locales. El estilo seleccionado ajusta los tokens del kit y su modo claro u oscuro. Las muestras de color de la ficha convierten valores CSS como OKLCH a hexadecimal. Las variantes se renderizan con los mismos archivos que se guardan al crear el proyecto. El perfil Resume y el cuaderno Clean Blog conservan su navegación y usan contenido ficticio.

Freeframe aporta ejemplos enlazados de documentación, cursos, reserva de camping y tienda. El progreso de cursos, la cesta y la validación de la reserva funcionan con datos ficticios en la vista previa. El importador conserva las ilustraciones vectoriales incluidas en archivos con licencia y resuelve las referencias internas de sus SVG. Landing Page Atlas aporta páginas de divulgación y presentación con secciones editables. La recomendación reconoce recorridos como instalación, referencia de la API y ejemplos, o ficha de producto, cesta y pedido, y enumera las páginas disponibles en el motivo.

Sumi.css, Simple.css y U.S. Web Design System aportan bloques independientes para validar datos, alternar preferencias, guiar por pasos, filtrar documentos y mostrar progreso o requisitos. El importador fija las versiones, comprueba los ejemplos de referencia y guarda sus hojas de estilo en datos. Cada bloque incorpora su ficha de origen y los avisos de licencia. Los ejemplos adaptados de U.S. Web Design System usan datos ficticios y fuentes del sistema. El selector aplica las paletas, la tipografía y los controles de tema de Diseño. Los cambios de estilo preservan los selectores y las acciones del bloque.

GOV.UK Frontend y Foundation for Sites aportan bloques para adjuntar varios archivos, rellenar fechas separadas, revisar respuestas, navegar por resultados o filtrar por estado. Sus hojas de estilo se guardan en la biblioteca con las licencias y referencias de cada ejemplo. El formulario con resumen de errores lleva el foco al campo correspondiente. El selector de archivos muestra los nombres elegidos en la vista previa. La recomendación puede citar estos controles y sugerir una variante válida de Diseño.

Tabler aporta páginas de facturación, registro, gestión de tareas y comparación de planes, además de un bloque de cronología. Beer CSS aporta bloques con filtros extraíbles, navegación inferior, panel modal, aviso con deshacer y menú contextual. Los ejemplos incorporan sus hojas de estilo locales y conservan la atribución de cada fuente y de sus dependencias. El importador conserva las etiquetas de los controles y utiliza el texto de ejemplo como nombre de emergencia para un campo que carece de etiqueta.

La búsqueda reconoce etiquetas inglesas como «pagination» y «context menu». La recomendación reconoce peticiones en castellano o en inglés y devuelve ambas versiones del motivo. Las descripciones, los nombres y los contenidos de cada plantilla conservan el idioma de autoría. El importador coteja las huellas exactas con las plantillas propias y las importadas, incluso si una de las fichas carece de miniatura. Cuando coinciden, da prioridad a la plantilla propia.

Spectre.css aporta autocompletado por teclado, comparación visual, un estado vacío que permite recuperar resultados, turnos por día y un panel lateral desplazable. Nordic Store aporta una página con carrusel, filtro de colecciones y contador de cesta, y un bloque de fichas ordenables por precio. Profile Card aporta un perfil con trabajos y datos de contacto desplegables. Los ejemplos conservan su atribución y usan datos ficticios y estilos locales vinculados a los tokens de Diseño.

Cuando una descripción pide varios controles, la recomendación favorece las plantillas que reúnen todos los controles reconocidos. La ficha de propuesta indica cuántos coinciden en `feature_coverage.matched` y cuántos ha reconocido en `feature_coverage.requested`. El motivo lo explica en castellano e inglés. La cobertura se calcula sobre los controles presentes en la fuente de la plantilla.

El importador descarga los archivos fijados por bloques y contrasta la huella SHA-256 completa antes de publicarlos en caché. Al reconstruir una ficha, sustituye su huella exacta y su comparación visual en el índice de duplicados.

Pure CSS layouts aporta una bandeja con panel de lectura, un manual con índice y una revista con temas filtrables. Materialize CSS aporta una bandeja de acciones, un selector de franja horaria, una muestra ampliable, un índice que sigue la sección visible y un control para mostrar u ocultar un valor. Las adaptaciones incluyen las hojas de estilo locales y los avisos BSD de tres cláusulas, MIT y Normalize.css. Cada variante aplica la paleta y la tipografía de Diseño a los controles de la ficha.

Una petición puede excluir controles reconocidos con expresiones como «sin gráficas ni diálogos» o «without charts or dialogs». La respuesta devuelve las claves detectadas en `excluded_features` y filtra las fichas que contienen esos controles. `feature_coverage` cuenta los controles solicitados en positivo. El motivo sigue disponible en los dos idiomas.

La huella exacta trata como equivalentes las declaraciones de tipo que designan un script clásico y las distintas grafías de un atributo booleano presente. Conserva la distinción entre scripts clásicos y módulos.

Shoelace aporta una mesa de revisión con espacio repartible entre dos paneles, una valoración de medio en medio y un conversor de tamaño de archivos. PatternFly aporta un selector de doble lista, edición en línea, avisos agrupados y un campo de cantidad con botones de incremento. Las adaptaciones usan controles HTML editables, datos ficticios y hojas de estilo locales. El importador admite ejemplos independientes fijados por versión y SHA-256, como los archivos de referencia de PatternFly, junto al paquete de estilos y la licencia.

Las claves de `excluded_features` se acompañan de `excluded_labels` en castellano y `excluded_labels_en` en inglés. Las tres listas tienen el mismo orden y longitud. Por ejemplo, «sin gráficos ni diálogos y en oscuro» devuelve las etiquetas «diálogo» y «gráfica» y conserva la petición de una variante oscura.

La deduplicación equipara las grafías explícita y abreviada de atributos booleanos como `required` u `open`. La comparación conserva estados iniciales distintos, incluida una sección abierta o cerrada y el valor de `aria-pressed`.

En inglés, «A page with a reading pane and unread message filter, without charts or dialogs» reconoce los dos controles de la bandeja y devuelve sus dos exclusiones.

Carbon aporta un registro con detalles por fila, un explorador de carpetas anidadas y tarjetas de selección exclusiva. Primer CSS aporta una ficha de revisión con cambio de estado, filtros con recuento y una lista con tamaño de página ajustable. Cada colección tiene referencias fijadas por versión, su hoja de estilo local y los avisos de licencia correspondientes.

Las exclusiones admiten listas separadas por comas. Por ejemplo, «sin gráficas, tablas ni diálogos, con panel de lectura» excluye los tres controles y conserva el panel de lectura como requisito. La comparación de duplicados conserva las diferencias de nombre y valor de los campos, la asociación de sus etiquetas y el destino de los controles que abren otra pieza.

En la mesa de revisión de Shoelace, los valores de la ficha se colocan debajo de sus etiquetas cuando se estrecha el panel. El ajuste conserva los identificadores de los controles y se instala al reimportar la revisión de la adaptación.

La hoja de estilo adaptada de Carbon indica que se retiraron las reglas de fuentes y las referencias a recursos externos. El proyecto conserva ese aviso y la licencia Apache al exportarse.

Clarity aporta una página con columnas configurables, apartados de valores plegables y ayuda contextual junto a un campo. Blueprint aporta una entrada de etiquetas, un editor con atajos locales y una página con niveles de navegación plegables. El importador guarda las hojas y sus avisos MIT y Apache. Clarity usa fuentes del sistema. Los proyectos de Blueprint conservan la hoja original y un aviso de adaptación junto a su código editable.

La recomendación reconoce exclusiones como «que no incluya gráficas» y «with no charts» o «don't include charts», además de las listas por comas. La deduplicación conserva el espacio del texto preformateado y de los valores iniciales de las áreas de texto. Normaliza los saltos de línea de Windows y Unix.

«Panel de cuentas de un banco con tabla de movimientos y filtros» propone Margen. Las fichas propias declaran sus funciones a partir del HTML vigente. Una tabla se reconoce como filtrable cuando un campo de filtro apunta a su identificador en la misma página. Las tres fichas HTML5 UP conservan el crédito, el enlace de origen y los avisos CC BY 3.0 al crear el proyecto y exportarlo.

UIkit aporta una cola con botones para mover tareas, un temporizador con pausa y una guía con navegación fija. Picnic CSS aporta una vista previa de imágenes del dispositivo, una ficha con pestañas que se recorren con las flechas y una pista que responde al foco y al puntero. Los dos orígenes conservan sus licencias MIT y hojas de estilos locales. La vista previa de imágenes usa el archivo seleccionado en el navegador. Las fichas ofrecen miniaturas y variantes de la biblioteca de Diseño en ambos tamaños.

«Un bloque para subir y bajar tareas» y «A block to reorder the queue» proponen la cola de UIkit. Los motivos en ambos idiomas indican el área solicitada cuando coincide con la ficha. La deduplicación también distingue el texto de una opción de formulario cuando ese texto determina el valor que se envía.

Framework7 aporta un selector de cantidades con total, una bandeja que permite archivar al deslizar y deshacer esa acción, y una cronología con filtros. Leaflet aporta un mapa esquemático con capas y una página que sincroniza marcadores con una lista de paradas. Los mapas usan datos inventados y funcionan sin un servicio de teselas. Cada proyecto conserva su hoja de estilos local y la atribución MIT o BSD-2-Clause.

La descripción admite nombres de estilo en inglés como «industrial look» y distingue «lista clara» de «en modo claro». Al comparar fuentes parecidas, se conservan las diferencias en límites, pasos, patrones, tipos de archivo aceptados y listas de sugerencias de los campos.

Charts.css aporta una gráfica con series seleccionables y otra con barras que alternan entre cantidades y porcentajes. Tabulator aporta una tabla que recalcula el total al editar las celdas y otra con grupos de filas plegables. Se incluyen las hojas de estilos locales y los avisos MIT.

«Una página con series de gráfica seleccionables sin tablas y en oscuro» propone la gráfica de series con Nocturno. La búsqueda reconoce las gráficas de Charts.css por su presentación aunque el HTML conserve los encabezados de los datos. «Sin modo oscuro» solicita una variante clara. La deduplicación conserva las asociaciones de las celdas con sus encabezados y el alcance de las filas y columnas.

Flatpickr aporta un calendario con selección de inicio y fin mediante ratón o teclado y un selector de semanas numeradas. Tufte CSS aporta un artículo con notas enlazadas al texto y un epígrafe con procedencia desplegable. Las fichas conservan los avisos MIT y usan las hojas de estilos locales. La adaptación de Tufte CSS emplea tipografías del sistema.

La búsqueda interpreta expresiones como «no quiero tablas» y «don’t use charts». «No quiero tablas ni gráficas y sí un selector de semana numerada» conserva el selector como requisito. La deduplicación distingue enlaces destinados a descargar, destinos de navegación y formularios con distintas opciones de envío.

noUiSlider aporta un intervalo de dos tiradores que filtra muestras por gramaje y un deslizador con marcas que ajusta el espaciado. Splide aporta un carrusel con miniaturas sincronizadas y un recorrido que empieza en pausa y se puede reproducir o avanzar a mano. Los proyectos conservan las hojas de estilos locales y los avisos MIT.

«A page with a range slider with two handles and no charts» propone el intervalo y excluye las gráficas. La comparación de fuentes distingue el orden de tabulación, la orientación y los límites accesibles del deslizador.

Pickr aporta un selector de opacidad con dos fondos y un degradado con dos paradas y ángulo editable. Simple Keyboard aporta un teclado de caracteres especiales que respeta el cursor y la selección, y un teclado numérico con borrado. Los proyectos conservan las hojas de estilos locales y los avisos MIT.

«Sin tabla con filtros» excluye las tablas filtrables y permite las tablas sencillas. «No slider with tick marks» excluye los deslizadores con marcas y permite los deslizadores de ángulo. Al comparar fuentes parecidas se conservan el modo de entrada, la acción indicada al teclado y la descripción hablada de los valores.

La recomendación da prioridad a las fichas que contienen alguno de los controles concretos solicitados. El formato inferido por la descripción ayuda a ordenar las opciones. El parámetro explícito `kind` limita la búsqueda al formato indicado.

Driver.js aporta una visita guiada de tres pasos que resalta distintas piezas y un campo que recibe el foco al mostrar su ayuda. Los proyectos conservan la hoja de estilos local y el aviso MIT. Tom Select aporta una búsqueda entre opciones agrupadas que reconoce palabras con o sin tilde y una selección múltiple que limita el cupo. Los proyectos conservan la hoja de estilos local y los avisos Apache-2.0.

«Teclado numérico con borrado», «con retroceso» y «con tecla de retroceso» identifican el mismo control. Si una ficha carece del control solicitado, la recomendación lo dice en castellano e inglés. Al comparar fuentes parecidas se conservan las asociaciones entre un campo y sus instrucciones, y los nombres de los grupos de opciones.

FilePond aporta una cola local que permite añadir archivos con el teclado o arrastrándolos, revisar su tamaño y retirarlos por separado. Su bloque de revisión comprueba la extensión CSV o TSV y un máximo de 2 MiB. IMask aporta un código de inventario que se formatea al escribir y una página que calcula superficie a partir de dos medidas decimales. Los cuatro proyectos conservan los avisos MIT. Las máscaras usan JavaScript local y la cola funciona en el navegador.

En inglés, «multi-select with a selection limit» identifica el control tanto con guion normal o tipográfico como con espacio. También se puede excluir con «but no». La deduplicación distingue la captura de archivos, la selección de directorios y las asociaciones de un campo con su mensaje de validación.

Panzoom aporta un plano que se amplía con botones o con Mayús y rueda, y que se desplaza mediante arrastre o flechas. También aporta dos vistas de muestras que comparten un control de aumento. Split.js aporta tres paneles cuyo ancho se reparte con dos separadores y dos paneles apilados para editar y previsualizar una nota. Los separadores admiten arrastre, flechas, Inicio y Fin. Los proyectos conservan los avisos MIT y el JavaScript local.

«A page with a pan and zoom floor plan, no stacked panels with adjustable height, charts or tables, in dark mode» mantiene el plano como requisito positivo y excluye los paneles apilados, las gráficas y las tablas. La comparación de fuentes distingue los atajos declarados y la prioridad de las regiones que anuncian cambios.

wavesurfer.js aporta un reproductor con forma de onda y puntos de escucha y un bloque para marcar y escuchar un fragmento. La muestra sonora se sintetiza en el navegador. JsDiff aporta una comparación de revisiones por palabras y un bloque que compara líneas ignorando opcionalmente los espacios al principio y al final. Los proyectos conservan los avisos BSD de tres cláusulas y el JavaScript local.

«Prescinde del comparador de revisiones por palabras», «omit», «skip» y «leave out» permiten pedir que se excluya un control. Las propuestas conservan los requisitos positivos y el estilo. La comparación de fuentes distingue los controles de reproducción, la precarga y la configuración de las pistas de subtítulos.

«Synchronized zoom for two views» y «three panes with adjustable dividers» identifican el aumento sincronizado y los separadores ajustables. Si la biblioteca carece de esas fichas, las propuestas indican que falta el control.
