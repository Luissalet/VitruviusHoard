<img src="app-icon.png" width="96" alt="">

# Vitruvius's Hoard

A local software workbench: interface design, version-exact API documentation and reverse engineering in one app. [Castellano](README.es.md)

<img src="docs/screenshots/gallery.png" width="760" alt="The applications made in Vitruvius">

## What it is

Vitruvius's Hoard is the design and software-analysis studio of the Hoard family. It has three independent native modules: **Design** (interface design library, rendering, critique, tokens, motion, diagrams and application projects), **APIs** (version-exact documentation and checking of Python libraries) and **Reverse Engineering** (static and dynamic analysis of binaries, packages and web captures). A new profile enables Design and prepares its bundled library. Automatic work and the other modules are initially off. The workbench restores explicit module settings on subsequent starts.

A root workspace ties them together: a design/source project with an exact source revision can be linked to API environments and to a reverse-engineering project, and results keep identifying the revision they were produced for even after the source is edited. Retained results can be read with their modules off. The workbench and the Design and Babel interfaces offer English and Spanish (Spain).

Language-model work in the app uses only the globally selected model through Faustus. Provider keys stay in Faustus, the selection follows Faustus when the Hub's "Run on" moves it to a Spark, and there is no local fallback model.

## What it does

### Design library and rules

Design and API searches support `knowledge_backend` per module. Choose `local` for local search, `shadow` to compare results in the background or `mopple` to retrieve central matches with current local passages, symbols and citations. Both searches retain local results if central recall fails.
- Open the rule or passage directly from a local search result. The library can also search central memory with `family_memory_search` and open matches in their owning app, including the cited section when available.
- **Prepare library** in the workbench adds the bundled Design examples offline and reports what is available. It can be run again after the first start to add missing bundled examples.
- Searchable library of design criteria, styles, palettes and font pairings, plus a reference gallery with collections, original HTML patterns and curated design galleries that can be captured as references.
- The Form controls pattern provides a token-styled select, localised date and time fields, and a keyboard-accessible option group. Render recommends it when a form is detected. The browser lint reports visible controls that still use the default appearance on pages with design tokens.
- Briefs return domain-specific copy drafts, showcase recipes and three distinct library directions. Record the art direction in Alternatives before building a new design. [Alternatives workflow](docs/ALTERNATIVES.md)
- A lint rule registry (static, browser and visual engines) with severities, packs and Spanish text; `design_lint` can run the static engine alone after every edit. An interaction pack checks keyboard, focus and ARIA: controls without a name, click handlers on elements that are not controls, widgets missing what their role requires, and, in a real browser, a Tab walk that finds controls only a pointer can use and tab stops with no visible focus indicator. `design_critique` scores them and reports the walk.
- Lint on a browser capture measures action labels and reading density in the rendered viewport. Label wrapping includes explicit line breaks in the layout, even when the text boxes overlap. Render each visible step of a multi-step form to check it. `design_lint` returns sampled `rendered_fonts` on Chromium captures, with the first declared family and the platform faces that painted the glyphs at the widest viewport. Small tap targets include selector and dimensions. Pass `tokens_id` to recognise the system's intentional background and heading/body faces. Capture several viewport widths to distinguish responsive headings from other off-scale sizes.
- Critique in three tiers: Floor (never waived), Reflex (waivable with a reasoned justification) and Finish (advice). The gate passes only without Floor findings and open Reflex findings; a clean-context review gives a fresh second look.
- Cliché audit: renders a page at eight widths by default and scores the signs of a generic look from 0 to 100, with a fix plan and a design direction brief.
- **Look check:** measures a URL, an application, an HTML file or a capture in the DOM and in the picture, without a model, and returns each fault with its element, box, value and fix, framed on the capture. For an application, each fault that one line can correct becomes a change to keep or discard on the canvas. See [Look](docs/LOOK.md).
- **The family's design system:** values, rules, 18 pieces and four starting screens read from the theme every app shares. A new application can start from one of the screens, and an existing one can put the theme on. See [Look](docs/LOOK.md#the-familys-design-system).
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
- Motion compositions on a timeline of scenes, with the picture updated on every edit, three typefaces per text and templates. They export to MP4 or HTML, and MP4 can include sound events mixed to a target of -14 LUFS. **Pace** re-checks the composition after each edit: entrance durations, time on screen to read each text, the final hold and text inside the safe zone of its format (16:9, 9:16 with platform overlays, 1:1).
- Diagram editor with templates, connectors, groups, undo/redo and revisions; isometric diagrams, brand profiles, a reusable shape-style library, import of Mermaid, Excalidraw and draw.io subsets, and export to JSON, SVG, PNG, PDF or an interactive HTML reader. **Share diagram** lets you copy a document or shape link, save it in an Atlas project and publish a card to central memory. See [docs/DIAGRAM_EDITOR.md](docs/DIAGRAM_EDITOR.md).
- Logo audit and test sheet: single-colour behaviour, contrast, small-size legibility and more, scored out of 100.
- SEO and GEO site audit with indexability, security headers, web vitals, AI-crawler access and a phased action plan. See [docs/SITE-AUDIT.md](docs/SITE-AUDIT.md).

### Canvas

<img src="docs/screenshots/canvas.png" width="760" alt="The Canvas with four changes an agent proposes, each marked on its element">

Build an application or a page on the real thing. Choose a template, describe what you want or start blank, then shape it with handles and menus while the agent edits the same page. The [Canvas guide](docs/CANVAS-GUIDE.md) walks through it and the [reference](docs/APP_CANVAS.md) covers the API and MCP tools.

- **Template gallery:** 440 applications, pages and blocks in everyday categories, with desktop and phone previews, styles, brand colour and language. A description returns three proposals with their reasons.
- **Original applications:** [Pulso](docs/APP_TEMPLATE_CATALOG.md#pulso-caja-de-ritmos) (drum machine), [Estancia](docs/APP_TEMPLATE_CATALOG.md#estancia-planificador-de-interiores) (room planner), [Pliego](docs/APP_TEMPLATE_CATALOG.md#pliego-un-taller-de-carteles) (poster studio), [Platea](docs/APP_TEMPLATE_CATALOG.md#platea-selección-de-butacas) (theatre seating), [Cuenca](docs/APP_TEMPLATE_CATALOG.md#cuenca-un-panel-de-datos) (data dashboard), [Veredas](docs/APP_TEMPLATE_CATALOG.md#veredas-un-mapa-de-rutas) (route map), [Oficio](docs/APP_TEMPLATE_CATALOG.md#oficio-una-tienda-de-cerámica) (shop), [Fase](docs/APP_TEMPLATE_CATALOG.md#fase-un-programa-de-conciertos) (concert programme), [illustrated covers](docs/APP_CANVAS.md#illustrated-covers) and more.
- **Pieces drawer:** basic components, 336 library blocks that take the project's colours and typeface and adapt to the room they are given, and your own saved pieces, which work in every project. Copy, cut and paste between projects.
- **Direct editing:** select, nest, reorder, align, resize, pin, scroll and type on the page or in the element tree. Right-click for the piece's menu. Every change can be undone.
- **Look:** shapes, fills, gradients, project colours, five kinds of glass, metal, paper, neon, relief, aurora, textures, images with framing, typeface pairs and a style brush.
- **Motion:** entrances, pointer responses, continuous movement and scroll effects for each piece, with cascades for groups.
- **Sites:** several pages made and ordered from the Canvas, all in view at once. Link a button by dragging it to its page. Headers, footers and cards are linked pieces: change one copy and all change, while each can keep its own words or picture. A table fills a list of cards and gives every record its own page. See [Sites](docs/SITES.md).
- **Desk:** zoom, also with two fingers on a touch screen, phone view beside the canvas, and a size check at four widths with fixes you can try first.
- **Agent:** common orders (“frosted glass”, “add a pricing section below”, “pin this here”, “lift on hover”) apply at once without a model. Other requests go to the agent with your selection, and its named cursor shows where it is working. Pinned comments become tasks it can resolve.
- **Changes to keep or discard:** what the agent changes waits on the element itself, before and after, and you keep or discard it one by one, by element or all at once. A setting in the conversation lets it write directly. See [Canvas](docs/APP_CANVAS.md#changes-to-keep-or-discard).
- **Export:** a [standalone ZIP](docs/APP_PROJECTS.md#standalone-output) with its styles, scripts, licences and data.

### Application projects and instruments

- Projects with templates or custom sources, typed collections, relationships and atomic SQLite actions with undo. The preview, the standalone export and the agent share the same data API. [Application projects](docs/APP_PROJECTS.md)
- History names the author of each edit. Undo one step, return to a revision, [compare revisions](docs/APP_PROJECTS.md) file by file or branch a variant. Projects can be archived and restored.
- Exact source edits for agents (`app_project_patch`), with revision checks, guarded forms and a ready-to-resend answer when a match is ambiguous.
- [Critique loop](docs/APP_CRITIQUE_LOOP.md) that keeps the best revision, its score and the criteria that changed.
- Project addresses, cards in central memory and shared projects in Atlas.
- Voice for existing forms ([voice assistant](docs/APP_VOICE_ASSISTANT.md)) and an optional [transfer assistant](docs/APP_TRANSFER_ASSISTANT.md).
- Instrument factory: a typed spec of inputs, formulas and outputs becomes an app project with generated tests and a stdlib-only standalone export, plus an explainer. See [docs/INSTRUMENTS.md](docs/INSTRUMENTS.md).
- Protocol checker: explores every interleaving of a small bounded protocol, checks invariants and deadlocks, and returns the shortest counterexample with a reproducing pytest file.

### APIs (Babel)
- Indexes Python packages by exact version, answers lookups and checks source against the selected environment, with docsets, locales and Ask the docs.
- Dependency upgrade rehearsal: indexes the current and target versions in an isolated folder, diffs the API surface and classifies every use in a project as broken, at risk or fine.

### Reverse engineering (Theseus)
- Interface in Spanish and English, with the same side, language and theme as the rest of Vitruvius.
- Projects, artifacts, findings, scenarios, comparisons, native sessions, recordings and portable evidence that stays readable after import, without the original files.
- Binary analysis: read-only command queries and explicit command execution, GNU binary inspection, ELF layout, symbols and native context, Android packages and resources, .NET members, Electron sources, firmware, Flutter/Dart snapshots, WebAssembly, packet captures and live editor sessions.
- Web captures: script bytes and source maps, process captures with declared services, and scenario-based reconstruction checks.
- Equivalence workshop: suites of reference/candidate commands compared on identical fresh sandboxes, property tests with shrinking, a rules bank with executable checks, stateful sequences against a real HTTP service, and a causal performance workshop.
- The implemented scope and known gaps are listed in [docs/THESEUS-COVERAGE.json](docs/THESEUS-COVERAGE.json) and [source synchronisation](docs/THESEUS-SYNC.md); the module covers what that inventory declares.

## How to run it

Requires Python 3.11 or later. Building the Design interface requires Node 22.13 or later. Use Node 22.19 or later for the analysis core.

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

Linux and macOS:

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

`design_library_prepare`, `design_library_undo`, `design_search`, `design_brief`, `design_rules`, `styles_search`, `palettes_search`, `fonts_search`, `render_preview`, `design_lint`, `design_critique`, `page_assay`, `render_compare`, `tokens_generate`, `tokens_get`, `tokens_list`, `tokens_preview`, `tokens_delete`, `app_transfer_assistant_assets`, `app_templates`, `app_cover_preview`, `app_project_create`, `app_project_list`, `app_project_get`, `family_memory_search`, `app_project_workspace`, `app_project_publish`, `app_project_variant`, `app_project_compare`, `app_project_refresh_voice_assistant`, `app_project_update`, `app_project_patch`, `app_project_add_voice_assistant`, `app_project_edit_source`, `app_project_edit_template_data`, `app_project_canvas_operate`, `app_canvas_blocks`, `app_canvas_piece_save`, `app_site`, `app_site_page`, `app_site_link`, `app_site_piece`, `app_site_content`, `app_project_canvas_edit`, `app_project_source_count`, `app_project_archive`, `app_project_delete`, `app_project_change_undo`, `app_project_undo`, `app_project_preview`, `app_project_selection`, `app_copilot_space_get`, `app_project_canvas_view`, `app_project_canvas_act`, `app_project_comments`, `app_project_comment_ack`, `app_project_comment_resolve`, `app_project_comment_reply`, `app_project_comment_dismiss`, `app_project_comment_undo`, `app_project_export`, `app_project_critique_loop`, `app_project_critique_round`, `app_project_critique_round_undo`, `app_project_render`, `app_project_fonts`, `app_project_call`, `reference_collections`, `reference_import_collection`, `design_patterns`, `design_pattern`, `reference_add`, `reference_search`, `reference_get`, `reference_delete`, `design_galleries`, `design_gallery_ingest`, `sources_list`, `source_add`, `source_ingest`, `source_status`, `vitruvius_status`, `motion_templates`, `motion_save`, `motion_list`, `motion_get`, `motion_render`, `motion_sound_plan`, `motion_sound_render`, `site_audit`, `site_audit_reports`, `mark_audit`, `mark_test_sheet`, `mark_reports`, `diagram_style_list`, `diagram_style_get`, `diagram_style_save`, `diagram_style_remove`, `diagram_style_apply`, `diagram_atlas_projects`, `diagram_document_link`, `diagram_document_publish`, `diagram_document_list`, `diagram_document_get`, `diagram_document_save`, `diagram_document_edit`, `diagram_document_undo`, `diagram_document_history`, `diagram_document_compare`, `diagram_document_import`, `diagram_types`, `diagram_render`, `diagram_get`, `diagram_list`, `diagram_delete`, `diagram_brand_onboard`, `diagram_brands`, `diagram_brand_delete`, `page_check`, `design_rules_list`, `theme_list`, `theme_deal`, `theme_check`, `theme_memory`, `page_kept`, `design_slop_audit`, `design_look_check`, `design_look_reports`, `design_look_family`, `design_look_fix`, `design_house_system`, `design_house_apply`, `design_direction_brief`, `design_preset_list`, `design_pick_themes`, `design_preset_apply`, `design_figma_import`, `protocol_check`, `design_alternatives_create`, `design_alternatives_list`, `design_alternatives_get`, `design_alternatives_add`, `design_alternatives_evaluate`, `design_alternatives_criteria`, `design_alternatives_analyze`, `design_alternatives_decide`, `instrument_create`, `instrument_list`, `instrument_get`, `instrument_update`, `instrument_compute`, `instrument_explain`, `instrument_check`, `instrument_export`, `visual_parity`, `visual_parity_get`, `visual_parity_list`, `visual_parity_delete`, `remake_start`, `remake_get`, `remake_list`, `remake_code`, `remake_continue`, `remake_fidelity`, `remake_stop`, `remake_delete`, `benchmark_catalog`, `benchmark_start`, `benchmark_get`, `benchmark_list`, `benchmark_compare`, `benchmark_stop`, `benchmark_resume`, `app_template_catalog_search`, `app_template_catalog_get`, `app_template_catalog_recommend`, `app_template_catalog_create`

</details>

- Workspace tools include `software_modules`, `software_module_set`, `software_projects`, `software_project_read`, `software_references`, `software_environment_link`, `software_check`, `software_inspect`, `software_analysis_start` and `software_result_retain`. To undo a module setting, pass the values from `previous` back to `software_module_set`.
- The reference libraries expose `showcase_recipes`, `showcase_recipe`, `showcase_source`, `showcase_remake`, `web_guide_search`, `web_guide_read`, `web_legacy_scan`, `web_legacy_family_scan`, `craft_search`, `craft_read`, `craft_page`, `craft_model_site`, `craft_model_views`, `craft_motion_check`, `ui_set_install` and `ui_set_fetch`.
- The [native catalogue](vitruvius_hoard/software/catalog.json) lists all Design, Babel and Theseus tool schemas.
- Applications, diagrams, design systems, compositions and references are offered to the other apps of the family: each can be listed, previewed and handed over in its formats (page in one file, ZIP, SVG, PNG, PDF, CSS, tokens). The app takes in pages and pictures as references.
- `/` opens the applications. The modules and the code workbench are at `/modules`, which is also what `/` shows while Design is off.
- Central memory: library searches can be compared with Mopple's Hoard in the background, and each project page shows what the other apps of the family know about it. `hoard://` addresses become links that open the exact place in their app, and memory results open the exact item here. See [family memory and addresses](docs/FAMILY-LINKS.md).

## Screens

<details>
<summary>Screenshots</summary>

<img src="docs/screenshots/gallery.png" width="420" alt="Applications"> <img src="docs/screenshots/library.png" width="420" alt="References">
<img src="docs/screenshots/critique.png" width="420" alt="Look check"> <img src="docs/screenshots/tokens.png" width="420" alt="Design systems">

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
