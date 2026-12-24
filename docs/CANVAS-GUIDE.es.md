# Guía del Lienzo

El Lienzo es la mesa donde se monta una aplicación o una página: se ve la página real, se toca con tiradores y menús, y el agente trabaja sobre la misma página a la vez. [English](CANVAS-GUIDE.md) · [Referencia de API y MCP](APP_CANVAS.md)

<img src="screenshots/canvas-es.png" width="760" alt="El Lienzo con cuatro cambios que propone un agente, cada uno marcado sobre su elemento">

## Empezar

El Lienzo vuelve a la última aplicación abierta. Cuando no hay ninguna, o desde **Proyecto → Nueva aplicación**, hay tres caminos:

- **Elegir una plantilla.** La galería reúne aplicaciones, páginas y bloques en categorías con su recuento (Panel y datos, Tienda, Cuenta y acceso, Formularios…). Busca, filtra y baja: se cargan más solas. La ficha muestra la vista de escritorio y la de móvil, los estilos, el color de marca, el nombre y el idioma. **Crear y abrir en el lienzo** queda siempre a la vista y el doble clic en una plantilla la crea directamente.
- **Describir lo que quieres.** «Una caja de ritmos en modo claro, con color de marca #69fbd3, sin tablas» devuelve tres propuestas con sus motivos, los controles que cubren y los que has excluido.
- **Empezar en blanco.** **Añadir primera pieza** abre el cajón de piezas.

## La mesa

- **Modos.** **Seleccionar** (V) para tocar la página, **Navegar** (N) para usarla como un visitante y **Comentar** para anclar notas.
- **Cajón de piezas** a la izquierda y **panel** a la derecha, con Conversación (e historial), Diseño, Elementos, Tamaños, Cambios y Sitio. Se abren y cierran desde la barra.
- **Hablar** (el micrófono de la barra): pulsa y habla, o mantenlo pulsado. Lo entendido aparece en pasos y lo que cambia algo espera tu sí. Solo se muestra cuando hay un motor de voz disponible a través del Hub.
- **Zoom.** Ctrl + rueda, Ctrl con +, − y 0, o el menú del porcentaje. En una pantalla táctil, dos dedos acercan y mueven la página (desde 768 px de ancho). **Ajustar** encaja la página. El zoom no cambia el ancho CSS, así que los puntos de ruptura no se mueven.
- **Móvil al lado** abre la misma página a 390 px junto al lienzo. Los cambios aparecen en las dos vistas y un clic en cualquiera selecciona la misma pieza.
- **Revisar tamaños** (pestaña **Tamaños**) mide la portada guardada a 320, 390, 768 y 1440 px y localiza textos cortados, solapes y desbordamientos.

En un teléfono, los paneles son bandejas inferiores.

## Piezas

El cajón tiene tres pestañas:

- **Básicas:** botones, campos, textos, iconos, imágenes, tarjetas, barras, listas, tablas y zonas con scroll.
- **Bloques:** 336 bloques de la biblioteca (portadas, precios, menús, pies, tarjetas de producto, tablas, agendas, formularios de acceso, reproductores…). El bloque entra en la página abierta con su estructura, sus estilos y su comportamiento, y toma el papel, la tinta, el acento y la tipografía del proyecto. Desmarca **Con los colores del proyecto** para conservar los originales. Se adapta al hueco que le das, también dentro de una columna.
- **Mis piezas:** cualquier cosa que hayas guardado desde el menú de una selección. Sirven en cualquier proyecto y se pueden renombrar y borrar.

Pulsa una pieza para añadirla junto a la selección o arrástrala a su sitio. Con **Auto**, los botones, campos, iconos y textos entran en la selección, la barra superior va al principio de la página y las tarjetas, listas y bloques quedan debajo. **Antes**, **Dentro** y **Después** lo deciden a mano.

Ctrl+C, Ctrl+X y Ctrl+V copian, cortan y pegan la selección, también entre proyectos. Al borrar un bloque se van con él sus estilos y scripts.

## Seleccionar y mover

- Clic para elegir una pieza, Mayús + clic para añadir otras y **Selección rectangular** para rodear varias.
- El tirador de puntos anida y reordena: el contorno marca el contenedor y la línea, la posición. La cruceta desplaza la pieza con guías.
- **Elementos** muestra el árbol de la página. Ahí también se arrastra, y **Mover a otra capa…** hace lo mismo con teclado.
- Las flechas mueven un píxel y Mayús + flecha, diez. Supr borra, Ctrl+D duplica, Ctrl+Z deshace y Ctrl+Mayús+Z rehace.
- Doble clic en un texto para escribir en él.
- El botón derecho abre el menú de la pieza: copiar, guardar en Mis piezas, cambiar su aspecto o moverla.

## Cambiar el aspecto

Todo está en **Diseño**:

- **Forma y tamaño:** esquinas, píldora, círculo; ancho fijo, flexible o ajustado al contenido; scroll; anclar a la ventana o a otra pieza.
- **Aspecto y material:** relleno, borde, texto, degradados con sus dos extremos y el ángulo, y los colores del proyecto, que quedan vinculados al tema.
- **Cristal** en cinco variantes: esmerilado, transparente, lente (deforma lo que hay detrás en los bordes), con reflejos y tintado, con deslizadores de desenfoque, velo, reflejo y refracción. Además, mate, metal, papel, neón, relieve, contorno y aurora, y un brillo que sigue al puntero.
- **Textura:** plano, ondas, curvas de nivel o grafito.
- **Movimiento:** al aparecer (Aparecer, Subir, Izquierda, Derecha, Acercar, Enfocar, Destapar), al pasar el ratón (Levantar, Inclinar, Brillo, Hundir, Subrayar), sin parar (Flotar, Latido, Marquesina, Degradado) y con el scroll (Paralaje, Crecer, Avance). **Cascada** hace entrar uno tras otro los elementos de un contenedor. Cada ficha enseña su efecto al pasar por encima, y la duración, el retardo y la intensidad se ajustan con deslizadores. En **Navegar** la página se mueve como la verá un visitante.
- **Imagen y encuadre:** incrusta un archivo local, escribe su texto alternativo y ajusta el recorte.
- **Copiar estilo** y **Pegar estilo** repiten el aspecto de una pieza en otras.
- **Alinear y distribuir** ordena una selección de varias piezas.

**Tipografía** combina fuentes de títulos y de texto, y los colores del proyecto se pueden sacar de una imagen, una referencia o una marca.

## Trabajar con el agente

En **Conversación**, las órdenes frecuentes sobre lo seleccionado se aplican al momento y sin modelo:

- material y forma: «de cristal esmerilado», «hazlo de metal», «ponlo en píldora», «redondea las esquinas»
- tamaño: «hazlo más ancho», «300 px de ancho», «haz el tamaño flexible»
- sitio: «mete un scroll», «fija esto aquí», «pégalo arriba», «mete esto dentro de aquello», «pon estos botones en una fila a la derecha del título»
- piezas: «añade un botón dentro que diga Pagar», «añade una sección de precios debajo», «duplica esto», «bórralo»
- movimiento: «que aparezca al hacer scroll», «que entren en cascada», «que se levante al pasar el ratón», «más lento», «quítale el movimiento»

La respuesta dice lo que ha cambiado, por ejemplo «ancho 365 px → 754 px». Si el estilo se guarda pero no se nota, porque una regla de la página lo fija o la pieza ya estaba así, también lo dice. El resto de peticiones va al agente con la selección que tenías al enviarlas, y puedes seguir eligiendo otras piezas mientras trabaja: «esto» sigue siendo lo de antes. Su cursor, con nombre, se desplaza hasta lo que edita y los cambios de los dos aparecen en el mismo historial. Si los dos cambiáis la misma medida a la vez, al soltar puedes quedarte con la tuya o con la suya.

## Cambios que esperan tu visto bueno

De entrada, lo que un agente cambia se aplica directamente. En la pestaña **Cambios**, **Los cambios del asistente → Esperan tu sí** hace que cada cambio espere: el botón **Cambios por decidir** de la barra dice cuántos hay, cada uno va numerado sobre su elemento y la pestaña los reúne con su motivo y deja ver la página antes y después.

- **Conservar** (A) o **Descartar** (X) de uno en uno, o **Conservar todo** y **Descartar todo**. J y K pasan de uno a otro, y Z deshace la última decisión.
- Un cambio de otra página de la web dice de cuál es, y al elegirlo se abre esa página.
- Al descartar puedes decir por qué; el agente lo lee la próxima vez.
- Lo que conservas se guarda como una versión nueva, así que se deshace como cualquier otra.

**Crítica → Aspecto** también puede dejar aquí sus arreglos medidos, un cambio por fallo. Véase [Aspecto](LOOK.es.md).

## Guardar y llevarse el resultado

Cada cambio es una versión con su autor; lo que conservas de una vez, aunque toque varios archivos, es un solo paso. **Historial** permite deshacer un paso concreto o volver a una versión anterior, y **Comparar versiones** muestra las diferencias. **Exportar** genera un ZIP autónomo con los estilos, los bloques, las licencias, el movimiento y los datos, que funciona sin Vitruvius.
