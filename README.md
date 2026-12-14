<img src="app-icon.png" width="96" alt="">

# Vitruvius's Hoard

A local software workbench: interface design, version-exact API documentation and reverse engineering in one app. [Castellano](README.es.md)

<img src="docs/screenshots/gallery.png" width="760" alt="Reference gallery">

## What it is

Vitruvius's Hoard is the design and software-analysis studio of the Hoard family. It has three independent native modules: **Design** (interface design library, rendering, critique, tokens, motion, diagrams and application projects), **APIs** (version-exact documentation and checking of Python libraries) and **Reverse Engineering** (static and dynamic analysis of binaries, packages and web captures). A new profile enables Design and prepares its bundled library. Automatic work and the other modules are initially off. The workbench restores explicit module settings on subsequent starts.

A root workspace ties them together: a design/source project with an exact source revision can be linked to API environments and to a reverse-engineering project, and results keep identifying the revision they were produced for even after the source is edited. Retained results can be read with their modules off. The workbench and the Design and Babel interfaces offer English and Spanish (Spain).

Language-model work in the app uses only the globally selected model through Faustus. Provider keys stay in Faustus, the selection follows Faustus when the Hub's "Run on" moves it to a Spark, and there is no local fallback model.

## What it does

### Design library and rules
- Open the rule or passage directly from a local search result. The library can also search central memory with `family_memory_search` and open matches in their owning app, including the cited section when available.
- **Prepare library** in the workbench adds the bundled Design examples offline and reports what is available. It can be run again after the first start to add missing bundled examples.
- Searchable library of design criteria, styles, palettes and font pairings, plus a reference gallery with collections, original HTML patterns and curated design galleries that can be captured as references.
- The Form controls pattern provides a token-styled select, localised date and time fields, and a keyboard-accessible option group. Render recommends it when a form is detected. The browser lint reports visible controls that still use the default appearance on pages with design tokens.
- Briefs return domain-specific copy drafts, showcase recipes and three distinct library directions. Record the art direction in Alternatives before building a new design. [Alternatives workflow](docs/ALTERNATIVES.md)
- A lint rule registry (static, browser and visual engines) with severities, packs and Spanish text; `design_lint` can run the static engine alone after every edit. An interaction pack checks keyboard, focus and ARIA: controls without a name, click handlers on elements that are not controls, widgets missing what their role requires, and, in a real browser, a Tab walk that finds controls only a pointer can use and tab stops with no visible focus indicator. `design_critique` scores them and reports the walk.
- Lint on a browser capture measures action labels and reading density in the rendered viewport. Label wrapping includes explicit line breaks in the layout, even when the text boxes overlap. Render each visible step of a multi-step form to check it. `design_lint` returns sampled `rendered_fonts` on Chromium captures, with the first declared family and the platform faces that painted the glyphs at the widest viewport. Small tap targets include selector and dimensions. Pass `tokens_id` to recognise the system's intentional background and heading/body faces. Capture several viewport widths to distinguish responsive headings from other off-scale sizes.
- Critique in three tiers: Floor (never waived), Reflex (waivable with a reasoned justification) and Finish (advice). The gate passes only without Floor findings and open Reflex findings; a clean-context review gives a fresh second look.
- Slop audit: renders a page at eight widths by default and scores generic-AI-look signs from 0 to 100, with a fix plan and a design direction brief.
- Theme dealing blocks recently used themes. Use the same seed, history and deal options, including the brief, to reproduce the selection. The library includes 130 design presets with full light/dark tokens and shadcn registry items and supports importing a Figma frame through a personal access token.
- Design tokens with OKLCH palettes, preview and export to CSS and Tailwind.
- Kept-elements check and page assay: save the links, fields and handlers of a page and verify that a redesign keeps them.
- A showcase recipe library at `/showcase/` with working reference pages, reproduction prompts and agent skills.
- Modern web guidance: 210 vendored guides on native web platform features with search and a reader, and a legacy-pattern scan of front-end code that names the native replacement for each older pattern. **Review every Hoard** (`/craft/#todos`, `web_legacy_family_scan`) runs the same scan over every Hoard repository and Faustus in about half a minute and shows the patterns per app, the worst files and the family totals; the last report is kept. Also in the critique, which cites the guide next to each finding.
- Control style sets in the craft library: three MIT sets of ready-made controls with a distinct look (anime Sakuga VFX, 1930s Rubber Hose UI, pixel-art Pixel Worlds; 28 controls), each with a preview page and when to use it, installable into a project with its licence, plus an anime effects pack that is downloaded on demand with its required credit. See [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).
- On the Canvas, select a flat surface and open **Design → Texture** to apply a blueprint grid, waves, contours or graphite specks. Switch ink, adjust intensity or remove the pattern. The exported application includes the artwork. See [Canvas](docs/APP_CANVAS.md#background-textures).
- A craft library at `/craft/`: ten texture recipes with controls, hero layouts, native 3D scenes with controls, rules against generic dashboards, an index of a permissively licensed 3D component catalogue, and a recipe for a showcase site built from a 3D model with Blender. In that recipe, **Choose views** has Blender (no window) render 24 candidate cameras, score each still and keep the best different ones, with a contact sheet (`craft_model_views`). Three scroll page grammars that keep a design standard (pinned story, horizontal gallery, stacked chapters) open as working pages and accept your own steps (`craft_page` kind `scroll`). Motion rules with ids for durations, curves and safe zones have a live board at `/craft/motion/index.html` and a check (`craft_motion_check`). All consultable through MCP tools; see [docs/WEB-GUIDANCE.md](docs/WEB-GUIDANCE.md) and [docs/CRAFT-LIBRARY.md](docs/CRAFT-LIBRARY.md).

### Rendering and comparison

The `render_preview` tool opens public or loopback URLs and local HTML files with their relative assets. The result lists each capture's path and dimensions. Full-page screenshots capture up to 16,000 CSS pixels of height per width and report both heights and whether any content was cut.
- Render HTML or a URL in Chromium to screenshots (several widths) and scroll video; compare two renders.
- Visual parity: frozen-browser comparison of a candidate against a reference, screen by screen, with noise masking.
- Remake compares a static copy from a public URL or a rebuild from a URL or screenshot against the reference, with downloadable code and a report. Each measured round records visual parity. When fidelity can be calculated, it uses normalized SSIM per screen and checks known reference headings, links, buttons and fields. The fidelity image, when available, outlines the largest differences. Set a fidelity target and a round budget, then resume the run for more rounds if needed.
- A versioned reconstruction benchmark over pinned reference pages with scores by version, runtime and source hash. See [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Design by comparable alternatives: frozen criteria, measured alternatives, Pareto frontier, re-weightable ranking and a recorded decision. A custom app can keep that decision in its project metadata.

### Motion, diagrams and marks
- Motion compositions with a timeline and templates export to MP4 or HTML. MP4 can include sound events mixed to a target of -14 LUFS. The **Motion rules** panel beside the preview re-checks the composition after each edit: entrance durations, time on screen to read each text, the final hold and text inside the safe zone of its format (16:9, 9:16 with platform overlays, 1:1), each finding with its rule id.
- Diagram editor with templates, connectors, groups, undo/redo and revisions; isometric diagrams, brand profiles, a reusable shape-style library, import of Mermaid, Excalidraw and draw.io subsets, and export to JSON, SVG, PNG, PDF or an interactive HTML reader. **Share diagram** lets you copy a document or shape link, save it in an Atlas project and publish a card to central memory. See [docs/DIAGRAM_EDITOR.md](docs/DIAGRAM_EDITOR.md).
- Logo audit and test sheet: single-colour behaviour, contrast, small-size legibility and more, scored out of 100.
- SEO and GEO site audit with indexability, security headers, web vitals, AI-crawler access and a phased action plan. See [docs/SITE-AUDIT.md](docs/SITE-AUDIT.md).

### Application projects and instruments

In **Describe what I want**, try “A drum machine in light mode with brand colour #69fbd3, without tables”. Original template previews show the result and any contrast adjustment. If you specify several colours, choose a swatch and compare styles before creating the application.

In the template gallery, choose an original template and enter a **Brand colour** or pick a swatch from **References**. **Use colour** generates light and dark variants. Check the applied accent and contrast, then compare phone and desktop previews before creating an editable project. [API and MCP example](docs/APP_TEMPLATE_CATALOG.md#color-de-marca).

In **Canvas → New application**, [Platea](docs/APP_TEMPLATE_CATALOG.md#platea-selección-de-butacas) creates an 80-seat theatre. Edit the poster on the canvas. Open **Shows and prices** to change times, prices and availability by seat or row. Compare your changes and save them in one revision. Find adjacent seats within an aisle block and save the seating chart as an SVG. This local simulation takes no bookings or payments.

In **Canvas → New application**, [Pulso](docs/APP_TEMPLATE_CATALOG.md#pulso-caja-de-ritmos) creates a four-track drum machine. Edit 16 steps as the loop plays, then save a WAV you can reopen to keep composing. The ZIP includes the synthesizer and the project's starting pattern.

In **Canvas → New application**, [Estancia](docs/APP_TEMPLATE_CATALOG.md#estancia-planificador-de-interiores) creates a room planner. Position furniture in a floor plan or an isometric view, change finishes and reopen a saved SVG. The standalone ZIP runs the complete editor.

In new Pulso and Estancia projects, open [Starting state](docs/APP_TEMPLATE_CATALOG.md#inicio-de-la-app) beside **Export** to compare your session with the saved start. **Use current session** saves the beat or room in the project and future ZIPs. You can undo the change in Canvas.

In **Canvas → New application**, search for [Pliego](docs/APP_TEMPLATE_CATALOG.md#pliego-un-taller-de-carteles) to create a poster studio. Mix shapes, inks and type, then export a PNG or save an SVG you can reopen and edit. The studio also runs in the standalone ZIP.

In **Canvas → New application**, search for [Cuenca](docs/APP_TEMPLATE_CATALOG.md#cuenca-un-panel-de-datos) to build a reservoir dashboard. Edit a measurement in the table to update the chart, terrain illustration and totals. The exported application includes a CSV download for one station or the entire basin.

Choose **Canvas → New application → Illustrated cover** to make a field journal. Try a coastal or mountain scene, compare two variations, then open the version you prefer in Canvas. The SVG travels with the project. Use `app_cover_preview` to try the same designs without saving. [Variations, editing and export](docs/APP_CANVAS.md#illustrated-covers).

Select an image and open **Design → Image and framing** to [embed a local file, set alternative text and adjust the crop](docs/APP_CANVAS.md#images-and-framing).

Choose **Export** in Canvas or **Export application** in Applications to create a verified standalone ZIP. Repeat the export to check reproducibility or compare a local file without uploading it. [Export options and SHA-256 checks](docs/APP_PROJECTS.md#standalone-output).

In the Canvas **Inspector**, select a piece and choose **Copy style**. Select one or more destinations, choose which groups to reuse and hold the preview button to compare. Release to see the originals. **Paste style** saves the whole selection in one undoable step. [Using the style brush](docs/APP_CANVAS.md#style-brush).

In **Canvas → Typefaces → Mix fonts**, choose heading and body fonts separately or swap them. Compare with the saved pair, apply and undo. The [font controls](docs/APP_PROJECTS.md#try-a-font-pair-on-a-saved-project) are available on compatible catalogue projects.

**Canvas → Check sizes → Check repeatability** compares two independent loads of the saved page at four widths. See which captures match pixel for pixel and highlight content that changes between loads. [How to read the results](docs/APP_PROJECTS.md#check-repeatability).

Use **Canvas → Check sizes** to inspect the saved home page at 320, 390, 768 and 1440 px. Locate an affected element, try a change up to 480, 768 or 1024 px and apply it with undo. Check again to compare screenshots with a draggable divider. The exported ZIP keeps the responsive styles. [Workflow, API and MCP](docs/APP_CANVAS.md#check-layout-at-different-widths).

For a heading with a short last line, look for **Adjust heading → Balance lines** in the measurements. Compare the original breaks with the preview at each width. This keeps the font size and is offered only when the line lengths become more even without a loss at any other measured width.

Para elegir varias piezas a la vez, pulsa **Seleccionar → Selección rectangular** y rodéalas con el dedo o el ratón. Puedes alinearlas en Diseño o pedir al agente que edite esa selección.

En un proyecto en blanco, pulsa **Añadir primera pieza** para insertar una barra superior de ancho completo o una zona con scroll y filas de ejemplo. Los materiales respetan el color de fondo y del texto. Si compartes una pieza con el agente y ambos cambiáis la misma medida durante el arrastre, el lienzo te permite recuperar la suya al soltar.

En **Diseño → Aspecto y material**, la marca indica qué material tiene la pieza. Usa **Quitar material** para recuperar su aspecto anterior conservando los ajustes posteriores.

La familia **Cristal** tiene cinco variantes con miniatura real: **Esmerilado** (desenfoque fuerte, velo lechoso y grano fino), **Transparente** (casi sin desenfoque, canto fino brillante), **Lente** (un filtro SVG con mapa de desplazamiento calculado para el tamaño y el radio de la pieza deforma lo de detrás en los bordes; en motores sin ese soporte cae a esmerilado), **Con reflejos** (destellos diagonales y luz de canto) y **Tintado** (con el color de la pieza, o el del proyecto si la pieza es blanca, negra o gris). El cristal parte del color propio de la pieza y lo recuerda, así que quitarlo deja el atributo `style` exactamente como estaba. Al elegir un cristal aparecen los deslizadores **Desenfoque**, **Velo**, **Reflejo** y, en la lente, **Refracción**; cada cambio es una versión que se deshace con Ctrl+Z. En **Otros** están Mate (grano), Metal (cepillado), Papel, Neón, Relieve, Contorno y **Aurora**, un fondo degradado en movimiento para contenedores o la página. La casilla **Brillo que sigue al puntero** añade una luz que sigue al ratón sobre la pieza (vale para metal y cristal). Aurora y el brillo respetan `prefers-reduced-motion`. Todo queda en el HTML del proyecto (bloque de estilo, filtro SVG junto a la pieza y un pequeño estilo y script en la cabecera) y se exporta sin el editor. En **Conversación** se entienden «cristal esmerilado», «cristal tipo lente», «que deforme los bordes», «con reflejos», «cristal transparente», «tíntalo de verde», «más/menos desenfoque», «más transparente», «más opaco», «que el brillo siga al ratón», «quita el brillo», «ponle fondo aurora» y «quita el material»; la herramienta `app_project_canvas_operate` acepta `variant` y `params`.

Al elegir plantilla por descripción, puedes excluir controles con frases como «sin gráficas ni diálogos».

El tirador de puntos permite anidar y reordenar piezas. El indicador de destino usa el nombre de la tarjeta, también cuando el título es una leyenda breve. Puedes seleccionar la tarjeta pulsando junto a su borde. El árbol de Elementos muestra el mismo destino. Los botones Deshacer y Rehacer están en la barra del lienzo.

Desde el propio **Lienzo** puedes elegir una plantilla, obtener tres propuestas al describir la aplicación o empezar en blanco. El idioma elegido se guarda en el proyecto y sus páginas. Los textos de muestra se pueden editar en el lienzo. La guía recoge los tiradores, el árbol de capas, los materiales y los atajos para trabajar junto al agente. [Edición visual de aplicaciones](README.es.md#proyectos-de-aplicación-e-instrumentos)

La ficha muestra los controles de la plantilla y explica la recomendación en el idioma de la interfaz. En **Colores del proyecto**, una muestra vincula el relleno, el borde o el texto de la selección al color elegido del tema. En móvil, **Navegar** cierra la bandeja de edición.

En **Elementos → Mover a otra capa…**, elige una posición y pulsa el destino para anidar o reordenar la selección. Las flechas e Intro permiten hacerlo con teclado. Al cambiar de contenedor en la misma página, los campos identificados conservan el borrador y siguen respondiendo a la aplicación.

En **Diseño → Insertar componente**, **Auto** (la opción inicial) mete botones, campos, iconos y textos dentro de la selección, pone la barra superior al principio de la página y deja tarjetas, listas, tablas y zonas con scroll debajo de la selección, nunca dentro de una barra o un grupo de botones. Para decidirlo tú, elige **Antes**, **Dentro** o **Después** y pulsa la pieza. Puedes seguir escribiendo en un campo mientras el agente añade o retira un componente vecino. Si describes varios controles para una plantilla, cada propuesta indica cuántos incluye.

En **Conversación**, las órdenes frecuentes sobre lo seleccionado se aplican al momento y sin modelo, con las mismas operaciones que los tiradores y como una versión que se deshace con Ctrl+Z. Sirven para el material («de cristal», «hazlo de metal», «quítale el material») y la forma («ponlo en píldora», «redondea las esquinas»). También para el tamaño: «hazlo más ancho», «que ocupe todo el ancho», «300 px de ancho» o «haz el tamaño flexible». Otras órdenes son «mete un scroll», «fija esto aquí», «pégalo arriba», «duplica esto», «bórralo», alinear y repartir. Para colocar piezas, di «mete esto dentro de aquello» (el destino es lo último seleccionado) o «pon estos botones en una fila a la derecha del título». Para añadir, di «añade un botón al lado» o «añade un botón dentro que diga Pagar». La respuesta dice lo que midió en la vista previa, por ejemplo «ancho 365 px → 754 px». Si el cambio no se ve, explica el motivo. Una orden vaga como «cambia el tamaño» recibe una pregunta con las opciones. El resto va al agente con la selección del momento del envío. Su herramienta `app_project_canvas_operate` devuelve `verified`, medido en la vista previa. Si el agente no termina en 2 minutos, el turno se para con un aviso.
- Copy the application address to use it in another record. Publish the card to central memory with `app_project_publish` so it can be found by name or description and opened by address. The same page can create and open a shared project in Atlas with `app_project_workspace`. The shared project keeps a link back.
- Application-source projects with templates, typed actions, owned local previews with a Comment mode that pins notes on elements for the agent to acknowledge, resolve, answer or dismiss, a Select mode that hands the chosen elements to the agent, a functional page checker and standalone export. Preview elements link to their HTML source. Undo and Redo step through saved edits in sequence, including edits made by the agent. Resize, edit literal text and adjust spacing on the preview. In the inspector, choose all sides or one edge to change padding or margins. The inspector shows when the selected edges have different values. Press Escape during a slider adjustment to cancel it. Projects can be archived and restored with their revisions and data. See [docs/APP_PROJECTS.md](docs/APP_PROJECTS.md). The App Dock bridge lets an agent read the open preview and act with a named cursor. See [docs/APP_CANVAS.md](docs/APP_CANVAS.md).
- Creating an application requires a name. The description is optional. **Booking** asks for 1–100 options, each with a name, category and optional description. **Work board**, **Reference library**, **Inventory** and **Static page** need no extra starting data. Creation errors appear in the form in the interface language.
- Custom applications can declare multiple typed collections, relationships and atomic SQLite actions with undo. Their data API is available to the preview, the standalone export and the agent.
- The Canvas has one mode toolbar and a side rail with the project conversation, live agent steps, element selection, pinned comments and attributed history with undo per source edit. Focus mode folds the navigation and the rail can be collapsed independently. The [application critique loop](docs/APP_CRITIQUE_LOOP.md) shows the best revision, score and criteria that changed.
- `app_project_patch` takes a one-based `occurrence` when a literal repeats. An ambiguous match reports the exact count, up to ten line contexts and a `retry_with` entry ready to resend with the chosen occurrence. An unnamed form control can be removed by its unique label (`label:`), and the rest of the form stays guarded. History names the agent behind each step, including control removals, and marks assistant edits confirmed by the server relay. A single replacement can also be sent flat (`file`, `old`, `new`), and an explicit `null` in an optional field counts as omitted. Undoing an older step never overwrites a later edit: when it would, nothing changes and a 409 lists the conflicting paths. After undoing a step, the next undo stays reachable. When you stop or replace a preview, the app attempts to remove its temporary source copy.
- The Faustus panel learns which data space it is editing from `app_copilot_space_get` over the native MCP connection. `GET /design/api/app-projects/{id}/panel-tools` reads the latest tool reports for a project. They show whether the panel offered canvas edit tools and give the reason when it did not. The `edit_shapes` field describes refused or cut edit calls without storing their text.
- An open application preview follows source edits and undo in real time, briefly outlining the changed elements. The agent's named cursor travels to the target before an edit. With reduced motion, the outline appears on its own.
- **Compare revisions** (`app_project_compare`) on an application's page lists added, modified and removed source files with a diff for each file, and can create an independent variant from the target revision with `app_project_variant`.
- **Open in tab** in Applications opens the running preview at the browser’s full width. Its project link resolves the current preview port after a restart.
- The optional transfer assistant streams its full replies in the selected language, with immediate text and one voice per conversation. [Transfer assistant](docs/APP_TRANSFER_ASSISTANT.md)
- Add a voice assistant to an existing form with `app_project_add_voice_assistant`. Its schema maps voice input to the form, and the preview shows the reply, the services that handled each turn and the time to first audio. [Voice assistant for forms](docs/APP_VOICE_ASSISTANT.md)
- Instrument factory: a typed spec of inputs, formulas and outputs becomes an app project with generated tests and a stdlib-only standalone export, plus an explainer. See [docs/INSTRUMENTS.md](docs/INSTRUMENTS.md).
- Protocol checker: explores every interleaving of a small bounded protocol, checks invariants and deadlocks, and returns the shortest counterexample with a reproducing pytest file.

### APIs (Babel)
- Indexes Python packages by exact version, answers lookups and checks source against the selected environment, with docsets, locales and Ask the docs.
- Dependency upgrade rehearsal: indexes the current and target versions in an isolated folder, diffs the API surface and classifies every use in a project as broken, at risk or fine.

### Reverse engineering (Theseus)
- Projects, artifacts, findings, scenarios, comparisons, native sessions, recordings and portable evidence that stays readable after import, without the original files.
- Binary analysis: read-only command queries and explicit command execution, GNU binary inspection, ELF layout, symbols and native context, Android packages and resources, .NET members, Electron sources, firmware, Flutter/Dart snapshots, WebAssembly, packet captures and live editor sessions.
- Web captures: script bytes and source maps, process captures with declared services, and scenario-based reconstruction checks.
- Equivalence workshop: suites of reference/candidate commands compared on identical fresh sandboxes, property tests with shrinking, a rules bank with executable checks, stateful sequences against a real HTTP service, and a causal performance workshop.
- The implemented scope and known gaps are listed in [docs/THESEUS-COVERAGE.json](docs/THESEUS-COVERAGE.json) and [source synchronisation](docs/THESEUS-SYNC.md); the module covers what that inventory declares.

## How to run it

Requires Python 3.11 or later. Building the Design interface requires Node 22.13 or later. Use Node 22.19 or later for the analysis core.

```bash
pip install -e .
npm ci && npm run build     # also in babel_client/ and in software_native/engine/
python -m vitruvius_hoard   # http://127.0.0.1:5191
```

- `VITRUVIUS_PROFILE_DIR` sets the profile containing `design/`, `babel/`, `theseus/` and `software-links.db`. A source checkout defaults to `data/`. The installed package defaults to `%LOCALAPPDATA%/VitruviusHoard/data`, or `~/.local/share/VitruviusHoard/data` when `LOCALAPPDATA` is unset. `--data-dir` overrides the environment setting.
- Set the preferred port with `VITRUVIUS_PORT` or override it with `--port`. With `PORT_STRICT=1`, startup fails if another program occupies the requested port. If this app is already running on that port, the command reports it and exits successfully. `VITRUVIUS_TOKEN_FILE` selects the app's owner token file.
- The `[render]` extra installs the Chromium rendering integration. It needs an available browser. Set `VITRUVIUS_BROWSER_CHANNEL` to try a channel first and `VITRUVIUS_RENDER_TIMEOUT_S` to adjust the render timeout (45 s by default). MP4 export requires a video encoder. Optional `[vectors]`, `[runtime]` and `[sound]` extras provide local embeddings, Frida integration and sound processing. See the [workspace guide](docs/SOFTWARE-WORKSPACE.md).

## Connection with Faustus and Hoard Hub

The manifest declares production handoffs from a production brief to an interface brief, and from a web page to responsive captures.

- `faustus-plugin.json` is the plugin manifest (default URL `http://127.0.0.1:5191`, health at `/api/health`).
- `python -m mcp_server` lists the native tool schemas (design, API documentation and reverse engineering) and the shared tools. The native catalogue can be listed before the app starts and without opening the module stores. Set `VITRUVIUS_URL` to the running app. The HTTP catalogue is `GET /api/agent/tools` and tool calls use `POST /api/agent/call`. The API, MCP and UI share handlers. For native tool calls, the corresponding module must be active. Manage modules in the workbench at `/` and open their editors at `/design/`, `/babel/` and `/theseus/`. See [docs/SOFTWARE-API.md](docs/SOFTWARE-API.md) and [docs/NATIVE-CONNECTIONS.md](docs/NATIVE-CONNECTIONS.md).
- The shared Faustus panel is available inside the app: the shared launcher as it is, with the live canvas's own behaviour (inline panel, destination, rename, progress, source context, edit journal, confirmed Stop) added through its page extension points in `vitruvius_hoard/copilot_canvas_page.py`. Its identity read (`/design/api/copilot/info`) answers from memory; the destination check runs separately. Each panel request stays bound to the project and run it came from, resume and stop go to the Faustus server that opened the run, and the relay waits up to 300 s for Faustus to admit a turn, releasing it as soon as the browser disconnects.
- The app carries skills from the family's skill library for connected agents (design loop, unslop interface, accessibility, diagram authoring, documentation lookup, code impact analysis, reverse-engineering workflow and others). When skills are enabled and the bridge finds them in its local copy, it exposes `skills_list` and `skill_read` to list and read them and `skills_library` and `skills_assign` to find and assign them. Choose skills from the Design skills page at `/design/api/agent/skills/page`.

<details>
<summary>Design MCP catalogue</summary>

`design_library_prepare`, `design_library_undo`, `design_search`, `design_brief`, `design_rules`, `styles_search`, `palettes_search`, `fonts_search`, `render_preview`, `design_lint`, `design_critique`, `page_assay`, `render_compare`, `tokens_generate`, `tokens_get`, `tokens_list`, `tokens_preview`, `tokens_delete`, `app_templates`, `app_project_create`, `app_project_list`, `app_project_get`, `app_project_update`, `app_project_patch`, `app_project_add_voice_assistant`, `app_project_refresh_voice_assistant`, `app_project_change_undo`, `app_project_undo`, `app_project_critique_round`, `app_project_critique_round_undo`, `app_project_critique_loop`, `app_project_archive`, `app_project_delete`, `app_project_edit_source`, `app_project_edit_template_data`, `app_project_source_count`, `app_project_preview`, `app_project_selection`, `app_project_comments`, `app_project_comment_ack`, `app_project_comment_resolve`, `app_project_comment_reply`, `app_project_comment_dismiss`, `app_project_comment_undo`, `app_project_canvas_edit`, `app_project_canvas_view`, `app_project_canvas_act`, `app_project_export`, `app_project_render`, `app_project_call`, `app_copilot_space_get`, `app_transfer_assistant_assets`, `reference_collections`, `reference_import_collection`, `design_patterns`, `design_pattern`, `reference_add`, `reference_search`, `reference_get`, `reference_delete`, `design_galleries`, `design_gallery_ingest`, `sources_list`, `source_add`, `source_ingest`, `source_status`, `vitruvius_status`, `motion_templates`, `motion_save`, `motion_list`, `motion_get`, `motion_render`, `motion_sound_plan`, `motion_sound_render`, `site_audit`, `site_audit_reports`, `mark_audit`, `mark_test_sheet`, `mark_reports`, `diagram_style_list`, `diagram_style_get`, `diagram_style_save`, `diagram_style_remove`, `diagram_style_apply`, `diagram_atlas_projects`, `diagram_document_link`, `diagram_document_publish`, `diagram_document_list`, `diagram_document_get`, `diagram_document_save`, `diagram_document_edit`, `diagram_document_undo`, `diagram_document_history`, `diagram_document_compare`, `diagram_document_import`, `diagram_types`, `diagram_render`, `diagram_get`, `diagram_list`, `diagram_delete`, `diagram_brand_onboard`, `diagram_brands`, `diagram_brand_delete`, `page_check`, `design_rules_list`, `theme_list`, `theme_deal`, `theme_check`, `theme_memory`, `page_kept`, `design_slop_audit`, `design_direction_brief`, `design_preset_list`, `design_pick_themes`, `design_preset_apply`, `design_figma_import`, `protocol_check`, `design_alternatives_create`, `design_alternatives_list`, `design_alternatives_get`, `design_alternatives_add`, `design_alternatives_evaluate`, `design_alternatives_criteria`, `design_alternatives_analyze`, `design_alternatives_decide`, `instrument_create`, `instrument_list`, `instrument_get`, `instrument_update`, `instrument_compute`, `instrument_explain`, `instrument_check`, `instrument_export`, `visual_parity`, `visual_parity_get`, `visual_parity_list`, `visual_parity_delete`, `remake_start`, `remake_get`, `remake_list`, `remake_code`, `remake_continue`, `remake_fidelity`, `remake_stop`, `remake_delete`, `benchmark_catalog`, `benchmark_start`, `benchmark_get`, `benchmark_list`, `benchmark_compare`, `benchmark_stop`, `benchmark_resume`

</details>

- Workspace tools include `software_modules`, `software_module_set`, `software_projects`, `software_project_read`, `software_references`, `software_environment_link`, `software_check`, `software_inspect`, `software_analysis_start` and `software_result_retain`. To undo a module setting, pass the values from `previous` back to `software_module_set`.
- The reference libraries expose `showcase_recipes`, `showcase_recipe`, `showcase_source`, `showcase_remake`, `web_guide_search`, `web_guide_read`, `web_legacy_scan`, `web_legacy_family_scan`, `craft_search`, `craft_read`, `craft_page`, `craft_model_site`, `craft_model_views`, `craft_motion_check`, `ui_set_install` and `ui_set_fetch`.
- The [native catalogue](vitruvius_hoard/software/catalog.json) lists all Design, Babel and Theseus tool schemas.
- Mopple's Hoard comparison (read side of `design_search` and Babel's `docs_search` only): the setting `knowledge_backend` (`PUT /api/settings`, body `{"knowledge_backend": "local"|"shadow"|"mopple"}`) defaults to `local`, which changes nothing. With `shadow` the local answer is returned exactly as before and, in a background worker, the same question is asked to Mopple's Hoard restricted to origin app `vitruvius`; the comparison (document and rule ids, overlap, timings, never text) is appended to `mopple-shadow.jsonl` in the data folder (last 2000 lines), and the `knowledge` block of `/api/health` and `/api/status` reports backend, comparisons, mean overlap, errors and dropped comparisons. `mopple` behaves as `shadow` for now: Mopple does not answer yet. The Babel module has the same setting of its own, kept in its own settings (`GET`/`PUT /babel/api/settings`, same body), for its documentation search (`docs_search` and `GET /api/search`): with `shadow` the question goes to Mopple restricted to origin app `babel`, once per library that could answer (the libraries of the local hits first, at most 8) under the `babel:[ecosystem, name, version]` scope the importer filed its entries in; the comparison (`entry:<id>` ids, overlap, scopes asked, timings) goes to `mopple-shadow.jsonl` in Babel's data folder and the `knowledge` block appears in `/babel/api/health`. The manifest names both routes in `x-family.status_path` (`design` and `docs` lanes), so the Hub's central memory panel reads them directly; a module that is off answers 409 there and is not started.
- Related across the family: the page of a design project (Applications, not the live canvas or the preview) has a folding section with what the other apps of the family know about that project, grouped by app, each entry opening the exact place in its app. The page only names the project (`GET /design/api/app-projects/{id}/related`, `.../related/open`; the element at `/design/api/family/related.js`); the server builds the question from the project's name and the first 400 characters of its description (only the name and up to 8 distinctive words reach the memory, never the project's pages, styles or code), always asks in the personal sphere (anything the page sends as `title`, `text` or `scope` is ignored) and leaves out this app and the modules it hosts (`vitruvius`, `babel`). Unknown or archived projects answer 404 without asking. A memory that is down or slow shows a discreet note with a retry button within 1.5 s.
- Family links: `hoard://app/type/id` addresses written in a project's brief (shown under its name) and in library notes, descriptions and rule texts become compact links «app · title» that open the exact place in the owning app (routes of the design module: `GET`/`POST /design/api/family/open`, `GET /design/api/family/open/describe`, `GET /design/api/family/uri-links.js`). An address of a module that is off (`/design/…`, `/babel/…`, `/theseus/…`) opened in a browser shows a short page that explains it and offers «Turn … on and open» (one explicit click, then the same address, hash included, opens); API calls keep the JSON 409. On a phone the design library no longer overflows sideways and the documentation interface turns its sidebar into an icon rail. Family addresses also open and highlight projects, Babel library entries and documentation sets.
- Open by URI: a central-memory result opens the exact item here. The manifest declares `x-family.open` (12 patterns: design `source`, `document` with its `section:` passage, `style`, `palette`, `font-pairing`, `rule`, `project`; Babel `document` with its `symbol:` locator, `library`, `docset`) pointing at `/design/#/open?uri=` or `/babel/#/open?uri=`, which ask `GET /design/api/open` / `GET /babel/api/open` (read only; the memory names items by a SHA-256 of their identity, so the module recomputes those names over its own rows, cached and rebuilt on a miss) and go to the item: the library item view `#/library/item?kind=&id=&chunk=` (`GET /design/api/library/item`, the passage marked and scrolled to), the entry panel in Search, or the marked row in Libraries/Docsets. A design module that is off answers 409 instead of the page.

## Screens

<details>
<summary>Screenshots</summary>

<img src="docs/screenshots/gallery.png" width="420" alt="Gallery"> <img src="docs/screenshots/library.png" width="420" alt="Library">
<img src="docs/screenshots/critique.png" width="420" alt="Critique"> <img src="docs/screenshots/tokens.png" width="420" alt="Tokens">

</details>

## Project layout

| Path | Contents |
| --- | --- |
| `vitruvius_hoard/` | Python package: API, design tools, rendering, critique, diagrams, benchmarks, web guides (`webguide/`) and craft library (`craft/`) |
| `client/` | React/Vite interface |
| `babel_client/`, `babels_hoard/` | API documentation module |
| `theseus/`, `software_native/` | Reverse-engineering module and Node analysis engine |
| `mcp_server.py` | MCP stdio bridge |
| `faustus-plugin.json` | Faustus plugin manifest |
| `docs/` | Reference docs |
| `provenance/` | Source and licence inventory |
| `tests/`, `babel_tests/`, `theseus_tests/` | Test suites |

## Development

Install the `[dev]` extra for the Python tests. Run each suite from the repository root.

```bash
python -m pytest -q
python -m pytest -q babel_tests
python -m pytest -q theseus_tests
```

Licence: see `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md`.
