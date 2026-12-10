# Plantillas y bloques de Aplicaciones

El catálogo contiene aplicaciones, páginas y bloques para empezar un proyecto editable. Cada entrada ofrece una miniatura renderizada por Vitruvius, una descripción y etiquetas de tema, tipo, tono, densidad y modo claro u oscuro. Las variantes usan las paletas, familias tipográficas y tokens de los estilos de Diseño. La creación guarda HTML, CSS y JavaScript en la primera revisión del proyecto. Los elementos llevan identificadores `data-vid` persistentes para el lienzo.

## Uso por HTTP y MCP

| Operación | HTTP | MCP |
| --- | --- | --- |
| Listar o buscar | `GET /design/api/app-template-catalog` | `app_template_catalog_search` |
| Ver entrada | `GET /design/api/app-template-catalog/{id}` | `app_template_catalog_get` |
| Elegir por descripción | `POST /design/api/app-template-catalog/recommend` | `app_template_catalog_recommend` |
| Crear proyecto | `POST /design/api/app-template-catalog/{id}/projects` | `app_template_catalog_create` |

La lista acepta `q`, `kind` (`application`, `page`, `block`), `mode` (`light`, `dark`), `origin` (`original`, `imported`), `offset` y `limit`. Cada ficha indica el número de páginas en `page_count` y las funciones detectadas en `features`. El detalle admite `include_files` y enumera en `pages` las rutas, los títulos y las dos miniaturas de cada página. La URL `thumbnail` devuelve una imagen WebP de escritorio. `thumbnail_mobile` solicita la vista de 390 píxeles. Ambas aceptan `style` y la ruta admite `width=390`, `width=1180` y `page` con una de las rutas del detalle. El campo `styles` contiene los IDs que se pueden enviar al crear.

Envía `{"description":"Un sitio de empresa con páginas de servicios y contacto"}` para recibir hasta tres opciones con `reason` y `match`. La búsqueda incluye encabezados y detecta páginas enlazadas, formularios y controles presentes en el HTML, como diálogos desplazables, tablas con ordenación o filtros, campos de código de un solo uso, validación de campos, interruptores, indicadores de pasos y botones para copiar código. La recomendación usa esas coincidencias junto con el buscador de texto de la biblioteca y, cuando está disponible, los embeddings configurados. Si hay opciones con puntuaciones próximas, alterna tipos y familias de plantillas. `suggested_style` recomienda una variante válida de `styles` para el tono o modo pedido. Con `kind` puedes restringir las propuestas a aplicaciones, páginas o bloques.

Para crear, envía `{"name":"Mi sitio","style":"ledger-ink"}` y el identificador de la plantilla en la ruta o en el argumento MCP `id`. Puedes proporcionar una descripción propia y solicitar los archivos generados con `include_files`. La respuesta conserva el identificador, la revisión y el contrato habitual de los proyectos del lienzo. El campo opcional `lang` acepta `es` o `en` y declara el idioma del documento en la vista previa y la exportación. La copia de muestra conserva su idioma. Si omites el campo, se usa el idioma original de la plantilla. Los sitios enlazados se guardan en archivos independientes bajo `pages/`. El prefijo de ruta hace que cada `data-vid` se pueda usar para localizar un elemento único del proyecto.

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
