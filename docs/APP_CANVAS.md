# App preview canvas

In **Applications**, choose **Open in Canvas** to select the project on the Canvas. Entering Canvas from the sidebar
selects the last active project created or opened in this browser. Use the project picker to switch or clear the selection.
Choose **Open preview** to start the preview in either view. The preview runs on its own loopback origin and keeps the same address when the project switches revisions. Links, stylesheets and record actions use the project's own routes. Opening the preview in another tab is still available.

## The desk

From 768 px wide, an open project fills the window. The heading holds the project picker, the version on screen, **Export** and a **Project** menu. One row of tools sits under it, and the line at the bottom explains the current mode. The page never scrolls: the preview takes the remaining height and the side panels scroll on their own. The app's sections fold to icons while a project is open. The first button of the heading unfolds them, and the browser remembers that choice.

- **Modes.** A preview opens in **Select** with the **Design** panel. Press **N** to navigate and **V** to select when the focus is outside a text field and outside the assistant. Inside the page, **N** leaves Select or Comment. Alt+Shift+S, Alt+Shift+C and Esc work from both documents. On a phone the preview opens in Navigate and the panels are bottom sheets.
- **Pieces.** The first tool opens a drawer at the left with the basic components, the [library blocks](#library-blocks) and the [saved pieces](#saved-pieces-and-clipboard). Drag a piece onto the page, or select a place first and click the piece. Below 1600 px the drawer and the phone view take turns.
- **Inspector.** The last tool shows or hides the right panel.

### Zoom

Use the − and + buttons, the percentage menu, Ctrl+wheel (or a trackpad pinch) or Ctrl with +, − and 0. They work with the pointer over the page as well, and the browser's own zoom stays at its level. Ctrl+wheel keeps the point under the pointer in place. The buttons and keys keep the selected piece in view. **Fit** (Ctrl+0) is the default: it shrinks a page that is wider than the desk and never enlarges one.

Zoom scales the page without changing its CSS width, so its breakpoints hold. The page gets the height it needs to fill the desk, so zooming out shows more of it and sections sized in `vh` grow. Handles, the floating bar, labels and guides keep their size on screen. From 1100 px, **Auto width** keeps a layout of at least 960 px and fits it when the panels leave less room.

### Phone beside the canvas

From 1100 px, **Phone beside** opens the same page at 390 px next to the canvas. It repeats each saved change of the person or the agent, patches the open page when the change allows it, and follows the main preview to another page. Both views scroll in proportion. In Select, a click there selects the same element in the main preview, and the selected piece is outlined in both. In Navigate, the phone page handles its own input. The agent's canvas tools only see the main preview: the phone view never connects as a Dock host and never publishes a selection.

The frame protocol for this view uses `inspect/mirror {pick, selectors, zoom}`, `inspect/scroll-sync {on}`, `inspect/scroll-to {ratio}` and `inspect/choose {selector, page, revision, additive}` towards the page, and `dock/mirror-pick` and `dock/scroll {ratio}` back. The canvas sends `inspect/zoom {zoom, shift?, reveal?}` to the main page and receives `dock/zoom` with a `step` or a wheel `delta` and its point. New controls drawn in the inspector layer take their screen size from `ui(pixels)` and the rules in `ZOOM_RULES` of `preview-inspector.js`.

## Style brush

1. Open **Inspector → Design**, select the source piece and choose **Copy style**. The swatch and label identify the current sample. Copying leaves the project unchanged.
2. Select another piece. Add more with Shift+click or use **Elements → Select multiple layers**. Each target needs its own editable source in the current revision. Leave the source out of the selection.
3. **Colors** copies text and background colors. **Border & shadow** includes corner radii. **Type** and **Padding** start off because measured pixel values can replace flexible sizing. Enable them to repeat a specific treatment at the sampled size.
4. Hold the preview button with the pointer or focus it and hold Space. The guides disappear during comparison. Release to restore the page. **Paste style** writes one edit for the selection. The inspector checks the selected pieces for matching `!important` rules, including those inside breakpoints. Uncheck protected groups or choose different targets to enable preview and paste. The match count compares measured properties with the checked groups. **Undo** restores the whole batch. Reuse the sample on another selection or choose **Discard**.

The sample stays in this project's open inspector. It uses the values measured at copy time. Editing the original later leaves the sample intact. Images, gradients, materials, dimensions, margins, positioning, content and actions stay with each target. Padding, borders and type can affect layout. Check sizes after applying.

Read the source with `GET /design/api/app-projects/{id}/selection` or MCP `app_project_selection`. Merge the desired maps from `selection[0].style_groups` in order (`colors`, `edges`, `type`, `padding`). Only available properties appear. Skip incomplete measurements and expired sources. Read `style_locks` on each target before applying. Omit protected groups across the selection. Skip the target if the list contains `all` or `unknown`, or if the inspector could not report its locks. For example, with `colors` selected, send the following body to `POST /design/api/app-projects/{id}/canvas/operations` or add the project ID for MCP `app_project_canvas_operate`. Use the actual target revision, selectors and measured colors.

```json
{
  "expected_revision": "current-target-revision",
  "targets": ["#coast", "#hill"],
  "operations": [{"op": "style", "styles": {"color": "rgb(254, 244, 189)", "background-color": "rgb(11, 78, 69)"}}]
}
```

## Library blocks

An insert operation can bring a whole block of the template library into an open page. Find one with `GET /design/api/canvas-blocks` (`q`, `group`, `limit`, `offset`) or MCP `app_canvas_blocks`. The answer lists the blocks and the size of each group for the search. Blocks whose licence has not been verified are left out.

```json
{"targets":["#intro"],"operations":[{"op":"insert","block":"hyperui-marketing-pricing-1","placement":"section"}]}
```

- `placement: "section"` puts the block after the section that holds the target, or last in the page. `before`, `after` and `inside` work as with components. A target inside a paragraph, a link or a button moves out to valid ground.
- `colors: "project"` (the default) spells the block's neutral colours as mixes of the project's paper and ink, and its main hue as the project's accent. Red, green and amber keep their meaning and have a dark version. `colors: "original"` keeps the block's own colours.
- The block's sheet is cut down to the rules its markup can match and written to `assets/blocks.css` inside `@scope ([data-block~="…"])`, so nothing leaks in either direction. Width queries become container queries, and page rules such as viewport heights stay out. A block with a natural width of its own keeps its width queries.
- Inline scripts move to `assets/blocks/<block>.js` and receive a `document` that only sees their own block, so two copies on one page work apart from each other. Framework files go to `assets/blocks/<framework>/` and the licence to `licenses/<framework>.txt`.
- Ids are renamed when they clash, together with the labels and references that point at them. Deleting the last copy of a block removes its rules from the sheet.

The block is an ordinary element afterwards: select inside it, move pieces out, restyle it or delete it. It starts 1.5rem below what precedes it. What the agent adds scrolls into view, unless the person has touched the page in the last four seconds.

## Saved pieces and clipboard

**Save to My pieces** in the menu of a selection keeps it for any project. Ctrl+C, Ctrl+X and Ctrl+V use the same path through a separate slot, so a piece copied in one project pastes into another.

| Action | HTTP | MCP |
| --- | --- | --- |
| List | `GET /design/api/canvas-pieces` | `app_canvas_blocks` with `mine: true` |
| Save the selection or `targets` | `POST /design/api/app-projects/{id}/canvas/pieces` | `app_canvas_piece_save` |
| Copy to the clipboard | `POST /design/api/app-projects/{id}/canvas/copy` | |
| Rename, delete | `PATCH`, `DELETE /design/api/canvas-pieces/{piece}` | |
| Insert | `{"op":"insert","block":"mine:<piece>"}`, or `mine:clip` for the clipboard | same operation |

A piece stores its markup, the chain of elements around it and the sheets of its project. In the same project it is inserted as a plain copy. In another one it travels like a library block, with the rules that reached it through its old ancestors. Glass, pointer light and motion bring the small runtime they need. Text bound to the project name or description is written out. Markup generated from project data cannot be copied elsewhere.

## Background textures

In the Canvas inspector, open Design and select a flat surface. Under Texture, choose Blueprint, Waves, Contours or Graphite. Light ink suits dark backgrounds. Start at the default 12% intensity and check the smallest type at narrow and wide sizes. Remove texture keeps the fill, text and borders. Undo restores the previous revision.

The panel adapts four patterns from the ten recipes in the [craft library](CRAFT-LIBRARY.md). A transparent SVG tile in the saved style travels with the ZIP. It does not change the box, add children or require a network request. Use it on plain fills, including compatible materials such as Paper. An existing image, gradient or another material can compete for the same background layer. Check the preview after changing the fill or material.

Send the same operation to `POST /design/api/app-projects/{id}/canvas/operations` or to `app_project_canvas_operate` with the project `id` added. Omit targets for the current selection.

While a turn of the Conversation is under way, an agent's call without targets edits what was selected when the person sent it, on every revision the turn saves. Otherwise it edits the live selection, and fails when nothing is selected.

`verified` in the MCP answer is measured in the open preview. For materials, colours, borders, shadows and lettering, `changed_on_screen` is false when the piece looks exactly as before, for example because the page uses `!important`. Its `note` gives the reason. `POST /design/api/app-projects/{id}/canvas/order` runs the same check on plain-language orders, in Spanish or English (`lang`).

```json
{"targets":["#cover"],"operations":[{"op":"texture","value":"contour","variant":"light","params":{"opacity":14}}]}
```

Use `blueprint`, `waves`, `contour`, `graphite` or `none`. The ink is `dark` by default in the API. Opacity is an integer from 1 to 25. The selection reports `texture` with the name, ink, opacity and whether the computed background includes that tile. This checks the CSS applied in the open preview. Verify actual contrast in the rendered output before publishing.

## Motion

Select one or more pieces and open **Design → Motion**. Point at a tile to see the effect, click it to apply it. The piece plays the motion in the preview at once and the outline comes back when it ends. **Play** repeats it. A piece keeps one effect of each family, and clicking the marked tile removes it. **Remove motion** takes everything away and gives the source back as it was, including the block in the page head once no other piece moves.

| Family | Effects | Settings |
| --- | --- | --- |
| On entrance | `fade`, `rise`, `from-left`, `from-right`, `zoom`, `focus`, `wipe` | duration, delay, intensity |
| On hover or keyboard focus | `lift`, `tilt`, `shine`, `press`, `underline` | duration, intensity |
| Continuous | `float`, `pulse`, `marquee`, `drift` (moving gradient) | cycle length, intensity |
| With the scroll | `parallax`, `grow`, `progress` (a bar that fills) | intensity |

**Cascade** works on a container: its direct children enter one after another with the chosen entrance. **Between pieces** sets the gap. Pieces already in view play on load. The rest play as they come into view while scrolling down. A marquee moves the children of a row, or a text as one line, and stops under the pointer. For a reading bar, apply **Progress** to a thin piece and pin it with **Size and position → Position → Sticky**.

In Select and Comment mode the page is still, so outlines, handles and measurements match the saved layout. Switch to **Navigate** to see it as a visitor would. Clicking the preview stops a rehearsal.

The Conversation tab understands short orders without a model, such as «que aparezca al hacer scroll», «que entren en cascada», «que se levante al pasar el ratón», «hazlo flotar», «más lento», «quítale el movimiento», `lift on hover`, `slower` or `remove the motion`. Use the `motion` operation from the API or `app_project_canvas_operate`.

```json
{"targets":["#cards"],"operations":[{"op":"motion","value":"rise","variant":"cascade","params":{"duration":700,"stagger":90}}]}
```

- `value` names the effect and its family follows from it. `value: "cascade"` turns the current entrance, or `rise`, into a cascade. `variant: "single"` goes back to the whole piece.
- `params` takes `duration`, `delay` and `stagger` in ms and `intensity` from 0 to 100. A string such as `"+35%"` or `"-200"` moves the current value. Without `value` it adjusts the motion that the piece already has, in one family when `variant` names it.
- `value: "none"` removes everything, or one family with `variant` set to `enter`, `hover`, `loop` or `scroll`.

The selection reports `motion` with the effect of each family, `cascade` and the current settings.

The piece stores the names in `data-canvas-motion` and the values in a block of its style attribute. One style and script pair in the page head plays them, with no dependency, so they travel in the ZIP. Durations and curves come from the motion rules of the [craft library](CRAFT-LIBRARY.md). The animations only touch transform, opacity, filter and clip-path, and they add to the transform of the piece, so a moved or rotated piece stays where it was saved. The saved page is always the finished state: without JavaScript, with reduced motion and in print every piece is in place. Below the fold nothing is hidden until the page scrolls, so full-page captures show it. Vitruvius holds the motion still before it measures or captures a page. Scroll effects use view and scroll timelines and stay still in browsers without them.

## Images and framing

Select a single image in the preview and open **Design → Image and framing**. To start from an empty page, insert the **Image** component first. Choose a local PNG, JPEG or WebP (still images up to 2 MiB and 24 megapixels). Describe the new image or mark it decorative. The original bytes, including any file metadata, are embedded in the HTML and travel with the project and exported ZIP. The page needs no access to the original file.

**Cover** fills the frame and can crop the edges. **Contain** keeps the entire image visible. Choose a frame ratio or keep the current dimensions. Click the thumbnail or use the horizontal and vertical sliders to adjust the position. At 0% an edge aligns with the start of the frame, at 100% with the end. Moving along an axis has no effect if the image already fits that axis exactly. If the browser cannot read the original thumbnail, the position grid still works.

**Cancel** clears the trial. **Apply image** saves the edits in one revision. Use Undo to restore the previous source, text and framing. For images with `srcset` or inside `picture`, change the sources in the code editor. You can adjust their framing in the inspector.

Use `POST /api/app-projects/{id}/canvas/operations` or MCP `app_project_canvas_operate` with the project ID, current `expected_revision`, and an image target. For example, to frame a product photo without replacing the file

```json
{"targets":["#product"],"operations":[{"op":"image","image":{"alt":"Glazed blue vase","fit":"cover","ratio":"4/5","x":65,"y":35}}]}
```

Position uses two integer percentages. The optional ratio sets CSS aspect-ratio and automatic height while preserving width. A replacement needs both a base64 `data_url` in the image object and `alt` (empty for decorative images). The response includes the embedded file's byte count, format, dimensions and digest in `images`. Use the live measurements to check computed properties, then compare screenshots at your target widths.

## Illustrated covers

Choose **New application → Illustrated cover**. Coast and Peaks are illustrated field journals with an expandable route. The number controls the palette and composition. The same landscape and number reproduce the artwork in either language. Fill empty fields from the example to edit the sample copy, or write your own title and introduction.

**Compare another version** keeps A and opens B with the next illustration. You can change the language, scene, variation and text independently. Switch between A and B at desktop or phone width. These drafts live in the current creation form. Creating the selected option saves just that project.

In **Select** mode, double-click the title or introduction to edit it. Press Enter to save. **Undo** restores the previous version. In **Navigate** mode, expand the route to read the stops. The project includes the route in `pages/index.html`, the editable theme in `assets/style.css` and the local vector print in `assets/cover.svg`. The page records the scene and variation in `data-cover` and `data-seed`. These attributes identify the original illustration. Editing the attributes alone leaves the SVG unchanged.

Use `POST /api/app-projects/cover-preview` (under `/design` on the software host) or MCP `app_cover_preview` with a draft such as

```json
{"cover":{"scene":"peaks","seed":23},"lang":"es","name":"El collado","include_html":true}
```

The response includes the localized `create` arguments, an image description, the SVG digest `art_sha256` and, on request, `html` for a sandboxed iframe. No project is written. Submit `create` to `POST /api/app-projects` or `app_project_create`. The cover option requires the static page starter and cannot be combined with source overrides, fields, records or a custom accent. Once created, use normal source edits and [standalone export](APP_PROJECTS.md#standalone-output).

## Check layout at different widths

**Canvas → Check sizes** opens the **Sizes** tab. Set the preview width in the toolbar to work at the actual CSS width, or pick **Auto width** to follow the workspace. A wider preview shrinks to fit. Pick 100 % in the zoom menu to see it at its size and scroll sideways. Widths simulate viewport sizes, not touch hardware.

1. Choose **Check 4 widths**. Chromium loads the saved home page at 320, 390, 768 and 1440 px, using a temporary copy of the project database. The live preview stays on its page. Reloads include scripts that only run at startup.
2. Select a width to see its screenshot and findings. The checks look for horizontal scrolling, clipped text, overlapping text and uncaught script errors. Ellipsis and line clamping count as intentional. A failed measurement has a question mark. The checks sample the initial state, so try menus, dialogs and form states manually as well.
3. Choose **Locate** for a unique source position on the same page. For a fixed-width parent, check the container as well. If the revision changed, repeat the check. Generated and repeated items may lack an individual source target.
4. Choose a maximum width and a preset. Try fitting a fixed box, wrapping text, letting height grow, stacking children or wrapping them into rows. **Apply** writes a versioned change. **Cancel** clears the trial. Select a checked preset to remove it. Only these controls create width-specific rules. Other inspector edits still affect the base styles.
5. Choose **Check again** after saving. **Compare screenshots** shows the last two measurements at the selected width. Drag the divider or use the arrow keys to inspect both captures. A partial screenshot is marked. Select a thumbnail for the original PNG.

The exported HTML uses a scoped `data-canvas-adapt` attribute and CSS media queries. Narrower rules take priority over broader ones. Inline `!important` declarations can still override the adaptation.

### Balance a heading

Choose **Adjust heading → Balance lines** when the size check offers it. Each bar represents a line of text. The percentage compares the shortest line with the longest. For example, two lines measuring 276.6 and 88.6 px score 32%. Moving one word to the second line can yield 212.5 and 152.7 px, or 72%, at the same font size. Switch widths and choose **Show original** to inspect the actual breaks on the canvas. **Apply balance** saves one undoable `text-wrap-style: balance` declaration at all widths. **Check again** compares the measured results. Browsers without support use their usual wrapping.

The check needs the same editable plain heading at two or more widths. It skips protected styles and ambiguous line boxes. It offers a change if a ratio below 67% improves by at least 12 percentage points, with the same line count and no lower ratio at any sampled width. The canvas checks the live heading against both sets of measurements before enabling the action. A changed preview can require a new check.

### API and MCP

Use `POST /design/api/app-projects/{id}/render` or `app_project_render` with `isolated: true` and an optional `revision`. Isolated checks accept up to eight distinct widths from 240 to 3840 px. Each `layout` row carries either an error or the measured issues. The optional `target` on an issue includes the literal source location, tag and revision. The isolated capture has no live URL.

For a measured heading in `layout[].headings[]`, compare `line_px` and `ratio_pct` with the same fields under the optional `balance` object. To accept the proposal, send one `style` operation with `styles` from `balance.styles`, the heading's `target` in `targets` and its revision as `expected_revision`. Render again to verify the result.

Use `POST /design/api/app-projects/{id}/canvas/operations` or `app_project_canvas_operate` with the project ID. The following example uses a stable selector. For a measured issue, pass its target object in `targets` and the measured revision in `expected_revision`. The latter rejects a stale batch before applying any edits.

```json
{
  "targets": ["#headline"],
  "operations": [
    {"op": "responsive", "value": "fit", "max_width": 768},
    {"op": "responsive", "value": "wrap", "max_width": 480}
  ]
}
```

The values are `fit`, `wrap`, `grow`, `stack` and `flow`. Use `max_width` of 480, 768 or 1024 and `enabled: false` to remove one setting. `GET /design/api/app-projects/{id}/canvas/breakpoints` lists the matching CSS properties. Verify the saved result with another isolated capture and use `app_project_undo` with the returned undo arguments to restore the previous revision.

## Work with the live preview

- `app_project_canvas_view(id, scope?, max_chars?, actor?)` reads the displayed page or current viewport and returns control references.
- `app_project_canvas_act(id, action, args, actor?, target?)` supports `click`, `fill`, `select`, `navigate`, `scroll`, `highlight` and `wait`. It uses the App Dock arguments for that action. Send `actor: {id, name, color}` to identify the cursor. To point out part of a page, call `highlight` with a `ref` or `text` and an optional `note`.
- For `click`, `fill` and `select`, the cursor travels to the control and pulses before the action. The control is outlined after the action. Each actor's cursor starts from its last position in the preview. Agent scrolling and highlighting carry the cursor to the destination. The label and note move outside the target wherever there is space. Use `args.ref`, `args.text` or `args.label` to locate it. You can also supply `target` with a CSS `selector` or a `vsrc` from the current preview. A document-relative `box` with `x`, `y`, `w` and `h` can distinguish repeated source positions. Reduced motion places the cursor directly at its destination and retains the outline. The edit cue fades after four seconds of inactivity and keeps its position for the next action.
- The app uses the same cursor for reads, actions and source edits. When a call identifies the caller, the project remembers the caller's explicit actor for later calls. The caller ID supplies the default name and a stable color. Each caller without a declared color gets an unused color in the project while the palette has room. An explicit name or color carries through to the next edit even when it omits actor. Both tools need one Applications tab hosting the project's preview. They report when it is absent or when multiple tabs are hosting it. Preview actions go through the project's own controls. Source revisions and `app_project_undo` are managed by the [application project workflow](APP_PROJECTS.md).

The dedicated **Canvas** places Navigate, Select and Comment together in its toolbar. The conversation rail is available as soon as a project is open. It places the person's submitted request and the agent's visible replies beside the preview. The native copilot supplies the text of requests and replies, and the embedded transfer assistant supplies its transcribed request and response through the validated preview bridge. While the native conversation is open, the panel reports running and finished tool steps and the arrival of a reply. Conversation and activity streams visible reply text, applies any final replacement in place and omits private thinking. When a turn reaches its time or round limit, or when Stop is confirmed, Canvas adds a local closing note beside the chat and in Conversation and activity. It lists the newly saved agent revisions and counts tool steps that still have no result. Clicks, scrolling and navigation from the cursor's event stream stay available in collapsed groups. Committed source steps come from revision history with their author, target and files. The history and live edit activity show up to three library references by name, and the `+N` control reveals the rest. Lint findings appear on a separate line. Older history entries resolve from their saved IDs. Project read and edit responses retain those IDs and include a bilingual `materials` view with `references` and `warnings`. The rail can be collapsed independently of the app's sections, which fold to icon links. Opening comment mode reveals the rail and resizes the existing preview continuously. With reduced motion, the layout changes immediately. Elements in the inspector select and bring into view the corresponding node from the active document. Alt+Shift+S and Alt+Shift+C switch modes, and the toolbar and element list also support arrow keys, Home and End. Comments keep their original reference. A pin with a unique ID or data-vid follows text edits if its tag and source file still match. The preview marks an anchor lost after checking the current revision. The person can resolve, reopen or undo comments. The source history shows each recorded transition, author and time. Edits made through the agent API use the caller's identity when present and show Agent when it is unavailable. Edits made in the workbench or Canvas show Person. Saved authors on existing steps are retained. An edit with several changed files shows the total in the active language, with the paths in the item's tooltip. Undo checks that the current revision and its update timestamp still match. The last undo result follows the active interface language. The latest-change control restores the preceding saved source. Undo on an individual history step reverses that edit while leaving other files intact. An undone step stays in the history with an Undone label. Redo restores the source immediately before the most recent undo while that undo is still the latest change. It reports a conflict if a later edit would be overwritten in a file touched by the selected step. The history groups older unattributed revisions in one expandable row and keeps the current revision visible. The person can explicitly restore the prior saved version. Element labels in the layer list stay on one line and expose their full text in the tooltip. Selected cards show the localized element type and its name. Technical details reveal the selector, source path and generated origin when available. The agent still receives the original selection fields. In-place updates keep the preview document open when its source change can be safely patched. Other source changes load the replacement frame before switching to it.

Requests and replies use the rail's full text area. Live actions scroll in a fixed area below them, so clicks
and scrolling in the preview leave the history in place.
While connecting to the preview, the mode toolbar shows that it is waiting for the inspector. A request for Select
or Comment stays pending and starts when the inspector answers. Navigate and Escape cancel the pending request.
Canvas holds the first click until the preview confirms the mode.
The click then selects or anchors the element without activating its link or form.
The host waits for the preview document before sending its greeting to the preview's origin.
The preview proxy loads the inspector before project scripts so its window capture handles subsequent clicks
in Select and Comment as well. In Navigate, the page handles its own input.
Picking an element in Comment mode brings the whole form into view and focuses the note field. A saved comment
  quotes the text of its anchor on the displayed page. Editing, undoing and redoing text in place keep comments from
  earlier revisions when the saved snapshots establish a path of unchanged markup and verified text edits. A change
  in text length can move the element and its parent in the source. The preview maps those positions and checks that
  the element is unique and still occupies the same sibling slot. Deleting an element cannot pass its pin to a sibling
  whose text differs. When the text changes,
**Text when commented** contains the original quote and crop. The preview's edit confirmation and text
editor use the same theme. The outline label uses the same type and name as the selection card,
with selectors and source paths available under Technical details. It uses a free area near the element, clear of text,
controls and edit handles. If only a shorter label fits, it shows the element type. In a fully occupied
preview, the outline and the name in the selection card remain available.
Inline text edits save when the field loses focus, when you click outside it, or when you press Enter.
Double-clicking a text node bound entirely to `{{name}}` or `{{description}}` edits the corresponding project field.
The editor identifies the field and says the value is shared across the application. Those edits keep the template
bindings in the source and can be undone from History. The application selector updates to the saved name
when the name is edited, undone or redone.
Escape cancels the draft. Edits that affect several rendered elements still ask for confirmation.
Navigate clears the active selection from the sidebar, preview outline and agent context. Returning to Select
restores the last selection on that page. Picking an element from the list starts a new selection.
When an edit or undo updates the open preview, the selected cards reflect the newly displayed revision.
The edit handles show the nearest whole pixel
while applying and saving the precise value.
History and comments show the readable element name. Selectors, source locators and file lists are available
under **Technical details**. Older history entries without a saved name still retain their locators there.
Canvas edits to the project name or description keep a comment attached to its text binding when the anchor still matches. A cleared field or removed element cannot supply that anchor.

A comment follows its anchor's name in the visible revision. If the name changes,
**Text when commented** keeps the original name and any saved crop.
The Canvas header names the source revision in the preview. History numbers each action and labels the revision
shown in the preview separately. Restoring a snapshot adds a step and keeps that snapshot's revision number.
History credits a removed form control to the saved agent. A successful write confirmed by the server-side Conversation relay is labeled as an assistant edit.
Resolving a pending comment as an agent records its acknowledgement and resolution together. Undo on the comment
restores the previous pending state. Undoing the source edit that resolved a comment reopens the comment and keeps
its previous summary visible. The agent
can name the exact revision of the fix, including a change in another file. Without an explicit revision the
comment follows an unambiguous edit at its anchor or in the anchored file. Closing a comment by hand does not
link it to a source edit.

Vitruvius owns the reverse proxy and starts a separate copy of the source runtime for each displayed revision. The current runtime stays available until its successor is ready. The proxy adds the shared App Dock bridge and any installed scripts listed in `app_preview.PREVIEW_SCRIPTS` to HTML. A response exposes its actual revision through `X-Vitruvius-Revision` and the `vitruvius-preview-revision` meta tag. It also names the opening of the preview (one per proxy, unchanged by revision refreshes) through `X-Vitruvius-Session` and `vitruvius-preview-session` meta tag; `app_project_preview` status carries it as `session`. The same response declares `hoard-bridge-namespace` (`vitruvius`) and `hoard-bridge-source-attribute` (`data-vsrc`), so the shared bridge reads these metas, dispatches `vitruvius:canvas-changed`, follows `vitruvius:preview-updated` and resolves sources through `data-vsrc`. The script list affects served previews. The source files, standalone runtime and export ZIP preserve the project's own content.

The current styles stay active until all replacement sheets are ready, including when a save edits the page and its stylesheets together. A failed stylesheet keeps the previous preview visible and reports the refresh error.

When Vitruvius is docked, the outer App Dock continues to address the Vitruvius page. **Applications** hosts the preview in an inner frame with `referrerPolicy="origin"`. The inner handshake and calls use the existing `dock/hello`, `dock/ready`, `dock/call` and `dock/result` messages. Each host checks its own frame's window and origin. A project-specific event stream connects the Applications page to the canvas tools without opening a tab.

The browser includes its displayed revision in the canvas stream request. This gives consecutive agent edits a short window to let the previous revision reach the visible frame. The inner host relays `canvas/presence {id, actor, revision, target, expires_at}` for source edits on the same stream as tool calls. The preview checks its served revision before using the target's `vsrc`, `selector`, inferred `sources` or `box`. It measures the element in the live document when it can resolve one. It acknowledges through `dock/result` after the pulse starts, or immediately when reduced motion is enabled. The committed revision still arrives on the revision stream. A mutating `dock/call` may carry `presence` with locator hints for the same cursor and outline behavior. When the preview then shows the new revision (patched in place or reloaded) while that cursor is still on screen, the host sends the same presence once more for the new revision, so the cursor lands on the element now at the edit's source position, also when the edit removed or replaced the element it first pointed at.

The copilot relay keeps the agent's first-round tool report of each panel turn
(`panel_tools`: whether the canvas edit tools were offered, a reason code and
the candidate count). `GET /api/app-projects/{id}/panel-tools` lists the latest
32 for the project. When available, `edit_shapes` lists up to 32 rejected or
truncated edit calls observed by the same relay on a new panel turn.
Each report contains the transport, finish reason, round, native schemas sent,
estimated input tokens, rejection stage and cut category. It measures the
received and parsed character lengths of old and new values. A missing
measurement is `null`. Each field with a received string can carry
`argument_form`, either `top_level_string` for a direct string argument or
`nested_json` for a string inside a JSON parameter such as `replacements`.
An unmeasured field or a report from an earlier version can omit this member.
The report contains no argument text, paths or IDs.
The relay forwards only validated shape fields, including when a turn resumes
or replays. An invalid shape is discarded. The other events keep their
original contents.

This observation is Vitruvius's `stream_hook` for the shared relay
(`vitruvius_hoard/copilot_canvas.py`, passed with the rest of the relay options in
`vitruvius_hoard/copilot_host.py`). The panel launcher is the shared one, served
unchanged and followed by the canvas's page script
(`vitruvius_hoard/copilot_canvas_page.py`), which uses only the launcher's opt-in
page extension points (`mount`, `slots`, `onState`, `onTurnStart`, `onEvent`,
`onError`, `fetch` and their `api`): the inline panel in the canvas's conversation
area, the destination, rename, stop warning and turn summary above the chat, the
work progress below it, the canvas source context of each turn, the turn's
conversation events, the edit journal with the stop after three rejected edits, a
Stop confirmed by the assistant within 12 s, and a fresh `/info` read when the
inline panel opens again. The page's own hooks (`context`, `onTurn`,
`onDestination`, `onChange`/`onTurnEnd`, the `hoard:copilot-destination` event)
keep working beside it. Two details lean on the panel's markup instead of a hook:
the «Loading conversation…» line in `.hoard-copilot-body` and the app's wording of
the unavailable notice. The vendored `hoard_link/` copies stay identical to the
shared package.

`tests/test_canvas_copilot_e2e.py` (it runs wherever there is a browser; `VITRUVIUS_BROWSER_TESTS=0` leaves it out) walks the canvas with the panel end to end in
headless Chrome: a separate app process on a free port with a temporary data folder, and two simulated assistant
endpoints (one configured, one placed by a simulated Hub) that serve a minimal panel and scripted turns.

## Changes to keep or discard

While **What the agent changes** is set to **Is proposed**, the edits of an agent do not reach the project. The ordinary tools run on a branch of the current source with the waiting changes already in place, and the result is cut into changes by element: text, attribute, block, style declaration, file.

On the canvas each change is painted on its element with its number. Select it to see the previous state, then keep it (`A`) or discard it (`X`); `J` and `K` go to the next and the previous. **Keep all** and **Discard all** work on the whole set or on one element. A kept change is a revision of the project with its author and can be undone. When the source has changed underneath, the change is marked as outdated instead of being applied to something else.

- `POST /design/api/app-projects/{id}/agent-edits` with `{"mode": "propose"}` or `{"mode": "direct"}` sets what happens with an agent's edits in that project.
- `GET /design/api/app-projects/{id}/proposals` includes the mode, and the tools that edit answer with `proposal` (its identifier and `applied: false`).
- When the person says why a change was discarded, the next edits and `app_project_get` carry it in `discarded_before`.
- The shared tools of the family (`proposal_list`, `proposal_get`, `proposal_decide`, `proposal_undo`) read and decide the same changes.

The preview opens with the canvas. **Stop preview** keeps it closed until it is opened again.
