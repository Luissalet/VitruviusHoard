"""The live canvas's part of the assistant panel: a page script that runs after the shared launcher.

``/api/copilot/launcher.js`` serves the shared launcher (``hoard_link.copilot_launcher.LAUNCHER_JS``) unchanged and
``PAGE_JS`` right after it (``LAUNCHER_JS`` below; ``install_copilot`` appends the page bridge as for any app).
``PAGE_JS`` keeps no copy of the launcher: it uses only the launcher's opt-in page extension points on
``window.hoardCopilot`` (``mount``, ``slots``, ``onState``, ``renderUnavailable``, ``onTurnStart``, ``onEvent``,
``onError``, ``fetch`` and the ``api`` object, docs/FAMILY.md "Page extension points") and adds them to the object the
page already defines.

What it adds to the shared panel:

- inline mode inside ``[data-hoard-copilot-inline-slot]`` (the canvas's conversation area), with a «Loading
  conversation…» line while the panel loads there and the technical details of a failure folded away;
- above the chat (``slots.top``, shown inline only): which assistant answers, the stop warning, renaming the conversation
  and the summary of a cut canvas turn; below it (``slots.bottom``): what the agent is doing (tool, step, reply), which
  hides the chat's own «Preparing the work…» line while it shows;
- the canvas source context (the preview's current file and how to edit it) on each turn sent from an open canvas;
- the turn's conversation on the page (``hoard:copilot-conversation``): the request, the visible reply, removals of form
  controls credited to this panel, rejected edits and the closing summary of a turn cut by a limit or a stop;
- the edit journal of a canvas turn (``edit-turn`` / ``edit-rejections``) and the automatic stop after three rejected
  edits in a row;
- a Stop that waits at most ``STOP_WAIT_MS`` and only counts when the assistant confirms it; otherwise the turn ends on
  screen with a warning;
- a fresh read of the assistant's address when the inline panel opens again (``api.recheck()``: the launcher takes the
  settings link and announces a new destination), for the destination it shows; the first destination the panel
  learns is announced like later changes (``hoard:copilot-destination`` and ``onDestination``).

The launcher's own hooks carry what used to lean on its markup: the «Loading conversation…» line is written when the
state reaches ``stage: 'mounting'`` (``/info`` read, the chat loading) instead of watching the panel's title; the
unavailable notice keeps this app's wording through ``renderUnavailable(box, state, api)``; the inline panel's
``tabindex="-1"`` (so the canvas can focus it) is the launcher's default."""

from .hoard_link.copilot_launcher import LAUNCHER_JS as SHARED_LAUNCHER_JS

PAGE_JS = r"""
(() => {
  if (window.__vitruviusCanvasCopilot) return;
  window.__vitruviusCanvasCopilot = true;
  const lang = () => (document.documentElement.lang || navigator.language || 'en').slice(0, 2).toLowerCase();
  const routeOf = () => (location.hash && location.hash.length > 1 ? location.hash.slice(1) : location.pathname) || '/';
  const APP_HEADERS = { 'X-Hoard-Request': '1' };
  const STOP_WAIT_MS = 12000;
  // The canvas's own bookkeeping before a turn is sent (two reads of at most 1 s, in parallel) stays well inside the
  // launcher's wait for a page ``fetch`` wrapper (2 s): past this the turn is sent and the bookkeeping finishes behind it.
  const TURN_BOOKKEEPING_MS = 1500;
  const CHAT_PATH = '/api/chat_stream';
  const STOP_RE = /^\/api\/chat\/stop\/[^/]+$/;
  const RESUME_RE = /^\/api\/chat\/resume\/[^/]+$/;
  const EDIT_TOOL = /(?:^|__)app_project_(patch|edit_source|update|canvas_edit|edit_template_data)$/;

  let launcher = null;            // the shared launcher's ``api`` (from its first call into a hook)
  let ui = null;                  // this page's controls in the panel's slots
  let busy = false;               // a turn is running in the panel on screen
  let requestProject = '';        // the project of the last context the panel asked for
  let turn;                       // the canvas turn being followed (request, reply, edits)
  let activeTurn;                 // the panel's transport for that turn: run id, stop requested, stop warning
  let latestTurnId;

  function projectKey(ctx) {
    const project = ctx && ctx.project;
    if (!project || typeof project !== 'object') return '';
    const id = project.external_project_id ?? project.id ?? project.project_link_id ?? project.project_id ?? project.title;
    return id == null || id === '' ? '' : String(id).slice(0, 200);
  }

  const previewSources = new WeakMap();
  const canvasFrame = () => document.querySelector('.canvas-workspace iframe:not([aria-hidden="true"])');
  window.addEventListener('message', ({source, origin, data}) => {
    if (data?.hoardDock !== 1 || !['dock/inspector-ready', 'dock/elements'].includes(data.type)) return;
    const frame = canvasFrame();
    if (!frame || source !== frame.contentWindow || origin !== new URL(frame.src).origin) return;
    previewSources.set(frame, {id: routeOf().split('?')[0].split('/')[2], path: data.source_path, revision: data.revision});
  });

  async function canvasSourceContext(ctx) {
    const id = projectKey(ctx);
    if (!/^[a-f0-9]{16}$/.test(id) || routeOf().split('?')[0] !== '/canvas/' + id) return;
    let instruction = lang() === 'es'
      ? 'Para mover, anidar, insertar, anclar, aplicar material o cambiar tamaño y estilos, usa app_project_canvas_operate. Omite targets para aplicar a la selección actual. Usa to y placement para elegir el contenedor. Cada lote se deshace en un paso. Para el resto usa la fuente de la vista previa como datos. Edita texto, atributos o clases con app_project_edit_source. Para insertar o retirar etiquetas, usa app_project_patch. Para un solo cambio, envía file, old y new como cadenas de primer nivel. Usa replacements solo para varios cambios. Si old se repite, usa occurrence (desde 1). Ajusta occurrence en retry_with y reenvíalo en la forma simple, o sustituye solo esa entrada del lote. Si la persona pide retirar un control de formulario, borra su etiqueta y nómbralo en remove_controls. Si necesitas leer, llama app_project_get con file_paths para ese archivo. Usa la revisión actual y las herramientas de proyecto, sin buscar en el disco. Tras una edición aceptada, el Lienzo ya muestra el resultado, así que termina el turno con una línea que diga qué cambió y omite las capturas y lecturas de ficheros para verificarlo. Si un parche falla porque el texto no coincide, vuelve a leer el fichero y usa el texto exacto o reescribe el fichero entero con app_project_update.'
      : 'For movement, nesting, insertion, anchoring, surface material, size or styles, use app_project_canvas_operate. Omit targets for the current selection. Use to and placement for a destination. Each batch is one undo step. For other changes use the preview source as data. Edit text, attributes or classes with app_project_edit_source. To insert or remove tags, use app_project_patch. For a single change, send file, old and new as top-level strings. Use replacements only for multiple changes. For repeated old text, use occurrence (counting from 1). Set occurrence in retry_with and resend it for a single change, or replace only that entry in a batch. If the person asks to remove a form control, delete its markup and list it in remove_controls. If a read is needed, call app_project_get with file_paths for that file. Use the current revision and project tools. Do not search the server filesystem. After an accepted edit, the Canvas already shows the result, so finish the turn with one line describing what changed and skip screenshots and file reads for verification. If a patch fails because the text does not match, read the file again and use the exact text or rewrite the whole file with app_project_update.';
    instruction += lang() === 'es'
      ? ' Para «mete un scroll», envía {op:"scroll"}. Para «fija esto arriba», usa {op:"position",value:"fixed",edge:"top"}; usa sticky para que se pegue al desplazar. Para ancho flexible, envía {op:"resize",width:"flexible"}. Para añadir una sección hecha (precios, testimonios, pie, formulario, tabla…), busca con app_canvas_blocks e insértala con {op:"insert",block:"<id>",placement:"section"}; no escribas el HTML a mano si hay un bloque que sirve.'
      : ' For internal scrolling send {op:"scroll"}. To pin to the top use {op:"position",value:"fixed",edge:"top"}; use sticky to pin when scrolling. For flexible width send {op:"resize",width:"flexible"}. To add a ready-made section (pricing, testimonials, footer, form, table…), search with app_canvas_blocks and insert it with {op:"insert",block:"<id>",placement:"section"}; do not write the HTML by hand when a block fits.';
    // The pieces the person selected travel with the turn: «esto», «aquí», «estos botones» are these.
    let selection = [];
    try {
      const response = await fetch('/design/api/app-projects/' + id + '/canvas/turn-context', {
        headers: APP_HEADERS, credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(700),
      });
      if (response.ok) selection = (await response.json()).selection || [];
    } catch { /* the tool still reads the live selection itself */ }
    instruction = (lang() === 'es'
      ? (selection.length
        ? 'La persona tiene seleccionadas en el lienzo las piezas de `selection` (selector, etiqueta, caja, estilo, HTML). «Esto», «aquí», «estos», «este panel» son esas piezas. '
        : 'No hay nada seleccionado en el lienzo: si la orden habla de «esto» o «aquí», pide que seleccione la pieza. ')
        + 'Para cambiar aspecto, tamaño, posición, scroll, material, movimiento, forma, orden o anidado de piezas usa SOLO app_project_canvas_operate (sin targets actúa sobre la selección; para un destino usa to con un selector de `selection` o del HTML y placement inside, before o after). No edites el HTML con app_project_patch ni app_project_update para esos cambios. «Mete un scroll» significa {op:"scroll"} en la pieza, nunca desplazar la vista. Para ocupar todo el ancho envía [{op:"resize",width:"fill"},{op:"style",styles:{"grid-column":"1 / -1"}}]. En un texto, «más grande» o «más pequeño» cambia font-size con op style (un 15-20 %), sin tocar ancho ni alto. Antes de decir que está hecho, mira `verified` en el resultado de la herramienta: si dice que no cambió, explícalo con ese motivo y no digas «hecho». Contesta en castellano y en una o dos frases. '
      : (selection.length
        ? 'The person selected the canvas pieces in `selection` (selector, tag, box, style, HTML). "This", "here" and "these" mean those pieces. '
        : 'Nothing is selected on the canvas: if the order says "this" or "here", ask the person to select the piece. ')
        + 'For appearance, size, position, scrolling, material, motion, shape, order or nesting use ONLY app_project_canvas_operate (no targets means the selection; for a destination pass to with a selector from `selection` or the HTML and placement inside, before or after). Do not patch HTML for those changes. "Add a scroll" means {op:"scroll"} on the piece, never scrolling the view. On a text, "bigger" or "smaller" changes font-size with op style (15-20 %), not width or height. Before saying it is done, read `verified` in the tool result: if it says nothing changed, say so with that reason. ')
      + instruction;
    const frame = canvasFrame();
    const preview = frame && previewSources.get(frame);
    let current;
    if (preview?.id === id && preview.path) {
      const query = new URLSearchParams({path: preview.path});
      const signal = AbortSignal.timeout(800);
      let requestedRevision = preview.revision;
      try {
        for (let attempt = 0; attempt < 2 && !signal.aborted; attempt++) {
          const response = await fetch('/design/api/app-projects/' + id + '/turn-source?' + query, {
            headers: APP_HEADERS, credentials: 'same-origin', cache: 'no-store', signal,
          });
          if (!response.ok) break;
          const result = await response.json();
          const latest = previewSources.get(canvasFrame());
          if (signal.aborted || routeOf().split('?')[0] !== '/canvas/' + id
              || latest?.id !== id || latest.path !== preview.path) break;
          if (latest.revision === result.revision || latest.revision === requestedRevision) {
            current = result;
            break;
          }
          requestedRevision = latest.revision;
        }
      } catch { /* The one-file tool remains available when the preview moves or fails. */ }
    }
    if (current && !Object.hasOwn(current, 'source')) {
      instruction += lang() === 'es'
        ? ' La página no va incluida: léela con app_project_get y file_paths antes de editar.'
        : ' The page is not included: read it with app_project_get and file_paths before editing.';
    }
    ctx.view = {...ctx.view, source_editing: {instruction, selection, ...(current ? {current} : {})}};
  }

  function messageText(value) {
    if (typeof value === 'string') return value;
    const content = value?.content ?? value;
    if (typeof content === 'string') return content;
    if (Array.isArray(content)) {
      return content.filter(part => ['text', 'input_text', 'output_text'].includes(part?.type))
        .map(part => typeof part.text === 'string' ? part.text : '').filter(Boolean).join('\n');
    }
    return typeof value?.text === 'string' ? value.text : '';
  }

  function requestText(body) {
    const messages = Array.isArray(body?.messages) ? body.messages : Array.isArray(body?.input) ? body.input : [];
    const user = messages.findLast(message => message?.role === 'user');
    const candidates = [body?.message, body?.user_message, body?.user_input, user, body?.text,
      typeof body?.input === 'string' ? body.input : null, body?.prompt];
    return candidates.filter(value => !value?.role || value.role === 'user').map(messageText).find(text => text.trim()) || '';
  }

  let turnSequence = 0;
  const textEvents = new Set(['delta', 'text', 'text_delta', 'assistant_delta', 'assistant_text', 'content_block_delta']);
  const textBoundaries = new Set(['tool_input', 'tool_start', 'tool_call', 'tool_use', 'tool_output', 'tool_result', 'text_end', 'message_stop']);

  function publishConversation(turn, role, text, speaker, part = turn.part) {
    const suffix = role === 'user' ? 'request' : part;
    window.dispatchEvent(new CustomEvent('hoard:copilot-conversation', {
      detail: { projectId: turn.projectId, id: 'copilot:' + turn.id + ':' + suffix, role, text, speaker },
    }));
  }

  async function publishControlRemovals(turn, after) {
    const before = await turn.journal;
    if (!before || !after) return;
    const known = new Set(before.map(step => step.id));
    turn.controlRemovalSteps ??= new Set();
    for (const step of after) {
      if (!step.id || known.has(step.id) || turn.controlRemovalSteps.has(step.id) || !step.removed_controls?.length) continue;
      // Only a removal credited to this panel's own tool call is the assistant's.
      // A concurrent removal by another agent stays in the history under its author.
      if (step.author?.via !== 'copilot') continue;
      turn.controlRemovalSteps.add(step.id);
      for (const [index, { form, control }] of step.removed_controls.entries()) {
        const es = turn.editLang === 'es';
        const text = es ? 'El asistente quitó el control ' + control + ' (formulario ' + form + ') a petición.'
          : 'The assistant removed control ' + control + ' (form ' + form + ') as requested.';
        publishConversation(turn, 'assistant', text, es ? 'Edición guardada' : 'Saved edit', 'removal:' + step.id + ':' + index);
      }
    }
  }

  function recordAssistantText(turn, event) {
    if (!turn || event.thinking || (event.role && event.role !== 'assistant')) return false;
    if (textBoundaries.has(event.type)) {
      if (turn.text) { turn.part++; turn.text = ''; }
      return false;
    }
    if (event.type === 'response_replace') {
      const text = messageText(event);
      if (!text.trim()) return false;
      const part = turn.lastAssistantPart ?? turn.part;
      if (part === turn.part) turn.text = text;
      turn.lastAssistantPart = part;
      publishConversation(turn, 'assistant', text, event.actor?.name || turn.speaker, part);
      return true;
    }
    const full = event.type === 'assistant_message' || event.type === 'message' && event.message?.role === 'assistant';
    if (!full && !textEvents.has(event.type)) return false;
    if (event.type === 'content_block_delta' && event.delta?.type !== 'text_delta') return false;
    if (event.type === 'delta' && typeof event.delta !== 'string') return false;
    const delta = typeof event.delta === 'string' ? event.delta : event.delta?.text;
    const text = typeof delta === 'string' ? delta : messageText(event.message || event);
    if (!text) return false;
    if (full) {
      if (turn.text && !text.startsWith(turn.text)) turn.part++;
      turn.text = text;
    } else if (event.type === 'assistant_text' && typeof delta !== 'string') {
      turn.text = text;
    } else {
      turn.text += text;
    }
    const visible = Boolean(turn.text.trim());
    if (visible) {
      turn.lastAssistantPart = turn.part;
      turn.speaker = event.actor?.name || turn.speaker;
      publishConversation(turn, 'assistant', turn.text, turn.speaker);
    }
    if (full) { turn.part++; turn.text = ''; }
    return visible;
  }

  const workLabels = {
    es: { tool: 'Herramienta en curso…', finished: 'Paso terminado. El agente sigue trabajando…', reply: 'Respondiendo…' },
    en: { tool: 'Running a tool…', finished: 'Step finished. The agent is still working…', reply: 'Replying…' },
  };
  const preparationLabel = /^(?:Preparando el trabajo|Preparing (?:the )?work)(?:…|\.{3})$/;

  function workProgress(element) {
    let phase = '';
    let masked;
    function render() {
      if (!launcher || launcher.panel !== element || !ui) return;
      const progress = ui.progress;
      const label = (workLabels[lang()] || workLabels.en)[phase] || '';
      if (progress.textContent !== label) progress.textContent = label;
      progress.hidden = !label;
      const root = element.shadowRoot || element;
      // The embedded chat owns its other notices, including queue, failures and reconnects.
      const stale = label ? [...root.querySelectorAll('[role=status], [aria-live]')].find(
        node => (node === masked || !node.hidden) && preparationLabel.test(node.textContent.trim()),
      ) : undefined;
      if (stale === masked) return;
      if (masked) masked.hidden = false;
      masked = stale;
      if (masked) masked.hidden = true;
    }
    const observer = new MutationObserver(render);
    return (next) => {
      if (next === phase) return;
      if (!phase && next) observer.observe(element.shadowRoot || element, {
        subtree: true, childList: true, characterData: true,
      });
      if (!next) observer.disconnect();
      phase = next;
      render();
    };
  }

  const cutReasons = new Map([
    ['timeout', 'time'], ['time_limit', 'time'], ['deadline_exceeded', 'time'], ['timed_out', 'time'],
    ['rounds_exhausted', 'rounds'], ['max_rounds', 'rounds'], ['round_limit', 'rounds'], ['max_rounds_reached', 'rounds'],
    ['budget_exhausted', 'limit'], ['cancelled', 'stopped'], ['canceled', 'stopped'],
    ['aborted', 'stopped'], ['user_stopped', 'stopped'],
  ]);

  function cutoff(detail) {
    if (detail?.type === 'harness_check' && detail.reason === 'turn_wall_clock_ceiling') return 'time';
    for (const value of [detail?.reason, detail?.code, detail?.finish_reason, detail?.status, detail?.type]) {
      if (cutReasons.has(value)) return cutReasons.get(value);
    }
    return '';
  }

  function canvasIsOpen(projectId) {
    return /^[a-f0-9]{16}$/.test(projectId) && routeOf().split('?')[0] === '/canvas/' + projectId;
  }

  function canvasSummary() {
    return ui?.summaryNotice;
  }

  function clearCanvasSummary(output) {
    if (!output) return;
    output.hidden = true;
    output.textContent = '';
    delete output.dataset.projectId;
  }

  async function bindEditTurn(turn, active) {
    if (!turn.editTrace) return false;
    try {
      const response = await fetch('/design/api/app-projects/' + turn.projectId + '/edit-turn', {
        method: 'POST', headers: {'Content-Type': 'application/json', ...APP_HEADERS},
        credentials: 'same-origin', signal: AbortSignal.timeout(800),
        body: JSON.stringify({turn: turn.editTrace, lang: turn.editLang, active}),
      });
      return response.ok && (await response.json()).active === active;
    } catch { return false; }
  }

  async function readEditRejections(turn) {
    if (!turn.editTrace) return [];
    try {
      const response = await fetch('/design/api/app-projects/' + turn.projectId + '/edit-rejections?turn=' + turn.editTrace, {
        headers: APP_HEADERS, credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(800),
      });
      if (response.ok) return (await response.json()).rejections || [];
    } catch { /* The journal remains readable if a poll fails. */ }
    return [];
  }

  async function canvasTurnHistory(projectId) {
    try {
      const response = await fetch('/design/api/app-projects/' + encodeURIComponent(projectId), {
        headers: APP_HEADERS, credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(1000),
      });
      if (!response.ok) return null;
      const project = await response.json();
      return project.id === projectId && Array.isArray(project.history) ? project.history : null;
    } catch { return null; }
  }

  function trackCanvasTurn(turn, event) {
    if (!turn?.journal || turn.closed) return;
    if (!event.type || ['harness_check', 'done', 'turn_end', 'error'].includes(event.type) || cutReasons.has(event.type)) {
      turn.cutoff = cutoff(event) || turn.cutoff;
    }
    const { type, tool, call_id: id } = event;
    if (typeof tool !== 'string' || !tool) return;
    if (type === 'tool_start') {
      if (!id || !turn.pending.some(step => step.id === id)) turn.pending.push({ tool, id });
    } else if (type === 'tool_output') {
      if (id && turn.completed.has(id)) return;
      if (id) turn.completed.add(id);
      const exact = id ? turn.pending.findIndex(step => step.id === id) : -1;
      // The embedded component forwards the tool name but can omit the ID on the start.
      const index = exact >= 0 ? exact : turn.pending.findIndex(step => step.tool === tool && (!id || !step.id));
      if (index >= 0) turn.pending.splice(index, 1);
    }
  }

  function closureText(before, after, pending, reason, es) {
    const headings = es
      ? { time: 'El turno alcanzó el límite de tiempo.', rounds: 'El turno alcanzó el límite de rondas.',
          limit: 'El turno alcanzó un límite.', stopped: 'El turno se detuvo.', empty: 'El turno terminó sin respuesta final.' }
      : { time: 'The turn reached the time limit.', rounds: 'The turn reached the round limit.',
          limit: 'The turn reached a limit.', stopped: 'The turn was stopped.', empty: 'The turn ended without a final reply.' };
    let saved = es ? 'Guardado durante el turno: sin datos verificables.' : 'Saved during the turn: verification unavailable.';
    if (before && after) {
      const known = new Set(before.map(entry => entry?.id));
      const changes = after.filter(entry => entry?.id && !known.has(entry.id) && entry.author?.kind === 'agent');
      const files = [...new Set(changes.flatMap(entry =>
        Array.isArray(entry.files) ? entry.files.filter(file => typeof file === 'string' && file).map(file => file.slice(0, 120)) : []
      ))].slice(0, 3);
      const count = changes.length;
      saved = es ? 'Guardado durante el turno: ' + count + (count === 1 ? ' revisión' : ' revisiones')
        : 'Saved during the turn: ' + count + (count === 1 ? ' revision' : ' revisions');
      if (files.length) saved += (es ? ' en ' : ' in ') + files.join(', ');
      saved += '.';
    }
    const unconfirmed = es
      ? 'Sin confirmar: ' + (pending ? pending + (pending === 1 ? ' paso y ' : ' pasos y ') : '') + 'la finalización del encargo.'
      : 'Unconfirmed: ' + (pending ? pending + (pending === 1 ? ' step and ' : ' steps and ') : '') + 'completion of the request.';
    return headings[reason || 'empty'] + ' ' + saved + ' ' + unconfirmed;
  }

  function showDestination(value) {
    announceDestination(value);
    if (!ui || typeof value !== 'string') return;
    const es = lang() === 'es';
    const spark = /^spark:(\d+)$/.exec(value);
    const labels = {
      searching: es ? 'Buscando Faustus…' : 'Looking for Faustus…',
      pc: 'Faustus · PC',
      spark: 'Faustus · Spark',
      remote: es ? 'Faustus · Servidor remoto' : 'Faustus · Remote server',
      connection_lost: es ? 'Se ha perdido la conexión con Faustus.' : 'The connection to Faustus was lost.',
      unavailable: es ? 'Ningún Faustus responde.' : 'No Faustus server is responding.',
    };
    const label = spark ? 'Faustus · Spark ' + spark[1] : labels[value];
    if (typeof label !== 'string') return;
    ui.destination.textContent = label;
    ui.destination.hidden = false;
  }

  const css = `
    .hoard-copilot .hoard-copilot-slot.hoard-copilot-conversation-tools{display:none}
    .hoard-copilot[data-inline] .hoard-copilot-slot.hoard-copilot-conversation-tools{display:block}
    .hoard-copilot-conversation-tools p{margin:0}
    .hoard-copilot-conversation-tools form{display:flex;flex-wrap:wrap;align-items:end;gap:6px;margin-top:6px}
    .hoard-copilot-conversation-tools label{min-width:0;flex:1 1 10ch}
    .hoard-copilot-conversation-tools input{display:block;width:100%;box-sizing:border-box}
    .hoard-copilot-conversation-tools :is(input,button){font:inherit;color:inherit;background:#242132;border:1px solid #91879d;border-radius:4px;padding:3px 6px}
    .hoard-copilot .hoard-copilot-loading{margin:12px}
    .hoard-copilot details summary{cursor:pointer}
    .hoard-copilot .hoard-copilot-slot[data-slot=bottom]{padding:0;border-top:0}
    .hoard-copilot .hoard-copilot-progress{margin:0;padding:8px 12px;border-top:1px solid rgba(127,127,127,.25)}`;

  // Adopted after the launcher's own sheet, so these rules win at equal specificity (and pass ``style-src 'self'``).
  function addStyles() {
    try {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(css);
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
      return;
    } catch { /* older browser: a <style> element */ }
    const style = document.createElement('style');
    style.textContent = css;
    document.head.appendChild(style);
  }

  // The first destination the panel learns (its /info read) is announced like the later ones the relay reports; the
  // launcher's own announcements are heard so none is repeated.
  let announced = null;
  window.addEventListener('hoard:copilot-destination', (event) => {
    const value = event.detail && event.detail.destination;
    if (typeof value === 'string' && value) announced = value;
  });
  function announceDestination(value) {
    if (typeof value !== 'string' || !value || value === 'searching' || value === announced) return;
    announced = value;
    window.dispatchEvent(new CustomEvent('hoard:copilot-destination', { detail: { destination: value } }));
    try { window.hoardCopilot && typeof window.hoardCopilot.onDestination === 'function' && window.hoardCopilot.onDestination(value); }
    catch { /* display only */ }
  }

  // The page's controls: destination, stop warning, rename and turn summary above the chat; progress below it.
  function build(api) {
    if (ui) return ui;
    const top = api.slots.top;
    const bottom = api.slots.bottom;
    if (!top || !bottom) return null;
    const es = lang() === 'es';
    top.classList.add('hoard-copilot-conversation-tools');
    const destination = document.createElement('p');
    destination.setAttribute('role', 'status');
    destination.hidden = true;
    const progress = document.createElement('p');
    progress.className = 'hoard-copilot-progress';
    progress.setAttribute('role', 'status');
    progress.hidden = true;
    const rename = document.createElement('details');
    rename.hidden = true;
    const summary = document.createElement('summary');
    summary.textContent = es ? 'Renombrar conversación' : 'Rename conversation';
    const form = document.createElement('form');
    const label = document.createElement('label');
    label.textContent = es ? 'Nuevo nombre' : 'New name';
    const field = document.createElement('input');
    field.required = true;
    label.appendChild(field);
    const save = document.createElement('button');
    save.type = 'submit';
    save.textContent = es ? 'Guardar' : 'Save';
    const notice = document.createElement('p');
    notice.setAttribute('role', 'status');
    form.append(label, save);
    rename.append(summary, form);
    const stopNotice = document.createElement('p');
    stopNotice.setAttribute('role', 'alert');
    stopNotice.hidden = true;
    const summaryNotice = document.createElement('p');
    summaryNotice.setAttribute('role', 'status');
    summaryNotice.dataset.copilotTurnSummary = '';
    summaryNotice.hidden = true;
    top.append(destination, stopNotice, rename, notice, summaryNotice);
    bottom.append(progress);

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (save.disabled) return;
      const name = field.value.trim();
      const empty = es ? 'Escribe un nombre para la conversación.' : 'Enter a name for the conversation.';
      if (!api.session() || !name) {
        notice.textContent = empty;
        return;
      }
      save.disabled = true;
      notice.textContent = '';
      try {
        // ``stale``: another conversation came on screen meanwhile; it says nothing about this one.
        const result = await api.rename(name);
        if (result.ok) {
          rename.open = false;
          field.value = '';
          notice.textContent = es ? 'Nombre guardado.' : 'Name saved.';
          summary.focus();
        } else if (result.reason === 'unsupported') {
          notice.textContent = es ? 'Este Faustus no permite renombrar conversaciones.' : 'This Faustus does not support renaming conversations.';
        } else if (result.reason === 'failed') {
          notice.textContent = es ? 'No se pudo guardar el nombre. Vuelve a intentarlo.' : 'Could not save the name. Try again.';
        } else if (result.reason === 'empty' || result.reason === 'no_session') {
          notice.textContent = empty;
        }
      } finally {
        save.disabled = false;
      }
    });
    ui = { destination, progress, rename, field, notice, stopNotice, summaryNotice };
    return ui;
  }

  // Rename follows the conversation on screen: shown with a session, closed and emptied when it changes.
  let renameShown = { element: undefined, session: undefined };
  function syncRename(element, session) {
    if (!ui || (renameShown.element === element && renameShown.session === session)) return;
    renameShown = { element, session };
    ui.rename.hidden = !session;
    ui.rename.open = false;
    ui.field.value = '';
    ui.notice.textContent = '';
  }

  // The inline panel opened again: ask the launcher to read which assistant answers now (it keeps the settings link
  // and announces a new destination); the label follows its answer.
  let discovery = 0;
  async function recheck(api) {
    const request = ++discovery;
    showDestination('searching');
    const result = await api.recheck();
    if (request !== discovery || !ui) return;
    const destination = result && result.ok ? result.destination : 'unavailable';
    if (destination) showDestination(destination);
    else ui.destination.hidden = true;
  }

  // In the canvas's narrow column the conversation gets the room: its tools take one line and the writing box starts small.
  const inlineCss = `
    :host([data-canvas-inline]) .fc-context{display:none}
    :host([data-canvas-inline]) .fc-conversations{flex-wrap:nowrap;align-items:center;gap:5px;padding:7px 10px;overflow-x:auto;scrollbar-width:none}
    :host([data-canvas-inline]) .fc-conversations select{flex:1 0 8rem;padding:4px 6px}
    :host([data-canvas-inline]) .fc-conversations .fc-btn{flex:none;padding:4px 8px;font-size:12px}
    :host([data-canvas-inline]) :is(.fc-header,.fc-footer):not(:has(slot:not(:empty))){padding-block:0;border-block:0}
    :host([data-canvas-inline]) .fc-transcript{padding:10px}
    :host([data-canvas-inline]) .fc-composer{padding:8px 10px;gap:6px}
    :host([data-canvas-inline]) .fc-composer textarea{min-height:60px}
    :host([data-canvas-inline]) .fc-composer button{min-height:34px;padding-block:4px}`;
  function fitInline(element, inline) {
    if (!element) return;
    element.toggleAttribute('data-canvas-inline', inline);
    const root = element.shadowRoot;
    if (!inline || !root || root.__canvasInline) return;
    try {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(inlineCss);
      root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet];
      root.__canvasInline = true;
    } catch { /* older browser: the chat keeps its own measures */ }
  }

  // Each panel the launcher builds: the canvas source context joins its turns.
  const wired = new WeakSet();
  function wire(element) {
    if (!element || wired.has(element)) return;
    wired.add(element);
    const provide = element.contextProvider;
    if (typeof provide === 'function') {
      element.contextProvider = async () => {
        const value = await provide.call(element);
        requestProject = projectKey(value);
        await canvasSourceContext(value);
        if (launcher && launcher.panel !== element) throw new DOMException('Conversation changed', 'AbortError');
        return value;
      };
    }
    syncRename(element, element.session || null);
  }

  const bodyOf = (api) => api.root && api.root.querySelector(':scope > .hoard-copilot-body');

  // Inline, the body says the conversation is loading from the ``mounting`` stage (the launcher has read /info) until
  // the chat replaces it.
  let loading = false;
  function showLoading(api) {
    loading = false;
    const body = bodyOf(api);
    if (!body || !api.root.hasAttribute('data-inline') || body.querySelector('faustus-chat')) return;
    const status = document.createElement('p');
    status.className = 'hoard-copilot-loading';
    status.setAttribute('role', 'status');
    status.textContent = lang() === 'es' ? 'Cargando conversación…' : 'Loading conversation…';
    body.replaceChildren(status);
  }

  // Faustus unreachable: the launcher hands its notice over (``renderUnavailable``); this app's wording, and inline the
  // technical details folded away.
  function renderUnavailable(box, state) {
    const es = lang() === 'es';
    const text = box.querySelector(':scope > p');
    if (text) {
      text.textContent = es
        ? 'Ningún Faustus responde ahora mismo. La aplicación sigue funcionando y tu borrador se conserva; vuelve a intentarlo cuando Faustus esté en marcha.'
        : 'No Faustus server is responding right now. The app keeps working and your draft is kept; try again once Faustus is running.';
    }
    const detail = box.querySelector(':scope > small');
    if (detail && state && state.inline) {
      const disclosure = document.createElement('details');
      const label = document.createElement('summary');
      label.textContent = es ? 'Detalles técnicos' : 'Technical details';
      disclosure.append(label, detail);
      box.appendChild(disclosure);
    }
  }

  const progressOf = new WeakMap();
  function progress(phase) {
    const element = launcher && launcher.panel;
    if (!element) return;
    if (!progressOf.has(element)) progressOf.set(element, workProgress(element));
    progressOf.get(element)(phase);
  }

  // A navigation away from the canvas of a turn summary takes the summary away.
  function checkSummary() {
    const output = canvasSummary();
    if (output?.dataset.projectId && !canvasIsOpen(output.dataset.projectId)) clearCanvasSummary(output);
  }

  function onState(state, api) {
    launcher = api;
    if (!build(api)) return;
    const change = state.change;
    if (api.panel) fitInline(api.panel, Boolean(state.inline));
    if (change === 'status' && state.status === 'searching') {
      discovery += 1;   // an earlier read no longer speaks for the panel
      showDestination('searching');
      loading = Boolean(state.inline);
      if (loading) bodyOf(api)?.replaceChildren();
    } else if (change === 'mounting') {
      if (loading) showLoading(api);
      wire(api.panel);
    } else if (change === 'status' && state.status === 'ready') {
      loading = false;
      if (state.destination) showDestination(state.destination);
      else ui.destination.hidden = true;
      wire(api.panel);
      syncRename(api.panel, state.session);
    } else if (change === 'status' && state.status === 'unavailable') {
      loading = false;
      announceDestination(state.destination || 'unavailable');
      ui.destination.hidden = true;
      syncRename(null, null);
    } else if (change === 'destination') {
      showDestination(state.destination);
    } else if (change === 'session') {
      syncRename(api.panel, state.session);
    } else if (change === 'panel') {
      ui.stopNotice.hidden = true;
      wire(api.panel);
      syncRename(api.panel, state.session);
    } else if (change === 'visibility') {
      if (state.visible && state.inline && state.status === 'ready' && api.panel) void recheck(api);
      checkSummary();
    }
  }

  function startTurn(body, element) {
    const projectId = projectKey(body.context) || projectKey(body.hoard_context) || requestProject;
    const text = requestText(body);
    if (!projectId || !text) return;
    if (!turn?.closed && turn?.projectId === projectId && turn.request === text) return;
    if (turn?.editTrace) {
      clearInterval(turn.editPoll);
      void bindEditTurn(turn, false);
    }
    turn = { projectId, request: text, id: ++turnSequence, part: 0, text: '', element };
    latestTurnId = turn.id;
    clearCanvasSummary(canvasSummary());
    publishConversation(turn, 'user', text);
    if (!canvasIsOpen(projectId)) return;
    turn.pending = [];
    turn.completed = new Set();
    turn.journal = canvasTurnHistory(projectId);
    turn.editTrace = globalThis.crypto?.randomUUID?.();
    turn.editLang = lang() === 'es' ? 'es' : 'en';
    turn.editSeen = new Set();
    turn.editCounted = new Set();
    turn.editStreak = 0;
    turn.editQueue = Promise.resolve();
    if (turn.editTrace) {
      const observed = turn;
      observed.editPoll = setInterval(() => {
        if (!element.isConnected) clearInterval(observed.editPoll);
        else void showEditRejections(observed);
      }, 1200);
    }
    return Promise.all([turn.journal, bindEditTurn(turn, true)]);
  }

  // The message and context of a turn about to be sent, from a JSON body or the fields of a multipart one.
  async function turnFields(request) {
    const type = request.headers.get('Content-Type') || '';
    try {
      if (type.startsWith('application/json')) return await request.clone().json();
      if (!type.startsWith('multipart/form-data')) return null;
      const data = await request.clone().formData();
      const fields = {};
      for (const name of ['message', 'user_message', 'user_input', 'prompt', 'text', 'input', 'session']) {
        if (typeof data.get(name) === 'string') fields[name] = data.get(name);
      }
      for (const name of ['context', 'hoard_context']) {
        if (typeof data.get(name) !== 'string') continue;
        try { fields[name] = JSON.parse(data.get(name)); } catch { /* the chat still handles its own payload */ }
      }
      return fields;
    } catch { return null; /* an attachment must never prevent the native chat from sending */ }
  }

  async function beforeTurn(request, element) {
    const fields = await turnFields(request);
    if (fields && typeof fields === 'object') await startTurn(fields, element);
  }

  async function showEditRejections(observed, transport, detail) {
    const rows = await readEditRejections(observed);
    const es = observed.editLang === 'es';
    for (const row of rows) {
      if (observed.editSeen.has(row.id)) continue;
      observed.editSeen.add(row.id);
      const attempted = es ? 'El asistente intentó ' : 'The assistant tried ';
      const rejected = es ? ' y la edición se rechazó: ' : ' and the edit was rejected: ';
      const text = attempted + row.tool + (row.file ? ' (' + row.file + ')' : '') + rejected + row.message;
      publishConversation(observed, 'assistant', text, es ? 'Edición rechazada' : 'Edit rejected', 'rejection:' + row.id);
      if (row.consecutive >= 3 && !observed.editLimitNotice) {
        observed.editLimitNotice = true;
        const note = es ? 'Tres ediciones seguidas fueron rechazadas. Revisa el último motivo antes de continuar.'
          : 'Three edits in a row were rejected. Review the last reason before continuing.';
        publishConversation(observed, 'assistant', note, es ? 'Estado del turno' : 'Turn status', 'rejection-limit');
      }
    }
    if (!detail || turn !== observed || activeTurn !== transport || observed.limitShown) return;
    const output = typeof detail.output === 'string' ? detail.output : JSON.stringify(detail.output || {});
    const rejectionId = output.match(/"rejection_id"\s*:\s*"([a-f0-9]{32})"/)?.[1];
    const confirmed = rows.find(row => row.id === rejectionId);
    if (!confirmed) {
      observed.editStreak = 0;
      return;
    }
    if (observed.editCounted.has(rejectionId)) return;
    observed.editCounted.add(rejectionId);
    observed.editStreak += 1;
    const third = observed.editStreak >= 3 && confirmed.consecutive >= 3;
    if (!third) return;
    observed.limitShown = true;
    // Only a confirmed run ID plus a matching tool receipt may stop a remote turn.
    if (!transport?.runId || !observed.element.session || !launcher) return;
    transport.rejectStop = true;
    await launcher.stop();   // through the panel's own transport: the Stop below sees it
  }

  async function closeCanvasTurn(active, reason) {
    if (!active?.journal || active.closed) return;
    active.closed = true;
    if (!reason && active.hasReply) return;
    const [before, after] = await Promise.all([active.journal, canvasTurnHistory(active.projectId)]);
    void publishControlRemovals(active, after);
    const es = lang() === 'es';
    const text = closureText(before, after, active.pending.length, reason, es);
    const output = canvasSummary();
    if (output && launcher?.panel === active.element && latestTurnId === active.id && canvasIsOpen(active.projectId)) {
      output.dataset.projectId = active.projectId;
      output.textContent = text;
      output.hidden = false;
    }
    publishConversation(active, 'assistant', text, es ? 'Estado del turno' : 'Turn status', 'closure');
  }

  // A stop the assistant did not confirm: say so and end the turn on screen without claiming it stopped.
  function stopUnavailable(stopping, element, api) {
    if (!stopping || stopping !== activeTurn || stopping.warning || api.panel !== element || !ui) return;
    stopping.warning = lang() === 'es'
      ? 'No se pudo confirmar que el trabajo se haya detenido. Revisa los cambios antes de volver a enviar el mensaje.'
      : 'The stop could not be confirmed. Check for changes before sending the message again.';
    ui.stopNotice.textContent = stopping.warning;
    ui.stopNotice.hidden = false;
    api.endStream(stopping.warning);
  }

  async function stopRun(request, next, api, current) {
    const stopping = turn;
    const element = api.panel;
    if (current) current.stopRequested = true;
    const signal = AbortSignal.any([request.signal, AbortSignal.timeout(STOP_WAIT_MS)]);
    try {
      const response = await next(request, { signal });
      showDestination(response.headers.get('X-Hoard-Copilot-Destination'));
      let stopped = false;
      try { stopped = response.ok && (await response.clone().json()).stopped === true; } catch { stopped = false; }
      if (stopped) {
        if (current?.rejectStop && stopping) {
          const text = stopping.editLang === 'es' ? 'El turno se detuvo tras tres ediciones rechazadas.'
            : 'The turn stopped after three rejected edits.';
          publishConversation(stopping, 'assistant', text, stopping.editLang === 'es' ? 'Estado del turno' : 'Turn status', 'rejection-stopped');
        }
        void closeCanvasTurn(stopping, stopping?.cutoff || 'stopped');
      } else {
        stopUnavailable(current, element, api);
      }
      return response;
    } catch (error) {
      stopUnavailable(current, element, api);
      throw error;
    }
  }

  // Frequent canvas orders («de cristal», «mete un scroll», «hazlo más ancho», «fija esto arriba»…) run without a model:
  // the server maps them to canvas operations on the selection pinned at send time, measures the result in the preview
  // and the panel shows its reply as the turn's answer (one undoable revision, like the handles).
  const ORDER_MS = 900;
  async function canvasOrder(request) {
    const id = routeOf().split('?')[0].split('/')[2] || '';
    if (!canvasIsOpen(id)) return null;
    const fields = await turnFields(request);
    const text = fields ? requestText(fields).trim() : '';
    if (!text || text.length > 300) return null;
    const url = '/design/api/app-projects/' + id + '/canvas/order';
    const language = lang() === 'es' ? 'es' : 'en';
    const response = await fetch(url, {
      method: 'POST', headers: {'Content-Type': 'application/json', ...APP_HEADERS}, credentials: 'same-origin',
      body: JSON.stringify({text, lang: language}), signal: AbortSignal.timeout(ORDER_MS),
    });
    if (!response.ok || !(await response.json()).handled) return null;
    const encoder = new TextEncoder();
    const frame = (event) => encoder.encode('data: ' + JSON.stringify(event) + '\n\n');
    const es = language === 'es';
    const body = new ReadableStream({
      async start(controller) {
        controller.enqueue(frame({type: 'delta', delta: es ? 'Aplicando la orden en el lienzo…' : 'Applying the order on the canvas…'}));
        let reply = '';
        try {
          const applied = await fetch(url, {
            method: 'POST', headers: {'Content-Type': 'application/json', ...APP_HEADERS}, credentials: 'same-origin',
            body: JSON.stringify({text, lang: language, apply: true}), signal: AbortSignal.timeout(25000),
          });
          const result = await applied.json().catch(() => ({}));
          reply = result.reply || result.error?.message || result.detail?.message
            || (typeof result.detail === 'string' ? result.detail : '');
          if (!reply) reply = es ? 'No pude aplicar la orden (HTTP ' + applied.status + ').' : 'The order could not be applied (HTTP ' + applied.status + ').';
        } catch {
          reply = es ? 'No pude aplicar la orden: Vitruvius no respondió en 25 s.' : 'The order could not be applied: no answer within 25 s.';
        }
        controller.enqueue(frame({type: 'response_replace', text: reply}));
        controller.enqueue(encoder.encode('data: [DONE]\n\n'));
        controller.close();
      },
    });
    return new Response(body, {headers: {'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store'}});
  }

  // An agent turn that runs past AGENT_LIMIT_MS is stopped with a reason the person can act on.
  const AGENT_LIMIT_MS = 120000;
  function armWatchdog(current) {
    if (!current) return;
    clearTimeout(current.watchdog);
    current.watchdog = setTimeout(async () => {
      if (activeTurn !== current || !launcher) return;
      const es = lang() === 'es';
      const text = es
        ? 'El agente no terminó en 2 minutos y lo he parado. Lo que haya guardado sigue en el historial (Ctrl+Z lo deshace). Prueba con una orden más concreta sobre la pieza seleccionada.'
        : 'The agent did not finish within 2 minutes and was stopped. Anything it saved stays in the history (Ctrl+Z undoes it). Try a more specific order on the selected piece.';
      current.timedOut = true;
      try { await launcher.stop(); } catch { /* the end below still closes the turn on screen */ }
      if (turn) publishConversation(turn, 'assistant', text, es ? 'Estado del turno' : 'Turn status', 'watchdog');
      if (ui) { ui.stopNotice.textContent = text; ui.stopNotice.hidden = false; }
      if (activeTurn === current) launcher.endStream?.(text);
    }, AGENT_LIMIT_MS);
  }

  // Every request of the panel: the turn's transport, the canvas bookkeeping before a send and the Stop above.
  async function panelFetch(request, next, api) {
    const path = new URL(request.url).pathname;
    const send = request.method === 'POST' && path === CHAT_PATH;
    const resume = request.method === 'GET' && RESUME_RE.test(path);
    if (send) {
      activeTurn = {};
      if (ui) ui.stopNotice.hidden = true;
    } else if (resume) {
      activeTurn ??= {};
    }
    const current = activeTurn;
    if (request.method === 'POST' && STOP_RE.test(path)) return stopRun(request, next, api, current);
    if (send) {
      let timer = 0;
      const bookkeeping = beforeTurn(request, api.panel).catch(() => { /* never stops the turn */ });
      let quick = null;
      const order = canvasOrder(request).then((answer) => { quick = answer; }, () => { /* the agent answers */ });
      await Promise.race([Promise.all([bookkeeping, order]),
        new Promise((resolve) => { timer = setTimeout(resolve, TURN_BOOKKEEPING_MS); })]);
      clearTimeout(timer);
      if (quick) return quick;
      armWatchdog(current);
    }
    const response = await next();
    showDestination(response.headers.get('X-Hoard-Copilot-Destination'));
    const runId = response.headers.get('X-Odysseus-Run-Id');
    if (current && runId && (send || resume)) current.runId = runId;
    return response;
  }

  function onEvent(detail) {
    trackCanvasTurn(turn, detail);
    const replying = recordAssistantText(turn, detail);
    if (replying) turn.hasReply = true;
    if (busy && turn) {
      if (detail.type === 'tool_start') progress('tool');
      else if (detail.type === 'tool_output') progress('finished');
      else if (replying) progress('reply');
    }
    if (detail.type !== 'tool_output') return;
    if (turn?.editTrace && typeof detail.tool === 'string' && EDIT_TOOL.test(detail.tool)) {
      const observed = turn;
      const transport = activeTurn;
      observed.editQueue = observed.editQueue.then(() => showEditRejections(observed, transport, detail));
      if (detail.exit_code == null || detail.exit_code === 0) {
        void canvasTurnHistory(observed.projectId).then(after => publishControlRemovals(observed, after));
      }
    }
  }

  window.addEventListener('hoard:copilot-turn-end', (event) => {
    progress('');
    const ending = activeTurn;
    const finished = turn;
    const reason = finished?.cutoff || cutoff(event.detail);
    clearTimeout(ending?.watchdog);
    activeTurn = undefined;
    busy = false;
    turn = undefined;
    if (finished?.editTrace) {
      clearInterval(finished.editPoll);
      void showEditRejections(finished);
      void bindEditTurn(finished, false);
    }
    // A local Stop only counts as confirmed after its POST explicitly acknowledges it.
    if (!ending?.stopRequested || (reason && reason !== 'stopped')) void closeCanvasTurn(finished, reason);
    checkSummary();
  });

  for (const name of ['pushState', 'replaceState']) {
    const original = history[name];
    if (typeof original !== 'function') continue;
    history[name] = function (...args) { const out = original.apply(this, args); checkSummary(); return out; };
  }
  for (const type of ['popstate', 'hashchange', 'hoard:copilot-context-changed']) window.addEventListener(type, checkSummary);

  const hooks = {
    // The panel opens inside the canvas's conversation area while the page shows it, else it floats.
    mount: { container: () => document.querySelector('[data-hoard-copilot-inline-slot]') },
    slots: ['top', 'bottom'],
    onState,
    renderUnavailable,
    onTurnStart(detail, api) { launcher = api; busy = true; },
    onEvent,
    onError(detail) {
      progress('');
      trackCanvasTurn(turn, detail || {});
    },
    fetch: panelFetch,
  };
  const host = window.hoardCopilot && typeof window.hoardCopilot === 'object' ? window.hoardCopilot : (window.hoardCopilot = {});
  Object.assign(host, hooks);

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addStyles, { once: true });
  else addStyles();
})();
"""

#: What ``/api/copilot/launcher.js`` serves for the design app: the shared launcher as it is, then the canvas's script.
LAUNCHER_JS = SHARED_LAUNCHER_JS + "\n" + PAGE_JS
