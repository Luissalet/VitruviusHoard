<img src="app-icon.png" width="96" alt="">

# Vitruvius's Hoard

Banco de trabajo de software local: diseño de interfaces, documentación de API por versión exacta e ingeniería inversa en una sola app. [English](README.md)

<img src="docs/screenshots/gallery.png" width="760" alt="Galería de referencias">

## Qué es

Vitruvius's Hoard es el estudio de diseño y análisis de software de la familia Hoard. Tiene tres módulos nativos independientes: **Diseño** (biblioteca de diseño de interfaces, renderizado, crítica, tokens, movimiento, diagramas y proyectos de aplicación), **APIs** (documentación y comprobación de librerías Python por versión exacta) e **Ingeniería inversa** (análisis estático y dinámico de binarios, paquetes y capturas web). Un perfil nuevo activa Diseño y prepara la biblioteca incluida. Los automatismos y los otros módulos empiezan desactivados. En los siguientes arranques se respeta la configuración guardada.

Un espacio de trabajo raíz los une: un proyecto de diseño/código con una revisión exacta puede vincularse a entornos de API y a un proyecto de ingeniería inversa, y los resultados siguen indicando la revisión para la que se produjeron aunque el código se edite después. Los resultados guardados se pueden consultar con sus módulos desactivados. El banco de trabajo y las interfaces de Diseño y Babel se pueden usar en inglés y en castellano de España.

El trabajo con modelos de lenguaje usa solo el modelo global elegido a través de Faustus. Las claves de proveedor se quedan en Faustus, la selección sigue a Faustus cuando el Hub lo traslada a una Spark con «Ejecutar en» y no hay modelo local de reserva.

## Qué hace

### Biblioteca y reglas de diseño
- Desde un resultado local se puede abrir directamente su regla o fragmento. El buscador también puede consultar la memoria central con `family_memory_search` y abrir cada resultado en su aplicación, con la sección citada cuando existe.
- **Preparar biblioteca**, en el banco de trabajo, añade sin conexión los ejemplos de Diseño incluidos en la instalación e informa de lo que queda disponible. Se puede repetir para incorporar ejemplos incluidos que falten.
- Biblioteca consultable de criterios de diseño, estilos, paletas y parejas tipográficas, y una galería de referencias con colecciones, patrones HTML originales y galerías de diseño curadas que se pueden capturar como referencias.
- El patrón Controles de formulario incluye un desplegable con tokens, fecha y hora localizadas y un grupo de opciones accesible por teclado. Render lo propone cuando detecta un formulario. El lint de navegador avisa de los controles visibles que conservan la apariencia predeterminada en páginas con tokens.
- Los briefings devuelven borradores de texto para el ámbito, recetas de escaparate y tres direcciones de la biblioteca. Registra la dirección artística en Alternativas antes de construir el diseño. [Flujo de trabajo de Alternativas](docs/ALTERNATIVES.md)
- Registro de reglas de lint con motores estático, de navegador y visual, severidades, paquetes y textos en español. `design_lint` puede ejecutar solo el motor estático tras cada edición. El paquete de interacción comprueba teclado, foco y ARIA. Detecta controles sin nombre, manejadores de clic en elementos que no son controles y componentes incompletos para su rol. En el navegador, el recorrido de Tab detecta controles que solo se pueden manejar con el puntero y paradas sin indicador de foco visible. `design_critique` puntúa los problemas y devuelve el recorrido.
- En una captura de navegador, el lint mide las etiquetas de las acciones y la densidad de lectura en el área visible. Cuenta los saltos de línea explícitos de las etiquetas aunque se solapen sus cajas de texto. Renderiza cada paso visible de un formulario para comprobarlo. En capturas de Chromium, `design_lint` devuelve una muestra `rendered_fonts` con la primera familia declarada y las fuentes de la plataforma que dibujaron los glifos en el ancho mayor. Los objetivos táctiles pequeños incluyen selector y dimensiones. Pasa `tokens_id` para reconocer el fondo y las fuentes de títulos y cuerpo del sistema. Captura varios anchos para distinguir los títulos adaptables de otros tamaños fuera de escala.
- Crítica en tres niveles: Suelo (nunca se exime), Reflejo (se puede eximir con una justificación razonada) y Acabado (consejo). La puerta pasa solo sin hallazgos de Suelo ni de Reflejo abiertos; una revisión en contexto limpio da una segunda mirada nueva.
- Auditoría de «slop»: renderiza una página en ocho anchos por defecto y puntúa de 0 a 100 las señales de aspecto genérico de IA, con plan de arreglo y un briefing de dirección de diseño.
- El reparto bloquea los temas usados recientemente. Usa la misma semilla, historial y opciones de reparto, incluido el briefing, para reproducir la selección. La biblioteca de Diseño incluye 130 preajustes con tokens completos claro/oscuro y elementos de registro shadcn y admite importar un marco de Figma con un token de acceso personal.
- Tokens de diseño con paletas OKLCH, vista previa y exportación a CSS y Tailwind.
- Comprobación de elementos conservados y ensayo de página: guarda los enlaces, campos y manejadores de una página y verifica que un rediseño los mantiene.
- Una biblioteca de recetas de escaparate en `/showcase/` con páginas de referencia funcionales, prompts de reproducción y skills para agentes.
- Guías de desarrollo web moderno. Incluye 210 guías sobre funciones nativas de la plataforma web con buscador y lector, y un análisis del código que indica el sustituto nativo de cada patrón antiguo detectado. La crítica cita la guía junto al hallazgo.
- Estilos de controles en la biblioteca de recursos. Tres conjuntos MIT reúnen 28 controles listos para usar (Sakuga VFX de anime, Rubber Hose UI de los años treinta y Pixel Worlds de arte pixelado), cada uno con vista previa y pautas de uso. Se pueden añadir a un proyecto con su licencia. Hay también un conjunto de efectos de anime que se descarga bajo demanda con su atribución obligatoria. Véase [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).
- En el Lienzo, selecciona una pieza con fondo liso y abre **Diseño → Textura**. Elige plano, ondas, curvas de nivel o grafito. Puedes cambiar la tinta, ajustar la intensidad o quitar el patrón. La aplicación exportada incluye el dibujo. Consulta la [guía del Lienzo](docs/APP_CANVAS.md#background-textures).
- Biblioteca de recursos en `/craft/` con diez recetas de texturas con controles, diseños de cabecera, escenas 3D nativas con controles, reglas contra paneles genéricos, un índice de componentes 3D con licencia permisiva y una receta para crear una web de escaparate a partir de un modelo 3D con Blender. Se puede consultar mediante MCP. Véanse [docs/WEB-GUIDANCE.md](docs/WEB-GUIDANCE.md) y [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).

### Renderizado y comparación

La herramienta `render_preview` abre URL públicas o de bucle local y archivos HTML con sus recursos relativos. El resultado incluye la ruta y las dimensiones de cada captura. Las capturas de página completa abarcan hasta 16.000 píxeles CSS de altura por ancho y muestran la altura original, la capturada y si hubo recorte.
- Renderiza HTML o una URL en Chromium a capturas (varios anchos) y vídeo de desplazamiento; compara dos renders.
- Paridad visual: comparación en navegador congelado de un candidato con una referencia, pantalla a pantalla, con máscara de ruido.
- Rehacer compara con la referencia una copia estática a partir de una URL pública o una reconstrucción a partir de una URL o captura, con código descargable e informe. Cada ronda medida registra la paridad visual. Si se puede calcular la fidelidad, usa SSIM normalizado por pantalla y comprueba los títulos, enlaces, botones y campos conocidos de la referencia. La imagen de fidelidad, cuando está disponible, marca las mayores diferencias. Puedes fijar un objetivo de fidelidad y un número de rondas y reanudar el trabajo si hacen falta más.
- Un banco de reconstrucción versionado sobre páginas de referencia fijadas, con puntuaciones por versión, runtime y hash de código. Véase [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Diseño por alternativas comparables: criterios congelados, alternativas medidas, frontera de Pareto, ranking reponderable y decisión registrada. Una aplicación personalizada puede guardar la decisión en los metadatos del proyecto.

### Movimiento, diagramas y marcas
- Las composiciones de movimiento con línea de tiempo y plantillas se exportan como MP4 o HTML. El MP4 puede incluir eventos de sonido mezclados con un objetivo de -14 LUFS.
- Editor de diagramas con plantillas, conectores, grupos, deshacer/rehacer y revisiones; diagramas isométricos, perfiles de marca, biblioteca reutilizable de estilos de forma, importación de subconjuntos de Mermaid, Excalidraw y draw.io, y exportación a JSON, SVG, PNG, PDF o un lector HTML interactivo. Desde **Compartir diagrama** se puede copiar un enlace al documento o a una forma, guardarlo en un proyecto de Atlas y publicar una ficha en la memoria central. Véase [docs/DIAGRAM_EDITOR.md](docs/DIAGRAM_EDITOR.md).
- Auditoría de logotipos y hoja de pruebas: comportamiento en un color, contraste, legibilidad en tamaño pequeño y más, puntuado sobre 100.
- Auditoría SEO y GEO de sitios con indexabilidad, cabeceras de seguridad, web vitals, acceso de rastreadores de IA y plan de acción por fases. Véase [docs/SITE-AUDIT.md](docs/SITE-AUDIT.md).

### Proyectos de aplicación e instrumentos

En **Lienzo → Nueva aplicación → Portada ilustrada** puedes crear un cuaderno de campo. Elige Costa o Cumbres, compara dos variaciones y abre la que prefieras en el lienzo. El proyecto incluye su propio SVG. Con `app_cover_preview` puedes probar los diseños sin guardar. [Variaciones, edición y exportación](docs/APP_CANVAS.md#illustrated-covers).

Selecciona una imagen y abre **Diseño → Imagen y encuadre** para [incrustar un archivo local, escribir el texto alternativo y ajustar el encuadre](docs/APP_CANVAS.md#images-and-framing).

Usa **Exportar** en el lienzo o **Exportar aplicación** en Aplicaciones para generar un ZIP autónomo verificado. Puedes repetir la exportación para comprobar si es idéntica o verificar un archivo local sin subirlo. [Opciones y comprobación SHA-256](docs/APP_PROJECTS.md#standalone-output).

En **Lienzo → Revisar tamaños**, comprueba la portada guardada a 320, 390, 768 y 1440 px. Localiza la pieza de un aviso, prueba un ajuste hasta 480, 768 o 1024 px y aplícalo con deshacer. Vuelve a medir para comparar capturas con un separador móvil. El ZIP conserva los ajustes. [Uso, API y MCP](docs/APP_CANVAS.md#check-layout-at-different-widths).

En el lienzo, pulsa **Seleccionar → Selección rectangular** y arrastra alrededor de las piezas con el ratón o con el dedo. Al rodear una tarjeta entera se selecciona la tarjeta con su contenido. Mayús añade piezas a la selección y Esc cancela el gesto. Abre **Diseño → Alinear y distribuir** para ordenar el grupo. El agente recibe la misma selección.

Al empezar en blanco, **Añadir primera pieza** abre la paleta. La barra superior ocupa el ancho del lienzo y sigue visible al desplazarte. La zona con scroll trae filas de ejemplo. En móvil, abre **Proyecto** para acceder a las acciones del proyecto.

Al seleccionar una plantilla, el botón **Crear y abrir en el lienzo** queda a la vista mientras recorres la galería. Puedes cambiar el nombre, el idioma y el estilo antes de crearla. Cada propuesta indica si es una aplicación, una página o un bloque. Si ninguna incluye los controles pedidos, la galería muestra la cobertura y te permite elegir una base para adaptarla o cambiar la descripción.

En **Diseño → Aspecto y material**, las muestras del tema tienen nombres como **Acento** y **Ámbar claro**. En un degradado lineal de dos colores puedes elegir cada extremo y ajustar el ángulo con el deslizador. **Quitar degradado** deja visible el relleno de la pieza. **Deshacer** recupera los colores, la posición de las paradas y el ángulo.

Los materiales conservan el relleno, los degradados y el color del texto. Cristal añade un matiz frío en toda la superficie y un reflejo en el borde. Metal marca bandas de luz horizontales y Relieve suave ilumina un canto y sombrea el opuesto. Si el tema mantiene iguales el borde, la sombra y el filtro tras aplicar un acabado, el panel indica qué pieza conserva su aspecto. Si el agente cambia la misma altura o anchura que estás arrastrando, al soltar verás ambas medidas. Puedes mantener la tuya o recuperar la del agente.

En **Diseño → Aspecto y material**, una marca identifica el material de la pieza. Para editar varias en una pantalla táctil, abre **Elementos**, activa **Seleccionar varias capas** y toca cada capa que quieras añadir o quitar. En Diseño, un guion indica los materiales que solo tienen algunas piezas. **Quitar material** recupera los estilos de cada pieza y conserva los ajustes hechos después, como el radio o el color del texto.

Al pedir una plantilla puedes indicar qué controles quieres excluir. Por ejemplo, «una página sin gráficos, tablas ni diálogos, con panel de lectura y filtro de mensajes pendientes y en oscuro» busca una bandeja de lectura, muestra los tres tipos excluidos y cuenta los dos controles solicitados.

Al abrir un **Lienzo** vacío puedes elegir una plantilla en la galería, describir la aplicación para comparar tres propuestas con sus motivos o empezar en blanco con un clic. **Nueva aplicación** vuelve a este inicio desde un proyecto abierto. Si la plantilla contiene varias páginas, **Página de vista previa** permite inspeccionar cada una con el estilo elegido. La aplicación creada se abre por su portada. Desde **Aplicaciones** también puedes pulsar **Elegir plantilla con el agente** o utilizar los iniciadores clásicos.

El agente usa `app_project_canvas_operate` para modificar la selección de la persona o piezas identificadas por selector. Para elegir una plantilla dispone de `app_template_catalog_search`, `app_template_catalog_get`, `app_template_catalog_recommend` y `app_template_catalog_create`.

El selector **Idioma de la aplicación** guarda el idioma del proyecto y lo declara en el HTML de sus páginas. Los textos de muestra de cada plantilla conservan su idioma de origen y se pueden editar en el lienzo.

La ficha de una plantilla muestra sus funciones y la recomendación explica por qué encaja, en el idioma de la interfaz. Una vez en el lienzo, selecciona una pieza y abre **Diseño → Aspecto y material → Colores del proyecto**. Elige **Relleno**, **Borde** o **Texto** y pulsa una muestra. La pieza queda vinculada a ese color del tema y cambia con él. Con varias piezas seleccionadas se muestran los colores que comparten. En móvil, pulsa **Navegar** para cerrar la bandeja de edición y usar la aplicación.

En **Diseño → Insertar componente**, elige **Antes**, **Dentro** o **Después**. La guía muestra el nombre y la posición del destino. Pulsa la pieza que quieras añadir. Un campo o un botón admite piezas a ambos lados. Si hay varias piezas seleccionadas, la primera sirve de referencia. También puedes arrastrar directamente al destino. Al añadir, duplicar o borrar una pieza vecina en la vista previa, puedes seguir escribiendo en el campo que tenías abierto.

Arrastra el tirador de puntos de la selección hasta la pieza de destino. El contorno marca el contenedor y la línea muestra dónde quedará la pieza. El destino lleva la misma leyenda que en Elementos. Un clic justo al lado del borde selecciona la tarjeta más cercana. Suelta cuando veas **Dentro de**, **Antes de** o **Después de**. Puedes hacer el mismo movimiento en **Elementos**. En una pantalla táctil, mantén el tirador cerca del extremo de la lista para recorrer más capas. Para desplazar la pieza libremente utiliza la cruz de flechas o mantén Alt al empezar el arrastre.

**Deshacer** y **Rehacer** están junto a los modos del lienzo. Ctrl+Z (⌘Z en Mac) deshace desde la barra o desde la vista previa. Ctrl+Mayús+Z rehace el cambio. Al escribir en un campo, esos atajos actúan sobre su texto. El material **Cristal** aplica un reflejo translúcido y la forma **Píldora** reserva espacio interior para el texto de una tarjeta. En **Aplicaciones**, abre el proyecto y pulsa **Borrar proyecto…** para confirmar el borrado definitivo.

Para mover una selección sin arrastrarla, abre **Elementos → Mover a otra capa…**. Elige **Dentro de**, **Antes de** o **Después de**. Al recorrer las capas con el puntero o las flechas, una guía en el lienzo muestra dónde quedará la pieza. Pulsa la capa o usa Intro para colocarla y Esc para cancelar. Al mover un campo identificado dentro de la misma página, el borrador y su validación siguen activos en la vista previa.

En **Seleccionar**, pulsa una pieza para mostrar sus tiradores. Arrastra la pieza hasta otra para colocarla antes, después o dentro; la marca muestra el destino. La cruceta de la barra flotante la desplaza con guías. El menú contextual abre Diseño, la paleta y las capas. En Diseño puedes cambiar forma, relleno, borde, material, tipografía y espaciado, ajustar el tamaño al contenido o hacerlo flexible, activar scroll y anclar a la ventana o a otra pieza. En Texto y espaciado puedes cambiar el margen o el relleno en todos los lados o en uno solo. «Varios» indica que los lados seleccionados tienen medidas distintas. Durante un ajuste con deslizador, Escape descarta el gesto. Deshacer y Rehacer recorren los cambios guardados en orden, incluidos los del agente. La paleta admite clic y arrastre. El árbol de Elementos permite mover piezas entre contenedores.

Usa Mayús + clic para seleccionar varias piezas y alinearlas o distribuirlas. Las flechas las mueven un píxel y Mayús + flecha las mueve diez. Supr borra, Ctrl/Cmd + D duplica y Ctrl/Cmd + Z deshace; añade Mayús para rehacer. Mayús al iniciar un arrastre de tamaño o margen conserva la opción de editar la regla de estilo compartida. Los cambios de la persona y del agente aparecen en el mismo historial.
- Copia la dirección de una aplicación para usarla en otra ficha. Publica su ficha en la memoria central con `app_project_publish` para encontrarla por nombre o descripción y abrirla por su dirección. Desde la ficha también se puede crear y abrir un proyecto compartido en Atlas con `app_project_workspace`, que conserva un enlace de vuelta.
- Proyectos de código de aplicación con plantillas, acciones tipadas, vistas previas locales propias con un modo Comentar que ancla notas en los elementos para que el agente las vea, resuelva, conteste o descarte, un modo Seleccionar que entrega al agente los elementos elegidos, comprobador funcional de páginas y exportación autónoma. Los elementos de la vista previa enlazan con su fuente HTML y admiten edición con comprobación de revisión y deshacer. Ajusta el tamaño y el espaciado con tiradores y edita el texto literal sobre la vista previa. Los proyectos se pueden archivar y restaurar con sus versiones y datos. Véase [docs/APP_PROJECTS.md](docs/APP_PROJECTS.md). El puente del App Dock permite al agente leer la vista previa abierta y actuar con un cursor con nombre. Véase [docs/APP_CANVAS.md](docs/APP_CANVAS.md).
- Al crear una aplicación, el nombre es obligatorio y la descripción es opcional. **Reservas** pide de 1 a 100 opciones, cada una con nombre y categoría y una descripción opcional. **Tablero de trabajo**, **Biblioteca de referencias**, **Inventario** y **Página estática** no requieren datos iniciales adicionales. Los errores de creación se muestran en el formulario, en el idioma de la interfaz.
- Las aplicaciones personalizadas permiten declarar varias colecciones tipadas, relaciones y acciones atómicas con deshacer en SQLite. Su API está disponible en la vista previa, la exportación autónoma y las herramientas del agente.
- El Lienzo reúne los modos en una barra y el panel lateral muestra la conversación del proyecto, los pasos del agente, los elementos de la página, los comentarios anclados y el historial con autor y deshacer por cambio de código. El modo enfoque pliega la navegación y el panel se recoge por separado. El [bucle de crítica de aplicaciones](docs/APP_CRITIQUE_LOOP.md) muestra la mejor revisión, la nota y los criterios que han cambiado.
- `app_project_patch` admite `occurrence` (empezando en 1) cuando un literal se repite. Una coincidencia ambigua da el recuento exacto, hasta diez líneas de contexto y una entrada `retry_with` lista para reenviar con la aparición elegida. Un control de formulario sin nombre se puede quitar por su etiqueta única (`label:`), y el resto del formulario sigue protegido. El historial nombra al agente de cada paso, también en las retiradas de controles, y marca como del asistente las ediciones que confirma el relé del servidor. Un único reemplazo también puede enviarse plano (`file`, `old`, `new`), y un `null` explícito en un campo opcional cuenta como omitido. Deshacer un paso antiguo nunca pisa una edición posterior: si lo haría, no cambia nada y un 409 indica las rutas en conflicto. Tras deshacer un paso, el siguiente «Deshacer» sigue disponible. Al detener o reemplazar una vista previa, la app intenta retirar su copia temporal de código.
- El panel de Faustus sabe qué espacio de datos edita gracias a `app_copilot_space_get` por la conexión MCP nativa. `GET /design/api/app-projects/{id}/panel-tools` consulta los últimos informes de herramientas de un proyecto. Indican si el panel ofreció las herramientas de edición del Lienzo y el motivo cuando no lo hizo. El campo `edit_shapes` describe las llamadas de edición rechazadas o cortadas sin guardar su texto.
- La vista previa abierta se actualiza al editar o deshacer cambios en el código y resalta brevemente los elementos modificados. El cursor con nombre del agente se desplaza al elemento antes de editarlo. Con el movimiento reducido, solo se muestra el resalte.
- **Comparar versiones** (`app_project_compare`), en la ficha de una aplicación, muestra los archivos añadidos, modificados o eliminados y permite leer los cambios de cada uno o crear una variante independiente desde la versión de destino con `app_project_variant`.
- **Abrir en pestaña**, en Aplicaciones, muestra la vista previa activa a todo el ancho del navegador. El enlace del proyecto resuelve el puerto vigente tras cada reinicio.
- El asistente de transferencias opcional muestra la respuesta al momento y la lee completa por bloques en el idioma elegido, con una voz por conversación. [Asistente de transferencias](docs/APP_TRANSFER_ASSISTANT.md)
- Añade un asistente de voz a un formulario existente con `app_project_add_voice_assistant`. El esquema vincula lo dicho con los campos y la vista previa muestra la respuesta, los servicios de cada turno y el tiempo hasta el primer audio. [Asistente de voz para formularios](docs/APP_VOICE_ASSISTANT.md)
- Fábrica de instrumentos: una especificación tipada de entradas, fórmulas y salidas se convierte en un proyecto de aplicación con pruebas generadas y una exportación autónoma solo con la biblioteca estándar, más un explicador. Véase [docs/INSTRUMENTS.md](docs/INSTRUMENTS.md).
- Comprobador de protocolos: explora todos los entrelazados de un protocolo pequeño y acotado, comprueba invariantes e interbloqueos y devuelve el contraejemplo más corto con un archivo pytest que lo reproduce.

### APIs (Babel)
- Indexa paquetes Python por versión exacta, responde consultas y comprueba código contra el entorno elegido, con docsets, idiomas y Ask the docs.
- Ensayo de actualización de dependencias: indexa las versiones actual y destino en una carpeta aislada, compara la superficie de la API y clasifica cada uso en un proyecto como roto, en riesgo o correcto.

### Ingeniería inversa (Theseus)
- Proyectos, artefactos, hallazgos, escenarios, comparaciones, sesiones nativas, grabaciones y evidencia portátil que sigue siendo legible tras importarla, sin los archivos originales.
- Análisis de binarios: consultas de solo lectura y ejecución explícita de comandos, inspección con herramientas GNU, estructura ELF, símbolos y contexto nativo, paquetes y recursos de Android, miembros .NET, código Electron, firmware, snapshots de Flutter/Dart, WebAssembly, capturas de paquetes y sesiones con editores en vivo.
- Capturas web: bytes de scripts y mapas de fuentes, capturas de procesos con servicios declarados y comprobaciones de reconstrucción por escenarios.
- Taller de equivalencia: suites de comandos de referencia/candidato comparadas en sandboxes nuevos e idénticos, pruebas de propiedades con reducción, banco de reglas con comprobaciones ejecutables, secuencias con estado contra un servicio HTTP real y taller causal de rendimiento.
- El alcance implementado y las lagunas conocidas están en [docs/THESEUS-COVERAGE.json](docs/THESEUS-COVERAGE.json) y en la [sincronización de código](docs/THESEUS-SYNC.md); el módulo cubre lo que ese inventario declara.

## Cómo ejecutarlo

Requiere Python 3.11 o posterior. Para compilar la interfaz de Diseño se necesita Node 22.13 o posterior. Usa Node 22.19 o posterior para el núcleo de análisis.

```bash
pip install -e .
npm ci && npm run build     # también en babel_client/ y en software_native/engine/
python -m vitruvius_hoard   # http://127.0.0.1:5191
```

- `VITRUVIUS_PROFILE_DIR` indica el perfil que contiene `design/`, `babel/`, `theseus/` y `software-links.db`. Desde una copia del código se usa `data/` por defecto. El paquete instalado usa `%LOCALAPPDATA%/VitruviusHoard/data`, o `~/.local/share/VitruviusHoard/data` si `LOCALAPPDATA` no está definida. `--data-dir` tiene prioridad sobre la variable de entorno.
- Define el puerto preferido con `VITRUVIUS_PORT` o dale prioridad a `--port`. Con `PORT_STRICT=1`, el arranque falla si otro programa ocupa el puerto solicitado. Si la app ya está en marcha en ese puerto, el comando lo indica y termina con éxito. `VITRUVIUS_TOKEN_FILE` indica el fichero del token del propietario de la app.
- El extra `[render]` instala la integración de renderizado con Chromium. Necesita un navegador disponible. Usa `VITRUVIUS_BROWSER_CHANNEL` para probar primero un canal y `VITRUVIUS_RENDER_TIMEOUT_S` para ajustar el plazo de renderizado (45 s por defecto). La exportación MP4 necesita un codificador de vídeo. Los extras `[vectors]`, `[runtime]` y `[sound]` aportan embeddings locales, integración con Frida y procesamiento de sonido. Véase la [guía del espacio de trabajo](docs/SOFTWARE-WORKSPACE.es.md).

## Conexión con Faustus y el Hoard Hub

El manifiesto declara relevos de producción del briefing de producción al briefing de interfaz, y de una página web a capturas en varios anchos.

- `faustus-plugin.json` es el manifiesto del plugin (URL por defecto `http://127.0.0.1:5191`, salud en `/api/health`).
- `python -m mcp_server` lista los esquemas de herramientas nativas (diseño, documentación de API e ingeniería inversa) y las herramientas comunes. El catálogo nativo se puede consultar antes de arrancar la app y sin abrir los almacenes de los módulos. Configura `VITRUVIUS_URL` con la dirección de la app en marcha. El catálogo HTTP se consulta con `GET /api/agent/tools` y las herramientas se llaman con `POST /api/agent/call`. La API, MCP y la interfaz comparten manejadores. Para llamar a una herramienta nativa, su módulo debe estar activo. Gestiona los módulos en el banco de trabajo, en `/`, y abre sus editores en `/design/`, `/babel/` y `/theseus/`. Véanse [docs/SOFTWARE-API.md](docs/SOFTWARE-API.md) y [docs/NATIVE-CONNECTIONS.md](docs/NATIVE-CONNECTIONS.md).
- El panel común de Faustus está disponible dentro de la app: el lanzador común tal cual, con lo propio del lienzo en vivo (panel integrado, destino, renombrar, progreso, contexto de la fuente, diario de ediciones, parada confirmada) añadido mediante sus puntos de extensión de página en `vitruvius_hoard/copilot_canvas_page.py`. Su lectura de identidad (`/design/api/copilot/info`) contesta de memoria; la comprobación del destino va aparte. Cada petición del panel queda ligada al proyecto y al turno de los que salió, reanudar y parar van al servidor de Faustus que abrió el turno, y el relé espera hasta 300 s a que Faustus admita un turno y lo suelta en cuanto el navegador se desconecta.
- La app lleva skills de la biblioteca de la familia para los agentes conectados (bucle de diseño, interfaz sin «slop», accesibilidad, autoría de diagramas, consulta de documentación, análisis de impacto de código, flujo de ingeniería inversa y otras). Cuando las skills están habilitadas y el puente las encuentra en su copia local, ofrece `skills_list` y `skill_read` para listarlas y leerlas y `skills_library` y `skills_assign` para buscarlas y asignarlas. Puedes elegir las skills desde la página de Diseño en `/design/api/agent/skills/page`.

<details>
<summary>Catálogo MCP de diseño</summary>

`design_library_prepare`, `design_library_undo`, `design_search`, `design_brief`, `design_rules`, `styles_search`, `palettes_search`, `fonts_search`, `render_preview`, `design_lint`, `design_critique`, `page_assay`, `render_compare`, `tokens_generate`, `tokens_get`, `tokens_list`, `tokens_preview`, `tokens_delete`, `app_templates`, `app_project_create`, `app_project_list`, `app_project_get`, `app_project_update`, `app_project_patch`, `app_project_add_voice_assistant`, `app_project_refresh_voice_assistant`, `app_project_change_undo`, `app_project_undo`, `app_project_critique_round`, `app_project_critique_round_undo`, `app_project_critique_loop`, `app_project_archive`, `app_project_delete`, `app_project_edit_source`, `app_project_edit_template_data`, `app_project_source_count`, `app_project_preview`, `app_project_selection`, `app_project_comments`, `app_project_comment_ack`, `app_project_comment_resolve`, `app_project_comment_reply`, `app_project_comment_dismiss`, `app_project_comment_undo`, `app_project_canvas_edit`, `app_project_canvas_view`, `app_project_canvas_act`, `app_project_export`, `app_project_render`, `app_project_call`, `app_copilot_space_get`, `app_transfer_assistant_assets`, `reference_collections`, `reference_import_collection`, `design_patterns`, `design_pattern`, `reference_add`, `reference_search`, `reference_get`, `reference_delete`, `design_galleries`, `design_gallery_ingest`, `sources_list`, `source_add`, `source_ingest`, `source_status`, `vitruvius_status`, `motion_templates`, `motion_save`, `motion_list`, `motion_get`, `motion_render`, `motion_sound_plan`, `motion_sound_render`, `site_audit`, `site_audit_reports`, `mark_audit`, `mark_test_sheet`, `mark_reports`, `diagram_style_list`, `diagram_style_get`, `diagram_style_save`, `diagram_style_remove`, `diagram_style_apply`, `diagram_atlas_projects`, `diagram_document_link`, `diagram_document_publish`, `diagram_document_list`, `diagram_document_get`, `diagram_document_save`, `diagram_document_edit`, `diagram_document_undo`, `diagram_document_history`, `diagram_document_compare`, `diagram_document_import`, `diagram_types`, `diagram_render`, `diagram_get`, `diagram_list`, `diagram_delete`, `diagram_brand_onboard`, `diagram_brands`, `diagram_brand_delete`, `page_check`, `design_rules_list`, `theme_list`, `theme_deal`, `theme_check`, `theme_memory`, `page_kept`, `design_slop_audit`, `design_direction_brief`, `design_preset_list`, `design_pick_themes`, `design_preset_apply`, `design_figma_import`, `protocol_check`, `design_alternatives_create`, `design_alternatives_list`, `design_alternatives_get`, `design_alternatives_add`, `design_alternatives_evaluate`, `design_alternatives_criteria`, `design_alternatives_analyze`, `design_alternatives_decide`, `instrument_create`, `instrument_list`, `instrument_get`, `instrument_update`, `instrument_compute`, `instrument_explain`, `instrument_check`, `instrument_export`, `visual_parity`, `visual_parity_get`, `visual_parity_list`, `visual_parity_delete`, `remake_start`, `remake_get`, `remake_list`, `remake_code`, `remake_continue`, `remake_fidelity`, `remake_stop`, `remake_delete`, `benchmark_catalog`, `benchmark_start`, `benchmark_get`, `benchmark_list`, `benchmark_compare`, `benchmark_stop`, `benchmark_resume`

</details>

- El banco de trabajo ofrece `software_modules`, `software_module_set`, `software_projects`, `software_project_read`, `software_references`, `software_environment_link`, `software_check`, `software_inspect`, `software_analysis_start` y `software_result_retain`. Para deshacer un ajuste de módulo, vuelve a llamar a `software_module_set` con los valores de `previous`.
- Las bibliotecas de referencia ofrecen `showcase_recipes`, `showcase_recipe`, `showcase_source`, `showcase_remake`, `web_guide_search`, `web_guide_read`, `web_legacy_scan`, `craft_search`, `craft_read`, `craft_page`, `craft_model_site`, `ui_set_install` y `ui_set_fetch`.
- El [catálogo nativo](vitruvius_hoard/software/catalog.json) contiene todos los esquemas de herramientas de Diseño, Babel y Theseus.
- Comparación con Mopple's Hoard (solo la lectura de `design_search` y de `docs_search` de Babel): el ajuste `knowledge_backend` (`PUT /api/settings`, cuerpo `{"knowledge_backend": "local"|"shadow"|"mopple"}`) vale `local` por defecto y no cambia nada. Con `shadow` la respuesta local sale exactamente igual y, en un hilo de fondo, se hace la misma pregunta a Mopple's Hoard restringida a la app de origen `vitruvius`; la comparación (ids de documentos y reglas, solape, tiempos, nunca texto) se anota en `mopple-shadow.jsonl` en la carpeta de datos (últimas 2000 líneas) y el bloque `knowledge` de `/api/health` y `/api/status` informa de backend, comparaciones, solape medio, errores y comparaciones descartadas. `mopple` se comporta como `shadow` por ahora: Mopple todavía no responde. El módulo Babel tiene el mismo ajuste por separado, guardado en sus propios ajustes (`GET`/`PUT /babel/api/settings`, mismo cuerpo), para su búsqueda de documentación (`docs_search` y `GET /api/search`): en `shadow` la pregunta va a Mopple restringida a la app de origen `babel` y una vez por cada biblioteca que podía responder (primero las de los resultados locales, como mucho 8), con el ámbito `babel:[ecosistema, nombre, versión]` en que el importador guardó sus entradas; la comparación (ids `entry:<id>`, solape, ámbitos preguntados, tiempos) va a `mopple-shadow.jsonl` en la carpeta de datos de Babel y el bloque `knowledge` sale en `/babel/api/health`. El manifiesto nombra ambas rutas en `x-family.status_path` (carriles `design` y `docs`), así que el panel de memoria central del Hub las lee directamente; un módulo apagado responde 409 ahí y no se arranca.
- Relacionado en la familia: la página de un proyecto de diseño (Aplicaciones, no el lienzo en vivo ni la vista previa) tiene una sección plegable con lo que saben las otras aplicaciones de la familia sobre ese proyecto, agrupado por aplicación; cada entrada abre el sitio exacto en su aplicación. La página solo nombra el proyecto (`GET /design/api/app-projects/{id}/related`, `.../related/open`; el elemento en `/design/api/family/related.js`); el servidor arma la consulta con el nombre del proyecto y los primeros 400 caracteres de su descripción (a la memoria solo llegan el nombre y hasta 8 palabras distintivas, nunca las páginas, estilos ni código del proyecto), pregunta siempre en la esfera personal (se ignora lo que la página mande como `title`, `text` o `scope`) y deja fuera esta aplicación y los módulos que aloja (`vitruvius`, `babel`). Un proyecto desconocido o archivado responde 404 sin preguntar. Si la memoria está caída o tarda, aparece en 1,5 s un aviso discreto con botón para reintentar.
- Enlaces de la familia: las direcciones `hoard://app/tipo/id` escritas en el encargo de un proyecto (bajo su nombre) y en notas, descripciones y textos de reglas de la biblioteca se convierten en enlaces compactos «app · título» que abren el sitio exacto en la app dueña (rutas del módulo de diseño: `GET`/`POST /design/api/family/open`, `GET /design/api/family/open/describe`, `GET /design/api/family/uri-links.js`). Una dirección de un módulo apagado (`/design/…`, `/babel/…`, `/theseus/…`) abierta en el navegador muestra una página breve que lo explica y ofrece «Activar … y abrir» (un clic explícito; después se abre la misma dirección, con su almohadilla); las llamadas a la API siguen respondiendo el JSON 409. En el móvil la biblioteca de diseño ya no desborda en horizontal y la interfaz de documentación convierte su barra lateral en un carril de iconos. Las direcciones también abren y resaltan proyectos, fichas de la biblioteca de Babel y conjuntos de documentación.
- Abrir por URI: un resultado de la memoria central abre aquí el elemento exacto. El manifiesto declara `x-family.open` (12 patrones: en diseño `source`, `document` con su pasaje `section:`, `style`, `palette`, `font-pairing`, `rule` y `project`; en Babel `document` con su localizador `symbol:`, `library` y `docset`) hacia `/design/#/open?uri=` o `/babel/#/open?uri=`, que preguntan a `GET /design/api/open` / `GET /babel/api/open` (solo lectura; la memoria nombra los elementos con un SHA-256 de su identidad, así que el módulo recalcula esos nombres sobre sus propias filas, con caché que se rehace al fallar) y saltan al elemento: la ficha de biblioteca `#/library/item?kind=&id=&chunk=` (`GET /design/api/library/item`, con el pasaje marcado y a la vista), el panel de la entrada en Buscar o la fila marcada en Librerías/Docsets. Si el módulo de diseño está apagado responde 409 en vez de la página.

## Pantallas

<details>
<summary>Capturas</summary>

<img src="docs/screenshots/gallery.png" width="420" alt="Galería"> <img src="docs/screenshots/library.png" width="420" alt="Biblioteca">
<img src="docs/screenshots/critique.png" width="420" alt="Crítica"> <img src="docs/screenshots/tokens.png" width="420" alt="Tokens">

</details>

## Estructura del proyecto

| Ruta | Contenido |
| --- | --- |
| `vitruvius_hoard/` | Paquete Python: API, herramientas de diseño, renderizado, crítica, diagramas, bancos de pruebas, guías web (`webguide/`) y biblioteca de recursos (`craft/`) |
| `client/` | Interfaz React/Vite |
| `babel_client/`, `babels_hoard/` | Módulo de documentación de API |
| `theseus/`, `software_native/` | Módulo de ingeniería inversa y motor de análisis en Node |
| `mcp_server.py` | Puente MCP por stdio |
| `faustus-plugin.json` | Manifiesto del plugin de Faustus |
| `docs/` | Documentación de referencia |
| `provenance/` | Inventario de orígenes y licencias |
| `tests/`, `babel_tests/`, `theseus_tests/` | Pruebas |

## Desarrollo

Instala el extra `[dev]` para las pruebas de Python. Ejecuta cada suite desde la raíz del repositorio.

```bash
python -m pytest -q
python -m pytest -q babel_tests
python -m pytest -q theseus_tests
```

Licencia: véanse `LICENSE`, `NOTICE` y `THIRD_PARTY_NOTICES.md`.
