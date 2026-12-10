# Plantillas y bloques de Aplicaciones

El catálogo contiene aplicaciones, páginas y bloques para empezar un proyecto editable. Cada entrada ofrece una miniatura renderizada por Vitruvius, una descripción y etiquetas de tema, tipo, tono, densidad y modo claro u oscuro. Las variantes usan las paletas, familias tipográficas y tokens de los estilos de Diseño. La creación guarda HTML, CSS y JavaScript en la primera revisión del proyecto. Los elementos llevan identificadores `data-vid` persistentes para el lienzo.

## Uso por HTTP y MCP

| Operación | HTTP | MCP |
| --- | --- | --- |
| Listar o buscar | `GET /design/api/app-template-catalog` | `app_template_catalog_search` |
| Ver entrada | `GET /design/api/app-template-catalog/{id}` | `app_template_catalog_get` |
| Elegir por descripción | `POST /design/api/app-template-catalog/recommend` | `app_template_catalog_recommend` |
| Crear proyecto | `POST /design/api/app-template-catalog/{id}/projects` | `app_template_catalog_create` |

La lista acepta `q`, `kind` (`application`, `page`, `block`), `mode` (`light`, `dark`), `origin` (`original`, `imported`), `offset` y `limit`. El detalle admite `include_files`. El campo `styles` contiene los IDs que se pueden enviar al crear. La URL `thumbnail` devuelve una imagen WebP de escritorio. `thumbnail_mobile` solicita la vista de 390 píxeles. Ambas aceptan `style` y la ruta admite `width=390` o `width=1180`.

Envía `{"description":"Un panel de finanzas con saldo y movimientos"}` para recibir hasta tres opciones con `reason` y `match`. El ranking combina la intención de la descripción y el buscador de texto de la biblioteca con los embeddings configurados cuando el motor está disponible. Si hay opciones con puntuaciones próximas, alterna tipos y familias de plantillas. `suggested_style` recomienda una variante válida de `styles` para el tono o modo pedido. Con `kind` puedes restringir las propuestas a aplicaciones, páginas o bloques.

Para crear, envía `{"name":"Mi panel","style":"ledger-ink"}` y el identificador de la plantilla en la ruta o en el argumento MCP `id`. Puedes proporcionar una descripción propia y solicitar los archivos generados con `include_files`. La respuesta conserva el identificador, la revisión y el contrato habitual de los proyectos del lienzo.

## Importar colecciones

Desde la raíz, ejecuta el importador con una carpeta de datos del módulo Diseño.

```powershell
python scripts/ingest_templates.py --data-dir data/design
```

El registro `vitruvius_hoard/template_catalog/sources.json` fija versiones y huellas SHA-256 de las colecciones y dependencias locales. El importador admite `--cache`, `--source`, `--originals-only`, `--skip-originals` y `--rebuild`. Reutiliza entradas ya importadas y genera un informe en `app-template-catalog/import-report.json`. Utiliza el mismo Chromium headless que los renders de Diseño. Las fuentes y miniaturas se guardan bajo `app-template-catalog` dentro de los datos.

La adaptación preserva el diseño y los controles disponibles en cada ejemplo, sustituye las imágenes remotas por una ilustración neutra y localiza las hojas de estilo y dependencias registradas. El filtro identifica duplicados exactos aunque cambien los identificadores de Canvas o el orden de las clases. En bloques con la misma estructura, contrasta además el texto con la huella de su miniatura. Solo incorpora los ejemplos que superan el lint de Diseño y las comprobaciones en escritorio y móvil. El informe indica la entrada que se conserva cuando se detecta un duplicado. El detalle conserva autoría, licencia, origen y versión. Los proyectos importados incluyen los avisos de licencia y atribución junto a su código. Una entrada con licencia por comprobar conserva su ficha y procedencia para revisión.

La lista, el detalle y la recomendación consultan la misma biblioteca. Las variantes importadas adaptan las familias tipográficas y las variables compatibles con su hoja de estilo. Los ejemplos adaptados de Bulma indican en `styles[].mode` si la variante usa su tema claro u oscuro. Las demás entradas importadas conservan el modo de origen.
