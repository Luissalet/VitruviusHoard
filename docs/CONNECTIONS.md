# Connection with Faustus and the Hub

Tools, bridge settings, permissions, handoffs and what an agent can undo. The [README](../README.md) says what the app is.

## Connection with Faustus and Hoard Hub

The manifest declares production handoffs from a production brief to an interface brief, and from a web page to responsive captures.

- `faustus-plugin.json` is the plugin manifest (default URL `http://127.0.0.1:5191`, health at `/api/health`).
- `python -m mcp_server` lists the native tool schemas (design, API documentation and reverse engineering) and the shared tools. The native catalogue can be listed before the app starts and without opening the module stores. Set `VITRUVIUS_URL` to the running app. The HTTP catalogue is `GET /api/agent/tools` and tool calls use `POST /api/agent/call`. The API, MCP and UI share handlers. For native tool calls, the corresponding module must be active. Manage modules in the workbench at `/` and open their editors at `/design/`, `/babel/` and `/theseus/`. See [docs/SOFTWARE-API.md](SOFTWARE-API.md) and [docs/NATIVE-CONNECTIONS.md](NATIVE-CONNECTIONS.md).
- The shared Faustus panel is available inside the app: the shared launcher as it is, with the live canvas's own behaviour (inline panel, destination, rename, progress, source context, edit journal, confirmed Stop) added through its page extension points in `vitruvius_hoard/copilot_canvas_page.py`. Its identity read (`/design/api/copilot/info`) answers from memory; the destination check runs separately. Each panel request stays bound to the project and run it came from, resume and stop go to the Faustus server that opened the run, and the relay waits up to 300 s for Faustus to admit a turn, releasing it as soon as the browser disconnects.
- The app carries skills from the family's skill library for connected agents (design loop, unslop interface, accessibility, diagram authoring, documentation lookup, code impact analysis, reverse-engineering workflow and others). When skills are enabled and the bridge finds them in its local copy, it exposes `skills_list` and `skill_read` to list and read them and `skills_library` and `skills_assign` to find and assign them. Choose skills from the Design skills page at `/design/api/agent/skills/page`.

- The [native catalogue](../vitruvius_hoard/software/catalog.json) lists all Design, Babel and Theseus tool schemas.
- Applications, diagrams, design systems, compositions and references are offered to the other apps of the family: each can be listed, previewed and handed over in its formats (page in one file, ZIP, SVG, PNG, PDF, CSS, tokens). The app takes in pages and pictures as references.
- `/` opens the applications. The modules and the code workbench are at `/modules`, which is also what `/` shows while Design is off.
- Central memory: library searches can be compared with Mopple's Hoard in the background, and each project page shows what the other apps of the family know about it. `hoard://` addresses become links that open the exact place in their app, and memory results open the exact item here. See [family memory and addresses](FAMILY-LINKS.md).
