# Vitruvius's Hoard — REST API

Base URL: `http://127.0.0.1:5191` (or whatever `VITRUVIUS_PORT` resolved to; see `data/url`). Every route below is
served from the same FastAPI app as the MCP bridge and uses the same domain logic — the client should never need
anything not listed here. All bodies and responses are JSON unless noted. Errors are always
`{"error": "message"}` with a 4xx/5xx status.

## Health & status

### `GET /api/health`

```json
{
  "service": "vitruvius-hoard",
  "version": "0.1.0",
  "dataDirConfigured": false,
  "browser": {"ok": true, "error": null, "playwright_installed": true},
  "ffmpeg": true,
  "git": true,
  "counts": {"sources": 19, "documents": 240, "chunks": 3100, "styles": 40, "palettes": 12,
            "font_pairings": 18, "rules": 120, "renders": 4, "design_systems": 2, "references": 6},
  "hoard_link": {"version": "0.4.0", "family": "0.4.0", "events": true, "app": "vitruvius", "hub": "http://127.0.0.1:8810"}
}
```

### `GET /api/status`

```json
{
  "service": "vitruvius-hoard",
  "version": "0.1.0",
  "data_dir": "/path/to/data",
  "started_at": 1790000000.0,
  "now": 1790000123.0,
  "browser": {"ok": true, "error": null, "playwright_installed": true},
  "ffmpeg": true,
  "git": true,
  "counts": { "...": "same shape as /api/health" },
  "models": {
    "llm": {"capability": "llm", "provider": "llamacpp", "url": "...", "model": "...", "api": "openai", "state": "resolved", "reason": "..."},
    "vision": {"...": "same Resolution shape, or state: \"unavailable\", reason: \"no vision model\""},
    "embeddings": {"...": "..."}
  }
}
```

## Library

### `GET /api/library/search?query=...&kind=&source=&area=&limit=8`

Query params: `query` (required), `kind` (`skill|guide|rule|catalog|reference|readme|other`), `source` (source
id), `area` (`typography|color|layout|motion|a11y|forms|performance|content`), `limit` (1-50).

```json
{
  "count": 2,
  "items": [
    {
      "cite": "[vitruvius: vercel-web-interface-guidelines/AGENTS.md § Motion]",
      "source": "vercel-web-interface-guidelines",
      "license": "MIT",
      "score": 4.21,
      "text": "Prefer easing curves over linear timing functions for UI motion.",
      "kind": "rule",
      "heading": "Motion"
    }
  ]
}
```

### `POST /api/library/brief`

Request:

```json
{"subject": "a fintech dashboard", "vibe": "editorial", "product_type": "finance", "platform": "web",
 "mode": "marketing", "knobs": {"variance": 5}, "use_model": false}
```

Response (a "brief" object — this exact shape is reused by the `design_brief` MCP tool):

```json
{
  "subject": "a fintech dashboard", "vibe": "editorial", "product_type": "finance", "platform": "web", "mode": "marketing",
  "styles": [{"id": 1, "source_id": "ui-ux-pro-max", "name": "Aurora", "slug": "aurora", "description": "...",
             "keywords": ["gradient", "vibrant"], "colors": [], "typography": {"heading": "", "body": ""},
             "effects": [], "best_for": [], "avoid": [], "css_hints": ""}],
  "palette": {"id": 3, "source_id": "ui-ux-pro-max", "name": "Finance Dark", "product_type": "finance",
             "colors": [{"role": "primary", "hex": "#1b2f9e"}], "notes": ""},
  "font_pairing": {"id": 2, "source_id": "ui-ux-pro-max", "heading": "Fraunces", "body": "Inter", "mono": "",
                   "category": "", "mood": "editorial", "google_fonts_url": "", "notes": ""},
  "rules": [{"id": 10, "source_id": "vercel-web-interface-guidelines", "area": "motion", "severity": "warn",
            "title": "No linear easing", "text": "...", "check_id": "motion.linear-easing"}],
  "motion_guidance": [{"cite": "[vitruvius: ...]", "source": "...", "license": "MIT", "score": 1.2, "text": "...", "kind": "rule", "heading": "Motion"}],
  "anti_patterns": ["Do not default to the generic hero + three feature cards layout.", "..."],
  "checklist": ["Run render_preview at 390/1024/1440 and check for horizontal overflow.", "..."],
  "cites": ["[vitruvius: ui-ux-pro-max style/aurora]", "..."],
  "direction": "An optional 150-word paragraph (only present when use_model=true and a model resolved)."
}
```

### `GET /api/library/rules?area=&severity=&source=&limit=30`

```json
{"count": 1, "rules": [{"id": 10, "source_id": "...", "area": "motion", "severity": "warn", "title": "...", "text": "...", "check_id": "motion.linear-easing"}]}
```

## Catalog

### `GET /api/catalog/styles?limit=100`

```json
{"styles": [{"id": 1, "source_id": "ui-ux-pro-max", "name": "Glassmorphism", "slug": "glassmorphism",
            "description": "Frosted, translucent panels.", "keywords": ["glass", "blur"],
            "colors": ["#ffffff33"], "typography": {"heading": "", "body": ""}, "effects": ["backdrop-blur"],
            "best_for": ["dashboards"], "avoid": ["print"], "css_hints": "backdrop-filter: blur(20px);"}]}
```

### `GET /api/catalog/palettes?limit=100`

```json
{"palettes": [{"id": 3, "source_id": "ui-ux-pro-max", "name": "Finance Dark", "product_type": "finance",
              "colors": [{"role": "primary", "hex": "#1b2f9e"}, {"role": "surface", "hex": "#0b1130"}], "notes": ""}]}
```

### `GET /api/catalog/fonts?limit=100`

```json
{"fonts": [{"id": 2, "source_id": "ui-ux-pro-max", "heading": "Fraunces", "body": "Inter", "mono": "IBM Plex Mono",
           "category": "serif+sans", "mood": "editorial", "google_fonts_url": "https://fonts.google.com/...", "notes": ""}]}
```

## Sources (ingestion)

### `GET /api/sources`

```json
{"sources": [{"id": "impeccable", "kind": "git", "url": "https://...", "license": "Apache-2.0", "category": "criterion",
             "tags": ["design-language"], "paths": ["skill/**"], "structured": false, "status": "ready", "error": "",
             "docs": 42, "chunks": 310, "commit": "a1b2c3...", "last_ingest_ts": 1790000000.0, "note": ""}]}
```

`status` is one of `idle | cloning | ingesting | ready | error`.

### `POST /api/sources`

Request:

```json
{"id": "my-skill", "url": "https://github.com/me/my-skill", "kind": "git", "license": "MIT",
 "category": "criterion", "paths": ["SKILL.md"], "tags": ["custom"], "structured": false}
```

Response: the created source object (same shape as one item of `GET /api/sources`), `201 Created`.

### `POST /api/sources/{id}/ingest`

No body. Response: `{"ok": true, "queued": ["my-skill"]}`. Runs in the background; poll `GET /api/sources` or the
`source_status` tool for progress. `404` if the id is unknown.

## Renders

### `GET /api/renders?limit=30`

```json
{"renders": [{"id": "a1b2c3d4e5f6", "created_ts": 1790000000.0, "kind": "html", "input_hash": "123456",
             "url": "", "title": "", "widths": [390, 1024, 1440], "dark": false,
             "files": [{"width": 390, "path": "/abs/path/390.png", "full_page": true, "w": 390, "h": 812}],
             "metrics": {"fonts": {"loaded": ["Inter"]}, "colors": [], "libs": [], "dom_size": 210},
             "lint": {"findings": [], "score": 9.5, "counts": {"info": 0, "warn": 1, "error": 0}}, "ms": 812.4}]}
```

### `POST /api/renders`

Request:

```json
{"html": "<html>...</html>", "url": null, "widths": [390, 1024, 1440], "full_page": true, "dark": false,
 "wait_ms": 800, "lint": true, "title": "landing v1"}
```

Exactly one of `html`/`url` must be given. A `url` must be a public web page: one that points at this machine, the local
network or a cloud metadata address is refused with `400` (`VITRUVIUS_ALLOW_LOCAL_URLS=1` lets local and private-network
pages through); the same rule applies to `url` in `POST /api/lint`, `POST /api/assay` and `POST /api/references`. Response: a render object (same shape as one item of `GET /api/renders`
above), `201 Created`. On a capture failure `metrics` is `{"error": "no browser", "hint": "..."}` and `lint` is the
default all-clear shape.

### `GET /api/renders/{id}`

The render object. `404` if unknown.

### `GET /api/renders/{id}/files/{name}`

Serves one captured file (a PNG, a `.mp4`/`.webm` scroll video, or `poster.png`) by its path relative to that
render's folder, e.g. `390.png` or `scroll.mp4`. `403` if the path escapes the render's own folder, `404` if the
file does not exist.

### `POST /api/renders/{id}/critique`

Request: `{"focus": "hierarchy and motion", "use_vision": true}` (both optional; `use_vision` defaults `true`).

Response (a "critique" object):

```json
{
  "score": 7.8, "heuristic_score": 8.33, "vision_model": "qwen2.5-vl-7b-instruct",
  "findings": [{"check_id": "motion.no-reduced-motion", "area": "motion", "severity": "warn",
               "title": "No prefers-reduced-motion support", "detail": "...", "evidence": null,
               "fix": "Add an @media (prefers-reduced-motion: reduce) block..."},
              {"check_id": null, "area": "hierarchy", "severity": "info", "title": "Weak visual hierarchy",
               "detail": "The hero heading and body text are nearly the same size.", "evidence": null,
               "fix": "Increase the heading's size and weight relative to body text."}],
  "summary": "Solid layout, but hierarchy and motion need work.",
  "ms": 940.2
}
```

`404` if the render id is unknown.

Lint's `score` and critique's `heuristic_score` use `10 / (1 + P / 10)`, rounded to two decimals. `P` sums
the weights of open findings. Errors weigh 4, warnings 1.5, advisories 0.5 and unrecognised severities 1.
One error carries more weight than two warnings. A waived finding contributes zero. A clean result scores 10,
a penalty of 10 scores 5, and larger penalties approach zero gradually. Fixing a finding or lowering its
severity raises the unrounded score. Very small changes can tie at the displayed precision.

Critique scores the combined findings after deduplication and waivers. Its rendered design checks include these
calibrated weights, returned as `score_weight` on the finding with the browser evidence and the reason.

| Finding | Contribution to `P` |
| --- | ---: |
| Headings and reading text actually render in default faces | 2.65 |
| Select or date controls retain default native indicators | 1.65 |
| Prototype or sample copy appears in rendered text | 1.30 |
| Stock category composition | 0.50–3.40, strongest observed pattern |

The composition check measures repeated geometry and structure, such as matching cards, three price columns with
a highlighted middle plan, a dominant form, a form with a separate step sidebar, an image beside an opening heading,
repeated sections with a heading on the left and the same column split, or a short back-to-top footer.
An independent editorial section can keep a page from being classified as a standalone form.
When the desktop capture shows a split heading and image, complete single-screen phone and tablet captures can trigger a
stronger penalty. A lone action on the right must end the main content and leave at least 18% of each viewport empty below it.
Independent footer links are excluded. The finding reports the main region, viewport sizes, action and unused pixels.
The typography check compares the requested face with rendered fallback metrics, so an unavailable custom font
cannot hide the browser default. The native-control finding identifies closed-dialog evidence separately and
reports a possible date-locale mismatch when the browser and page use different languages.

Without a model rating `score` equals `heuristic_score`. With a model rating it averages the two.
Use `gate.state` for shipping. Floor findings and unwaived Reflex findings block shipping. Finish findings are advisory.

Set `VITRUVIUS_CRITIQUE_BANK` to the external calibration bank directory and run
`python -m pytest tests/test_critique_calibration.py` to replay the ten pinned exports and compare the deterministic scores
with the blind review. The replay uses the project's preview runtime and headless Chrome via Playwright.
When the bank is configured, the suite also checks five follow-up exports and their design-system receipts
in the sibling `bateria-despues` folder.

### `POST /api/lint`

Request: exactly one of `html`, `url`, or `render_id`. Optional `packs` and `engines` (`static`, `browser`, `visual`): `engines: ["static"]` with `html` runs only the static rules over the source and never starts the browser.

```json
{"html": "<html>...</html>"}
```

Response (a "lint result" object):

```json
{"findings": [{"check_id": "a11y.missing-alt", "area": "a11y", "severity": "error",
              "title": "Images missing alt text", "detail": "2 image(s) have no alt attribute.", "evidence": 2,
              "fix": "Add descriptive alt text to every meaningful image (alt=\"\" for decorative ones)."}],
 "score": 7.14, "counts": {"info": 0, "warn": 0, "error": 1}}
```

### `POST /api/renders/compare`

Send `{"render_a":"id1","render_b":"id2","width":1024}` here or to MCP `render_compare`. Omit `width` to use the first width in A that B also captured. An unavailable width gives an `error` with `common_widths` and a null percentage.

The result includes the following measurements.

- `viewport_width` identifies the requested CSS width. `size_a` and `size_b` give the actual PNG dimensions as width and height in pixels. `width` and `height` cover both images aligned at the top left. `partial` flags a truncated or viewport-only capture.
- `exact_match` requires identical dimensions and RGB pixels. `raw_changed_pixels` counts all differences. `max_channel_delta` is the largest absolute channel difference in the shared area, on a scale of 0 to 255.
- `changed_pixels` counts pixels differing by at least `threshold` (16) in any RGB channel, plus all `unpaired_pixels` found in only one image. `diff_pct` is their percentage of `total_pixels` in the union, rounded to four decimal places. Use the counts for very small changes.
- `changed_bbox` encloses those marked pixels or is null. `regions` groups them vertically into at most twelve bands separated by the largest blank gaps. Each band has a `pixels` count and a `bbox`. Boxes use left, top, right and bottom coordinates with exclusive right and bottom edges.
- `diff_image` is a local PNG of absolute channel differences with unpaired pixels in white. Fetch the transparent highlight using `GET /api/renders/{render_b}/files/{mask_file}`. Each viewport gets separate files.

## Design tokens

### `GET /api/tokens?limit=30`

```json
{"design_systems": [{"id": "d1e2f3", "name": "Finance dark", "created_ts": 1790000000.0,
                     "brief": {"name": "Finance dark", "base_color": "#1b2f9e"}, "css": "...", "tailwind": "...",
                     "preview_render_id": "a1b2c3", "roles": {"light": {"background": "#fafafa", "text": "#...", "accent": "#..."}, "dark": {}, "fonts": {}, "radius": {}}}]}
```

(`tokens`, the full generated token tree, is omitted from the list for size — fetch one by id for that. `roles` is the
compact reading other apps use: colour roles per mode, font families and radii, derived from the tokens.)

### `POST /api/tokens`

Request:

```json
{"name": "Finance dark", "base_color": "#1b2f9e", "hue": null, "style": "soft", "vibe": "trustworthy",
 "mode": "both", "knobs": {"motion_intensity": 4}, "fonts": {"heading": "Fraunces", "body": "Inter"},
 "radius": null, "density": "comfortable"}
```

Response, `201 Created` (a "design system" object):

```json
{
  "id": "d1e2f3", "name": "Finance dark", "created_ts": 1790000000.0,
  "brief": {"name": "Finance dark", "base_color": "#1b2f9e", "style": "soft", "density": "comfortable"},
  "tokens": {
    "name": "Finance dark", "hue": 233.4,
    "color": {
      "primary": {"50": "#eff3ff", "100": "...", "200": "...", "300": "...", "400": "...", "500": "#1b2f9e",
                 "600": "...", "700": "...", "800": "...", "900": "...", "950": "..."},
      "neutral": {"50": "...", "...": "...", "950": "..."},
      "semantic": {"success": {"50": "...", "...": "..."}, "warn": {"...": "..."}, "danger": {"...": "..."}, "info": {"...": "..."}},
      "surfaces": {"light": {"bg": "#f...", "surface": "#ffffff", "surface-2": "#...", "border": "#..."},
                  "dark": {"bg": "#...", "surface": "#...", "surface-2": "#...", "border": "#..."}},
      "on": {"light": {"on-bg": "#0a0a0f", "on-surface": "#0a0a0f", "on-primary": "#ffffff"}, "dark": {"...": "..."}}
    },
    "typography": {"heading": "Fraunces, ui-serif, Georgia, serif", "body": "Inter, ui-sans-serif, system-ui, sans-serif",
                   "mono": "IBM Plex Mono, ui-monospace, monospace",
                   "scale": {"xs": "clamp(...)", "sm": "clamp(...)", "base": "clamp(...)", "lg": "clamp(...)",
                            "xl": "clamp(...)", "2xl": "clamp(...)", "3xl": "clamp(...)", "4xl": "clamp(...)", "5xl": "clamp(...)"}},
    "spacing": {"0_5": "2.00px", "1": "4.00px", "...": "..."},
    "radius": {"sm": "6px", "md": "10px", "lg": "16px", "xl": "24px", "pill": "999px"},
    "shadow": {"sm": "0 1px 2px rgb(0 0 0 / 0.06)", "md": "...", "lg": "..."},
    "motion": {"duration": {"fast": 120, "base": 200, "slow": 320, "enter": 240, "exit": 160},
              "easing": {"standard": "cubic-bezier(0.2, 0, 0, 1)", "emphasized": "...", "decelerate": "...",
                        "accelerate": "...", "spring": "..."}, "travel_px": 16, "intensity": 5},
    "z_index": {"base": 0, "dropdown": 1000, "sticky": 1100, "overlay": 1200, "modal": 1300, "toast": 1400},
    "breakpoints": {"sm": "480px", "md": "768px", "lg": "1024px", "xl": "1280px", "2xl": "1536px"},
    "style": "soft", "density": "comfortable"
  },
  "roles": {"light": {"background": "#...", "surface": "#...", "surface2": "#...", "border": "#...", "text": "#...",
                      "muted": "#...", "accent": "#...", "on_accent": "#...", "accent2": "#..."},
            "dark": {"...": "same keys"}, "fonts": {"heading": "...", "body": "...", "mono": "..."},
            "radius": {"sm": "6px", "md": "10px", "lg": "16px", "xl": "24px", "pill": "999px"}},
  "css": ":root {\n  --color-primary-50: #...;\n  ...\n}\n",
  "tailwind": "@theme {\n  --color-primary-50: #...;\n  ...\n}\n",
  "preview_render_id": null
}
```

### `GET /api/tokens/{id}`

The full design system object above. `404` if unknown.

### `DELETE /api/tokens/{id}`

`{"ok": true}`, or `404`.

### `GET /api/tokens/{id}/export?format=json|css|tailwind|w3c`

- `format=css` or `format=tailwind`: returns the raw CSS text (`Content-Type: text/css`), not wrapped in JSON.
- `format=json`: `{"format": "json", "content": {"color-primary-500": "#1b2f9e", "...": "..."}}` (the flat,
  Style-Dictionary-ish map).
- `format=w3c`: `{"format": "w3c", "content": {"color": {"primary": {"500": {"$value": "#1b2f9e", "$type": "color"}}}, "...": "..."}}`.

### `POST /api/tokens/{id}/preview`

Request: `{"dark": false}`. Renders the token playground HTML and returns a render object (same shape as
`POST /api/renders`), and stamps `preview_render_id` on the design system.

### `GET /api/tokens/{id}/playground?dark=false`

Returns the raw, self-contained playground HTML (`Content-Type: text/html`) — point an `<iframe>` at this URL.

## References (gallery)

### `GET /api/references?query=&tags=a,b&vibe=&lib=&limit=12`

`tags` is a comma-separated list. Response:

```json
{"count": 1, "references": [{"id": "8a5e7b321c36", "created_ts": 1790000000.0, "url": "https://example.com",
                             "title": "Example", "description": "", "tags": ["editorial"], "note": "", "vibe": "bold and warm",
                             "files": {"desktop": "/abs/.../desktop/1440.png", "mobile": "/abs/.../mobile/390.png",
                                      "video": "/abs/.../desktop/scroll.mp4", "poster": "/abs/.../desktop/poster.png"},
                             "palette": ["#1b2f9e", "#f4ede1"], "fonts": ["Fraunces", "Inter"], "libs": ["gsap"],
                             "motion": {"animations": 4, "transitions": 6, "scroll_driven": 1, "reduced_motion_respected": true},
                             "analysis": {"raw": "A bold editorial vibe with warm serif headings."}, "source_id": null}]}
```

### `POST /api/references`

Request: `{"url": "https://example.com", "html": null, "tags": ["editorial"], "note": "great hero", "video": true, "analyze": true}`
(exactly one of `url`/`html`). Response: a reference object as above, `201 Created`.

### `GET /api/references/{id}`

The reference object. `404` if unknown.

### `DELETE /api/references/{id}`

`{"ok": true}`, or `404`.

### `GET /api/references/{id}/files/{name}`

Serves one captured file by its path relative to that reference's folder, e.g. `desktop/1440.png` or
`desktop/scroll.mp4`. `403`/`404` as above.

## Settings

### `GET /api/settings`

```json
{"backend": {}, "vision_enabled": true, "widths": [390, 1024, 1440], "video_enabled": true, "language": "en"}
```

`backend` is the parsed `data/backend.json` (empty object if the file does not exist) — see the hoard_link
`LinkConfig` schema for its keys (`only_resident`, `faustus`, `comfy`, `gpu_lease`, `capabilities`).

### `PUT /api/settings`

Request: any subset of `{"backend": {...}, "vision_enabled": true, "widths": [390, 1024, 1440], "video_enabled": true, "language": "en"}`.
Response: the full settings object (same shape as `GET /api/settings`).

## Agent bridge

### `GET /api/agent/tools`

```json
{"instructions": "Vitruvius's Hoard is a design workbench...", "tools": [{"name": "design_search",
 "description": "Search the design library...\n...", "annotations": {"readOnlyHint": true, "destructiveHint": false,
 "idempotentHint": true, "openWorldHint": false}, "inputSchema": {"type": "object", "properties": {"...": "..."}}}]}
```

### `POST /api/agent/call`

Header: `Authorization: Bearer <token from data/mcp-token>`. Body: `{"name": "vitruvius_status", "arguments": {}, "caller": "faustus"}`.
Response: whatever that tool returns (see each tool's shape above/below). `401` on a bad/missing token, `404` for
an unknown tool, `400` on an argument validation error.

#### Edit project text with `app_project_patch`

For one change, send the current revision and `file`, `old` and `new` as top-level strings to the agent call endpoint.

```json
{
  "name": "app_project_patch",
  "arguments": {
    "id": "0123456789abcdef",
    "expected_revision": "0123456789abcdefabcd",
    "file": "assets/style.css",
    "old": ".card { padding: 12px; }",
    "new": ".card { padding: 16px; }"
  }
}
```

For multiple changes use the ordered `replacements` array of `{file, old, new, occurrence?}` entries. Existing one-entry arrays are still accepted. Combining the array with any single-change field or leaving the single change incomplete returns HTTP 400. Use an existing project-relative `.css`, `.js`, `.html`, `.json` or `.md` file. Matches are literal and case-sensitive. Each nonempty `old` refers to the file as modified by the preceding entries. If it repeats, use the one-based integer `occurrence` to select the match. An empty `new` removes the match. The batch is atomic. An unresolved match returns HTTP 400 with `file`, `replacement` (one-based) and the exact `occurrences`. When there are matches, the rejection gives up to ten line contexts and `retry_with`. Set its `occurrence` and resend it as the full arguments for a single change, or replace only the rejected entry in a batch. A stale `expected_revision` returns HTTP 409 with the current revision in `revision`. Use `lang: "es"` for Spanish errors.

The compact receipt gives the new `revision`, `changed`, paths and UTF-8 sizes in `changed_files`, the sum of those sizes in `bytes`, current `preview` status and an `app_project_undo` call. A running preview follows the saved revision through the same path as `app_project_update`. A batch with no effective change keeps the current revision and returns `changed: false`, `bytes: 0` and no undo call.

## PWA

`GET /manifest.webmanifest` (`application/manifest+json`) and `GET /sw.js` (`application/javascript`) — standard
PWA installability files; the client does not need to call these directly.


## POST /api/page-check and POST /api/assay

Request: `{"html"?: string, "url"?: string, "render_id"?: string, "path"?: string, "timeout_s"?: number (30-900, default 300), "criteria"?: [object]}` — one page source. The owned `page_check` MCP operation and historical `page_assay` alias use the same service. Each optional criterion has `id`, `what`, `acts`, `expect` and `control`; for example `{"id":"counter","what":"counter increases","acts":[{"click":"#inc"}],"expect":{"want":"1"},"control":"#inc"}`.

Response (200): `{"id": string, "works": boolean, "planned": number, "passed": number, "failed": number, "blocked": number, "unchecked": number, "blocked_cases": [{"id": string, "what": string, "detail": string}], "surface": [{"kind": string, "label": string, "selector": string, "enabled": boolean}], "failing": [{"id": string, "what": string, "detail": string, "measured": string, "acts": [object]}], "cases_sample": [{"id": string, "what": string, "outcome": "passed"|"failed"|"unknown"|"blocked"}], "ms": number, "folder": string, "entry": string, "exit_code": number}`

The measuring, planning and execution core is incorporated in `functional_check`, with its MIT notice and pinned distribution hashes. The response includes `engine`. The read-only preview records intercepted writes under `blocked_cases`, separately from cases counted in `unchecked`. Both blocked and unchecked cases prevent `works=true`. After planning, a timed-out run also lists pending or inconclusive cases in `unchecked_cases`. Automatic coverage measures observable behaviour. Use explicit criteria to test intended behaviour. A missing browser dependency or a page that cannot be opened returns `{"error": string, "hint": string}` with status 200. The route returns 404 for a render without saved source and 400 without a page source.

`GET /api/status` retains `"assay": boolean` for the incorporated checker's browser dependency.


## Dense search (multilingual vectors)

`GET /api/library/search` gains `mode` = `auto` (default: hybrid when vectors exist, else bm25) | `hybrid` | `bm25` | `dense`; the response adds `"dense": boolean` and each item `"match": "bm25"|"dense"|"both"` and `"similarity": number|null`.

`GET /api/library/embeddings` → `{"backend": "fastembed"|"fake"|"none", "model": string, "state": string, "dim": number, "error": string|null, "chunks": number, "vectors": number, "active": boolean, "build": {"state": "idle"|"queued"|"building"|"ready"|"error", "done": number, "total": number, "error": string|null, "seconds": number|null}}`

`POST /api/library/embeddings` → starts the background build (`{"started": boolean, ...build}`). The tool equivalent is `source_ingest` with `embeddings: true`. Env: `VITRUVIUS_EMBED` (auto|fake|none), `VITRUVIUS_EMBED_MODEL`, `VITRUVIUS_MODELS_DIR`, `VITRUVIUS_EMBED_AUTO` (rebuild after an ingest, default 1).

## Diagrams

### `GET /api/diagrams/types?intent=&type=`
No arguments: the patterns and the nine types (`isometric` included, pattern `mechanism`). `intent`: the pattern, the chosen type and its card. `type`: that card.

### `POST /api/diagrams`
Body as the `diagram_render` tool: `diagram` (structure) or `source` (Mermaid, Excalidraw JSON, draw.io XML) with `format`,
`profile` (brand profile name or design-system id), `colors`, `modes`, `save`, `browser_check`, `include_svg`.
Returns `ok`, `failed`, `gates`, `id`, `files` and `svg`. 201. With `browser_check`, `browser` has the `render_id` and
`files`; an isometric diagram is captured at 1440 and 390 wide in light and dark (`browser.widths`, `browser.renders`
per mode).

#### Type `isometric`
`diagram` is `{"type": "isometric", "title", "figure", "hint", "readout", "azimuth", "elevation", "pieces": [...]}`.
`figure` 1-99 is the `Fig n` of the frame, `hint` (40 chars) and `readout` (24) are the short bottom lines, `azimuth`
10-80 (default 45) and `elevation` 15-60 (default 30) place the camera. Each piece:
`{id, kind, plan, z, h, tone, lit, label, face, turns, details}`.

| kind | plan | notes |
|---|---|---|
| `slab` | `{x, y, w, d, corner?}` | block with rounded corners, default `h` 8 |
| `plate` | `{x, y, w, d, corner?}` | thin slab, default `h` 1.5 |
| `cylinder` | `{cx, cy, r}` | default `h` 8 |
| `post` | `{cx, cy, r}` | thin cylinder, default `h` 12 |
| `ring` | `{cx, cy, r, r2?}` | hollow cylinder; keep the hole empty |
| `coil` | `{cx, cy, r}` | vertical spring, `turns` 0.5-40 |

`z` is the height of the bottom face (a piece stands on `z + h` of the one below), `tone` is `lo` (base), `mid`
(structure) or `hi` (the subject), `lit` marks the one piece to watch (at most one), `label` (24 chars, slab, plate or
cylinder) is engraved on `face` (`auto`, `top`, `left`, `right`), and `details` is any of `ticks`, `seam`, `knurl`
(cylinder), `screws` and `groove` (slab, plate). Aliases such as `box`, `disc`, `pin` or `spring` are accepted for the
kinds. Up to 150 pieces; a wrong shape comes back as a 400 (`ValueError` in the tool) that names the piece and what it needs. Gates
(`one_lit`, `no_interpenetration`, `depth_order`, `label_size`, `label_fits`, `label_contrast_*`, `frame_text_fit`,
`inside_canvas`, `line_ends` plus the profile contrast gates) are in `gates`; the frame is 640 x 420. Example: `docs/examples/isometric-cache.json`.

### `GET /api/diagrams?limit=30` · `GET /api/diagrams/{id}?svg=false` · `DELETE /api/diagrams/{id}`
List, read (structure, gates, optional SVG) and delete saved diagrams.

### `GET /api/diagrams/{id}/{light|dark}.svg`
The drawing (`image/svg+xml`).

### `GET /api/diagrams/brands` · `POST /api/diagrams/brands` · `DELETE /api/diagrams/brands/{name}`
Brand profiles. POST body: `name` and exactly one of `url`, `folder`, `tokens_id`, `colors`.
