# Native application projects

The Applications page and `/api/app-projects` expose a complete source workspace. `app_templates` lists work board, reference library, inventory, booking and static page. `app_project_create` saves the source and the standalone Python server. No framework repository, external CLI, generated model or workbench installation is required to run the exported app.

Use `template: "static-page"` for a landing page, article or other standalone page. It starts with a single editable page, its layout and a stylesheet. Use `files` at creation to supply source you already have in one call. The work-board starter remains the default for projects that need a records interface.

In **Create application**, **Application language** defaults to the current workbench language and can be changed before creating the project. The choice controls the generated layout, pages and record controls. When calling the API or agent tool, pass `lang: "es"` or `lang: "en"` to make the same choice. When completing partial source, the starter uses this language for missing files and keeps supplied files as written. Saved projects and exports keep their existing source.

For a browser capture, static floor checks for colour and style skip stylesheet selectors whose required elements, IDs or classes are absent from the captured widths and page source. Selectors with interactive or more complex conditions retain their usual lint coverage. Source-only lint still checks the declared stylesheet.

`page_check` checks an owned preview in a browser. Writes blocked while the page loads and before the case acts appear in `startup_blocked_writes`. This includes `fetch` and XMLHttpRequest writes from timers or frame callbacks scheduled at startup, including native async callbacks resumed after an `await` in Chromium. When the read-only boundary intercepts a request from a case's action, the report records the case as `blocked` and lists its ID, description and request in `blocked_cases`. Blocked cases have a separate count and prevent a successful `works` verdict. When the boundary blocks an explicit criterion, the checker still runs the other requested criteria and marks skipped automatic cases as unchecked.

Automatic coverage presses navigation links once and gives each case a fresh tab with clean browser storage. If an enabled native radio button or checkbox receives the pointer at the centre of its own label text, each derived click on that text exercises the native control. Double-press cases measure the page after both presses.

The checker defaults to a 105-second limit to allow a response inside the Hub CLI's 120-second limit. For a different transport limit, pass a smaller `timeout_s` in the tool arguments to leave room for the response. A run that reaches its budget returns `timed_out: true`, completed cases, and `stopped_at` with the current phase, case and action when available. Once the plan is known, `unchecked_cases` lists the cases still pending or attempted without a verdict, with reasons when available. Any cases already blocked appear in `blocked_cases`.

## Source and data

`app_project_create` and `app_project_get` return the project ID, selected revision, preview status and a `file_manifest` with the path, UTF-8 byte length and SHA-256 of each source file. The creation receipt also includes its undo call. Creation and retrieval use the same options. By default the receipt omits all source bodies. `include_files: true` returns history and editable source bodies. The export runtime, packaging files and known shared assistant assets stay in the manifest. `include_all_files: true` returns the complete package with history. On `app_project_get`, `file_paths: ["pages/index.html"]` takes precedence and returns exactly that file, including shared files when requested. Each receipt lists all sources in `file_manifest` and the bodies it did not send in `omitted_files`, with each file's path, UTF-8 byte length and SHA-256. Pass `revision` to read a retained revision. After restoring an archived project, use the same `app_project_get` options to retrieve it.

For saved design tokens or library examples, request just `project.json` with `file_paths`. The Canvas conversation uses the active preview to identify the page and reads its current saved revision. It includes that page's complete HTML up to 65,536 UTF-8 bytes and lists project files in the manifest. If the page exceeds that limit, the conversation tells the assistant to read the exact path with `app_project_get` and `file_paths` before editing. Use `app_project_edit_source` for selected text, attributes or classes and `app_project_patch` to insert or remove tags. Once an edit is accepted, report the change in one line.

Use `app_project_patch` with the current `expected_revision` for literal replacements in existing CSS, JS, HTML, JSON or Markdown files. Send `file`, `old` and `new` as top-level strings for one change. Use `replacements` for multiple changes and keep those fields inside each entry. Earlier callers can still send a one-entry list. The list applies in order, including successive edits to one file. A replacement without `occurrence` requires one match. To select a repeated literal, supply its one-based `occurrence` as a JSON integer. The index refers to the source after earlier entries in the same batch. A stale revision or unresolved match leaves the source untouched.

A `literal_match` rejection reports the exact `occurrences` and gives line numbers and contexts for the first ten matches. If matches exist, copy `retry_with` and set `occurrence` to the intended match. For one change, resend the returned arguments. In a batch, replace only the entry identified by the one-based `replacement` field. Keep the other entries in their original order. You can also extend `old` with nearby text to make the match unique.

Before saving, the server checks changed HTML for unclosed or unmatched tags and keeps an existing h1 on each affected page. A heading can move between the page source and its shared layout. A rejected batch leaves the saved revision, history and live preview intact. Apply all parts of a markup edit in one batch. One successful batch produces one history step, updates a running preview and returns changed file metadata and an undo call. For HTML, the patch searches equal-width copies in which typographic double quotes compare as straight double quotes. Matches can overlap. The patch replaces the selected span in the original file. HTML writes repair only paired typographic attribute delimiters around a value with no quote or angle bracket. Mixed, nested or unclosed typographic delimiters are rejected. Quotes in already valid attribute values and page text stay literal. The receipt reports the number of recovered delimiters as `quotes_normalized`. An attribute whose delimiters remain invalid is rejected with its location and an example. The check misses a mixed pair of attribute quotes when another attribute intervenes, for example `title="before» data-extra='x' data-note=" after"`. The server saves that HTML as received, as it did before this change.

Agent source revisions preserve the count of each control type and named field in existing literal HTML forms. For example, replacing a submit button with a text field returns `form_control_removed` with the file, form, kind, original fragment and a `removal_example` for that exact control. Forms match by unique `id` or `name` in the same file. For unnamed forms, the check first pairs unchanged control sets, then pairs forms with shared field names when the match is unique on both sides. It also pairs a sole unmatched form on each side. An equivalent control such as `<input type="submit">` can replace a `<button>` in the same batch. Direct user edits can remove controls intentionally.

When the person expressly requests removal, delete the control markup using `app_project_patch` and include `"remove_controls": [{"file": "pages/index.html", "form": "enrol", "control": "send"}]`. Identify a form by unique `id` (optionally prefixed with `#`) or `name`, or use its original one-based position as `@N` for an unnamed form. Identify a control by unique `id` or `name`. For a control without either, use its associated label text prefixed with `label:`, for example `label:Organisation`. The label must be unique in the original form. A label can wrap the control or sit immediately before it in the same container. Control positions are rejected.

For a removal authorised by `label:`, the resulting form must have no control associated with that original label. That authorisation only covers the selected control. The other controls must still pass the usual check for control types, names and identifiers. To rename a label while keeping its control, send an ordinary patch without a removal declaration.

`file` scopes the reference to a specific source file. Leave `remove_controls` absent when adding a field. A missing, ambiguous, duplicated or retained control returns `invalid_remove_controls`. An additional protected removal returns `form_control_removed`. Rejected edits leave the revision, history and preview in place. Setting `hidden`, `disabled` or CSS visibility still works as an ordinary edit. A successful removal records `removed_controls` on the undoable history step and appears in Conversation and activity.

`app_project_update` accepts a file patch and `expected_revision`; unchanged files are preserved. Disjoint edits merge across newer revisions. A conflicting edit to the same file reports the affected path and preserves both the current saved revision and the caller's draft. Earlier revisions remain readable/exportable. The UI retains drafts while switching files, revisions and projects, and keeps edits made after an asynchronous save started.

When saving a source file, Applications shows HTML validation errors in the interface language. The source editor passes `ui_lang` (`en` or `es`) to `PUT /api/app-projects/{id}`. The HTTP route defaults to English.

Project creation and source edits return an `app_project_undo` call. Use it while the recorded update is still current. Undoing a source edit restores the earlier source and retains both revisions. The creation receipt only applies while the project has had no saved source edits. If you save a revision and then undo it, the history stays and the creation receipt cannot be used to retire the project.

A content revision can appear at several points in the edit history. Undo follows the active sequence of saved steps, so restoring a repeated revision keeps the predecessor of the occurrence reached. Going forward again with **Redo** passes `redo: true` to `app_project_undo` (or the HTTP route): the restore then returns to the step the last undo left, even when the same content also appears earlier in the active sequence. **Undo step** keeps changes to other files. It returns a conflict with the affected paths when an active later edit changed one of the step's files, even if those files now have the same content as they did immediately after the step.

### Archive and restore

Use **Archive project** in Applications and confirm. The preview closes and the project moves from **Active** to **Archived**. The project ID, saved revisions, records and existing exports are kept. Use **Restore** on its archived row to make the project available again. Open the preview when you want to resume.

Use `app_project_archive` with the project ID, `expected_revision`, `operation: "archive" or "restore"` and `confirm: true`. For a receipt that also checks whether the archive state has changed, pass `expected_updated_ts` from the current project or archived listing. A change returns an `undo` call for the opposite operation with both checks set. The HTTP equivalent is `POST /api/app-projects/{id}/archive`. Both interfaces reject stale checks. The HTTP API returns 409 for a conflict. An already applied operation with the current checks returns `changed: false`.

In **Archived**, choose **Delete permanently…** and confirm the named project. This removes its project directory, including saved sources, records, comments and exports kept there. It cannot be undone. Copies exported elsewhere stay in place.

Call `app_project_delete` with the archived project's `id`, `expected_revision` and `expected_updated_ts` from `app_project_list(archived: true)`, and `confirm: true`. The HTTP equivalent is `POST /api/app-projects/{id}/delete` with the same body fields except `id`. Use `lang: "es"` for Spanish messages. The operation closes any owned preview and returns `id`, `name`, `path`, `files` (file count), `bytes` (sum of file sizes) and `deleted: true`. Active projects and stale checks return 409, and a missing or already deleted project returns 404. The server accepts a 16-digit lowercase hexadecimal ID and checks the directory path, index and contents for links and junctions before renaming. It verifies the stored ID, archive state, revision and update timestamp. The project directory is then renamed on the same volume. If the rename fails, the API returns 500 `delete_failed` and the project stays intact and restorable in Archived.

Once the rename succeeds, both project lists and lookups exclude the project, including after restart. The receipt reports how many files and bytes were removed from the retired directory. A 200 receipt with `cleanup_complete: false`, `remaining_path` and a localized `warning` identifies the folder left for manual cleanup. A fully removed directory returns `cleanup_complete: true`.

Use `app_project_list` to list active projects or use `archived: true` to find archived ones with their revision and update timestamp. The HTTP archive list is `GET /api/app-projects?archived=true`. Restore an archived project before reading or editing its source.

A single-record-type `project.json` declares `name`, `description` and `fields`. Fields have an identifier `name`, human `label`, `type` (`text`, `number`, `boolean`, `choice`), optional `required`, and `choices` for a choice field. A choice field can include `choice_labels` to display friendlier text for its stored values. Record identity uses the reserved `id` property. The original starter supplies matching `contracts.d.ts` and an annotated client; custom schema edits should keep their custom declarations/client consistent. Runtime input validation uses the running revision's schema. Existing stored values are retained rather than silently migrated or removed when a schema changes.

The server discovers `pages/**/*.html`: `index.html` defines the containing path and `[parameter].html` defines a dynamic segment. `layout.html` wraps each page. Templates support `{{name}}`, `{{description}}`, `{{table}}`, `{{form}}`, `{{count}}`, `{{query}}`, `{{record_title}}` and, for each `[segment]` in the file path, an escaped `{{param_<segment>}}`: `pages/accounts/[id].html` reads its value as `{{param_id}}`, not `{{id}}`. A marker the runtime does not know is served as written; `app_project_get`, `app_project_create` and the edit tools list it in `unknown_markers` with the marker to use instead. This is HTML templating with server-rendered content; it does not execute template expressions. Source files can be edited to change the runtime itself.

Data lives separately in `app-projects/<id>/data/app.db`. It survives preview restarts and source revisions. The record API uses SQLite write transactions; independent field updates merge in one transaction. The supplied client sends changed fields for edits and retains newer form edits if an older request completes. Source revision history is independent of data. The single-record-type API retains its existing data operations.

## Collections and declared actions

A `vitruvius-app/v2` project declares named `collections` and `actions` in `project.json`. Create a custom project with `app_project_create` using `template: "custom"` and a `files` map with `project.json`, `layout.html`, `pages/index.html` and any other pages or assets. Omit `server.py` to save the current built-in standalone runtime with the project. To upgrade an existing project, save the new specification and the current `vitruvius_hoard/app_runtime.py` as `server.py` in the same source revision. Earlier source versions and their data are retained. The legacy starter reads its original single-type records, and the v2 runtime uses separate tables for named collections.

Each collection has `fields` and optional initial `records` with explicit string IDs. Identifiers for collections, actions and fields start with a letter or underscore and can contain ASCII letters, digits and underscores. Record IDs also allow hyphens and can start with a digit. A new collection's records are inserted together on its first start, including references between collections declared in either order. Editing initial records after the first start leaves the stored records intact. A source-only export loads the stated initial records on first start. An export with data keeps the captured records and action receipts.

Fields are required by default. In addition to the v1 field types, `integer` accepts integers in the range from −(2⁵³−1) to 2⁵³−1 and optional inclusive `min` and `max`. Use it for money in minor units. A `ref` field names a target `collection` and takes an existing record ID. A `text` field with `format: "iban"` normalises whitespace and case and checks the generic IBAN form and MOD97 checksum. Declare that format on stored and input fields used in the same lookup.

Actions validate the `input` field list. `exactly_one` can require one of the named optional inputs. Omit an absent field. `confirmable_by_voice` is metadata for clients that gather and confirm data before submitting it.

- An expression is a scalar literal, `{"input":"field"}`, `{"record":"lookup_alias","field":"field"}`, `{"negate":expression}` for an integer, or `{"coalesce":[expression,...]}` to select the first present value.
- An optional named `lookups` object resolves records by exact field value. Each entry uses `collection`, `field` (including `id`) and `equals` (an expression). A missing match yields no value. Multiple matches reject the action with `ambiguous_reference`. Lookups run in declaration order and can use earlier aliases.
- An optional `different` pair of expressions rejects equal values when both are present. An effect's optional `when` runs it when the expression is present, including a present zero or false.
- An `adjust` effect names `collection`, `id`, integer `field` and `amount` (a signed integer expression). A debit below the field minimum returns HTTP 409 with `insufficient_balance`. A `create` effect names `collection` and a `values` object of field expressions. An absent evaluated value is omitted and required fields still apply.

The following action deducts units from a seeded stock record and logs the change.

```json
{
  "format": "vitruvius-app/v2",
  "name": "Stock room",
  "collections": {
    "stock": {
      "fields": [{"name": "units", "type": "integer", "min": 0}],
      "records": [{"id": "shelf-1", "units": 12}]
    },
    "entries": {
      "fields": [
        {"name": "stock_id", "type": "ref", "collection": "stock"},
        {"name": "units", "type": "integer"}
      ]
    }
  },
  "actions": {
    "take": {
      "input": [
        {"name": "stock_id", "type": "ref", "collection": "stock"},
        {"name": "units", "type": "integer", "min": 1}
      ],
      "effects": [
        {"op": "adjust", "collection": "stock", "id": {"input": "stock_id"},
         "field": "units", "amount": {"negate": {"input": "units"}}},
        {"op": "create", "collection": "entries",
         "values": {"stock_id": {"input": "stock_id"}, "units": {"input": "units"}}}
      ]
    }
  }
}
```

These declarations run the fixed operations in order inside a single SQLite write transaction. If any effect fails, the transaction rolls back every change and no receipt is committed. On success the response contains `ok`, `action`, `undo_token` and an ordered `changes` array with each effect's `collection`, `operation` and resulting `record`. Undo reverses the receipt atomically and returns 409 if newer changes or references would be lost. The app can supply an idempotency key per confirmed operation. A retry with the same key and normalised input returns the original receipt, and a different input or already undone receipt returns 409.

| Operation | Owned preview and standalone HTTP | `app_project_call` arguments besides `id` |
| --- | --- | --- |
| Discover schema and actions | `GET /api/schema` | `operation: "schema"` |
| List or search records | `GET /api/collections/{collection}?q=...` | `operation: "list", collection, query?` |
| Read one record | `GET /api/collections/{collection}/{record_id}` | `operation: "get", collection, record_id` |
| Execute an action | `POST /api/actions/{action}` with the input object as JSON and optional `Idempotency-Key` header | `operation: "invoke", action, data, request_key?` |
| Undo an action | `POST /api/action-receipts/{undo_token}/undo` | Apply the returned `undo` call or use `operation: "undo_action", undo_token` |

The native `POST /api/app-projects/{id}/call` accepts the same arguments as the tool. V2 runtime errors use an `error` message and a stable `code`. Custom pages can use relative API URLs and present translations based on those codes. When the failure belongs to named inputs the response also lists them in `fields`: `same_value` for a `different` rule, `exactly_one` when none or several of the alternatives arrive (`fields` holds the ones that did, or all of them when none did), and `invalid_input` for a missing or malformed field. V2 HTML templates provide `{{name}}`, `{{description}}`, `{{query}}`, `{{param_<segment>}}` (`{{param_id}}` in `[id].html`) and `{{content}}`.

An integer field can take its `min` or `max` from another integer field of the same record: `{"name":"balance_cents","type":"integer","min":{"negate":{"field":"limit_cents"}}}` lets a card go down to minus its own limit while an account without a limit stops at 0. A sibling without a value counts as 0. Use a custom client to render or act on collections.

For step-by-step transfer entry by text and local microphone, see the [transfer assistant](APP_TRANSFER_ASSISTANT.md).

## Preview, calls and inspection

`app_project_preview` starts an owned hidden Python process on a free loopback port, or stops that project's process. It reuses a healthy process for the same revision. When changing revisions, it starts the captured source and switches the proxy after the new runtime is ready. Editing the source, applying a canvas edit, refreshing the voice assistant, or undoing a change updates a running preview after the new runtime is ready. The running preview keeps its loopback URL and session. If the new runtime fails, the edit remains saved and its result includes `preview_warning`. The previous healthy runtime remains available and `app_project_get` reports the revision actually served. A stopped preview remains stopped. The preview works in the workbench iframe or an independent browser tab. Previews stop when Vitruvius shuts down, while records and source remain saved. Replacing, stopping or failing to start a preview removes the owned runtime's temporary source copy. Saved snapshots, application records and startup logs remain available.

In Applications, **Open preview** starts the saved revision in the workbench. **Open in tab** opens the preview at the full width of the browser. Copy its link to reuse it across restarts. The workbench host accepts both `/design/api/app-projects/{id}/preview/open` and `/api/app-projects/{id}/preview/open`. An optional URL-encoded `path` query parameter opens a page such as `/transferir?lang=en`. Set `lang=es` on the stable link for Spanish error messages. The link reuses a running preview or starts the saved revision and waits for it to be ready. It responds with a non-cached 307, a retryable 503 if startup fails, or 404 for an archived or unknown project. The `app_project_preview` start result supplies the short `open_path` alongside the current `url`.

The Applications page connects the App Dock bridge to the visible preview. Agents can read the open page with `app_project_canvas_view` and point at or operate its controls with `app_project_canvas_act`. See [the canvas tool and frame contract](APP_CANVAS.md).

For single-record-type projects, `app_project_call` provides `list`, `get`, `create`, `update` and `delete`. Their standalone application exposes the following routes.

- `GET /api/health`, `/api/schema`, `/api/routes`.
- `GET/POST /api/records`, `GET/PATCH/DELETE /api/records/<id>`.
- `POST /actions/create`, `/actions/update`, `/actions/delete`.

Inputs are checked against the declared field types and choices; text stays literal in server-rendered pages. These are application JSON calls with a generated typed client, not component compiler transforms. Additional runtime behavior belongs to the editable project's code.

`app_project_render` captures the selected owned preview through a local browser worker into render history. `path` chooses another page (`/accounts/daily`, `/records?q=search`) and `dark: true` captures the dark scheme; the project, revision and source SHA stay in the receipt, with the page and scheme. A path the application does not serve is refused with the list of its pages. The receipt includes the render ID, preview URL, widths, screenshot paths, project identity, source revision and source SHA. Its lint summary includes the score, finding counts and the Floor and Reflex findings. Pass `detail: true` for the full findings, metrics and raw browser probe. `design_critique` can inspect the render by ID. Full-page screenshots capture up to 16,000 CSS pixels of height per width. Each file reports `page_height`, `captured_height` and `truncated`. `capture_truncation` lists the cropped widths with both heights. Applications and Critique show the warning, and `design_lint`, `design_critique` and `page_check` include it when given that render ID. The warning describes the image coverage. Page checks open the saved page revision. Source is pinned for a preview process, and data can change between screenshots if users continue editing it. The ordinary HTML patterns, reference gallery, tokens, diagrams, movement and criterion library remain available.

`app_project_fonts` keeps typefaces inside the project. With only `id` it lists the faces the project carries and the addresses of font services it still loads. With `expected_revision` it writes every family found in those links, plus the ones in `families` and `files`, as `@font-face` data in `assets/project-fonts.css`, saves each licence in `assets/fonts/`, links the sheet before the others and removes the service links. `heading` and `body` point the project's font variables (`--vt-heading`, `--font-heading`, `--font-body`…) at a family. A family is downloaded once from the open Fontsource catalogue and kept in the data folder; Barlow and Instrument Serif come with the app. If one family cannot be found its link stays and `failed` says why. The change is one revision with undo. `GET` and `POST /design/api/app-projects/{id}/fonts` do the same.

`design_critique` and `page_assay` can also open a loopback preview by URL. Assay uses the page in place so its relative assets remain available. The critique counts consecutive Tab stops inside one native date or time input as a single control and follows focus to the remaining fields. Loopback assay reads the preview. Use the publication's synthetic form check to verify an inbox write. Set `VITRUVIUS_BROWSER_CHANNEL=chrome` to prefer the installed Chrome channel, for example on a machine with more than one supported channel.

### Try a font pair on a saved project

Open **Canvas → Typefaces** on a compatible catalogue project. Each sample shows the heading face on the left and the body face on the right. Try a pair, resize the preview and check the number of lines in the first heading. The panel reports horizontal overflow at the current preview width. **Show saved** and **Show preview** switch between the two treatments. **Cancel** clears the trial. **Apply fonts** saves a single revision. Use **Undo** to restore the previous sheet.

Choose **Mix fonts** to set **Headings** and **Body** separately. The selectors include the saved families and five built-in choices. Change just one to keep the other intact, or choose **Swap fonts** to exchange them. **Show pairs** returns to the six presets and keeps the preview. If the preview takes too long to respond, the panel tries once more. **Retry preview** repeats the check without saving.

**Magazine** uses Instrument Serif for headings and Barlow for body text. **Studio** uses Barlow throughout. Both work offline with the same font files in the exported ZIP. **Book** and **Column** use Georgia for body text, **Index** uses a system monospace for headings, and **System** uses the platform interface font. System families and glyph fallbacks can vary by device. Use **Check sizes** to compare the saved result at four widths.

The editor changes `--vt-heading` and `--vt-body` in `assets/starter-tokens.css`. It keeps colours, monospace tokens, text edits and overrides on individual elements. Only the bundled fonts used by the chosen pair are embedded in the stylesheet, with their OFL notices. The panel is available when the starter has a compatible root palette, unambiguous heading and body variables, and any previously generated font block is intact.

Call `app_typefaces` on the workspace MCP with `{"id":"…"}`. Pass its `revision` to `app_typefaces_apply` as `expected_revision` together with the project `id` and a `choice` from the returned options, for example `review` for Magazine. For a custom pair, use `mix:<heading key>:<body key>` with keys from `faces`. For example, `mix:georgia:barlow` sets Georgia headings and bundled Barlow body text. The keys `heading` and `body` refer to the current revision, so `mix:heading:barlow` leaves headings alone and `mix:body:heading` swaps the saved fonts. Read `current_mix` to identify a combination even when `selected` is null. Use the returned undo action to revert a change. The HTTP equivalents are `GET` and `POST /design/api/app-projects/{id}/typefaces`. The POST body contains `expected_revision` and `choice`. The HTTP preview response also includes the local font data for the canvas.

### Try a different palette on an edited project

Open **Canvas → Palette** on an original catalogue starter or an illustrated cover. Select **Light** or **Dark** and a swatch. Try the page at different widths and switch between **Show saved** and **Show preview**. **Cancel** clears the trial without changing the saved revision. **Apply palette** saves one CSS change for every page that uses the sheet. Use **Undo** to restore the previous colours. The starter selection in `project.json` records the origin of the project. Its fonts, content, local overrides and illustrations keep their authored values.

The contrast numbers compare text and accent colours with the background token. Inspect the result with **Check sizes** to measure rendered text, including local overrides. The canvas checks the active document’s root values before allowing a trial. An unlinked sheet or conflicting style can prevent the preview.

- With MCP, read `app_project_get`. When the receipt includes `palette_file`, request that single path in `file_paths`. Compare `palette.current` with `palette.options`. Pass the chosen option’s `patch` object to `app_project_patch` and use the returned undo call to revert it. The patch is bound to the selected source revision.
- With HTTP, use `GET /design/api/app-projects/{id}/palette` to see the current colours, variants and ratios. Send `{"expected_revision":"…","choice":"civic-dark"}` to `POST` on the same route. A revision conflict returns HTTP 409. Reload the current project before trying again.

For custom projects use a simple initial `:root` rule in `assets/style.css` with six-digit hex values for `--surface`, `--ink`, `--accent` or `--bg`, `--fg`, `--primary`. The catalogue’s `assets/starter-tokens.css` takes precedence and uses the `--vt-` roles. Keep these declarations unique. Complex or ambiguous rules need manual editing.

#### Colours from an image, a reference or a brand

Choose **Custom** in the palette. Type a three or six digit hex value or use the colour picker. **From image** reads a still PNG, JPEG or WebP of up to 2 MiB and 24 megapixels. It offers up to six distinct swatches, ignoring transparent padding. **Gallery** lets you search saved references and pick a colour from a result. Switch between **Light** and **Dark** and compare the preview with the saved page before applying it.

The palette derives tinted surfaces and text from the chosen hue in OKLCH. It keeps the original accent when it reaches 4.5∶1 on the background, panel and soft surface and against its button text. Otherwise the panel shows the adjusted accent. Only the resulting project variables are saved. The sample image stays out of project files and the ZIP.

- HTTP accepts `{"color":"#285966"}` or `{"data_url":"data:image/png;base64,…"}` at `POST /design/api/app-projects/{id}/palette/sample`. Use a returned option ID and revision to save through the palette route above.
- On the workspace MCP, call `app_palette_sample` with the project `id` and either `color` or `data_url`. For a gallery colour, use a hex entry from the `palette` returned by `reference_get`. Each option has its source `seed`, resulting `values`, `adjusted` flag, contrast ratios and a ready-to-use `patch` for `app_project_patch`.

### Size a heading across screens

In **Canvas → Check sizes → Check 4 widths**, choose a width to read the font size and line count under **Headings**. A title can wrap intentionally. It does not count towards the findings. Select **Adjust heading → Fluid type** to try an estimated single line when available. You can also select a text element directly on the canvas and enter your own sizes. Set whole pixels at 320 and 1440 px, between 12 and 320, with the second size equal to or larger than the first. The four width buttons show the interpolation. **Show original** and **Show preview** switch between versions. **Reset to suggestion** restores the proposed endpoints and **Cancel** clears the trial.

The live preview checks the selected element and stylesheet rules before enabling **Apply size**. Matching priority rules, including those inside media queries, or stylesheets the browser cannot inspect can block the trial. Review the element’s CSS if the canvas reports a conflict.

**Apply size** writes one inline `font-size` with a bounded CSS `clamp()` or a constant when both sizes match. **Check again** measures the saved result. Use **Compare screenshots** at each width to check the line breaks and surrounding content. **Undo** restores the previous revision. Check other widths, font loading, overriding CSS and zoom before export.

For MCP, call `app_project_render` with the project ID, `isolated: true` and `widths: [320,390,768,1440]`. The API route is `POST /design/api/app-projects/{id}/render`. Each measured `layout` row can include up to twelve simple visible `headings` with `element`, a text excerpt, `lines`, `font_px`, `available_px` and an optional editable `target`. A `fit` requires the same unique source heading and text at all requested widths, at least one wrap or horizontal overflow, and an estimated fit of at least 20 px at every sample. The estimate uses the browser's font metrics, reserves space for tracking and a margin, and stays within the measured font sizes. It includes `from_width`, `to_width`, `from_px`, `to_px` and `styles`.

To apply a measured fit, call `app_project_canvas_operate` or `POST /design/api/app-projects/{id}/canvas/operations` with `targets: [heading.target]`, `expected_revision: heading.target.revision` and `operations: [{op: "style", styles: heading.fit.styles}]`. Render again to verify the result.

### Check repeatability

In **Canvas → Check sizes → Check repeatability**, compare two loads of the same saved home page at 320, 390, 768 and 1440 px. Select a width, open **Compare screenshots** and drag the divider between **Load 1** and **Load 2**. Use **Highlight changes** to locate differences that meet the threshold. Measurements and editable targets come from the second load.

| Mark | State | Meaning |
| --- | --- | --- |
| = | `identical` | Both full captures have the same RGB pixels. |
| ≈ | `below_threshold` | Some pixels differ, all by fewer than 16 levels in every RGB channel. |
| ≠ | `changed` | At least one channel differs by 16 or more, or a pixel exists in only one capture. |
| ? | `partial` or `unavailable` | A screenshot was cropped or could not be compared. |

Only complete, exact matches count towards **Identical captures**. The check uses software rendering for both passes to reduce variation in vector artwork. Each pass reads the same source revision with a new temporary database copy. Isolated checks use fresh browser storage and cookies for each width. The widths in one pass share that pass’s temporary server. Live data, clocks, animation and random choices can still change. Identical pixels only describe the two captures on this machine.

Use `app_project_render` with `{"id":"…","repeat":true}` or send `{"repeat":true}` to `POST /design/api/app-projects/{id}/render`. This implies `isolated: true` and also accepts `revision` and `widths`. The top-level `id` identifies the second render. The response includes `repeatability.first.id`, `repeatability.identical` and one entry per viewport in `repeatability.checks`. Inspect `viewport_width`, `state` and, when available, `raw_changed_pixels`, `changed_pixels`, `max_channel_delta` and `regions`. Both captures are in render history. If a render fails, the receipt contains an error and omits the comparison.

### Find visual changes between two captures

In **Canvas → Check sizes**, run **Check 4 widths** on the saved home page. Edit a piece, save and use **Check again**. Select a width and open **Compare screenshots**. Drag the divider to compare both versions or use **Previous** and **Latest**. **Highlight changes** marks affected pixels in pink over a muted view of the latest capture. Small regions also show the same crop in both versions side by side when there is enough screen height. Use the arrows to move between regions, click the region number to return to its location, or choose **100%** for a closer look. Toggle the highlight off to return to the divider. Comparison leaves the project and its history unchanged.

The measurement includes rows added or removed at the bottom. Partial captures only describe the visible area. Repeating the check without edits can reveal variable content or small rendering differences. The comparison distinguishes identical pixels from differences below the threshold. It measures the screenshots, without judging which design looks better.

For the same comparison via MCP, run `app_project_render` twice with `isolated: true` and the same widths. Pass the two render IDs to `render_compare` as `render_a` and `render_b`, plus a shared `width`. The HTTP equivalent is `POST /design/api/renders/compare`. See [the response fields](API.md#post-apirenderscompare) for region coordinates, coverage and exact pixel counts.

### Check text contrast on the saved home page

In **Canvas → Check sizes → Check 4 widths**, select a width and look under **Text contrast**. The report shows examples of low contrast, their text and background colours, the measured ratio and the minimum. **Locate** selects a unique source element. When there is one colour that meets the measured thresholds across 320, 390, 768 and 1440 px, use **Preview colour** to try it on the canvas. **Cancel** clears the preview. **Apply colour** saves an inline colour at all widths. **Check again** measures the result and lets you compare the two captures. **Undo** restores the previous revision. Recheck after changes to the page or stylesheet, including any rules that override inline styles.

For the same check by MCP, use `app_project_render` with `isolated: true` and `widths: [320,390,768,1440]`. The API route is `POST /design/api/app-projects/{id}/render`. Each measured `layout` row can include a separate `contrast` report. It counts measured and skipped elements, flags a limited sample and returns the total failure `count` plus up to eight `findings` with the lowest ratios relative to their targets. A finding can include a source `target`. A `suggestion` requires matching simple text, source and foreground at every requested width, including passing widths. Ambiguous fills that could track the text colour, matching priority rules and stylesheets the browser cannot inspect require manual review. The search adjusts OKLCH lightness and checks the resulting sRGB colour on each measured background. The suggested ratio refers to the current row.

To accept a suggestion, call `app_project_canvas_operate` or `POST /design/api/app-projects/{id}/canvas/operations` with `targets: [finding.target]`, `expected_revision: finding.target.revision` and `operations: [{op: "style", styles: {color: finding.suggestion.color}}]`. Use the receipt's undo action to revert the change. Measure the saved result again before export.

The check samples the first three text rectangles per element on solid, opaque backgrounds and checks them against screenshot pixels. It uses a minimum ratio of 4.5, or 3 for large text (24 CSS px, or 18.66 CSS px at weight 700 and above). It examines up to 500 visible text elements among the first 5,000 elements. Review complex backgrounds, transparency, overlays, states, unmeasured text and intermediate widths separately. A clean sample cannot establish accessibility for the whole application.

## Selecting elements on the preview

With the preview open, **Select** (button, or `Alt+Shift+S`) turns on a selection mode over the framed page. Hovering shows a thin outline with the element name. The outline clears when the pointer leaves the preview, and a chosen element keeps its own outline and label. A click selects it, `Shift`+click adds or removes one, `Tab`/`Enter` choose by keyboard, `Esc` leaves the mode. Outside the mode the page is used normally, and the overlay has no transitions under `prefers-reduced-motion`. The chips below the preview list what is selected (tag, class, text, source position, and "affects N elements" when several served elements share one source position); each chip has a remove button, and **Clear all** empties the list.

Each selected element is a card: a stable selector (`data-vid`, then `id`, then a unique `data-vsrc`, then the shortest unique `tag:nth-of-type()` path), its visible text (up to 200 characters), its HTML (up to 1200 characters), its box in page coordinates, tag and classes, a few computed styles, `same_vsrc_count`, its source position when the page carries one (`data-vsrc="file:line:column"`, or the position of the `{{marker}}` that generated it, with `data-vgen`), `own_vsrc` (whether that position is the element's own), and the revision the page was served from. A page without annotations still selects; the card then says it has no source position. The card also carries `clip`, a small image of the element made by the page (an SVG `foreignObject` drawn to a canvas, up to 150 KB). Pictures the page has already loaded (`<img>`, `<canvas>`, CSS background images) are drawn into the clip from their own pixels, including a project's own SVG and PNG assets, also when the selected element is itself the picture; one the browser will not hand over (another origin) or that is not loaded is left out of the clip, and the card says so (`clip.omitted`, `clip_note`): the tool returns its size and, with `clips: true`, its pixels as a data URL; the copilot and App Dock contexts carry only its description.

The revision comes from the served page (`<meta name="vitruvius-preview-revision">`), not from what the workbench believes, and travels in every message and card. The selection reaches the agent three ways: the copilot turn context carries a card per element (selector, source, text, HTML excerpt, styles, revision), the page's App Dock context (when the bridge is present) carries the whole card of each element in its `view` (`kind: preview-selection`, with the revision) and names them in `summary` and `focus`, and the read-only tool `app_project_selection` (`id`) returns the full list of the open preview, so "change this" needs no description. An empty list says nothing is selected.

The list belongs to the open workbench and stays in its browser memory. Following a link to another page clears it. Reloading or replacing the preview frame keeps it while the same workbench remains open on that page. A separate workbench starts with an empty selection, even when the preview process is still running. The read-only tool asks a single open workbench for its current selection and verifies the served revision before returning it. Each element is remembered as what it was when chosen: tag, visible text, source position, place among its siblings and the names it declares (`data-vid`, `id`, `href`, `name`). A `data-vid` or `id` is the element's own name: the element that still has it is the same element wherever it moved (two rows with the same text and different ids keep their own selection when swapped), and when nothing has it any more the selection expires; `href` and `name` tell lookalikes apart. After a new revision is served (a live refresh patches the page in place), or when the page replaces the element, it is matched again by tag and text; several lookalikes are told apart by source position and then by place, and a source position alone is never an identity across revisions (editing the source reassigns positions, so swapping two rows moves the selection with the row's text, not with the position). An element whose text changed at the same place and whose old text appears nowhere else is the same element edited in place, unless the new text used to belong to a neighbour. Otherwise the element is kept in the list as **expired**: flagged in the chips, listed apart by the tool (`expired`, never in `selection`), and removable by the person; it is never handed to a neighbour. A frame the live refresh swaps in (after an edit of `layout.html`, for instance) is greeted by the workbench, which gives it the selection back, so chips, highlight and tool agree again. A live selection needs the served revision and each selected card must belong to that revision.

The script is `vitruvius_hoard/preview_scripts/preview-inspector.js` (also served at `/api/app-projects/preview-inspector.js`; `preview_inspector.inspector_script()` returns its text). It is loaded only into the owned preview, next to the App Dock bridge, by whatever injects scripts into the preview pages; it is never part of an export, and `server.py` does not reference it. It has no dependencies and no vendored code. Its overlay lives in a shadow root under its own element whose inline `!important` style (and re-attachment, if the page removes it) keeps project CSS from hiding it; the crosshair cursor is an adopted stylesheet, so the page's own inline styles are never touched.

Messages use the bridge's envelope, `{hoardDock: 1, type, ...}`, and only travel between the preview frame and the Vitruvius page that frames it. The host checks the source window and origin of every message. The inspector listens only to its parent window and fixes the parent's origin once, from the browser's ancestor origin or else from the first `inspect/hello`; messages from any other origin are ignored afterwards.

- page → host: `dock/inspector-ready {mode, page, revision, selection}`, and `dock/select {mode, page, revision, selection}` after every change. `selection` is the whole list of cards.
- host → page: `inspect/hello`, `inspect/mode {on}`, `inspect/clear`, `inspect/remove {index}`, `inspect/dismiss {index}` (an expired item), `inspect/restore {items}` (identities: selector, tag, text, vsrc, own_vsrc, parent, index, near, revision, expired).

`GET /api/app-projects/<id>/selection` and the agent tool read the active selection through the canvas relay. The relay sends `inspect/read-selection` to the open frame and returns its answer without storing it. An explicit `PUT /api/app-projects/<id>/selection` can still supply an in-memory selection for the current preview revision. Ordinary selection and close stay in browser memory.

`GET /api/app-projects/<id>/canvas-edit/scale` reads the current page's snapping tokens for the given preview revision and root font size. Explicit editing actions use `POST /api/app-projects/<id>/canvas-edit` to validate and apply changes.

### Source positions in the preview

The owned preview maps each served opening tag in `layout.html` and `pages/**/*.html` to a `data-vsrc` value such as `pages/index.html:1:49`. Lines and columns start at 1 and count Unicode code points, including an initial BOM. The offset points to the opening angle bracket. The preview preserves the original newlines and source files. The static `public/` site follows its own client and asset paths.

`app_project_source_count` takes id, vsrc and an optional preview path (including its query). It returns `same_vsrc_count` for that rendered response, with the preview's revision. Reusing `{{content}}` in a layout can serve the same source tag several times. The table and form fragments mark their existing top-level elements with `data-vgen` and the marker's source position. For a generated descendant, use the closest `data-vgen` ancestor.

`app_project_edit_source` takes id, vsrc, tag, `expected_revision` and a change. Use the revision from the preview that supplied the selection. A mismatch in revision, tag or position requires a fresh selection. The receipt reports the saved revision, preview status, and each changed file's path, UTF-8 byte length and SHA-256 in `changed_files`. A material edit includes an undo call. An identical edit returns `changed: false` and an empty `changed_files` list. Pass `include_files: true` for the full saved project with source contents.

### Rejected agent edits

A positional edit that would leave the source unchanged returns `no_source_change`. For a stale or mismatched source position, the tool returns `source_position`. When the file has an editable element, the error includes an example for that file and its current revision. A rejected patch can report `preserve_fragment` for a form control or `closest_literal` for a missing match.

Canvas binds the interface language at the beginning of a conversation turn. When tool calls arrive without a turn ID, diagnostics use the newest active turn registered for that project. Re-registering an existing turn extends its lifetime and preserves its order and rejection count. Rejected writes to a known project go to its separate diagnostic journal. Use the read-only `GET /api/app-projects/{id}/edit-rejections` to inspect it. It keeps up to two rotating generations of at most 32 entries and 768 KiB each. Requested replacement snippets are limited to the first 300 characters of each value and the first 64 replacements per call. The revision history and undo sequence exclude diagnostic events.

After three consecutive rejected source edits, the tool tells the agent to stop editing and explain the attempted change and its rejection. The panel displays the rejected edits and the limit while the turn runs. It requests a stop when the live stream supplies the run ID and the three results match the journal. A missing acknowledgement is shown as an unconfirmed stop.


- `{"kind":"text","value":"New label"}` replaces a single direct literal text node, preserving surrounding source indentation.
- `{"kind":"attribute","name":"aria-label","value":"New label"}` sets a literal attribute. A null value removes it.
- `{"kind":"class","operation":"add","value":"emphasis"}` adds one class. Use remove to remove it.

A marker-generated fragment, a text node with template bindings or an attribute bound to a marker identifies the marker in the error. Use `app_project_edit_template_data` for project name and description. Edit the corresponding records or styles for other generated content. The position tool also reports ambiguous text when an element has multiple direct text nodes and leaves script and style bodies to the source editor. Use `lang: "es"` for Spanish edit messages.

The HTTP equivalents are `POST /api/app-projects/{id}/source-edit` and `GET /api/app-projects/{id}/source-count`. The packaged starter runtime applies the map only when launched by the owned preview. Exported source and the ordinary standalone server contain no preview markup. Earlier stock starters get the source map in preview while retaining their exact saved runtime on export. Custom runtimes can use the starter's optional template-rendering hook. The preview reserves the `data-vsrc` and `data-vgen` attribute names.

### Edit template text

Call `app_project_edit_template_data` with the project `id`, its current `expected_revision` and `name`, `description` or both.
The tool updates the corresponding data in `project.json`. The runtime renders `{{name}}` and `{{description}}` as escaped text
where the saved templates use them. Use ordinary text or a quoted text attribute such as `aria-label`. The same call can set
`description` to an empty string. Generated content, record fields and request parameters continue to use their own data.

The receipt lists the saved revision and `changed_files` with a path, byte count and SHA-256. Apply the returned
`undo.tool` with its `undo.arguments` once to restore the previous data. Passing identical values leaves the revision in place. The project history uses the caller supplied by the agent transport and records an unidentified agent for anonymous agent calls.

En castellano, indica `name` o `description` y la revisión vigente. La herramienta cambia los datos del proyecto, conserva
las plantillas y devuelve un recibo breve con deshacer.

### Live preview

An open Applications preview follows project source changes saved in the editor or by `app_project_update`, `app_project_patch` and `app_project_edit_source`. Undo through `app_project_undo` follows the same path. Unsaved drafts and an explicitly selected historical revision remain available in the source editor.

`GET /api/app-projects/{id}/events` streams `revision` events with the current and previous revision IDs, changed `files`, and inclusive before/after line spans for page HTML. A span with no lines ends before its start. `global_styles` lists changed stylesheets linked by the layout. The event ID is the new revision. A reconnect can use `Last-Event-ID` or the initial `revision` query parameter to recover changes since a saved snapshot.

When the preview has source annotations, a page-only change can replace the affected DOM nodes while preserving the rest of the page. Inert `<template>` contents can be updated in place, including when editing a section beside a template. Unchanged page `<link>`, `<script>` and `<style>` elements stay in the document when an edit moves their source positions. Changes to those elements in the page HTML use the replacement frame. A changed page stylesheet file can load in place. Layout, layout stylesheets and client code load in a replacement frame prepared while the previous page remains visible. The new frame opens on the same route and restores its scroll position when the preview bridge can report them. It opens the project's entry page if the old route has gone away. Custom or older runtimes without source positions use the replacement frame. The preview highlights the changed elements with a short outline and uses a static outline when reduced motion is enabled.
## Comments pinned on the preview

Next to **Select** the preview bar has **Comment** (button, or `Alt+Shift+C`). In the mode a click picks one element (a link is not followed), a note box opens with a crop of the element, and **Save comment** pins the note on it: a compact numbered pin sits at the element's top-right corner. The draft shows a dashed outline and the element name while the person writes. `Esc` leaves the mode. The comment keeps `{vsrc, own_vsrc, vgen, selector, tag, classes, box, element text, page}`, the note, **the revision the page was served from when the element was picked** and the crop. A draft keeps the revision of the page it was picked on: if the preview serves another revision when it is saved, the draft is dropped with a message (the server answers 409), never saved as the newer one. A revision the project does not have is refused with a message.

A comment moves through these states, and the pin shows each one by colour and glyph (and the list by name):

| State | Pin | Moved by |
| --- | --- | --- |
| pending | orange, number | the person saved it |
| seen by the agent | blue ring | the agent acknowledged it (the only step from pending) |
| answered | purple, `?` | the agent replied with a question or explanation (from seen); the person's reply makes it pending again |
| resolved | green, `✓` | the agent resolved it with a summary of what changed (from seen); the project revision holding the change is recorded and must be a real one |
| dismissed | grey, `×` | the agent (from seen) or the person (from pending, seen or answered), with an optional reason |

The agent cannot skip "seen". A batch acknowledgement is all or nothing: if one id cannot move, nothing is written. A resolved or dismissed comment can be reopened by the person, and every step can be undone (the last step of a comment, repeatedly, back to its creation). Nothing is deleted; a project keeps up to 1000 comments.

**Anchors.** The preview paints a pin by the identity recorded when the comment was made: tag, visible text and the attributes that tell look-alikes apart (`id`, `href`, `data-vid`, `name`, `src`, `for`). A changed identity attribute means another element, whatever its text says: a link with the same text but another id or address is not the pin's link. On the revision the pin was made on, a unique `data-vsrc` with the same tag and attributes finds it. On any other revision source positions mean other lines, so only an element with the same tag, the same non-empty text (or an identity attribute) and attributes, found alone on the page or singled out by its place among its siblings, is the same element. If it is ambiguous or changed, the pin is **without anchor**: it keeps its place in a separate **Without anchor** list with its note, state and crop, and is never moved to a neighbour. It is found again if the element returns. The page reports anchors with the revision it serves and the preview session it was served from (`<meta name="vitruvius-preview-session">`, stamped by the preview proxy once per opening of the preview, so it survives live refreshes that swap the process behind it and changes when the preview is stopped and opened again); the server refuses a report that has no session, when the preview is not running, when it serves another revision, or when the session is not the open one, so a late report never revives a lost pin. A long attribute (an address of hundreds of characters) is recorded as its start plus a hash of the whole value, so it is compared in full. Comments made on an earlier revision say so (`stale`).

**Limits.** A project keeps up to 1000 comments and a page up to 300, the same number of pins the preview paints per page: the 301st comment on a page is refused with that reason, so no comment is left without its pin.

**Crop.** When the pin is made, the page draws the element with its computed styles into a PNG or JPEG (the clip the selection makes; at most 300 KB; none when the element is too large or too busy or the browser refuses), and the comment keeps it, as it looked on that revision, in `app-projects/<id>/comment-crops/<comment>.png` (`GET /api/app-projects/<id>/comments/<comment>/crop`). It appears in the editor and in the list.

Comments are stored in the project's own data folder (`app-projects/<id>/comments.json`, written atomically). They are not in the source files, the revisions or an export; the exported application carries no trace of them, crops included.

The agent works them through short tools: `app_project_comments` (`id`, `status`: `open` by default = pending + seen, or `pending`, `seen`, `answered`, `resolved`, `dismissed`, `lost`, `all`; read-only; lists counts too), `app_project_comment_ack` (`comment_ids`), `app_project_comment_resolve` (`comment_id`, `summary`, optional `revision`), `app_project_comment_reply` (`comment_id`, `text`), `app_project_comment_dismiss` (`comment_id`, `reason`) and `app_project_comment_undo` (`comment_id`). The comments waiting for the agent reach the copilot turn context in the same card as the selection (`app-preview-selection`, fields `selection` and `comments`), so selecting an element does not hide them. The list refreshes by polling, so the agent's steps change the pins within seconds.

The page side adds to the inspector's contract: host → page `inspect/mode {on, kind: "comment"}`, `inspect/pins {pins: [{id, n, status, selector, vsrc, own_vsrc, tag, text, revision, attrs, parent, index}]}`, `inspect/draft-clear`, `inspect/pin-focus {id}`; page → host `dock/comment-target {page, revision, element, crop, attrs}`, `dock/comment-anchors {page, revision, session, anchors: [{id, state: "ok"|"lost", vsrc, box}]}` and `dock/comment-focus {id}`. `dock/select` and `dock/inspector-ready` also carry `comment_mode`. The API under `/api/app-projects/<id>/comments` lists (`GET ?status=`), adds (`POST`, with the picked revision and the crop), stores anchors (`PUT /anchors`, with the revision and the preview session the page came from) and takes the person's steps (`POST /<comment>/respond|dismiss|reopen|undo`).

`app_project_update`, `app_project_edit_source` and `app_project_canvas_edit` accept an optional `actor` with `id`, `name` and `color`. The project remembers a caller's declared actor across canvas actions and edits. With no declaration, the caller ID gives the cursor its name and a stable color. In an open preview the agent cursor uses a colored arrow and a contrasting name label with the same color swatch. It travels to the target and pulses before a source revision is saved. Pass `target` with a `vsrc`, a stable CSS `selector` or a document-relative `box` (`x`, `y`, `w`, `h`) when available. The position edit already knows its `vsrc`. A file patch can infer the position of the first edit in changed HTML from the previous source. For changes without a visible anchor, the cursor points to the page. The live preview outlines the change and the edit returns its usual undo call.

The session allows a short window for the animation. A closed preview, an unavailable target or an expired message still allows a valid source edit to save. With reduced motion, the preview shows a static outline after the edit.

### Editing on the canvas

In **Select** mode, select one sourced element to show its width, height, margin and padding handles. Margin and padding have a handle on each side. Dragging previews the change on the page. The value snaps within three pixels of a length token and shows its name. Hold Alt while dragging to bypass snapping. Releasing restores the temporary style and plans the source edit. The preview refresh displays the saved result once the new revision is served.

Press Alt+Enter to focus the first handle and Tab to move through the handles. Use the arrows on the handle's axis to change the value one pixel at a time, or ten with Shift. Enter saves and Esc cancels. Double-click a literal run of text to edit it in place. Enter saves and Esc cancels. Form, table and other marker-generated text remains editable through its project fields, records or source styling.

Canvas style edits use a matching length token from the linked local stylesheets as a CSS variable. The planner reads plain top-level class rules, including grouped class selectors with an optional tag or ID. It confirms the number of matching instances on the open page and warns that the shared stylesheet may affect other pages. If none matches, it adds a stable class at the source position and a rule in the last local stylesheet. The rule also uses the element's literal ID when present, so it can take precedence over a rule for that ID alone. The editor creates and links a project stylesheet when needed. A dedicated rule uses CSS priority to override a normal inline value on the edited property, while keeping existing inline declarations. Edit an inline priority declaration in the source editor first. Other styles and the template sources stay in the retained revision. Use the source editor for conditional or more complex rules.

The browser and the agent use the same planner and write through the normal revision update. The companion tool `app_project_canvas_edit` accepts `id`, `vsrc`, `tag`, `expected_revision`, `path`, and a change. Call with `operation: "plan"` to see the destination, matching token, scale and affected count. A shared-class plan marks the count with `affects_scope: "page"` and `shared_stylesheet: true`. If `confirmation_required` is true, pass its `affects` as `expected_count` with `operation: "apply"`. A changed result includes an `app_project_undo` call. The native HTTP route is `POST /api/app-projects/{id}/canvas-edit`.

Use a source position from the current saved `expected_revision`. A running preview normally follows the saved revision. If it still serves another revision, planning or applying the edit tries to load the current saved revision in the same preview session before reading the page. Start a stopped preview first. A stale revision requires a fresh selection.

- `{"kind":"style","property":"padding-left","pixels":24}` sets a dimension or physical spacing property. Pass `root_font_px` if the preview root font size differs from 16 pixels and the project uses rem tokens.
- `{"kind":"text","index":1,"original":"Old label","value":"New label"}` replaces the second direct nonblank text node. Use its exact original text without surrounding HTML whitespace.

Canvas style editing loads the declared tinycss2 dependency when needed. If it is unavailable, the style edit explains how to restore it and the other preview and text operations remain available.

The inspector uses the existing preview bridge and reported source revision. Canvas requests are `dock/commit` for styles and `dock/text` for text. The host validates the sender and returns `inspect/canvas-edit-result` to the same frame. The overlay lives in the inspector's shadow tree and stays out of standalone exports.

### Canvas screen

The Canvas screen (`#/canvas/<project>` in the workbench, `/design/#/canvas/<project>` from the Vitruvius root) shows one project's preview across the page, with a mode toolbar and a side panel. It uses the same preview, live refresh and App Dock frame bridge as Applications (`client/src/canvas/projectPreview.jsx`) and the same selection panel (`PreviewSelection`), so agent tools, the selection and its restoration after a frame swap behave the same on both screens. The toolbar always offers Navigate. Select and Comment appear only after the inspector in the visible frame announces them in `dock/inspector-ready`; a stopped, reopened or swapped frame starts again with Navigate alone. In Select mode a chosen element shows its resize and spacing handles, which save through the same in-place edit path as Applications. Comments are written, listed and stepped in the same panel. Each mode change is sent to the inspector as `inspect/mode`, and Esc returns to Navigate. While the screen is open the shared copilot opens on the left (`data-hoard-copilot-position="left"`), leaving the right to the preview.

While the Canvas screen is open, Vitruvius reports it to the Dock host through `HoardApp.setContext`: `view: "canvas"`, `focus` with the project, and a `summary` of at most 400 characters naming the revision, the mode, the selected elements with their source positions and any open comments. `selected N` counts only the elements that are active on the revision on screen, as the panel shows them; elements that are gone from that revision are listed apart as expired, without a source position. Comments keep their share of the summary; the active selection fills the rest and says how many elements it left out. When Vitruvius is docked in Faustus, `app_open` with `route: "/design/#/canvas/<project>"` opens this screen beside the chat, and the summary reaches the turn context through the Dock bridge. Agents use the project tools for the complete selection.

## Booking pages

For a new design, take the three directions from `design_brief` through [Alternatives](ALTERNATIVES.md#art-direction-before-building), then call `app_project_create` with `art_direction_study_id` and `template: "booking"`. Supply `items` with a stable lowercase `id`, `title`, `category` and optional `description` for each entry. A text value can be shared or supplied as an `{es, en}` pair. Set `lang: "es"` for Spanish on first load, with `description_es` for the introductory text and `description` for its English version. The site preserves the active category when switching languages.

In **Applications**, **File** opens `public/index.html` by default for new and saved booking projects. This is the home page served by the owned preview. The other source files remain selectable, including the templates for `/records` in the standalone server.

En **Aplicaciones**, **Archivo** abre por defecto `public/index.html`, la portada que sirve la vista previa de Reservas. Los demás archivos siguen disponibles en el selector, también en los proyectos ya guardados.

In **Select**, double-click the title or other literal text on the booking home to edit `public/index.html` in place. When a saved project serves a modified version of the source HTML, the preview shows a read-only notice and points to `public/index.html` in **Applications**. The preview shows where to edit generated text in **Applications**. Open `public/assets/booking.js` for translated labels such as “Catalogue”, or the embedded data in `public/index.html` for the localized description and catalogue entries.

En **Seleccionar**, haz doble clic sobre el título u otro texto literal de la portada de Reservas para editar `public/index.html` en el sitio. Si un proyecto guardado sirve una versión modificada del HTML de origen, el aviso de solo lectura remite a `public/index.html` en **Aplicaciones**. El aviso de los textos generados indica cómo editarlos en **Aplicaciones**. Abre `public/assets/booking.js` para rótulos traducidos como «Catálogo», o los datos incrustados en `public/index.html` para la descripción por idioma y las fichas del catálogo.

Export the booking revision with `app_project_export`. The publishable site is under `public/`, with a root `website.json` form contract. Register the ZIP and publish it with `hub_website_publish_piece`. On the published site, the form returns the reference written to the publication inbox. The owned preview uses the same page and assets for design checks. Es posible filtrar, cambiar de idioma y rellenar la solicitud en la vista previa. Envía la solicitud desde la web publicada para recibir la referencia.

## Standalone output

In **Canvas → Export** or **Applications → Export application**, check the version shown before creating a ZIP. Canvas uses the revision visible in the preview when it is open. The file editor uses the selected saved revision. Drafts are excluded. The optional data copy is a fresh SQLite snapshot, even when exporting older code. The receipt says whether the database was actually included. Changing revision, project or data options resets the receipt.

The exporter sorts source files and fixes ZIP timestamps and file permissions. Each source file keeps its original UTF-8 bytes and line endings. On the same installation, the same project and saved revision produce identical ZIP bytes without a database. With data, the snapshot must also be identical. Paths can differ between downloads. The reserved paths `vitruvius-export.json` and `data/app.db` belong to the manifest and optional database.

Each `vitruvius-export.json` lists the size and SHA-256 digest of every payload file. The exporter checks those files and the manifest by reading the closed ZIP before publishing it. The receipt gives the SHA-256 of the entire ZIP. Choose **Export again** to compare successive receipts or **Check a local ZIP** to compare a file in your browser without uploading it. The check establishes equality with the receipt. It cannot establish authorship.

The API endpoint `POST /design/api/app-projects/{id}/export` and MCP tool `app_project_export` accept an optional `compare_sha256` with the 64 hexadecimal digits from a previous receipt. A successful export returns `verified`, `file_count` (excluding the manifest), `size_bytes`, `manifest`, `includes_data` and, when requested, `matches_sha256`. Compare `source_sha256` separately to distinguish changes in source from changes in records.

`app_project_export` returns a ZIP path/hash and its source revision/hash. The UI supplies a native download link. Export uses the same captured file contents as preview, with exact UTF-8 source bytes. Optional data export makes an online SQLite backup and includes it only when a database actually exists. A code-only export starts with the initial records declared by its collections. A single-record-type export starts with an empty database.

Extract the ZIP and run `python server.py --port 3000` from that directory. Python 3.10+ and its standard library are sufficient. The supplied Dockerfile describes a Python container; cloud deployment/authentication/billing/provider adapters are not configured or certified by this feature. The worker is an editable local application server. No parity with RSC, streaming SSR, experimental compilers or every framework renderer is implied.
