<img src="app-icon.png" width="96" alt="">

# Vitruvius's Hoard

Banco de trabajo de software local: diseño de interfaces, documentación de API por versión exacta e ingeniería inversa en una sola app. [English](README.md)

<img src="docs/screenshots/gallery.png" width="760" alt="Las aplicaciones hechas en Vitruvius">

## Qué es

Vitruvius's Hoard es el estudio de diseño y análisis de software de la familia Hoard. Tiene tres módulos nativos independientes: **Diseño** (biblioteca de diseño de interfaces, renderizado, crítica, tokens, movimiento, diagramas y proyectos de aplicación), **APIs** (documentación y comprobación de librerías Python por versión exacta) e **Ingeniería inversa** (análisis estático y dinámico de binarios, paquetes y capturas web). Un perfil nuevo activa Diseño y prepara la biblioteca incluida. Los automatismos y los otros módulos empiezan desactivados. En los siguientes arranques se respeta la configuración guardada.

Un espacio de trabajo raíz los une: un proyecto de diseño/código con una revisión exacta puede vincularse a entornos de API y a un proyecto de ingeniería inversa, y los resultados siguen indicando la revisión para la que se produjeron aunque el código se edite después. Los resultados guardados se pueden consultar con sus módulos desactivados. El banco de trabajo y las interfaces de Diseño y Babel se pueden usar en inglés y en castellano de España.

El trabajo con modelos de lenguaje usa solo el modelo global elegido a través de Faustus. Las claves de proveedor se quedan en Faustus, la selección sigue a Faustus cuando el Hub lo traslada a una Spark con «Ejecutar en» y no hay modelo local de reserva.

## Qué hace

### Biblioteca y reglas de diseño

Las búsquedas de diseño y de documentación admiten `knowledge_backend` por módulo. Elige `local` para buscar en el índice local, `shadow` para comparar en segundo plano o `mopple` para recuperar coincidencias centrales con pasajes, símbolos y citas locales vigentes. Si falla la consulta central, ambas búsquedas conservan los resultados locales.
- Desde un resultado local se puede abrir directamente su regla o fragmento. El buscador también puede consultar la memoria central con `family_memory_search` y abrir cada resultado en su aplicación, con la sección citada cuando existe.
- **Preparar biblioteca**, en el banco de trabajo, añade sin conexión los ejemplos de Diseño incluidos en la instalación e informa de lo que queda disponible. Se puede repetir para incorporar ejemplos incluidos que falten.
- Biblioteca consultable de criterios de diseño, estilos, paletas y parejas tipográficas, y una galería de referencias con colecciones, patrones HTML originales y galerías de diseño curadas que se pueden capturar como referencias.
- El patrón Controles de formulario incluye un desplegable con tokens, fecha y hora localizadas y un grupo de opciones accesible por teclado. Render lo propone cuando detecta un formulario. El lint de navegador avisa de los controles visibles que conservan la apariencia predeterminada en páginas con tokens.
- Los briefings devuelven borradores de texto para el ámbito, recetas de escaparate y tres direcciones de la biblioteca. Registra la dirección artística en Alternativas antes de construir el diseño. [Flujo de trabajo de Alternativas](docs/ALTERNATIVES.md)
- Registro de reglas de lint con motores estático, de navegador y visual, severidades, paquetes y textos en español. `design_lint` puede ejecutar solo el motor estático tras cada edición. El paquete de interacción comprueba teclado, foco y ARIA. Detecta controles sin nombre, manejadores de clic en elementos que no son controles y componentes incompletos para su rol. En el navegador, el recorrido de Tab detecta controles que solo se pueden manejar con el puntero y paradas sin indicador de foco visible. `design_critique` puntúa los problemas y devuelve el recorrido.
- En una captura de navegador, el lint mide las etiquetas de las acciones y la densidad de lectura en el área visible. Cuenta los saltos de línea explícitos de las etiquetas aunque se solapen sus cajas de texto. Renderiza cada paso visible de un formulario para comprobarlo. En capturas de Chromium, `design_lint` devuelve una muestra `rendered_fonts` con la primera familia declarada y las fuentes de la plataforma que dibujaron los glifos en el ancho mayor. Los objetivos táctiles pequeños incluyen selector y dimensiones. Pasa `tokens_id` para reconocer el fondo y las fuentes de títulos y cuerpo del sistema. Captura varios anchos para distinguir los títulos adaptables de otros tamaños fuera de escala.
- Crítica en tres niveles: Suelo (nunca se exime), Reflejo (se puede eximir con una justificación razonada) y Acabado (consejo). La puerta pasa solo sin hallazgos de Suelo ni de Reflejo abiertos; una revisión en contexto limpio da una segunda mirada nueva.
- Auditoría de clichés: renderiza una página en ocho anchuras por defecto y puntúa de 0 a 100 las señales de aspecto genérico, con plan de arreglo y un encargo de dirección de diseño.
- **Revisión de aspecto:** mide una URL, una aplicación, un HTML o una captura en el DOM y en la imagen, sin modelo, y devuelve cada fallo con su elemento, su sitio, su medida y su arreglo, enmarcado en la captura. En una aplicación, cada fallo que se corrige en una línea se convierte en un cambio que conservas o descartas en el lienzo. Véase [Aspecto](docs/LOOK.es.md).
- **El sistema de diseño de la familia:** valores, reglas, 18 piezas y cuatro pantallas de partida, leídos del tema que comparten todas las apps. Una aplicación nueva puede nacer de una de esas pantallas y una que ya existe puede ponerse el tema. Véase [Aspecto](docs/LOOK.es.md#el-sistema-de-diseño-de-la-familia).
- El reparto bloquea los temas usados recientemente. Usa la misma semilla, historial y opciones de reparto, incluido el briefing, para reproducir la selección. La biblioteca de Diseño incluye 130 preajustes con tokens completos claro/oscuro y elementos de registro shadcn y admite importar un marco de Figma con un token de acceso personal.
- Tokens de diseño con paletas OKLCH, vista previa y exportación a CSS y Tailwind.
- Comprobación de elementos conservados y ensayo de página: guarda los enlaces, campos y manejadores de una página y verifica que un rediseño los mantiene.
- Una biblioteca de recetas de escaparate en `/showcase/` con páginas de referencia funcionales, prompts de reproducción y skills para agentes.
- Guías de desarrollo web moderno. Incluye 210 guías sobre funciones nativas de la plataforma web con buscador y lector, y un análisis del código que indica el sustituto nativo de cada patrón antiguo detectado. **Revisar todos los Hoards** (`/craft/#todos`, `web_legacy_family_scan`) pasa ese análisis por todos los repositorios Hoard y Faustus en medio minuto y muestra los patrones de cada app, los peores ficheros y los totales de la familia; el último informe se guarda. La crítica cita la guía junto al hallazgo.
- Estilos de controles en la biblioteca de recursos. Tres conjuntos MIT reúnen 28 controles listos para usar (Sakuga VFX de anime, Rubber Hose UI de los años treinta y Pixel Worlds de arte pixelado), cada uno con vista previa y pautas de uso. Se pueden añadir a un proyecto con su licencia. Hay también un conjunto de efectos de anime que se descarga bajo demanda con su atribución obligatoria. Véase [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).
- En el Lienzo, selecciona una pieza con fondo liso y abre **Diseño → Textura**. Elige plano, ondas, curvas de nivel o grafito. Puedes cambiar la tinta, ajustar la intensidad o quitar el patrón. La aplicación exportada incluye el dibujo. Consulta la [guía del Lienzo](docs/APP_CANVAS.md#background-textures).
- Biblioteca de recursos en `/craft/` con diez recetas de texturas con controles, diseños de cabecera, escenas 3D nativas con controles, reglas contra paneles genéricos, un índice de componentes 3D con licencia permisiva y una receta para crear una web de escaparate a partir de un modelo 3D con Blender. En esa receta, **Elegir vistas** hace que Blender, sin ventana, pruebe 24 cámaras, puntúe cada imagen y se quede con las mejores que no se parecen entre sí, con una hoja de candidatas (`craft_model_views`). Tres gramáticas de scroll con estándar de diseño (relato fijado, galería horizontal y capítulos apilados) se abren como páginas que funcionan y aceptan tus propios pasos (`craft_page` con kind `scroll`). Las reglas de movimiento con id para duraciones, curvas y zonas seguras tienen un tablero vivo en `/craft/motion/index.html` y una comprobación (`craft_motion_check`). Se puede consultar mediante MCP. Véanse [docs/WEB-GUIDANCE.md](docs/WEB-GUIDANCE.md) y [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).

### Renderizado y comparación

La herramienta `render_preview` abre URL públicas o de bucle local y archivos HTML con sus recursos relativos. El resultado incluye la ruta y las dimensiones de cada captura. Las capturas de página completa abarcan hasta 16.000 píxeles CSS de altura por ancho y muestran la altura original, la capturada y si hubo recorte.
- Renderiza HTML o una URL en Chromium a capturas (varios anchos) y vídeo de desplazamiento; compara dos renders.
- Paridad visual: comparación en navegador congelado de un candidato con una referencia, pantalla a pantalla, con máscara de ruido.
- Rehacer compara con la referencia una copia estática a partir de una URL pública o una reconstrucción a partir de una URL o captura, con código descargable e informe. Cada ronda medida registra la paridad visual. Si se puede calcular la fidelidad, usa SSIM normalizado por pantalla y comprueba los títulos, enlaces, botones y campos conocidos de la referencia. La imagen de fidelidad, cuando está disponible, marca las mayores diferencias. Puedes fijar un objetivo de fidelidad y un número de rondas y reanudar el trabajo si hacen falta más.
- Un banco de reconstrucción versionado sobre páginas de referencia fijadas, con puntuaciones por versión, runtime y hash de código. Véase [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Diseño por alternativas comparables: criterios congelados, alternativas medidas, frontera de Pareto, ranking reponderable y decisión registrada. Una aplicación personalizada puede guardar la decisión en los metadatos del proyecto.

### Movimiento, diagramas y marcas
- Composiciones de movimiento sobre una línea de escenas, con la imagen al día en cada cambio, tres letras por texto y plantillas. Se exportan como MP4 o HTML, y el MP4 puede incluir efectos de sonido mezclados con un objetivo de -14 LUFS. **Ritmo** revisa la composición tras cada cambio: duración de las entradas, tiempo en pantalla para leer cada texto, pausa final y texto dentro de la zona segura de su formato (16:9, 9:16 con los botones de cada plataforma, 1:1).
- Editor de diagramas con plantillas, conectores, grupos, deshacer/rehacer y revisiones; diagramas isométricos, perfiles de marca, biblioteca reutilizable de estilos de forma, importación de subconjuntos de Mermaid, Excalidraw y draw.io, y exportación a JSON, SVG, PNG, PDF o un lector HTML interactivo. Desde **Compartir diagrama** se puede copiar un enlace al documento o a una forma, guardarlo en un proyecto de Atlas y publicar una ficha en la memoria central. Véase [docs/DIAGRAM_EDITOR.md](docs/DIAGRAM_EDITOR.md).
- Auditoría de logotipos y hoja de pruebas: comportamiento en un color, contraste, legibilidad en tamaño pequeño y más, puntuado sobre 100.
- Auditoría SEO y GEO de sitios con indexabilidad, cabeceras de seguridad, web vitals, acceso de rastreadores de IA y plan de acción por fases. Véase [docs/SITE-AUDIT.md](docs/SITE-AUDIT.md).

### Lienzo

<img src="docs/screenshots/canvas-es.png" width="760" alt="El Lienzo con cuatro cambios que propone un agente, cada uno marcado sobre su elemento">

Monta una aplicación o una página sobre la propia página. Elige una plantilla, describe lo que quieres o empieza en blanco, y dale forma con tiradores y menús mientras el agente edita lo mismo que tú. La [guía del Lienzo](docs/CANVAS-GUIDE.es.md) lo explica paso a paso y la [referencia](docs/APP_CANVAS.md) recoge la API y las herramientas MCP.

- **Galería de plantillas:** 440 aplicaciones, páginas y bloques en categorías de uso diario, con vista de escritorio y de móvil, estilos, color de marca e idioma. Una descripción devuelve tres propuestas con sus motivos.
- **Aplicaciones originales:** [Pulso](docs/APP_TEMPLATE_CATALOG.md#pulso-caja-de-ritmos) (caja de ritmos), [Estancia](docs/APP_TEMPLATE_CATALOG.md#estancia-planificador-de-interiores) (planificador de interiores), [Pliego](docs/APP_TEMPLATE_CATALOG.md#pliego-un-taller-de-carteles) (taller de carteles), [Platea](docs/APP_TEMPLATE_CATALOG.md#platea-selección-de-butacas) (butacas de teatro), [Cuenca](docs/APP_TEMPLATE_CATALOG.md#cuenca-un-panel-de-datos) (panel de datos), [Veredas](docs/APP_TEMPLATE_CATALOG.md#veredas-un-mapa-de-rutas) (mapa de rutas), [Oficio](docs/APP_TEMPLATE_CATALOG.md#oficio-una-tienda-de-cerámica) (tienda), [Fase](docs/APP_TEMPLATE_CATALOG.md#fase-un-programa-de-conciertos) (programa de conciertos), [portadas ilustradas](docs/APP_CANVAS.md#illustrated-covers) y más.
- **Cajón de piezas:** componentes básicos, 336 bloques de biblioteca que toman los colores y la tipografía del proyecto y se adaptan al hueco que les das, y tus propias piezas guardadas, que sirven en cualquier proyecto. Copia, corta y pega entre proyectos.
- **Edición directa:** selecciona, anida, reordena, alinea, cambia de tamaño, ancla, añade scroll y escribe sobre la página o en el árbol de elementos. El botón derecho abre el menú de la pieza. Todo se puede deshacer.
- **Aspecto:** formas, rellenos, degradados, colores del proyecto, cinco tipos de cristal, metal, papel, neón, relieve, aurora, texturas, imágenes con encuadre, parejas tipográficas y pincel de estilo.
- **Movimiento:** entradas, respuesta al puntero, movimiento continuo y efectos con el scroll para cada pieza, con cascadas para los grupos.
- **Webs:** varias páginas creadas y ordenadas desde el Lienzo, todas a la vista a la vez. Un botón se enlaza arrastrándolo hasta su página. Cabeceras, pies y tarjetas son piezas enlazadas: cambias una copia y cambian todas, y cada una puede quedarse con su texto o su foto. Una tabla llena una lista de tarjetas y da a cada ficha su página. Más en [Webs](docs/SITES.es.md).
- **Mesa de trabajo:** zoom, también con dos dedos en pantalla táctil, vista de móvil al lado del lienzo y revisión de tamaños en cuatro anchos, con arreglos que puedes probar antes.
- **Agente:** las órdenes frecuentes («de cristal esmerilado», «añade una sección de precios debajo», «fija esto aquí», «que se levante al pasar el ratón») se aplican al momento y sin modelo. El resto va al agente con tu selección, y su cursor con nombre enseña dónde trabaja. Los comentarios anclados son tareas que puede resolver.
- **Cambios que conservas o descartas:** lo que cambia el agente espera sobre el propio elemento, antes y después, y lo conservas o descartas uno a uno, por elemento o todo a la vez. En la conversación puedes elegir que escriba directamente. Véase [Lienzo](docs/APP_CANVAS.md#changes-to-keep-or-discard).
- **Exportación:** un [ZIP autónomo](docs/APP_PROJECTS.md#standalone-output) con sus estilos, scripts, licencias y datos.

### Proyectos de aplicación e instrumentos

- Proyectos con plantillas o código propio, colecciones tipadas, relaciones y acciones atómicas con deshacer en SQLite. La vista previa, la exportación autónoma y el agente comparten la misma API de datos. [Proyectos de aplicación](docs/APP_PROJECTS.md)
- El historial nombra al autor de cada cambio. Deshaz un paso, vuelve a una versión, [compara versiones](docs/APP_PROJECTS.md) archivo a archivo o saca una variante. Los proyectos se archivan y se restauran.
- Ediciones exactas del código para agentes (`app_project_patch`), con control de versión, formularios protegidos y una respuesta lista para reenviar cuando una coincidencia es ambigua.
- [Bucle de crítica](docs/APP_CRITIQUE_LOOP.md) que conserva la mejor versión, su nota y los criterios que han cambiado.
- Direcciones de proyecto, fichas en la memoria central y proyectos compartidos en Atlas.
- Voz para formularios existentes ([asistente de voz](docs/APP_VOICE_ASSISTANT.md)) y un [asistente de transferencias](docs/APP_TRANSFER_ASSISTANT.md) opcional.
- Fábrica de instrumentos: una especificación tipada de entradas, fórmulas y salidas se convierte en un proyecto de aplicación con pruebas generadas y una exportación autónoma solo con la biblioteca estándar, más un explicador. Véase [docs/INSTRUMENTS.md](docs/INSTRUMENTS.md).
- Comprobador de protocolos: explora todos los entrelazados de un protocolo pequeño y acotado, comprueba invariantes e interbloqueos y devuelve el contraejemplo más corto con un archivo pytest que lo reproduce.

### APIs (Babel)
- Indexa paquetes Python por versión exacta, responde consultas y comprueba código contra el entorno elegido, con docsets, idiomas y Ask the docs.
- Ensayo de actualización de dependencias: indexa las versiones actual y destino en una carpeta aislada, compara la superficie de la API y clasifica cada uso en un proyecto como roto, en riesgo o correcto.

### Ingeniería inversa (Theseus)
- Interfaz en castellano y en inglés, con el mismo lateral, idioma y tema que el resto de Vitruvius.
- Proyectos, artefactos, hallazgos, escenarios, comparaciones, sesiones nativas, grabaciones y evidencia portátil que sigue siendo legible tras importarla, sin los archivos originales.
- Análisis de binarios: consultas de solo lectura y ejecución explícita de comandos, inspección con herramientas GNU, estructura ELF, símbolos y contexto nativo, paquetes y recursos de Android, miembros .NET, código Electron, firmware, snapshots de Flutter/Dart, WebAssembly, capturas de paquetes y sesiones con editores en vivo.
- Capturas web: bytes de scripts y mapas de fuentes, capturas de procesos con servicios declarados y comprobaciones de reconstrucción por escenarios.
- Taller de equivalencia: suites de comandos de referencia/candidato comparadas en sandboxes nuevos e idénticos, pruebas de propiedades con reducción, banco de reglas con comprobaciones ejecutables, secuencias con estado contra un servicio HTTP real y taller causal de rendimiento.
- El alcance implementado y las lagunas conocidas están en [docs/THESEUS-COVERAGE.json](docs/THESEUS-COVERAGE.json) y en la [sincronización de código](docs/THESEUS-SYNC.md); el módulo cubre lo que ese inventario declara.

## Cómo ejecutarlo

Requiere Python 3.11 o posterior. Para compilar la interfaz de Diseño se necesita Node 22.13 o posterior. Usa Node 22.19 o posterior para el núcleo de análisis.

Windows:

```powershell
git clone https://github.com/Luissalet/VitruviusHoard.git
cd VitruviusHoard
python -m venv venv
venv\Scripts\python -m pip install -e .
npm ci
npm run build
npm --prefix babel_client ci
npm --prefix babel_client run build
npm --prefix software_native/engine ci
npm --prefix software_native/engine run build
venv\Scripts\python -m vitruvius_hoard   # http://127.0.0.1:5191
```

Linux y macOS:

```sh
git clone https://github.com/Luissalet/VitruviusHoard.git
cd VitruviusHoard
python3 -m venv venv
venv/bin/python -m pip install -e .
npm ci
npm run build
npm --prefix babel_client ci
npm --prefix babel_client run build
npm --prefix software_native/engine ci
npm --prefix software_native/engine run build
venv/bin/python -m vitruvius_hoard   # http://127.0.0.1:5191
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

`design_library_prepare`, `design_library_undo`, `design_search`, `design_brief`, `design_rules`, `styles_search`, `palettes_search`, `fonts_search`, `render_preview`, `design_lint`, `design_critique`, `page_assay`, `render_compare`, `tokens_generate`, `tokens_get`, `tokens_list`, `tokens_preview`, `tokens_delete`, `app_transfer_assistant_assets`, `app_templates`, `app_cover_preview`, `app_project_create`, `app_project_list`, `app_project_get`, `family_memory_search`, `app_project_workspace`, `app_project_publish`, `app_project_variant`, `app_project_compare`, `app_project_refresh_voice_assistant`, `app_project_update`, `app_project_patch`, `app_project_add_voice_assistant`, `app_project_edit_source`, `app_project_edit_template_data`, `app_project_canvas_operate`, `app_canvas_blocks`, `app_canvas_piece_save`, `app_site`, `app_site_page`, `app_site_link`, `app_site_piece`, `app_site_content`, `app_project_canvas_edit`, `app_project_source_count`, `app_project_archive`, `app_project_delete`, `app_project_change_undo`, `app_project_undo`, `app_project_preview`, `app_project_selection`, `app_copilot_space_get`, `app_project_canvas_view`, `app_project_canvas_act`, `app_project_comments`, `app_project_comment_ack`, `app_project_comment_resolve`, `app_project_comment_reply`, `app_project_comment_dismiss`, `app_project_comment_undo`, `app_project_export`, `app_project_critique_loop`, `app_project_critique_round`, `app_project_critique_round_undo`, `app_project_render`, `app_project_fonts`, `app_project_call`, `reference_collections`, `reference_import_collection`, `design_patterns`, `design_pattern`, `reference_add`, `reference_search`, `reference_get`, `reference_delete`, `design_galleries`, `design_gallery_ingest`, `sources_list`, `source_add`, `source_ingest`, `source_status`, `vitruvius_status`, `motion_templates`, `motion_save`, `motion_list`, `motion_get`, `motion_render`, `motion_sound_plan`, `motion_sound_render`, `site_audit`, `site_audit_reports`, `mark_audit`, `mark_test_sheet`, `mark_reports`, `diagram_style_list`, `diagram_style_get`, `diagram_style_save`, `diagram_style_remove`, `diagram_style_apply`, `diagram_atlas_projects`, `diagram_document_link`, `diagram_document_publish`, `diagram_document_list`, `diagram_document_get`, `diagram_document_save`, `diagram_document_edit`, `diagram_document_undo`, `diagram_document_history`, `diagram_document_compare`, `diagram_document_import`, `diagram_types`, `diagram_render`, `diagram_get`, `diagram_list`, `diagram_delete`, `diagram_brand_onboard`, `diagram_brands`, `diagram_brand_delete`, `page_check`, `design_rules_list`, `theme_list`, `theme_deal`, `theme_check`, `theme_memory`, `page_kept`, `design_slop_audit`, `design_look_check`, `design_look_reports`, `design_look_family`, `design_look_fix`, `design_house_system`, `design_house_apply`, `design_direction_brief`, `design_preset_list`, `design_pick_themes`, `design_preset_apply`, `design_figma_import`, `protocol_check`, `design_alternatives_create`, `design_alternatives_list`, `design_alternatives_get`, `design_alternatives_add`, `design_alternatives_evaluate`, `design_alternatives_criteria`, `design_alternatives_analyze`, `design_alternatives_decide`, `instrument_create`, `instrument_list`, `instrument_get`, `instrument_update`, `instrument_compute`, `instrument_explain`, `instrument_check`, `instrument_export`, `visual_parity`, `visual_parity_get`, `visual_parity_list`, `visual_parity_delete`, `remake_start`, `remake_get`, `remake_list`, `remake_code`, `remake_continue`, `remake_fidelity`, `remake_stop`, `remake_delete`, `benchmark_catalog`, `benchmark_start`, `benchmark_get`, `benchmark_list`, `benchmark_compare`, `benchmark_stop`, `benchmark_resume`, `app_template_catalog_search`, `app_template_catalog_get`, `app_template_catalog_recommend`, `app_template_catalog_create`

</details>

- El banco de trabajo ofrece `software_modules`, `software_module_set`, `software_projects`, `software_project_read`, `software_references`, `software_environment_link`, `software_check`, `software_inspect`, `software_analysis_start` y `software_result_retain`. Para deshacer un ajuste de módulo, vuelve a llamar a `software_module_set` con los valores de `previous`.
- Las bibliotecas de referencia ofrecen `showcase_recipes`, `showcase_recipe`, `showcase_source`, `showcase_remake`, `web_guide_search`, `web_guide_read`, `web_legacy_scan`, `web_legacy_family_scan`, `craft_search`, `craft_read`, `craft_page`, `craft_model_site`, `craft_model_views`, `craft_motion_check`, `ui_set_install` y `ui_set_fetch`.
- El [catálogo nativo](vitruvius_hoard/software/catalog.json) contiene todos los esquemas de herramientas de Diseño, Babel y Theseus.
- Las aplicaciones, los diagramas, los sistemas de diseño, las composiciones y las referencias se ofrecen a las demás apps de la familia: cada cosa se puede listar, ver y entregar en sus formatos (página en un solo archivo, ZIP, SVG, PNG, PDF, CSS, tokens). La app recibe páginas e imágenes como referencias.
- `/` abre las aplicaciones. Los módulos y el banco de código están en `/modules`, que es también lo que enseña `/` con Diseño apagado.
- Memoria central: las búsquedas de la biblioteca se pueden comparar con Mopple's Hoard en segundo plano y la página de cada proyecto muestra lo que saben de él las demás apps de la familia. Las direcciones `hoard://` se convierten en enlaces que abren el sitio exacto en su app, y los resultados de la memoria abren aquí el elemento exacto. Véase [memoria y direcciones de la familia](docs/FAMILY-LINKS.md).

## Pantallas

<details>
<summary>Capturas</summary>

<img src="docs/screenshots/gallery.png" width="420" alt="Aplicaciones"> <img src="docs/screenshots/library.png" width="420" alt="Referencias">
<img src="docs/screenshots/critique.png" width="420" alt="Revisión de aspecto"> <img src="docs/screenshots/tokens.png" width="420" alt="Sistemas de diseño">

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
