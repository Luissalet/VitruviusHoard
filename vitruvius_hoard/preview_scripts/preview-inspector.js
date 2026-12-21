// Vitruvius preview inspector. Loaded only into the owned preview of an application project (never into an export).
// A person turns "select" mode on; hovering outlines the element under the pointer, a click selects it, Shift+click
// adds or removes one, Esc leaves the mode. Every change posts the whole selection to the host page (the frame
// parent) as {hoardDock: 1, type: 'dock/select', selection, mode}. A second mode, comment, picks one element for a note
// ('dock/comment-target', with the served revision and a crop of the element) and paints the pins the host sends
// ('inspect/pins') on the elements they were made on, reporting which of them it still finds ('dock/comment-anchors').
// Plain script: no build step, no dependencies.
(() => {
  'use strict';
  const MAX_TEXT = 200;
  const MAX_SELECTION = 24;
  const MAX_HTML = 1200;
  const COMPUTED = ['display', 'width', 'height', 'color', 'backgroundColor', 'fontFamily', 'fontSize', 'fontWeight',
    'lineHeight', 'margin', 'padding', 'marginTop', 'marginRight', 'marginBottom', 'marginLeft',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'borderRadius', 'borderWidth', 'gap', 'position', 'overflowY', 'opacity', 'boxShadow', 'borderColor', 'borderStyle', 'backdropFilter',
    'fontStyle', 'letterSpacing', 'textTransform'];

  const compact = value => String(value || '').replace(/\s+/g, ' ').trim();
  const escapeCss = value => (globalThis.CSS && CSS.escape ? CSS.escape(value)
    : String(value).replace(/^\d|[^a-zA-Z0-9_\u00a0-\uffff-]/g, (char, at) => (at === 0 && /\d/.test(char) ? `\\3${char} ` : `\\${char}`)));
  const tagOf = element => String(element.tagName || '').toLowerCase();
  const attrOf = (element, name) => (element.getAttribute ? element.getAttribute(name) : null);

  function sameTagIndex(element) {
    const parent = element.parentElement;
    if (!parent) return {index: 1, total: 1};
    const same = [...parent.children].filter(sibling => tagOf(sibling) === tagOf(element));
    return {index: same.indexOf(element) + 1, total: same.length};
  }

  // Stable selector: data-vid, then id, then the shortest unique tag/nth-of-type path (stopping at an anchor).
  // `count(selector)` says how many elements the selector matches in the document.
  function selectorFor(element, count) {
    const anchor = node => {
      const vid = attrOf(node, 'data-vid');
      if (vid) { const selector = `[data-vid="${String(vid).replace(/["\\]/g, '\\$&')}"]`; if (count(selector) === 1) return selector; }
      const id = attrOf(node, 'id');
      if (id) { const selector = `#${escapeCss(id)}`; if (count(selector) === 1) return selector; }
      const vsrc = attrOf(node, 'data-vsrc');
      if (vsrc) { const selector = `[data-vsrc="${String(vsrc).replace(/["\\]/g, '\\$&')}"]`; if (count(selector) === 1) return selector; }
      return null;
    };
    const own = anchor(element);
    if (own) return own;
    const parts = [];
    let node = element;
    let best = '';
    while (node && tagOf(node) && tagOf(node) !== 'html') {
      const {index, total} = sameTagIndex(node);
      const part = tagOf(node) === 'body' ? 'body' : (total > 1 ? `${tagOf(node)}:nth-of-type(${index})` : tagOf(node));
      parts.unshift(part);
      best = parts.join(' > ');
      if (count(best) === 1) return best;
      const parent = node.parentElement;
      const head = parent && parent !== node ? anchor(parent) : null;
      if (head) { best = `${head} > ${parts.join(' > ')}`; if (count(best) === 1) return best; }
      node = parent;
    }
    return best;
  }

  // Presentation hints describe the person-facing name without replacing the selector or source identity.
  function displayLabel(element, tag) {
    const labelled = compact(attrOf(element, 'aria-labelledby'));
    const names = labelled ? labelled.split(' ').map(id => element.ownerDocument?.getElementById(id))
      .filter(Boolean).map(textOf).join(' ') : '';
    const labels = Array.from(element.labels || [], textOf).join(' ');
    let caption = tag === 'figure' ? element.querySelector?.('figcaption')
      : tag === 'table' ? element.querySelector?.('caption')
      : /^(section|article|aside|header|footer|main|nav)$/.test(tag)
        ? element.querySelector?.('h1, h2, h3, h4, h5, h6') : null;
    if (!caption && /^(section|article|aside|fieldset|div)$/.test(tag)) {
      const first = element.firstElementChild;
      if (first?.matches('legend,summary,p,small,strong,h1,h2,h3,h4,h5,h6') && textOf(first).length <= 64) caption = first;
    }
    return compact(attrOf(element, 'data-canvas-name') || names || attrOf(element, 'aria-label') || labels || attrOf(element, 'alt')
      || (caption && textOf(caption))).slice(0, MAX_TEXT);
  }

  function pieceName(element, tag) {
    const hasText = !element.children.length || element.matches('a,button,label,[role="button"],p,h1,h2,h3,h4,h5,h6');
    return displayLabel(element, tag) || attrOf(element, 'placeholder') || attrOf(element, 'title')
      || (hasText && textOf(element)) || '';
  }

  function presentationOf(element) {
    const tag = tagOf(element);
    return {
      tag,
      role: compact(attrOf(element, 'role')).split(' ')[0],
      label: displayLabel(element, tag),
      text: textOf(element),
    };
  }

  // The preview is served as a standalone script. The Node parity test keeps
  // its outline labels in step with the workbench's selection cards.
  const ELEMENT_LABELS = {
    div: ['Contenedor', 'Container'], span: ['Texto', 'Text'], strong: ['Texto destacado', 'Strong text'],
    a: ['Enlace', 'Link'], link: ['Enlace', 'Link'], button: ['Botón', 'Button'],
    heading: ['Título', 'Heading'], section: ['Sección', 'Section'], region: ['Sección', 'Section'],
    article: ['Artículo', 'Article'], main: ['Contenido principal', 'Main content'], aside: ['Panel', 'Panel'],
    nav: ['Navegación', 'Navigation'], navigation: ['Navegación', 'Navigation'],
    header: ['Cabecera', 'Header'], footer: ['Pie de página', 'Footer'], form: ['Formulario', 'Form'],
    input: ['Campo', 'Field'], textarea: ['Campo de texto', 'Text field'], textbox: ['Campo de texto', 'Text field'],
    select: ['Lista desplegable', 'Dropdown'], combobox: ['Lista desplegable', 'Dropdown'],
    checkbox: ['Casilla', 'Checkbox'], radio: ['Opción', 'Option'], switch: ['Interruptor', 'Switch'],
    img: ['Imagen', 'Image'], figure: ['Figura', 'Figure'], p: ['Párrafo', 'Paragraph'],
    ul: ['Lista', 'List'], ol: ['Lista', 'List'], list: ['Lista', 'List'],
    li: ['Elemento de lista', 'List item'], listitem: ['Elemento de lista', 'List item'], table: ['Tabla', 'Table'],
    tr: ['Fila', 'Row'], td: ['Celda', 'Cell'], th: ['Celda de cabecera', 'Header cell'],
  };
  const DEFAULT_LABEL = ['Elemento', 'Element'];

  function formatOutlineLabel(item, es, number) {
    const tag = /^h[1-6]$/.test(item.tag) ? 'heading' : item.tag;
    const kind = Object.hasOwn(ELEMENT_LABELS, item.role) ? item.role : tag;
    const type = (Object.hasOwn(ELEMENT_LABELS, kind) ? ELEMENT_LABELS[kind] : DEFAULT_LABEL)[es ? 0 : 1];
    const text = compact(item.label || item.text);
    const characters = Array.from(text);
    const name = characters.length > 56 ? characters.slice(0, 55).join('').trimEnd() + '…' : text;
    const label = name ? type + ' · ' + name : type;
    return number ? number + ' · ' + label : label;
  }

  const OUTLINE_INSET = 4;
  const OUTLINE_GAP = 3;

  function outlineLabelPosition(rect, label, viewport, occupied) {
    const {width, height} = label;
    const right = viewport.width - width - OUTLINE_INSET;
    const bottom = viewport.height - height - OUTLINE_INSET;
    if (right < OUTLINE_INSET || bottom < OUTLINE_INSET) return null;
    const clampX = x => Math.max(OUTLINE_INSET, Math.min(x, right));
    const clampY = y => Math.max(OUTLINE_INSET, Math.min(y, bottom));
    const overlapsColumn = (x, block) => x < block.right + OUTLINE_GAP && x + width > block.left - OUTLINE_GAP;
    const fits = ({x, y}) => x >= OUTLINE_INSET && x <= right && y >= OUTLINE_INSET && y <= bottom &&
      occupied.every(block => !overlapsColumn(x, block) || y + height <= block.top - OUTLINE_GAP ||
        y >= block.bottom + OUTLINE_GAP);
    const x = clampX(rect.left);
    const y = clampY(rect.top);
    const near = [
      {x, y: rect.top - height - OUTLINE_GAP}, {x, y: rect.bottom + OUTLINE_GAP},
      {x: rect.right + OUTLINE_GAP, y}, {x: rect.left - width - OUTLINE_GAP, y},
      {x, y: rect.top + OUTLINE_GAP}, {x: clampX(rect.right - width), y: rect.top + OUTLINE_GAP},
    ].find(fits);
    if (near) return near;

    // An obstacle's side can expose a column that the element's own edges miss.
    const columns = new Set([x, OUTLINE_INSET, right]);
    const ordered = [...occupied].sort((a, b) => a.top - b.top);
    for (const block of ordered) {
      columns.add(clampX(block.left - width - OUTLINE_GAP));
      columns.add(clampX(block.right + OUTLINE_GAP));
    }
    const preferredY = [clampY(rect.top - height - OUTLINE_GAP), clampY(rect.bottom + OUTLINE_GAP)];
    let best = null;
    let distance = Infinity;
    for (const column of [...columns].sort((a, b) => Math.abs(a - x) - Math.abs(b - x))) {
      const horizontal = Math.abs(column - x);
      if (horizontal >= distance) break;
      let top = OUTLINE_INSET;
      const consider = limit => {
        const end = Math.min(bottom, limit);
        if (end < top) return;
        for (const preferred of preferredY) {
          const y = Math.max(top, Math.min(preferred, end));
          const score = horizontal + Math.abs(y - preferred);
          if (score < distance) {
            best = {x: column, y};
            distance = score;
          }
        }
      };
      for (const block of ordered) {
        if (!overlapsColumn(column, block)) continue;
        consider(block.top - height - OUTLINE_GAP);
        top = Math.max(top, block.bottom + OUTLINE_GAP);
        if (top > bottom) break;
      }
      consider(bottom);
    }
    return best;

  }

  function describeElement(element, env) {
    const {count, rect, style, scroll} = env;
    const vsrcOwner = attrOf(element, 'data-vsrc') ? element : null;
    const generated = element.closest ? element.closest('[data-vgen]') : null;
    const vsrc = vsrcOwner ? attrOf(vsrcOwner, 'data-vsrc') : (generated ? attrOf(generated, 'data-vsrc') : null);
    const box = rect(element);
    const computed = {};
    const styles = style(element) || {};
    const image = styles.backgroundImage;
    if (image) computed.backgroundImage = image === 'none' || (image.startsWith('linear-gradient(') &&
      image.length <= 1024 && !image.includes('url(')) ? image : 'custom';
    for (const key of COMPUTED) {
      if (styles[key] !== undefined && styles[key] !== '') computed[key] = String(styles[key]).slice(0, key === 'boxShadow' ? 2048 : 120);
    }
    const classes = String(attrOf(element, 'class') || '').split(/\s+/).filter(Boolean).slice(0, 12);
    const {tag, role, label, text} = presentationOf(element);
    if (tag === 'img') {
      computed.objectFit = styles.objectFit;
      computed.objectPosition = styles.objectPosition;
      computed.aspectRatio = styles.aspectRatio;
    }
    const name = element.style?.getPropertyValue?.('--canvas-texture')?.trim();
    let texture;
    if (name) {
      const ink = element.style.getPropertyValue('--canvas-texture-ink').trim();
      const opacity = Number(element.style.getPropertyValue('--canvas-texture-opacity'));
      const active = !!image?.includes('vt-' + name + '-' + ink + '-' + opacity + '%22');
      texture = {name, ink, opacity, active};
    }
    const motion = motionOf(element);
    return {
      ...(texture ? {texture} : {}),
      ...(motion ? {motion} : {}),
      ...(tag === 'img' ? {image: {
        alt: attrOf(element, 'alt'), width: element.naturalWidth, height: element.naturalHeight,
        responsive: attrOf(element, 'srcset') !== null || tagOf(element.parentElement || {}) === 'picture',
      }} : {}),
      vsrc: vsrc || null,
      own_vsrc: Boolean(vsrcOwner),
      html: String(element.outerHTML || '').slice(0, MAX_HTML).replace(/(data:image\/(?:png|jpeg|webp);base64,)[\w+/=]+/gi, '$1…'),
      vgen: generated ? attrOf(generated, 'data-vgen') : null,
      selector: selectorFor(element, count),
      tag,
      classes,
      ...(role ? {role} : {}),
      ...(label ? {label} : {}),
      text,
      box: {x: Math.round(box.left + scroll.x), y: Math.round(box.top + scroll.y), w: Math.round(box.width), h: Math.round(box.height)},
      computed,
      ...relationOf(element),
      ...placementOf(element, count),
      anchor: anchorOf(element),
      same_vsrc_count: vsrc ? count(`[data-vsrc="${String(vsrc).replace(/["\\]/g, '\\$&')}"]`) : 0,
    };
  }

  // The saved motion of a piece: {enter, cascade, hover, loop, scroll} and the values of each one.
  function motionOf(element) {
    const names = (attrOf(element, 'data-canvas-motion') || '').split(/\s+/).filter(Boolean);
    const read = name => element.style?.getPropertyValue?.('--canvas-motion-' + name).trim();
    if (!names.length) return null;
    const motion = {params: {}};
    for (const family of ['enter', 'hover', 'loop', 'scroll']) {
      const name = read(family);
      if (!name || !names.includes(name)) continue;
      motion[family] = name;
      motion.params[family] = {};
      for (const key of ['duration', 'delay', 'intensity', 'stagger']) {
        const value = parseFloat(read(family + '-' + key));
        if (Number.isFinite(value)) motion.params[family][key] = value;
      }
    }
    if (motion.enter && names.includes('cascade')) motion.cascade = true;
    return motion;
  }

  const textOf = element => compact(element.innerText ?? element.textContent).slice(0, MAX_TEXT);
  // What the element itself declares as its identity: data-vid and id are strong (unique in a document), href and name tell
  // lookalike links and fields apart.
  function anchorOf(element) {
    const anchor = {};
    for (const [key, name] of [['vid', 'data-vid'], ['id', 'id'], ['href', 'href'], ['name', 'name']]) {
      const value = attrOf(element, name);
      if (value) anchor[key] = String(value).slice(0, 200);
    }
    return anchor;
  }
  const sameAnchor = (item, element) => Object.entries(item.anchor || {}).every(([key, value]) => key === 'vid' || key === 'id' || attrOf(element, key === 'vid' ? 'data-vid' : key) === value);
  // Where a palette piece lands by default. A block piece (card, list, scroll area…) never goes inside a bar, a button
  // group or a line of text: it goes after the outermost such host. A top bar goes first in the page.
  const INLINE_HOST = '[data-canvas-bar],header,nav,footer,[role=group],[role=toolbar],[role=tablist],p,label,button,a,li,' +
    'h1,h2,h3,h4,h5,h6,td,th,caption,figcaption,summary,legend';
  const PAGE_ROOT = 'body,main,[data-canvas-page]';
  function placeRef(element, count) {
    return element ? {selector: selectorFor(element, count), vsrc: attrOf(element, 'data-vsrc') || null, tag: tagOf(element)} : null;
  }
  function placementOf(element, count) {
    if (typeof element?.closest !== 'function' || typeof document === 'undefined') return {};
    let host = null;
    for (let at = element.closest(INLINE_HOST); at && !at.matches(PAGE_ROOT); at = at.parentElement?.closest(INLINE_HOST)) {
      if (at.hasAttribute('data-vsrc')) host = at;
    }
    const root = element.closest('[data-canvas-page]') || element.closest('main') || document.body;
    let start = root && [...root.children].find(child => child.hasAttribute('data-vsrc') && !child.hasAttribute('data-vgen'));
    if (start && root === document.body && start.matches('main,[data-canvas-page]')) {
      start = [...start.children].find(child => child.hasAttribute('data-vsrc') && !child.hasAttribute('data-vgen')) || start;
    }
    return {...(host ? {block_host: placeRef(host, count)} : {}), ...(start ? {page_start: placeRef(start, count)} : {})};
  }

  // Where an element sits among its siblings: its parent (tag and source position) and its index there.
  function relationOf(element) {
    const parent = element.parentElement;
    const text = sibling => (sibling ? textOf(sibling).slice(0, 80) : null);
    return {parent: parent ? `${tagOf(parent)}|${attrOf(parent, 'data-vsrc') || ''}` : '', index: parent ? [...parent.children].indexOf(element) : 0,
      near: [text(element.previousElementSibling), text(element.nextElementSibling)]};
  }

  // The element a recorded description stands for, in this document or in another revision of it, or null when it is
  // no longer the same element: the tag and visible text must still match, and when several elements look alike the
  // source position and then the place among the siblings must single one out. A source position alone is never an
  // identity across revisions (editing the source reassigns positions). When no element carries the old text, an
  // element at the very same position and place is taken as the same element edited in place. Otherwise null: the
  // selection is reported as expired, never handed to a neighbour. `all(selector)` lists matching elements.
  function reconcile(item, all) {
    if (!item || typeof item !== 'object' || !item.tag) return null;
    // A data-vid or an id is the element's own name: the element that still has it is the same element, whatever its text or
    // position became; when nothing has it any more, the element is gone.
    const named = item.anchor && (item.anchor.vid ? ['data-vid', item.anchor.vid] : item.anchor.id ? ['id', item.anchor.id] : null);
    if (named) {
      let byName;
      try { byName = all(`[${named[0]}="${String(named[1]).replace(/["\\]/g, '\\$&')}"]`).filter(element => tagOf(element) === item.tag); } catch (_) { return null; }
      return byName.length === 1 ? byName[0] : null;
    }
    let alike;
    try { alike = all(String(item.tag)).filter(element => tagOf(element) === item.tag && textOf(element) === item.text && sameAnchor(item, element)); } catch (_) { return null; }
    let pick = alike;
    if (pick.length > 1 && item.vsrc) pick = pick.filter(element => attrOf(element, 'data-vsrc') === item.vsrc);
    if (pick.length > 1) pick = pick.filter(element => { const at = relationOf(element); return at.parent === item.parent && at.index === item.index; });
    if (pick.length === 1) return pick[0];
    if (alike.length > 0) return null; // several look alike and nothing singles one out
    if (item.own_vsrc && item.vsrc) {
      let here;
      try { here = all(`[data-vsrc="${String(item.vsrc).replace(/["\\]/g, '\\$&')}"]`).filter(element => tagOf(element) === item.tag && sameAnchor(item, element)); } catch (_) { return null; }
      // An edit keeps the place; text that used to belong to a neighbour means the content moved, not that this was edited.
      if (here.length === 1) { const at = relationOf(here[0]); if (at.parent === item.parent && at.index === item.index && !(item.near || []).includes(textOf(here[0]).slice(0, 80))) return here[0]; }
    }
    return null;
  }

  // Attributes that tell two look-alike elements apart (a link's address, an id): recorded with a comment and checked again.
  const IDENTITY_ATTRS = ['id', 'href', 'data-vid', 'name', 'src', 'for'];
  const MAX_PINS = 300; // the same limit per page as the server keeps (preview_comments.MAX_PER_PAGE)
  // A long attribute (an address of hundreds of characters) is kept as its start plus a hash of the whole, so two values that
  // differ only late are told apart and the stored value stays short. Recording and comparing both go through here.
  function compactAttr(value) {
    const text = String(value);
    if (text.length <= 200) return text;
    let hash = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) { hash ^= text.charCodeAt(i); hash = Math.imul(hash, 0x01000193) >>> 0; }
    return `${text.slice(0, 160)}#${text.length}:${hash.toString(16)}`;
  }
  function identityAttrs(element) {
    const found = {};
    for (const name of IDENTITY_ATTRS) { const value = attrOf(element, name); if (value) found[name] = compactAttr(value); }
    return found;
  }
  // A stable name follows edits within its source file. For unnamed elements, use the text when it still matches.
  // Verified text edits can map a unique source position and its parent across revisions.
  // The caller only sends pins for the current page. `all(selector)` lists matching elements.
  function locatePin(pin, all, pageRevision, textEdits = []) {
    const lost = {state: 'lost', element: null};
    const attrs = pin.attrs && typeof pin.attrs === 'object' ? pin.attrs : {};
    const attrsOk = element => IDENTITY_ATTRS.every(name => !attrs[name] || compactAttr(attrOf(element, name)) === attrs[name]);
    const quote = value => String(value).replace(/["\\]/g, '\\$&');
    const source = pin.vsrc && `[data-vsrc="${quote(pin.vsrc)}"]`;
    try {
      if (pin.revision && pin.revision === pageRevision && pin.own_vsrc && source) {
        const here = all(source).filter(element => tagOf(element) === pin.tag && attrsOk(element));
        if (here.length === 1) return {state: 'ok', element: here[0]};
      }
      if (!pin.text && !Object.keys(attrs).length) return lost;
      const sameTag = all(String(pin.tag)).filter(element => tagOf(element) === pin.tag && attrsOk(element));
      if (attrs.id || attrs['data-vid']) {
        const sourceFile = position => /^(.*):\d+:\d+$/.exec(position || '')?.[1];
        const file = sourceFile(pin.vsrc);
        const named = file ? sameTag.filter(element => {
          const generated = element.closest?.('[data-vgen]');
          const position = attrOf(element, 'data-vsrc') || (generated && attrOf(generated, 'data-vsrc'));
          return sourceFile(position) === file;
        }) : sameTag;
        return named.length === 1 ? {state: 'ok', element: named[0]} : lost;
      }
      if (pin.revision && pageRevision && pin.own_vsrc && source && pin.selector === source && /\|.+:\d+:\d+$/.test(pin.parent || '')) {
        const proof = textEdits.find(edit => Array.isArray(edit) && edit[0] === pin.revision &&
            edit[1] === pin.vsrc && edit[2] === pin.tag);
        if (proof) {
          if (proof[4] && proof[4] !== pin.parent) return lost;
          const here = all(`[data-vsrc="${quote(proof[3] || pin.vsrc)}"]`);
          if (here.length !== 1 || !sameTag.includes(here[0])) return lost;
          const element = here[0];
          const at = relationOf(element);
          if (at.parent !== (proof[5] || pin.parent) || at.index !== pin.index ||
              IDENTITY_ATTRS.some(name => !attrs[name] && attrOf(element, name))) return lost;
          return {state: 'ok', element};
        }
      }
      let pick = sameTag.filter(element => textOf(element) === (pin.text || ''));
      if (pick.length > 1 && pin.revision === pageRevision && pin.own_vsrc && pin.vsrc) pick = pick.filter(element => attrOf(element, 'data-vsrc') === pin.vsrc);
      if (pick.length > 1 && typeof pin.parent === 'string') pick = pick.filter(element => { const at = relationOf(element); return at.parent === pin.parent && at.index === pin.index; });
      return pick.length === 1 ? {state: 'ok', element: pick[0]} : lost;
    } catch (_) { return lost; }
  }

  // Who may talk to the inspector: only the frame's parent window, from the origin fixed at the start (the browser's
  // ancestor origin, or else the origin of the first hello). Returns the origin to keep, or null to ignore the message.
  function gate(known, event, parentWindow) {
    const data = event && event.data;
    if (!event || event.source !== parentWindow || !data || data.hoardDock !== 1 || typeof data.type !== 'string' || !data.type.startsWith('inspect/')) return null;
    if (known === null) return data.type === 'inspect/hello' ? event.origin : null;
    return event.origin === known ? known : null;
  }

  // The booking home is a static public page. Its localized copy and catalogue values are populated by booking.js.
  function bookingTextKind(element) {
    const doc = element.ownerDocument;
    if (!doc.querySelector('script#catalogue-data[type="application/json"]')
      || !doc.querySelector('form#reservation[action="/api/forms"]')) return null;
    if (element.closest('[data-label], #results, #confirmation')) return 'copy';
    if (element.closest('#catalogue, #description')) return 'data';
    return 'page';
  }

  function formatHandleValue(pixels) { return Math.round(pixels) + ' px'; }

  const core = {selectorFor, describeElement, reconcile, relationOf, anchorOf, textOf, locatePin, identityAttrs, compactAttr, gate, escapeCss, compact, formatHandleValue, formatOutlineLabel, outlineLabelPosition, bookingTextKind, COMPUTED, MAX_TEXT, MAX_SELECTION};
  if (globalThis.__VITRUVIUS_INSPECTOR_TEST__) { globalThis.VitruviusInspectorCore = core; return; }
  if (window.__vitruviusInspector) return;
  if (window === window.parent) return; // only meaningful inside the workbench frame

  // ---- browser side ------------------------------------------------------------------------------------------
  const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const env = {
    count: selector => { try { return document.querySelectorAll(selector).length; } catch (_) { return 0; } },
    rect: element => element.getBoundingClientRect(),
    style: element => getComputedStyle(element),
    scroll: {get x() { return window.scrollX; }, get y() { return window.scrollY; }},
  };
  let hostOrigin = null; // the origin of the page that frames this one: fixed by the browser, or by the first hello
  let hostLanguage;
  let hostTheme;
  let canvasHost = false;
  let hostViewport;
  // The canvas scales this whole frame. `ui(n)` is a length that measures n pixels on the person's screen, in page pixels.
  let zoom = 1;
  let zoomSheet;
  const ui = pixels => pixels / zoom;
  // The phone view beside the canvas: it outlines the main preview's selection and hands its picks to the host.
  let mirror = null; // {pick: boolean}
  let syncScroll = false;
  let mode = false;
  let commenting = false;
  let pins = []; // comments pinned on this page: {id, n, status, selector, vsrc, own_vsrc, tag, text, revision}
  let draft = null; // the element a new comment is being written on
  let flash = ''; let flashTimer = 0; let anchorKey = '';
  let selected = []; // elements, in the order they were chosen
  let hovered = null;
  let focusIndex = -1;
  const picked = new Map(); // element -> what it was when chosen (tag, text, position, place), so another revision can be matched
  const clips = new WeakMap(); // element -> data URL of its clip, or false when none could be made
  let expired = []; // chosen elements that are no longer the same element on the revision now served
  let lastRevision, updatedTs = null;
  let cursorSheet;
  let builder; let site;
  let layer; let root; let edits; let frame = 0; let watcher = 0;

  const post = (type, fields = {}) => { if (hostOrigin !== null) window.parent.postMessage({hoardDock: 1, type, ...fields}, hostOrigin); };
  const pageId = () => location.pathname + location.search;
  const sessionId = () => { const meta = document.querySelector('meta[name="vitruvius-preview-session"]'); return (meta && meta.content) || null; };
  const revision = () => { const meta = document.querySelector('meta[name="vitruvius-preview-revision"]'); return (meta && meta.content) || null; };
  function verifiedTextEdits(current) {
    const proof = document.querySelector('meta[name="vitruvius-preview-revision"]')?.getAttribute('data-vtext-edits');
    if (proof) {
      try {
        const {revision: served, edits} = JSON.parse(proof);
        if (served === current && Array.isArray(edits)) return edits;
      } catch (_) { /* An invalid proof cannot reattach a pin. */ }
    }
    return [];
  }
  // How a piece is painted, as one short value: equal before and after an edit means that the edit does not show.
  const LOOK = ['color', 'backgroundColor', 'backgroundImage', 'backgroundSize', 'borderWidth', 'borderStyle', 'borderColor', 'borderRadius',
    'boxShadow', 'filter', 'backdropFilter', 'opacity', 'textShadow', 'fontFamily', 'fontSize', 'fontWeight', 'fontStyle',
    'letterSpacing', 'lineHeight', 'textTransform', 'textDecoration'];
  function lookOf(element) {
    const styles = getComputedStyle(element);
    let hash = 0;
    for (const char of LOOK.map(key => styles[key]).join('|')) hash = Math.imul(hash, 31) + char.codePointAt(0) | 0;
    const moving = element.getAnimations?.().some(animation => animation.transitionProperty && animation.playState === 'running');
    return {look: (hash >>> 0).toString(36), ...(moving ? {moving: true} : {})};
  }
  const surfaceTransition = name => name === 'backdrop-filter' || name === 'box-shadow' || name?.startsWith('border');
  const projectColorRoles = [
    '--vt-primary', '--vt-on-primary', '--vt-bg', '--vt-panel', '--vt-fg', '--vt-muted', '--vt-line', '--vt-soft',
    '--accent', '--primary', '--surface', '--panel', '--ink', '--text', '--muted', '--line', '--border',
  ];
  function colorTokens(element) {
    const styles = getComputedStyle(element);
    const names = new Set([...projectColorRoles, ...Array.from(styles).filter(name => name.startsWith('--')).sort()]);
    const tokens = {};
    let count = 0;
    for (const name of names) {
      if (!/^--[\w-]{1,62}$/.test(name)) continue;
      const value = styles.getPropertyValue(name).trim();
      if (!value || value.length > 240 || !CSS.supports('color', value) ||
          /^(?:inherit|initial|unset|revert(?:-layer)?|currentcolor)$/i.test(value)) continue;
      tokens[name] = value;
      if (++count === 12) break;
    }
    return tokens;
  }
  const describe = element => {
    const item = {...describeElement(element, env), revision: revision()};
    if (canvasHost && mode) {
      item.adapt = (element.getAttribute('data-canvas-adapt') || '').split(/\s+/).filter(Boolean).slice(0, 20);
      item.color_tokens = colorTokens(element);
      item.material = element.style?.getPropertyValue('--canvas-material').trim() || null;
      if (item.material === 'glass') {
        item.material_variant = element.style.getPropertyValue('--canvas-material-variant').trim() || 'frosted';
        item.material_params = {};
        for (const name of ['blur', 'opacity', 'refraction', 'glare']) {
          const value = parseFloat(element.style.getPropertyValue('--cm-' + name));
          if (Number.isFinite(value)) item.material_params[name] = value;
        }
      }
      if (element.hasAttribute?.('data-canvas-light')) item.light = true;
      if (item.material && element.getAnimations?.().some(animation =>
        animation.playState === 'running' && surfaceTransition(animation.transitionProperty))) item.material_transitioning = true;
      item.color_bindings = {};
      for (const property of ['background', 'border-color', 'color']) {
        const value = element.style?.getPropertyValue(property) ||
          (property === 'background' && element.style?.getPropertyValue('background-color'));
        const match = /^var\(\s*(--[\w-]+)\s*\)$/.exec(value || '');
        if (match) item.color_bindings[property] = match[1];
      }
    }
    if (canvasHost && mode && window.installCanvasSite) Object.assign(item, window.installCanvasSite.describe(element, node => placeRef(node, env.count)));
    if (!picked.has(element)) picked.set(element, item);
    const clip = clips.get(element);
    if (clip) item.clip = clip;
    else if (clip === undefined) wantClip(element);
    return item;
  };
  // Live cards first, then the expired ones: they stay in the list, flagged, until the person removes them.
  const active = () => mode || commenting;
  const picking = () => active() || Boolean(mirror?.pick);
  const exposesSelection = () => !canvasHost || active();
  const sourcePath = () => document.querySelector('[data-vsrc^="pages/"]')?.getAttribute('data-vsrc')
    ?.match(/^(pages\/.+\.html):\d+:\d+$/)?.[1] || null;
  function snapshot() {
    const selection = selected.map(describe);
    if (canvasHost && mode && selected.length && builder?.brushLocks) {
      const locks = builder.brushLocks(selected);
      selection.forEach((item, i) => { item.style_locks = locks[i]; });
    }
    return {mode, comment_mode: commenting, page: pageId(), revision: revision(),
      source_path: sourcePath(), selection_visible: exposesSelection(), selection: [...selection, ...expired]};
  }
  // A clip of the element (an SVG foreignObject drawn to a canvas), made once, off the report path; the list is reported again when it is ready.
  let clipTimer = 0;
  function wantClip(element) {
    clips.set(element, false);
    captureClip(element).then(clip => { if (clip) { clips.set(element, clip); if (!clipTimer) clipTimer = setTimeout(() => { clipTimer = 0; if (selected.includes(element)) report(); }, 60); } }, () => {});
  }
  const CLIP_STYLES = ['display', 'position', 'box-sizing', 'width', 'height', 'margin', 'padding', 'border', 'border-radius', 'color', 'background-color', 'background-image', 'font-family', 'font-size', 'font-weight',
    'font-style', 'line-height', 'letter-spacing', 'text-align', 'text-decoration', 'text-transform', 'white-space', 'flex', 'flex-direction', 'justify-content', 'align-items', 'gap', 'grid-template-columns',
    'overflow', 'opacity', 'list-style', 'vertical-align', 'border-collapse', 'min-width', 'max-width', 'object-fit'];
  // Pixels of an element the page has already loaded (an <img>, a <canvas>), or null when the browser will not give them
  // (a cross-origin image taints the canvas). A clip is an SVG image and cannot load anything itself, so every picture
  // in it travels inline, or is left out and named in the card.
  function pixelsOf(source, width, height) {
    try {
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.min(800, Math.round(width))); canvas.height = Math.max(1, Math.min(800, Math.round(height)));
      canvas.getContext('2d').drawImage(source, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL('image/png');
    } catch (_) { return null; }
  }
  function loadImage(url) {
    return new Promise(resolve => { const image = new Image(); image.onload = () => resolve(image); image.onerror = () => resolve(null); image.src = url; });
  }
  async function captureClip(element) {
    const r = element.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) return null;
    const scale = Math.min(1, 480 / r.width, 360 / r.height);
    const w = Math.max(1, Math.round(r.width * scale)); const h = Math.max(1, Math.round(r.height * scale));
    const clone = element.cloneNode(true);
    const originals = [element, ...element.querySelectorAll('*')].slice(0, 80);
    const copies = [clone, ...clone.querySelectorAll('*')];
    const omitted = [];
    let root = clone; // the element being clipped: it may itself be the picture, which is then swapped like any other
    const swap = (target, replacement) => { if (target === root) root = replacement; else target.replaceWith(replacement); };
    const leaveOut = (original, target, why) => {
      omitted.push(`${tagOf(original)} ${(original.currentSrc || original.getAttribute('src') || '').slice(0, 80)}: ${why}`.trim());
      const box = original.getBoundingClientRect();
      const hole = document.createElement('span');
      hole.setAttribute('style', `display:inline-block;width:${Math.round(box.width)}px;height:${Math.round(box.height)}px`);
      swap(target, hole);
    };
    for (let index = 0; index < originals.length; index++) {
      const original = originals[index]; const target = copies[index];
      if (!target || !target.setAttribute) continue;
      const computed = getComputedStyle(original);
      let style = CLIP_STYLES.map(name => `${name}:${computed.getPropertyValue(name)}`).join(';') + ';margin:0';
      target.removeAttribute('data-vsrc'); target.removeAttribute('data-vgen');
      const kind = tagOf(original);
      if (kind === 'img' || kind === 'canvas') {
        const box = original.getBoundingClientRect();
        const loaded = kind === 'canvas' || (original.complete && original.naturalWidth > 0);
        const data = loaded ? pixelsOf(original, kind === 'canvas' ? original.width : original.naturalWidth || box.width, kind === 'canvas' ? original.height : original.naturalHeight || box.height) : null;
        if (data) {
          const picture = document.createElement('img');
          picture.setAttribute('src', data); picture.setAttribute('alt', original.getAttribute('alt') || '');
          picture.setAttribute('style', style + `;width:${Math.round(box.width)}px;height:${Math.round(box.height)}px`);
          swap(target, picture);
          continue;
        }
        leaveOut(original, target, loaded ? 'not readable (another origin)' : 'not loaded');
        continue;
      }
      const background = computed.getPropertyValue('background-image');
      if (background && background !== 'none' && background.includes('url(')) {
        const url = (background.match(/url\(["']?([^"')]+)["']?\)/) || [])[1];
        const picture = url ? await loadImage(url) : null;
        const data = picture ? pixelsOf(picture, picture.naturalWidth || 1, picture.naturalHeight || 1) : null;
        if (data) style = style.replace(/background-image:[^;]*/, `background-image:url("${data}")`);
        else { style = style.replace(/background-image:[^;]*/, 'background-image:none'); omitted.push(`${kind} background ${String(url || '').slice(0, 80)}: not readable`); }
      }
      target.setAttribute('style', style);
    }
    copies.slice(80).forEach(extra => extra.remove());
    const markup = new XMLSerializer().serializeToString(root);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${Math.ceil(r.width)} ${Math.ceil(r.height)}"><foreignObject x="0" y="0" width="${Math.ceil(r.width)}" height="${Math.ceil(r.height)}">${markup}</foreignObject></svg>`;
    const image = new Image();
    await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = reject; image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); });
    const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h;
    const context = canvas.getContext('2d'); context.fillStyle = '#fff'; context.fillRect(0, 0, w, h); context.drawImage(image, 0, 0, w, h);
    let data = canvas.toDataURL('image/png');
    if (data.length > 150000) data = canvas.toDataURL('image/jpeg', 0.6);
    return data.length <= 150000 ? {mime: data.slice(5, data.indexOf(';')), w, h, bytes: Math.round(data.length * 0.75), omitted: omitted.slice(0, 8), data_url: data} : null;
  }
  // The App Dock context of the page (when the bridge is present) names the selection, so the agent's turn carries it.
  function publishContext(items) {
    const app = window.HoardApp;
    if (!app || typeof app.setContext !== 'function') return;
    if (!exposesSelection()) items = [];
    const summary = items.length ? 'Selected on the preview: ' + items.map((item, index) => (item.expired ? '(expired) ' : '') + `${index + 1}. ${item.tag}${item.classes[0] ? '.' + item.classes[0] : ''} "${item.text.slice(0, 40)}"${item.vsrc ? ' (' + item.vsrc + ')' : ''}`).join('; ') : '';
    // The whole card travels in `view` (the clip as its description only: its pixels stay in the preview's report).
    const cards = items.map(({clip, ...card}) => ({...card, ...(clip ? {clip: {mime: clip.mime, w: clip.w, h: clip.h, bytes: clip.bytes, omitted: clip.omitted || []}} : {})}));
    try { app.setContext(() => ({summary: summary.slice(0, 400), ...(items[0] ? {focus: items[0].selector} : {}), view: {kind: 'preview-selection', revision: revision(), selection: cards}})); } catch (_) { /* the bridge must not break selection */ }
  }
  function report(modeRequest) {
    paintEdits();
    const message = snapshot();
    lastRevision = message.revision;
    updatedTs = message.selection.length ? Date.now() / 1000 : null;
    publishContext(message.selection);
    post('dock/select', Number.isSafeInteger(modeRequest) ? {...message, mode_request: modeRequest} : message);
    scheduleElements();
  }
  const isOwn = element => !element || element === layer || (element.closest && element.closest('[data-vitruvius-inspector-layer]'));
  const candidates = () => [...document.body.querySelectorAll('*')].filter(element => !isOwn(element)
    && !['script', 'style', 'link', 'meta', 'head', 'noscript', 'template'].includes(tagOf(element))
    && element.getClientRects().length && getComputedStyle(element).visibility !== 'hidden');

  function ensureLayer() {
    if (layer) return;
    layer = document.createElement('vitruvius-inspector-layer');
    layer.setAttribute('data-vitruvius-inspector-layer', '');
    layer.setAttribute('style', LAYER_STYLE);
    root = layer.attachShadow({mode: 'open'});
    root.innerHTML = `<style>
      :host{--inspection-ink:#1a2740;--inspection-blue:#3559b7;--inspection-amber:#8a5315;--inspection-paper:#fff}
      .box{position:absolute;box-sizing:border-box;pointer-events:none;background:transparent;
        border:1px solid var(--edge);box-shadow:inset 0 0 0 1px #fff}
      .hover{--edge:#526580}
      .picked{--edge:var(--inspection-blue)}
      .draft{--edge:var(--inspection-amber);border-style:dashed}
      .tag{position:absolute;left:0;top:0;width:max-content;box-sizing:border-box;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;
        color:var(--inspection-ink);background:var(--inspection-paper);border:1px solid var(--edge);border-radius:4px;
        font:600 12px/16px system-ui,sans-serif;padding:1px 5px;pointer-events:none}
      .tag.draft{border-style:solid}
      .pin{position:absolute;pointer-events:auto;cursor:pointer;min-width:22px;height:22px;padding:0 4px;box-sizing:border-box;
        border:1px solid var(--pin);border-radius:5px;background:var(--inspection-paper);color:var(--pin);
        font:700 12px/19px system-ui,sans-serif;box-shadow:0 1px 3px #131b2b40}
      .pin.s-pending{--pin:var(--inspection-amber)}
      .pin.s-seen{--pin:var(--inspection-blue);box-shadow:inset 0 0 0 1px var(--pin),0 1px 3px #131b2b40}
      .pin.s-answered{--pin:#69469a}
      .pin.s-resolved{--pin:#266249}
      .pin.s-dismissed{--pin:#545e70}
      .pin.flash,.pin:focus-visible{outline:2px solid var(--pin);outline-offset:2px}
    </style><div id="stage" aria-hidden="true"></div><div id="pins"></div>`;
    document.documentElement.appendChild(layer);
    paintZoom();
    edits = installCanvasEdits(root, post, schedule);
    edits?.setLanguage(hostLanguage);
    edits?.setTheme(hostTheme);
    // Project CSS must not hide or move the layer: inline !important wins over any stylesheet rule, and the layer is
    // put back (or its style restored) if the page removes or rewrites it.
    new MutationObserver(() => { if (layer.getAttribute('style') !== LAYER_STYLE) layer.setAttribute('style', LAYER_STYLE); }).observe(layer, {attributes: true, attributeFilter: ['style', 'class', 'hidden']});
  }
  const LAYER_STYLE = ['all:initial', 'display:block', 'position:fixed', 'inset:0', 'width:auto', 'height:auto', 'margin:0', 'padding:0', 'border:0', 'transform:none', 'opacity:1', 'visibility:visible',
    'overflow:visible', 'pointer-events:none', 'z-index:2147483647', 'contain:layout style'].map(rule => rule + '!important').join(';');
  // Controls, labels and lines keep their size on screen at any zoom. Their positions stay in page pixels.
  const ZOOM_RULES = `.tag,.pin,.canvas-tip,.canvas-panel,.piece-tools,.piece-drop-label{transform:scale(var(--k));transform-origin:0 0}
    .canvas-handle{transform:translate(-50%,-50%) scale(var(--k))}
    .canvas-tip{max-width:calc(100vw / var(--k) - 16px)} .canvas-panel{max-width:min(310px,calc(100vw / var(--k) - 16px))}
    .box,.piece-drop-container,.piece-drop{border-width:calc(var(--line) * var(--k))!important}
    .box{--line:1px;box-shadow:inset 0 0 0 calc(1px * var(--k)) #fff} .piece-drop-container,.piece-drop{--line:2px}
    .canvas-guide[data-axis=x]{border-left-width:calc(1px * var(--k))} .canvas-guide[data-axis=y]{border-top-width:calc(1px * var(--k))}
    .piece-guide.x{width:calc(1px * var(--k))} .piece-guide.y{height:calc(1px * var(--k))}`;
  function setZoom(value) {
    if (!Number.isFinite(value) || value <= 0 || value === zoom) return;
    zoom = value;
    paintZoom();
    schedule();
  }
  function paintZoom() {
    if (!root) return;
    try {
      zoomSheet ??= new CSSStyleSheet();
      zoomSheet.replaceSync(zoom === 1 ? '' : `:host{--k:${1 / zoom}} ${ZOOM_RULES}`);
      if (!root.adoptedStyleSheets.includes(zoomSheet)) root.adoptedStyleSheets = [...root.adoptedStyleSheets, zoomSheet];
    } catch (_) { /* without adopted stylesheets the controls scale with the page */ }
  }
  // Where the person sees the page: a canvas zoomed in shows part of its width.
  const visibleX = () => [hostViewport?.left ?? 0, hostViewport?.right ?? innerWidth];
  // The crosshair is an adopted stylesheet: the page's own inline styles are never touched.
  function setCursor(on) {
    try {
      if (!cursorSheet) { cursorSheet = new CSSStyleSheet(); cursorSheet.replaceSync('html,html *{cursor:crosshair!important}'); }
      const others = document.adoptedStyleSheets.filter(sheet => sheet !== cursorSheet);
      document.adoptedStyleSheets = on ? [...others, cursorSheet] : others;
    } catch (_) { /* a browser without adopted stylesheets keeps its normal cursor */ }
  }

  function installCanvasEdits(root, post, redraw) {
    const meta = document.querySelector('meta[name="vitruvius-preview-revision"]');
    if (!meta) return null;
    const style = document.createElement('style');
    style.textContent = [
      '[data-canvas-edits]{--canvas-surface:#1e2121;--canvas-surface-2:#282b2c;--canvas-ink:#e1eaec;',
      '--canvas-line:#3a3d3e;--canvas-accent:#d5b575;--canvas-field:#121414;',
      '--canvas-font:"Segoe UI",system-ui,sans-serif}',
      '.canvas-control{pointer-events:auto;box-sizing:border-box;font:600 13px/1.35 var(--canvas-font)}',
      '.canvas-handle{position:absolute;z-index:1;width:22px;height:22px;padding:0;display:grid;place-items:center;',
      'border:0;background:none;color:var(--inspection-blue);transform:translate(-50%,-50%);touch-action:none}',
      '.canvas-handle::before{content:"";width:6px;height:6px;border:1px solid currentColor;background:var(--inspection-paper);',
      'border-radius:1px;box-shadow:0 0 0 1px #fff;box-sizing:content-box}',
      '.canvas-handle[data-kind=padding]::before{border-radius:50%;width:5px;height:5px}',
      '.canvas-handle[data-kind=margin]::before{transform:rotate(45deg);width:5px;height:5px}',
      '.canvas-handle:focus-visible,.canvas-action:focus-visible,.canvas-text:focus-visible{outline:2px solid var(--canvas-accent);outline-offset:2px}',
      '.canvas-handle:hover::before,.canvas-handle:focus-visible::before{background:currentColor}',
      '.canvas-tip,.canvas-panel,.canvas-text{position:absolute;z-index:2;border:1px solid var(--canvas-line);',
      'border-radius:7px;background:var(--canvas-surface);color:var(--canvas-ink);box-shadow:0 3px 12px #0005}',
      '.canvas-tip{padding:4px 8px;font:600 12px/1.3 var(--canvas-font);pointer-events:none;max-width:calc(100vw - 16px)}',
      '.canvas-panel{width:max-content;max-width:min(310px,calc(100vw - 16px));padding:10px;',
      'display:flex;gap:8px;align-items:center;flex-wrap:wrap}',
      '.canvas-panel[hidden],.canvas-tip[hidden],.canvas-handle[hidden],.canvas-text[hidden]{display:none}',
      '.canvas-panel-message{width:100%;overflow-wrap:anywhere}',
      '.canvas-guide{position:absolute;box-sizing:border-box;pointer-events:none;color:#20458f}',
      '.canvas-guide[data-axis=x]{border-left:1px dashed currentColor} .canvas-guide[data-axis=y]{border-top:1px dashed currentColor}',
      '.canvas-action{min-height:32px;padding:4px 9px;border:1px solid var(--canvas-line);border-radius:6px;',
      'color:var(--canvas-ink);background:var(--canvas-surface-2);font:inherit;cursor:pointer}',
      '.canvas-action:hover,.canvas-action[data-apply]{border-color:var(--canvas-accent)}',
      '.canvas-action[data-apply]{background:var(--canvas-accent);color:var(--canvas-field)}',
      '.canvas-text{padding:4px 6px;resize:none;overflow:hidden;min-height:30px;background:var(--canvas-field)}',
    ].join('');
    root.append(style);

    const names = {
      en: {
        width: 'Width', height: 'Height', margin: 'Margin', padding: 'Padding',
        top: 'top', right: 'right', bottom: 'bottom', left: 'left',
        text: 'Edit text', apply: 'Apply', cancel: 'Cancel', saving: 'Saving…',
        fields: { name: 'Project name', description: 'Project description' },
        sharedField: 'This value is shared across the application.',
        nameRequired: 'Enter a project name.',
        saved: 'Revision saved', unchanged: 'No change', missing: 'Select the element in the current preview.',
        timeout: 'The edit could not be confirmed. Check the current revision.',
        count: count => count === 1 ? 'Affects 1 element' : 'Affects ' + count + ' elements',
        pageCount: count => (count === 1 ? 'Affects 1 element' : 'Affects ' + count + ' elements') + ' on this page.',
        shared: 'This stylesheet is shared. The change can also affect other pages.',
        bookingText: {
          page: 'Read-only home page text. Edit public/index.html in Applications.',
          copy: 'Text generated for this language. Edit public/assets/booking.js in Applications.',
          data: 'Text from booking data. Edit the catalogue data in public/index.html in Applications.',
        },
      },
      es: {
        width: 'Ancho', height: 'Alto', margin: 'Margen', padding: 'Relleno',
        top: 'superior', right: 'derecho', bottom: 'inferior', left: 'izquierdo',
        text: 'Editar texto', apply: 'Aplicar', cancel: 'Cancelar', saving: 'Guardando…',
        fields: { name: 'Nombre del proyecto', description: 'Descripción del proyecto' },
        sharedField: 'Este valor se usa en toda la aplicación.',
        nameRequired: 'Escribe un nombre para el proyecto.',
        saved: 'Versión guardada', unchanged: 'Sin cambios', missing: 'Selecciona el elemento en la vista previa actual.',
        timeout: 'No se ha podido confirmar la edición. Comprueba la revisión actual.',
        count: count => count === 1 ? 'Afecta a 1 elemento' : 'Afecta a ' + count + ' elementos',
        pageCount: count => (count === 1 ? 'Afecta a 1 elemento' : 'Afecta a ' + count + ' elementos') + ' en esta página.',
        shared: 'La hoja de estilos es compartida. El cambio puede afectar también a otras páginas.',
        bookingText: {
          page: 'Texto de portada, de solo lectura. Edita public/index.html en Aplicaciones.',
          copy: 'Texto generado según el idioma. Edita public/assets/booking.js en Aplicaciones.',
          data: 'Texto de los datos de Reservas. Edita los datos del catálogo en public/index.html en Aplicaciones.',
        },
      },
    };
    let lang = document.documentElement.lang.startsWith('es') ? 'es' : 'en';
    const copy = () => names[lang];
    const stage = document.createElement('div');
    stage.dataset.canvasEdits = '';
    root.append(stage);
    const button = (className) => {
      const node = document.createElement('button');
      node.type = 'button';
      node.className = 'canvas-control ' + className;
      return node;
    };
    const directions = { top: [0, 1], right: [1, 0], bottom: [0, 1], left: [1, 0] };
    const properties = ['width', 'height', ...['margin', 'padding'].flatMap(kind =>
      Object.keys(directions).map(side => kind + '-' + side))];
    const handles = properties.map(property => {
      const [kind, side] = property.split('-');
      const node = button('canvas-handle');
      node.hidden = true;
      node.dataset.property = property;
      node.dataset.kind = kind;
      node.style.cursor = kind === 'width' || side === 'left' || side === 'right' ? 'ew-resize' : 'ns-resize';
      stage.append(node);
      return node;
    });
    const tip = document.createElement('div');
    tip.className = 'canvas-tip';
    tip.role = 'status';
    tip.hidden = true;
    const panel = document.createElement('div');
    panel.className = 'canvas-control canvas-panel';
    panel.setAttribute('role', 'group');
    panel.hidden = true;
    const message = document.createElement('div');
    message.className = 'canvas-panel-message';
    message.role = 'status';
    const scope = document.createElement('div');
    const shared = document.createElement('div');
    message.append(scope, shared);
    const applyButton = button('canvas-action');
    applyButton.dataset.apply = '';
    const cancelButton = button('canvas-action');
    panel.append(message, applyButton, cancelButton);
    const input = document.createElement('textarea');
    input.rows = 1;
    input.wrap = 'off';
    input.className = 'canvas-control canvas-text';
    input.hidden = true;
    const guide = document.createElement('div');
    guide.className = 'canvas-guide';
    guide.hidden = true;
    guide.setAttribute('aria-hidden', 'true');
    stage.append(guide, tip, panel, input);

    let selected = null;
    let scale = [];
    let scaleKey = '';
    let gesture = null;
    let editor = null;
    let confirmation = null;
    let saving = false;
    let waitingFor = null;
    let tipTimer = 0;
    const pending = new Map();
    const labels = property => property.split('-').map(word => copy()[word]).join(' ');
    const trim = value => value.replace(/^[\t\n\f\r ]+|[\t\n\f\r ]+$/g, '');
    const textNodes = element => [...element.childNodes].filter(node => node.nodeType === Node.TEXT_NODE && trim(node.data));
    const source = element => element && !element.closest('[data-vgen]') && element.getAttribute('data-vsrc');
    const position = (node, x, y) => {
      node.style.left = Math.round(x * zoom) / zoom + 'px';
      node.style.top = Math.round(y * zoom) / zoom + 'px';
    };
    const bounded = (value, extent, padding) => Math.max(padding, Math.min(value, extent - padding));

    function anchor(node, rect) {
      const width = ui(node.offsetWidth);
      const height = ui(node.offsetHeight);
      const [from, to] = visibleX();
      const x = Math.max(from + ui(8), Math.min(rect.left, to - width - ui(8)));
      const top = canvasHost && hostViewport ? Math.max(0, hostViewport.top) : 0;
      const bottom = canvasHost && hostViewport ? Math.min(innerHeight, hostViewport.bottom) : innerHeight;
      const preferred = rect.bottom + height + ui(8) <= bottom ? rect.bottom + ui(4) : rect.top - height - ui(4);
      const y = Math.max(top + ui(6), Math.min(preferred, bottom - height - ui(6)));
      position(node, x, y);
    }

    function announce(text, rect = selected?.getBoundingClientRect(), sticky = false) {
      clearTimeout(tipTimer);
      tip.hidden = !text;
      tip.textContent = text || '';
      if (text) {
        anchor(tip, rect || { left: 8, top: 8, bottom: 8 });
        if (!sticky) tipTimer = setTimeout(() => { tip.hidden = true; }, 3300);
      }
    }

    const rootFont = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;

    function argumentsFor(element, change) {
      return {
        vsrc: source(element), tag: tagOf(element), expected_revision: meta.content, change,
        target_presentation: presentationOf(element),
        path: location.pathname + location.search,
        root_font_px: rootFont(),
      };
    }

    function exchange(type, args) {
      const request = crypto.randomUUID();
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          pending.delete(request);
          reject(new Error(copy().timeout));
        }, 7000);
        pending.set(request, data => {
          clearTimeout(timer);
          if (data.error) reject(new Error(data.error));
          else resolve(data.result);
        });
        post(type, { request, args });
      });
    }

    function request(args, operation, expectedCount) {
      return exchange(args.change.kind === 'style' ? 'dock/commit' : 'dock/text',
        { ...args, operation, expected_count: expectedCount });
    }

    function emitGesture(current, phase) {
      post('dock/gesture', {
        vsrc: source(current.element), revision: current.revision, path: current.path,
        property: current.property, value: current.value, phase,
      });
    }

    function restoreGesture(phase = 'cancel') {
      if (!gesture) return null;
      const current = gesture;
      gesture = null;
      guide.hidden = true;
      if (canvasHost && phase === 'end') queueMicrotask(() => emitGesture(current, phase));
      else emitGesture(current, phase);
      const { element, property, originalStyle, appliedStyle, originalValue, originalPriority } = current;
      if (!current.sourceUpdated && appliedStyle !== undefined && element.getAttribute('style') === appliedStyle) {
        if (originalStyle === null) element.removeAttribute('style');
        else element.setAttribute('style', originalStyle);
      } else if (appliedStyle !== undefined && element.style.getPropertyValue(property) === current.value + 'px') {
        if (originalValue) element.style.setProperty(property, originalValue, originalPriority);
        else element.style.removeProperty(property);
      }
      if (current.pointer !== null && current.handle.hasPointerCapture(current.pointer)) {
        current.handle.releasePointerCapture(current.pointer);
      }
      redraw();
      return current;
    }

    function closeEditor(focus = false) {
      if (!editor) return null;
      const current = editor;
      editor = null;
      input.hidden = true;
      if (focus) handles[0].focus({ preventScroll: true });
      return current;
    }

    function commitEditor(focus = false) {
      if (!editor) return;
      const value = trim(input.value);
      if (editor.field === 'name' && !value) {
        announce(copy().nameRequired, input.getBoundingClientRect());
        return;
      }
      // Clear the draft before hiding the input or moving focus, which can fire blur.
      const { args } = closeEditor(focus);
      if (value !== args.change.original) void save({ ...args, change: { ...args.change, value } }, handles[0]);
    }

    function closePanel(focus = true) {
      if (!confirmation) return;
      const previous = confirmation.focus;
      confirmation = null;
      panel.hidden = true;
      if (focus && previous?.isConnected && !previous.hidden) previous.focus({ preventScroll: true });
    }

    function closeStylePanel() {
      // A text save can ask for confirmation between a pointer press (blur) and release (change mode).
      if (confirmation?.args.change.kind === 'style') closePanel(false);
    }

    async function save(args, handle) {
      if (saving || waitingFor) return;
      saving = true;
      announce(copy().saving, undefined, true);
      try {
        const plan = await request(args, 'plan');
        if (args.expected_revision !== meta.content) throw new Error(copy().missing);
        if (plan.confirmation_required || visibleCount(args, plan) > 1) {
          ask(args, plan, handle);
        } else {
          await apply(args, undefined, handle);
        }
      } catch (error) {
        announce(error.message);
      } finally {
        saving = false;
      }
    }

    function visibleCount(args, plan) {
      if (plan.target.kind === 'class') {
        try { return Math.max(plan.affects, document.querySelectorAll(plan.target.selector).length); } catch { return plan.affects; }
      }
      return Math.max(plan.affects, [...document.querySelectorAll('[data-vsrc]')].filter(node => source(node) === args.vsrc).length);
    }

    function ask(args, plan, focus) {
      announce('');
      confirmation = { args, count: plan.affects, focus };
      const count = visibleCount(args, plan);
      scope.textContent = plan.affects_scope === 'page' ? copy().pageCount(count) : copy().count(count);
      shared.textContent = plan.shared_stylesheet ? copy().shared : '';
      panel.setAttribute('aria-label', scope.textContent);
      applyButton.textContent = copy().apply;
      cancelButton.textContent = copy().cancel;
      panel.hidden = false;
      const rect = selected?.getBoundingClientRect() || { left: 8, top: 8, bottom: 8 };
      anchor(panel, rect);
      applyButton.focus({ preventScroll: true });
    }

    async function apply(args, count, focus) {
      const result = await request(args, 'apply', count);
      if (result.confirmation_required) {
        ask(args, result, focus);
        return;
      }
      if (result.changed) {
        // The host's revision stream owns rendering the new revision.
        if (meta.content === args.expected_revision) waitingFor = result.revision;
        announce(copy().saved);
      } else {
        announce(copy().unchanged);
      }
    }

    applyButton.addEventListener('click', async () => {
      if (!confirmation || saving) return;
      const { args, count, focus } = confirmation;
      closePanel();
      saving = true;
      announce(copy().saving, undefined, true);
      try {
        await apply(args, count, focus);
      } catch (error) {
        announce(error.message);
      } finally {
        saving = false;
      }
    });
    cancelButton.addEventListener('click', () => closePanel());
    panel.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.preventDefault(); closePanel(); }
    });

    function locateHandles(element) {
      const rect = element.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0 || rect.bottom < 0 || rect.top > innerHeight
        || rect.right < 0 || rect.left > innerWidth) return false;
      const computed = getComputedStyle(element);
      const centres = [];
      const gapBetweenHandles = ui(matchMedia('(pointer:coarse)').matches ? 28 : 23);
      const [from, to] = visibleX();
      for (const handle of handles) {
        const { property, kind } = handle.dataset;
        const side = property.split('-')[1];
        let x = rect.left + rect.width / 2;
        let y = rect.top + rect.height / 2;
        if (kind === 'width') x = rect.right;
        else if (kind === 'height') y = rect.bottom;
        else {
          const horizontal = side === 'left' || side === 'right';
          const near = side === 'top' || side === 'left';
          const axis = horizontal ? rect.width : rect.height;
          const spacing = Math.abs(parseFloat(computed.getPropertyValue(property)) || 0);
          // Put each handle on its own side of the border, even when the spacing is zero.
          const gap = kind === 'padding' ? -Math.min(ui(7), axis / 4, Math.max(ui(3), spacing / 2))
            : Math.min(ui(7), Math.max(ui(3), spacing / 2));
          const fraction = kind === 'padding' ? .72 : .28;
          x = horizontal ? (near ? rect.left - gap : rect.right + gap) : rect.left + rect.width * fraction;
          y = horizontal ? rect.top + rect.height * fraction : (near ? rect.top - gap : rect.bottom + gap);
        }
        handle.hidden = false;
        // Keep the entire pointer target clear of previously placed handles, including on small controls.
        const horizontalSide = side === 'left' || side === 'right';
        const step = gapBetweenHandles;
        const offsets = [[0, 0], [0, step], [0, -step], [0, 2 * step], [0, -2 * step]];
        if (kind === 'width' || kind === 'height') offsets.length = 1;
        let centre;
        for (const [normal, tangent] of offsets) {
          const along = horizontalSide ? y + tangent : x + tangent;
          if (tangent && (along < (horizontalSide ? rect.top : rect.left) || along > (horizontalSide ? rect.bottom : rect.right))) continue;
          const point = [from + bounded(x + (horizontalSide ? normal : tangent) - from, to - from, ui(11)),
            bounded(y + (horizontalSide ? tangent : normal), innerHeight, ui(11))];
          centre ??= point;
          if (centres.every(([cx, cy]) => Math.abs(cx - point[0]) >= step || Math.abs(cy - point[1]) >= step)) {
            centre = point;
            break;
          }
        }
        centres.push(centre);
        position(handle, ...centre);
        const label = labels(property);
        handle.setAttribute('aria-label', label);
        handle.title = label;
      }
      return true;
    }

    const observer = new ResizeObserver(redraw);
    function paint(element) {
      const next = source(element) && element.isConnected ? element : null;
      if (next !== selected) {
        observer.disconnect();
        if (!canvasHost || !gesture) restoreGesture();
        closeEditor();
        closeStylePanel();
        selected = next;
        if (next) observer.observe(next);
      }
      if (waitingFor && waitingFor === meta.content) waitingFor = null;
      if (!next || (!canvasHost && source(next).startsWith('public/index.html:')) || !locateHandles(next)) {
        for (const handle of handles) handle.hidden = true;
        return;
      }
      if (confirmation && (confirmation.args.change.kind === 'style' || source(next) === confirmation.args.vsrc)) {
        anchor(panel, next.getBoundingClientRect());
      }
      const path = pageId();
      const rootFontPx = rootFont();
      const key = [meta.content, path, rootFontPx].join('|');
      if (key !== scaleKey) {
        scale = [];
        scaleKey = key;
        exchange('dock/edit-scale', { revision: meta.content, path, root_font_px: rootFontPx })
          .then(result => { if (scaleKey === key) scale = result.scale; }).catch(() => {});
      }
    }

    document.addEventListener("vitruvius:source-style", event => {
      const current = gesture;
      if (!current || event.target !== current.element) return;
      current.sourceUpdated = true;
      const {before, after} = event.detail;
      const prop = current.property;
      const value = after.getPropertyValue(prop);
      const priority = after.getPropertyPriority(prop);
      if (before.getPropertyValue(prop) === value && before.getPropertyPriority(prop) === priority) return;
      current.originalValue = value;
      current.originalPriority = priority;
      current.otherSize = {label: getComputedStyle(current.element).getPropertyValue(prop), value: value || null, priority};
    });
    function begin(handle, element, pointer) {
      if (!element || !source(element) || saving || confirmation || editor || waitingFor) return null;
      restoreGesture();
      const { property } = handle.dataset;
      const computed = getComputedStyle(element).getPropertyValue(property);
      const size = (property === 'width' ? element.offsetWidth : element.offsetHeight) || 0;
      const base = parseFloat(computed);
      const start = Number.isFinite(base) ? base : property === 'width' || property === 'height' ? size : 0;
      gesture = {
        element, handle, pointer, property, start, value: start,
        revision: meta.content, path: location.pathname + location.search,
        ref: canvasHost ? {selector:selectorFor(element, env.count), vsrc:source(element), tag:tagOf(element), revision:meta.content} : null,
        originalStyle: element.getAttribute('style'),
        originalValue: element.style.getPropertyValue(property),
        originalPriority: element.style.getPropertyPriority(property),
      };
      emitGesture(gesture, 'start');
      return gesture;
    }

    function drawGuide(property, rect, pixels) {
      const [kind, side] = property.split('-');
      const horizontal = kind === 'width' || side === 'left' || side === 'right';
      const near = side === 'top' || side === 'left';
      const inset = kind === 'margin' ? -pixels : kind === 'padding' ? pixels : 0;
      const along = horizontal ? (near ? rect.left + inset : rect.right - inset)
        : (near ? rect.top + inset : rect.bottom - inset);
      guide.dataset.axis = horizontal ? 'x' : 'y';
      position(guide, horizontal ? along : rect.left, horizontal ? rect.top : along);
      guide.style.width = (horizontal ? 0 : rect.width) + 'px';
      guide.style.height = (horizontal ? rect.height : 0) + 'px';
      guide.hidden = false;
    }

    function feedback(current, pixels, snap) {
      const minimum = current.property.startsWith('margin-') ? -100000 : 0;
      const value = Math.min(100000, Math.max(minimum, pixels));
      const nearby = snap ? scale.filter(token => token.pixels >= minimum && Math.abs(token.pixels - value) <= ui(3))
        .reduce((best, token) => !best || Math.abs(token.pixels - value) < Math.abs(best.pixels - value) ? token : best, null) : null;
      current.value = nearby ? nearby.pixels : Math.round(value * 10000) / 10000;
      current.element.style.setProperty(current.property, current.value + 'px', 'important');
      current.appliedStyle = current.element.getAttribute('style');
      redraw();
      emitGesture(current, 'move');
      const rect = current.element.getBoundingClientRect();
      if (nearby) drawGuide(current.property, rect, current.value);
      else guide.hidden = true;
      const text = labels(current.property) + ' ' + formatHandleValue(current.value) + (nearby ? ' · ' + nearby.name : '');
      announce(text, rect, true);
    }

    function complete() {
      const current = restoreGesture('end');
      announce('');
      if (!current || current.start === current.value) return;
      if (canvasHost && !current.shared && current.ref && current.path === location.pathname + location.search) {
        builder?.preview({[current.property]:current.value+'px'});
        const sizing = current.property === 'width' || current.property === 'height';
        const operation = sizing ? {op:'resize', [current.property]:current.value}
          : {op:'style', styles:{[current.property]:current.value+'px'}};
        const overlap = sizing && current.otherSize && Math.abs(parseFloat(current.otherSize.label) - current.value) >= .01
          ? {property: current.property, local: current.value, other: current.otherSize} : null;
        post('dock/operate', {targets:[current.ref], operations:[operation], overlap});
        return;
      }
      if (current.revision !== meta.content || current.path !== location.pathname + location.search || !current.element.isConnected) {
        announce(copy().missing);
        return;
      }
      void save(argumentsFor(current.element, { kind: 'style', property: current.property, pixels: current.value }), current.handle);
    }

    for (const handle of handles) {
      handle.addEventListener('pointerdown', event => {
        if (event.button !== 0 || !begin(handle, selected, event.pointerId)) return;
        event.preventDefault();
        handle.focus({ preventScroll: true });
        handle.setPointerCapture(event.pointerId);
        gesture.shared = event.shiftKey;
        gesture.x = event.clientX;
        gesture.y = event.clientY;
      });
      handle.addEventListener('pointermove', event => {
        if (gesture?.pointer !== event.pointerId) return;
        const [kind, side] = gesture.property.split('-');
        const [horizontal] = directions[side] || [kind === 'width' ? 1 : 0];
        const delta = horizontal ? event.clientX - gesture.x : event.clientY - gesture.y;
        const near = side === 'left' || side === 'top';
        const sign = (kind === 'margin' && near) || (kind === 'padding' && !near) ? -1 : 1;
        if (delta || gesture.appliedStyle !== undefined) feedback(gesture, gesture.start + delta * sign, !event.altKey);
      });
      handle.addEventListener('pointerup', event => { if (gesture?.pointer === event.pointerId) complete(); });
      const lost = event => {
        if (gesture?.pointer === event.pointerId) { restoreGesture(); announce(''); }
      };
      handle.addEventListener('pointercancel', lost);
      handle.addEventListener('lostpointercapture', lost);
      handle.addEventListener('keydown', event => {
        const horizontal = ['width', 'margin-left', 'margin-right', 'padding-left', 'padding-right'].includes(handle.dataset.property);
        const grow = horizontal ? 'ArrowRight' : 'ArrowDown';
        const shrink = horizontal ? 'ArrowLeft' : 'ArrowUp';
        if (event.key === grow || event.key === shrink) {
          event.preventDefault();
          const current = gesture?.handle === handle ? gesture : begin(handle, selected, null);
          if (current && current.pointer === null) feedback(current, current.value + (event.key === grow ? 1 : -1) * (event.shiftKey ? 10 : 1), false);
        } else if (gesture?.handle === handle && event.key === 'Enter') {
          event.preventDefault();
          complete();
        } else if (gesture?.handle === handle && event.key === 'Escape') {
          event.preventDefault();
          restoreGesture(); announce('');
        }
      });
      handle.addEventListener('blur', () => {
        if (gesture?.handle === handle && gesture.pointer === null) { restoreGesture(); announce(''); }
      });
    }

    async function editNode(node) {
      const element = node?.parentElement;
      if (!source(element) || saving || confirmation || waitingFor || editor) return false;
      const index = textNodes(element).indexOf(node);
      if (index < 0) return false;
      const original = trim(node.data);
      const args = argumentsFor(element, { kind: 'text', original, value: original, index });
      saving = true;
      try {
        const plan = await request(args, 'plan');
        if (!node.isConnected || args.expected_revision !== meta.content) throw new Error(copy().missing);
        const range = document.createRange();
        range.selectNodeContents(node);
        const rect = range.getBoundingClientRect();
        const computed = getComputedStyle(element);
        const field = plan.target.kind === 'project_field' ? plan.target.field : null;
        editor = { args, rect, field };
        input.value = original;
        input.setAttribute('aria-label', field ? copy().fields[field] : copy().text);
        if (field) input.maxLength = plan.target.max_length;
        else input.removeAttribute('maxlength');
        input.style.fontSize = computed.fontSize;
        input.style.fontFamily = computed.fontFamily;
        input.style.fontWeight = computed.fontWeight;
        input.style.width = Math.min(innerWidth - 16, Math.max(rect.width + 16, 172)) + 'px';
        input.style.height = Math.max(30, (parseFloat(computed.fontSize) || 16) * 1.35 + 10) + 'px';
        input.hidden = false;
        sizeEditor();
        if (field) announce(copy().sharedField, input.getBoundingClientRect());
        input.focus({ preventScroll: true });
        input.select();
      } catch (error) {
        announce(error.message, element.getBoundingClientRect());
      } finally {
        saving = false;
      }
      return true;
    }

    function sizeEditor() {
      if (!editor) return;
      const width = Math.min(innerWidth - 16, Math.max(input.offsetWidth, input.scrollWidth + 2));
      input.style.width = width + 'px';
      const { rect } = editor;
      position(input, Math.max(8, Math.min(rect.left, innerWidth - width - 8)),
        Math.max(0, Math.min(rect.top - 4, innerHeight - input.offsetHeight - 8)));
    }

    input.addEventListener('input', sizeEditor);
    input.addEventListener('keydown', event => {
      if (event.isComposing || !editor) return;
      if (event.key === 'Escape') { event.preventDefault(); closeEditor(true); }
      else if (event.key === 'Enter') {
        event.preventDefault();
        commitEditor(true);
      }
    });
    input.addEventListener('blur', () => commitEditor());
    new MutationObserver(() => {
      const interrupted = (!canvasHost && gesture) || editor || confirmation;
      if (!canvasHost) restoreGesture();
      closeEditor(); closePanel(false); waitingFor = null; redraw();
      if (interrupted) announce(copy().missing);
    }).observe(meta, { attributes: true, attributeFilter: ['content'] });

    function literalAt(event, throughHandle) {
      if (throughHandle) stage.style.visibility = 'hidden';
      try {
        const caret = document.caretPositionFromPoint?.(event.clientX, event.clientY);
        return caret?.offsetNode || document.caretRangeFromPoint?.(event.clientX, event.clientY)?.startContainer;
      } finally {
        if (throughHandle) stage.style.removeProperty('visibility');
      }
    }

    return {
      paint,
      handleBounds: () => handles.filter(handle => !handle.hidden).map(handle => handle.getBoundingClientRect()),
      hit: event => event.composedPath().includes(stage),
      hitHandle: event => event.composedPath().some(node => node.classList?.contains('canvas-handle')),
      editing: () => Boolean(gesture || editor || confirmation),
      commitEditor,
      leaveMode: () => { commitEditor(); restoreGesture(); closeStylePanel(); },
      focus: () => handles.find(handle => !handle.hidden)?.focus({ preventScroll: true }),
      doubleClick: (event, throughHandle) => {
        const node = literalAt(event, throughHandle);
        if (!node || node.nodeType !== Node.TEXT_NODE || !trim(node.data)) return null;
        // Only edit the actual run of text the pointer hit, not the nearest line in a paragraph.
        const range = document.createRange();
        range.selectNodeContents(node);
        if (![...range.getClientRects()].some(rect => event.clientX >= rect.left && event.clientX <= rect.right
          && event.clientY >= rect.top && event.clientY <= rect.bottom)) return null;
        const element = node.parentElement;
        if (source(element)) {
          void editNode(node);
        } else {
          const kind = bookingTextKind(element);
          if (!kind) return null;
          announce(copy().bookingText[kind], element.getBoundingClientRect());
        }
        return element;
      },
      setLanguage: value => { if (value) { lang = value === 'es' ? 'es' : 'en'; redraw(); } },
      setTheme: theme => {
        if (!theme) return;
        for (const name of ['surface', 'surface-2', 'ink', 'line', 'accent', 'field', 'font']) {
          const value = theme[name];
          const property = name === 'font' ? 'font-family' : 'color';
          if (typeof value === 'string' && CSS.supports(property, value)) stage.style.setProperty('--canvas-' + name, value);
        }
      },
      message: data => {
        if (data.type === 'inspect/canvas-edit-result' && pending.has(data.request)) {
          const callback = pending.get(data.request);
          pending.delete(data.request);
          callback(data);
        }
      },
    };
  }

  let siteMessage = null; // the names of the linked pieces can arrive before the canvas controls exist
  function paintEdits() {
    edits?.paint(mode && selected.length === 1 ? selected[0] : null);
    if (!builder && root && canvasHost && window.installCanvasBuilder) {
      builder = window.installCanvasBuilder({root, getSelection: () => selected,
        describe: el => ({...describeElement(el, env), revision: revision()}), hitAt: elementAt,
        targetLabel: el => pieceName(el, tagOf(el)) || formatOutlineLabel({tag: tagOf(el), role: attrOf(el, 'role')},
          /^es(?:-|$)/i.test(hostLanguage || document.documentElement.lang)),
        choose: el => {post('dock/piece-chosen'); selected = [el]; expired = []; schedule(); report();}, post,
        active: () => canvasHost && mode, es: () => (hostLanguage || document.documentElement.lang) === 'es', repaint: schedule,
        ui, visibleX, thread: (event, button) => site?.begin(event, button)});
    }
    if (!site && root && canvasHost && window.installCanvasSite) {
      site = window.installCanvasSite({root, post, ui, repaint: schedule, getSelection: () => selected.filter(el => el.isConnected),
        ref: el => ({...placeRef(el, env.count), revision: revision()}), active: () => mode, host: () => canvasHost,
        label: el => pieceName(el, tagOf(el)) || formatOutlineLabel({tag: tagOf(el), role: attrOf(el, 'role')}, /^es/i.test(hostLanguage || document.documentElement.lang)),
        es: () => /^es/i.test(hostLanguage || document.documentElement.lang), cancelGesture: () => builder?.cancel(),
        menuAt: point => {
          const target = selectionAt({clientX: point.x, clientY: point.y});
          if (target && !selected.includes(target)) { selected = [target]; expired = []; schedule(); report(); }
          if (target) builder?.menu(point);
        }});
      if (siteMessage) site.message(siteMessage);
    }
    builder?.paint();
    site?.paint();
  }

  function drawOutline(drawings, badges, element, kind, number) {
    const r = element.getBoundingClientRect();
    if (!r.width || !r.height || r.right <= 0 || r.bottom <= 0 || r.left >= innerWidth || r.top >= innerHeight) return;

    const box = document.createElement('div');
    box.className = 'box ' + kind;
    box.setAttribute('aria-hidden', 'true');
    Object.assign(box.style, {left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px'});

    const language = hostLanguage || document.documentElement.lang;
    const tag = document.createElement('div');
    tag.className = 'tag ' + kind;
    tag.setAttribute('aria-hidden', 'true');
    tag.dir = 'auto';
    const item = presentationOf(element);
    const es = /^es(?:-|$)/i.test(language);
    const linked = site?.nameOf(element);
    tag.textContent = linked ? (number ? `${number} · ${linked}` : linked) : formatOutlineLabel(item, es, number);
    tag.style.maxWidth = Math.max(0, Math.min(220, (document.documentElement.clientWidth - 2 * OUTLINE_INSET) * zoom)) + 'px';
    drawings.append(box, tag);
    badges.push({tag, rect: r, shortLabel: formatOutlineLabel({tag: item.tag, role: item.role}, es, number)});
  }

  function visibleContentBounds() {
    if (!document.body) return [];
    const occupied = [];
    const visibleRect = rect => rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.bottom > 0 &&
      rect.left < innerWidth && rect.top < innerHeight;
    const range = document.createRange();
    const nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = nodes.nextNode(); node; node = nodes.nextNode()) {
      if (!node.textContent.trim()) continue;
      range.selectNodeContents(node);
      const bounds = [...range.getClientRects()].filter(visibleRect);
      if (bounds.length && getComputedStyle(node.parentElement).visibility === 'visible') occupied.push(...bounds);
    }
    const controls = 'img,svg,video,canvas,iframe,object,embed,input,button,select,textarea,progress,meter';
    for (const element of document.body.querySelectorAll(controls)) {
      if (getComputedStyle(element).visibility !== 'visible') continue;
      const rect = element.getBoundingClientRect();
      if (visibleRect(rect)) occupied.push(rect);
    }
    return occupied;
  }

  function placeOutlineLabels(badges, pinLayer) {
    if (!badges.length) return;
    const viewport = {width: document.documentElement.clientWidth, height: document.documentElement.clientHeight};
    const occupied = visibleContentBounds();
    occupied.push(...(edits?.handleBounds() || []),...(builder?.bounds() || []), ...[...pinLayer.children].map(pin => pin.getBoundingClientRect()));
    const sizes = badges.map(({tag}) => tag.getBoundingClientRect());
    badges.forEach(({tag, rect, shortLabel}, index) => {
      let size = sizes[index];
      let position = outlineLabelPosition(rect, size, viewport, occupied);
      if (!position && tag.textContent !== shortLabel) {
        tag.textContent = shortLabel;
        size = tag.getBoundingClientRect();
        position = outlineLabelPosition(rect, size, viewport, occupied);
      }
      if (!position) {
        // The outline still points to the element. The selection card retains the full label.
        tag.remove();
        return;
      }
      const {x, y} = position;
      tag.style.left = x + 'px';
      tag.style.top = y + 'px';
      occupied.push({left: x, top: y, right: x + size.width, bottom: y + size.height});
    });
  }

  const commentLabels = {
    en: {comment: 'Comment', pending: 'pending', seen: 'seen', answered: 'answered', resolved: 'resolved', dismissed: 'dismissed'},
    es: {comment: 'Comentario', pending: 'pendiente', seen: 'visto', answered: 'respondido', resolved: 'resuelto', dismissed: 'descartado'},
  };
  function paint() {
    frame = 0;
    if (!layer) return;
    paintEdits();
    const stage = root.getElementById('stage');
    const pinLayer = root.getElementById('pins');
    const stalePins = new Map([...pinLayer.children].map(button => [button.dataset.pin, button]));
    const drawings = document.createDocumentFragment();
    const badges = [];
    if (picking()) selected.forEach((element, index) => {
      if (element !== draft && element.isConnected) {
        drawOutline(drawings, badges, element, 'picked', selected.length > 1 ? index + 1 : 0);
      }
    });
    if (draft?.isConnected) drawOutline(drawings, badges, draft, 'draft');
    if (picking() && hovered?.isConnected && hovered !== draft && !selected.includes(hovered)) {
      drawOutline(drawings, badges, hovered, 'hover');
    }

    const anchors = []; const slots = new Map(); const now = revision();
    const labels = hostLanguage === 'es' ? commentLabels.es : commentLabels.en;
    const textEdits = verifiedTextEdits(now);
    for (const pin of pins) {
      const found = locatePin(pin, all, now, textEdits);
      if (found.state === 'lost') { anchors.push({id: pin.id, state: 'lost'}); continue; }
      const r = found.element.getBoundingClientRect();
      const slot = slots.get(found.element) || 0; slots.set(found.element, slot + 1);
      anchors.push({id: pin.id, state: 'ok', vsrc: attrOf(found.element, 'data-vsrc') || null, ...presentationOf(found.element),
        box: {x: Math.round(r.left + window.scrollX), y: Math.round(r.top + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}});
      if (!r.width && !r.height) continue;

      let button = stalePins.get(pin.id);
      if (button) {
        stalePins.delete(pin.id);
      } else {
        button = document.createElement('button');
        button.type = 'button';
        button.dataset.pin = pin.id;
        pinLayer.append(button);
      }
      button.className = `pin s-${pin.status}${flash === pin.id ? ' flash' : ''}`;
      button.style.left = Math.max(0, Math.min(r.right, innerWidth - ui(18)) - ui(12) - slot * ui(26)) + 'px';
      button.style.top = Math.max(0, r.top - ui(10)) + 'px';
      button.setAttribute('aria-label', `${labels.comment} ${pin.n} · ${labels[pin.status]}`);
      const glyph = {resolved: '\u2713', answered: '?', dismissed: '\u00d7'}[pin.status] || '';
      button.textContent = `${pin.n}${glyph}`;
    }
    for (const button of stalePins.values()) button.remove();
    stage.replaceChildren(drawings);
    placeOutlineLabels(badges, pinLayer);
    const key = JSON.stringify([now, anchors.map(a => [a.id, a.state, a.vsrc, a.tag, a.role, a.label, a.text])]);
    if (pins.length && key !== anchorKey) { anchorKey = key; post('dock/comment-anchors', {page: pageId(), revision: now, session: sessionId(), anchors}); }
  }
  const schedule = () => { if (!frame) frame = requestAnimationFrame(paint); };
  // After a change of the served revision, or when the page replaced a selected element, each chosen element is matched
  // again against what it was when chosen. One that is no longer the same element is kept in the list as expired.
  function settle() {
    const next = []; const lost = [];
    for (const element of selected) {
      const identity = picked.get(element);
      const found = identity ? reconcile(identity, all) : (element.isConnected ? element : null);
      if (found && !next.includes(found)) {
        next.push(found);
        if (found !== element || (identity && revision() !== identity.revision)) picked.set(found, {...describeElement(found, env), revision: revision()});
      } else if (identity) lost.push({...identity, expired: true});
    }
    selected = next; expired = [...expired, ...lost].slice(-MAX_SELECTION); schedule(); report();
  }
  const all = selector => [...document.querySelectorAll(selector)];
  const layerSelector = 'header,main,footer,nav,aside,section,article,h1,h2,h3,h4,h5,h6,p,ul,ol,table,form,label,button,a,input,select,textarea,img,svg,video,canvas,[role],[data-vsrc],[data-vgen]';
  const layerIds = new WeakMap();
  let layerLimit = 200;
  let nextLayerId = 0, listedElements = new Map(), listFrame = 0, listKey = '', listRequested = false;

  function publishElements() {
    listFrame = 0;
    const elements = [...document.body.querySelectorAll(layerSelector)].filter(element =>
      !isOwn(element) && element.getClientRects().length && getComputedStyle(element).visibility === 'visible'
      && !element.matches('input[type=hidden]'));
    const es = /^es(?:-|$)/i.test(hostLanguage || document.documentElement.lang);
    const rows = [], depths = new Map(), counts = new Map();
    const count = selector => {
      if (!counts.has(selector)) counts.set(selector, env.count(selector));
      return counts.get(selector);
    };
    listedElements = new Map();
    for (const element of elements.slice(0, layerLimit)) {
      if (!layerIds.has(element)) layerIds.set(element, ++nextLayerId);
      const id = layerIds.get(element);
      let parent = element.parentElement;
      while (parent && !depths.has(parent)) parent = parent.parentElement;
      const depth = parent ? depths.get(parent) + 1 : 0;
      depths.set(element, depth);
      listedElements.set(id, element);
      const tag = tagOf(element);
      const name = pieceName(element, tag);
      const displayName = formatOutlineLabel({ tag, role: attrOf(element, 'role'), label: name }, es);
      rows.push({id, tag, displayName, mainId: layerIds.get(element.closest("main")) ?? null, text: compact(name || element.id).slice(0, 96), depth,
        parentId: parent ? layerIds.get(parent) : null,
        selector: selectorFor(element, count), vsrc: attrOf(element, 'data-vsrc'), vgen: attrOf(element, 'data-vgen'),
        selected: exposesSelection() && selected.includes(element)});
    }
    const payload = {page: pageId(), revision: revision(), source_path: sourcePath(), items: rows, total: elements.length};
    const key = JSON.stringify(payload);
    if (key !== listKey) { listKey = key; post('dock/elements', payload); }
  }

  function scheduleElements() {
    if (listRequested && !listFrame) listFrame = setTimeout(publishElements, 100);
  }
  function elementAt(event) {
    const hit = document.elementsFromPoint ? document.elementsFromPoint(event.clientX, event.clientY).find(element => !isOwn(element)) : event.target;
    return hit && hit !== document.documentElement ? hit : null;
  }

  // Forgive a near miss on the edge of a card without stealing clicks on its contents.
  function selectionAt(event) {
    const hit = elementAt(event);
    if (!canvasHost || !mode || commenting || !hit?.matches('body, main, div, section')) return hit;
    if (!hit.matches('body, main')) {
      const style = getComputedStyle(hit);
      if (!/grid|flex/.test(style.display) || style.backgroundColor !== 'rgba(0, 0, 0, 0)'
        || style.backgroundImage !== 'none') return hit;
    }
    const {clientX: x, clientY: y} = event;
    const distances = new Map();
    for (const [dx, dy] of [[-6, 0], [6, 0], [0, -6], [0, 6]]) {
      const under = elementAt({clientX: x + dx, clientY: y + dy});
      for (let card = under; card && card !== hit && hit.contains(card); card = card.parentElement) {
        if (!card.matches('article,section,aside,fieldset,figure,div,[role="region"]')) continue;
        const style = getComputedStyle(card);
        if (style.backgroundColor === 'rgba(0, 0, 0, 0)' && style.backgroundImage === 'none'
          && !parseFloat(style.borderTopWidth)) continue;
        const r = card.getBoundingClientRect();
        const distance = Math.hypot(Math.max(r.left - x, x - r.right, 0), Math.max(r.top - y, y - r.bottom, 0));
        if (distance <= 6) distances.set(card, distance);
        break;
      }
    }
    const closest = [...distances].sort((a, b) => a[1] - b[1]);
    return closest.length && closest[0][1] !== closest[1]?.[1] ? closest[0][0] : hit;
  }

  function choose(element, additive, fromLayerList = false) {
    if (!element) return;
    if (canvasHost) {
      if (!fromLayerList) window.focus();
      post('dock/piece-chosen');
    }
    const at = selected.indexOf(element);
    if (additive) { if (at >= 0) selected.splice(at, 1); else if (selected.length < MAX_SELECTION) selected.push(element); }
    else selected = at >= 0 && selected.length === 1 ? [] : [element];
    schedule(); report();
  }

  let areaCandidates = null;
  function visibleAreaCandidates() {
    const candidates = [];
    for (const element of document.body.querySelectorAll('[data-vsrc]')) {
      if (isOwn(element) || element.closest('[data-vgen]')) continue;
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height || rect.right <= 0 || rect.bottom <= 0 || rect.left >= innerWidth || rect.top >= innerHeight) continue;
      const hit = elementAt({ clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2 });
      if (hit && element.contains(hit)) candidates.push({element, rect});
    }
    return candidates;
  }
  function chooseArea(area) {
    const { left, top, right, bottom } = area;
    if (![left, top, right, bottom].every(Number.isFinite) || right <= left || bottom <= top) return;
    const next = new Set(area.additive ? selected.filter(node => node.isConnected) : []);
    const enclosed = [];
    let limited = false;
    // Visit parents first. A card wholly inside the rectangle moves as one piece with its children.
    const candidates = areaCandidates || visibleAreaCandidates();
    areaCandidates = null;
    for (const {element, rect} of candidates) {
      if (!element.isConnected || enclosed.some(parent => parent.contains(element))) continue;
      if (rect.left < left || rect.top < top || rect.right > right || rect.bottom > bottom) continue;
      if (!next.has(element) && next.size >= MAX_SELECTION) { limited = true; break; }
      enclosed.push(element);
      next.add(element);
    }
    selected = [...next];
    if (!area.additive) expired = [];
    schedule(); report();
    post('dock/area-selected', { count: selected.length, limited });
  }

  const swallow = event => { event.preventDefault(); event.stopPropagation(); event.stopImmediatePropagation?.(); };
  function keepInInspector(event) {
    // The original would pass through the page's window before reaching the shadow controls.
    // Forward it inside the shadow root and preserve cancellation of the native default.
    event.stopImmediatePropagation();
    const { bubbles, cancelable, detail, button, buttons, clientX, clientY, pointerId, pointerType,
      isPrimary, altKey, ctrlKey, metaKey, shiftKey } = event;
    const local = new event.constructor(event.type, {
      bubbles, cancelable, composed: false, detail, button, buttons, clientX, clientY, pointerId,
      pointerType, isPrimary, altKey, ctrlKey, metaKey, shiftKey,
    });
    if (!event.composedPath()[0].dispatchEvent(local)) event.preventDefault();
  }
  function updateHover(element) {
    if (element !== hovered) { hovered = element; focusIndex = -1; schedule(); }
  }
  function onMove(event) {
    if (!picking()) return;
    updateHover((mode && edits?.hit(event)) || pinOf(event) ? null : selectionAt(event));
  }
  function pinOf(event) {
    // Projects can use data-pin too. Only forward events inside our own shadow layer.
    const pinLayer = root?.getElementById('pins');
    if (!pinLayer) return null;
    const pin = event.composedPath?.().find(node => node?.parentNode === pinLayer && node.dataset?.pin);
    return pin?.dataset.pin || null;
  }
  // The crop is the clip the selection already makes (captureClip); a page that cannot draw it gives none, and the comment is kept anyway.
  async function pickForComment(element) {
    draft = element; hovered = null; schedule();
    const item = {...describeElement(element, env), revision: revision()};
    let clip = null;
    try { clip = await captureClip(element); } catch (_) { clip = null; }
    if (draft === element) post('dock/comment-target', {page: pageId(), revision: item.revision, element: item, crop: clip ? clip.data_url : null, attrs: identityAttrs(element)});
  }
  function onClick(event) {
    if (mirror?.pick) {
      swallow(event);
      const element = event.detail <= 1 && selectionAt(event);
      if (element) post('dock/mirror-pick', {...placeRef(element, env.count), page: pageId(), revision: revision(), additive: event.shiftKey});
      return;
    }
    if (mode && builder?.pickDestination(event)) {swallow(event);return;}
    if (builder?.suppress() || site?.suppress()) { swallow(event); return; }
    if (edits?.hit(event) || builder?.hit(event)) { keepInInspector(event); return; }
    // Select intercepts the pointer press, so a click outside can leave the editor without a native blur.
    if (mode) edits?.commitEditor();
    const pin = pinOf(event);
    if (pin) { swallow(event); post('dock/comment-focus', {page: pageId(), revision: revision(), id: pin}); return; }
    if (!active()) return;
    swallow(event);
    if (commenting || event.detail <= 1) pickElement(selectionAt(event), event.shiftKey);
  }
  function pickElement(element, additive) {
    if (!element) return;
    if (commenting) pickForComment(element);
    else choose(element, additive);
  }
  function onBlock(event) {
    if (site?.release(event)) { swallow(event); return; }
    if (mirror?.pick) { swallow(event); return; }
    if (mode && builder && event.type === 'contextmenu') {
      const target = selectionAt(event);
      if (target && !selected.includes(target)) { selected = [target]; expired = []; schedule(); report(); }
      builder.menu({x:event.clientX, y:event.clientY}); swallow(event); return;
    }
    if (active() && event.type === 'pointerdown') window.__canvasMotionPreview?.hold(true);   // work on a still page
    if (mode && builder?.pointer(event)) { swallow(event); return; }
    const hitOverlay = edits?.hit(event) || builder?.hit(event);
    if (!active() && !hitOverlay) return;
    if (pinOf(event)) { keepInInspector(event); return; }
    if (mode && event.type === 'dblclick' && (!hitOverlay || edits?.hitHandle(event))) {
      const element = edits?.doubleClick(event, hitOverlay);
      if (element) { selected = [element]; schedule(); report(); swallow(event); return; }
    }
    if (hitOverlay) { keepInInspector(event); return; }
    swallow(event);
  }
  // Zoom gestures belong to the canvas, also while the pointer is over the page: the browser's own zoom stays put.
  let wheeled = null;
  function onWheel(event) {
    if (!(canvasHost || mirror) || !event.ctrlKey) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    const delta = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 400 : 1);
    if (!wheeled) requestAnimationFrame(() => { post('dock/zoom', wheeled); wheeled = null; });
    wheeled = {delta: (wheeled?.delta || 0) + delta, x: event.clientX, y: event.clientY};
  }
  function zoomStep(event) {
    if (!(event.ctrlKey || event.metaKey) || event.altKey) return null;
    if (event.key === '+' || event.key === '=' || event.code === 'NumpadAdd') return 1;
    if (event.key === '-' || event.key === '_' || event.code === 'NumpadSubtract') return -1;
    return event.key === '0' || event.code === 'Numpad0' ? 0 : null;
  }
  // After a zoom the page point under the pointer stays there. The frame may take its new height a moment later.
  let holdTop = null;
  function shiftPage(by) {
    if (!by) return;
    holdTop = (holdTop?.until > Date.now() ? holdTop.top : scrollY) + by;
    window.scrollTo({top: holdTop, behavior: 'instant'});
    holdTop = {top: holdTop, until: Date.now() + 250};
  }
  // Without a pointer, keep the selected piece in view when the page gets shorter or taller.
  let keepSelection = 0;
  function showSelection() {
    const rect = mode && selected[0]?.isConnected && selected[0].getBoundingClientRect();
    if (!rect?.height) return;
    const gap = ui(12), over = rect.bottom + gap - innerHeight, under = rect.top - gap;
    const by = under < 0 || rect.height + 2 * gap > innerHeight ? under : Math.max(0, over);
    if (by) window.scrollBy({top: by, behavior: 'instant'});
  }
  const scrollRange = () => document.documentElement.scrollHeight - innerHeight;
  let placed = null; // where the other view put this page, so the move is not sent back
  function onScroll() {
    schedule();
    if (!syncScroll) return;
    if (placed !== null && Math.abs(scrollY - placed) < 2) { placed = null; return; }
    placed = null;
    const range = scrollRange();
    if (range > 0) post('dock/scroll', {ratio: Math.max(0, Math.min(1, scrollY / range))});
  }
  function onKey(event) {
    const step = canvasHost || mirror ? zoomStep(event) : null;
    if (step !== null) { swallow(event); post('dock/zoom', {step}); return; }
    const key = event.key.toLowerCase();
    if (canvasHost && !event.isComposing && !event.altKey && (event.ctrlKey || event.metaKey) &&
        (key === 'z' || key === 'y') && !event.composedPath().some(node =>
          node.matches?.('input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],dialog,[aria-modal=true]'))) {
      post('dock/piece-history', { redo: key === 'y' || event.shiftKey });
      swallow(event); return;
    }
    if (event.altKey && event.shiftKey && event.code === 'KeyS') { event.preventDefault(); setMode(!mode); return; }
    if (event.altKey && event.shiftKey && event.code === 'KeyC') { event.preventDefault(); setMode(!commenting, 'comment'); return; }
    if (canvasHost && active() && key === 'n' && !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey && !event.isComposing &&
        !event.composedPath().some(node => node.matches?.('input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox]'))) {
      swallow(event); setMode(false, commenting ? 'comment' : 'select'); return;
    }
    if (!edits?.hit(event) && builder?.shortcut(event)) { swallow(event); return; }
    if (!active() || (edits?.hit(event) && (event.key !== 'Escape' || edits.editing()))) return;
    if (mode && event.altKey && event.key === 'Enter' && selected.length === 1 && edits) {
      swallow(event); edits.focus(); return;
    }
    if (event.key === 'Escape') { swallow(event); setMode(false, commenting ? 'comment' : 'select'); return; }
    if (event.key === 'Tab') {
      swallow(event);
      const list = candidates(); if (!list.length) return;
      focusIndex = (focusIndex + (event.shiftKey ? -1 : 1) + list.length) % list.length;
      hovered = list[focusIndex]; hovered.scrollIntoView?.({block: 'nearest', behavior: reduced() ? 'auto' : 'smooth'}); schedule();
    } else if (event.key === 'Enter' && hovered) { swallow(event); if (commenting) pickForComment(hovered); else choose(hovered, event.shiftKey); }
  }

  // Select and Comment exclude each other: turning one on turns the other off.
  function setMode(on, kind = 'select', modeRequest) {
    if (kind === 'comment') { commenting = Boolean(on); if (commenting) mode = false; } else { mode = Boolean(on); if (mode) commenting = false; }
    ensureLayer();
    if (!active()) hovered = null;
    if (!mode) edits?.leaveMode();
    if (!commenting) draft = null;
    setCursor(active());
    window.__canvasMotionPreview?.hold(active());
    schedule(); report(modeRequest);
    if (mode && waitingRecall) recall(waitingRecall);
  }

  function bringIntoView(node) {
    const landed = node?.getBoundingClientRect();
    if (landed && (landed.bottom < 24 || landed.top > innerHeight - Math.min(landed.height, innerHeight / 3))) {
      node.scrollIntoView({block: landed.height > innerHeight * .8 ? 'start' : 'center', behavior: reduced() ? 'auto' : 'smooth'});
    }
  }

  // The agent's new pieces come into view too, unless the person is doing something on the page.
  let lastTouch = -Infinity;
  for (const type of ['pointerdown', 'keydown', 'wheel', 'touchstart']) {
    addEventListener(type, () => { lastTouch = performance.now(); }, {capture: true, passive: true});
  }

  // The pieces an edit left behind: selected, and in sight. A page that has just loaded gets its mode after the request.
  let waitingRecall = null;
  function recall(data) {
    waitingRecall = null;
    if (data.revision !== revision()) return;
    const nodes = data.selectors.flatMap(selector => { try { return all(selector).slice(0, 1); } catch { return []; } });
    selected = nodes; expired = []; schedule(); report();
    bringIntoView(nodes[0]);
  }

  // A mirror never reports a selection of its own and has no handles. A phone's scroll bar takes no width.
  let mirrorSheet, mirrorKey = '', mirrorHeld = 0;
  function setMirror({pick, selectors, zoom: scale}) {
    mirror = {pick: pick === true};
    syncScroll = true;
    ensureLayer();
    setZoom(scale);
    if (!mirrorSheet) {
      try {
        mirrorSheet = new CSSStyleSheet();
        mirrorSheet.replaceSync('html{scrollbar-width:none!important}');
        document.adoptedStyleSheets = [...document.adoptedStyleSheets, mirrorSheet];
      } catch (_) { /* the page keeps its scroll bar */ }
    }
    selected = (Array.isArray(selectors) ? selectors : []).slice(0, MAX_SELECTION).flatMap(selector => {
      try { return all(String(selector)).slice(0, 1); } catch (_) { return []; }
    });
    if (!mirror.pick) hovered = null;
    setCursor(mirror.pick);
    // A new selection shows here too when the layout of this width leaves it off screen.
    const key = String(selectors), rect = key !== mirrorKey && selected[0]?.getBoundingClientRect();
    mirrorKey = key;
    // The main page may still be scrolling to the piece: its proportion would undo this.
    if (rect?.height) mirrorHeld = Date.now() + 700;
    if (rect?.height && (rect.bottom > innerHeight || rect.top < 0)) {
      const top = Math.round(Math.max(0, Math.min(scrollRange(), scrollY + rect.top - Math.max(ui(24), (innerHeight - rect.height) / 2))));
      if (Math.abs(top - scrollY) >= 1) { placed = top; window.scrollTo({top, behavior: 'instant'}); }
    }
    schedule();
  }

  // A new document (a reload, or the frame replaced after an edit of the layout) gets the selection back: every item is
  // matched against what it was when chosen, and one that no longer identifies an element is reported as expired.
  function restore(items) {
    const found = []; const lost = [];
    for (const item of Array.isArray(items) ? items.slice(0, MAX_SELECTION) : []) {
      if (!item || typeof item !== 'object') continue;
      const element = item.expired ? null : reconcile(item, all);
      if (element && !found.includes(element)) { found.push(element); picked.set(element, {...describeElement(element, env), revision: revision()}); }
      else if (!element) lost.push({tag: item.tag, text: item.text, selector: item.selector, vsrc: item.vsrc || null, own_vsrc: Boolean(item.own_vsrc), index: item.index, parent: item.parent, anchor: item.anchor && typeof item.anchor === 'object' ? item.anchor : {}, revision: item.revision || null, classes: Array.isArray(item.classes) ? item.classes : [], html: '', box: item.box || {x: 0, y: 0, w: 0, h: 0}, computed: {}, same_vsrc_count: 0, vgen: item.vgen || null, expired: true});
    }
    selected = found; expired = lost; ensureLayer(); schedule(); report();
  }

  function onMessage(event) {
    const accepted = gate(hostOrigin, event, window.parent);
    if (accepted === null) return;
    hostOrigin = accepted;
    const data = event.data;
    edits?.message(data);
    if (data.type === 'inspect/report-selection') report();
    if (data.type === 'inspect/site' || data.type === 'inspect/pan') { if (data.type === 'inspect/site') siteMessage = data; site?.message(data); }
    if (data.type === 'inspect/viewport' && Number.isFinite(data.top) && data.bottom > data.top) {
      hostViewport = {top: data.top, bottom: data.bottom, ...(data.right > data.left ? {left: data.left, right: data.right} : {})};
      if (data.reveal && mode && selected[0]) {
        const bounds = [selected[0].getBoundingClientRect(), ...(edits?.handleBounds() || [])];
        const first = Math.min(...bounds.map(rect => rect.top));
        const last = Math.max(...bounds.map(rect => rect.bottom));
        const top = data.top + 8, bottom = data.bottom - 8;
        const delta = first < top || last - first > bottom - top ? first - top : Math.max(0, last - bottom);
        if (Math.abs(delta) > 1) {
          const before = scrollY;
          window.scrollBy({top: delta, behavior: 'instant'});
          const remainder = delta - (scrollY - before);
          if (Math.abs(remainder) > 1) post('dock/reveal-selection', {delta: remainder});
        }
      }
      schedule();
    }
    if (data.type === 'inspect/zoom') { setZoom(data.zoom); if (Number.isFinite(data.shift)) shiftPage(data.shift); if (data.reveal) { keepSelection = Date.now() + 250; showSelection(); } }
    if (data.type === 'inspect/zoom' || data.type === 'inspect/proposals') window.__canvasProposals?.receive(data, post);
    if (data.type === 'inspect/scroll-sync') { syncScroll = data.on === true; placed = null; }
    if (data.type === 'inspect/scroll-to' && syncScroll && Number.isFinite(data.ratio) && Date.now() > mirrorHeld) {
      const top = Math.round(scrollRange() * Math.max(0, Math.min(1, data.ratio)));
      if (Math.abs(top - scrollY) >= 1) { placed = top; window.scrollTo({top, behavior: 'instant'}); }
    }
    if (data.type === 'inspect/mirror') setMirror(data);
    if (data.type === 'inspect/choose' && canvasHost && mode && data.page === pageId() && data.revision === revision()) {
      let found = [];
      try { found = all(String(data.selector)).filter(element => !isOwn(element)); } catch (_) { /* not a selector of this page */ }
      if (found.length === 1) {
        if (data.additive || selected.length !== 1 || selected[0] !== found[0]) choose(found[0], data.additive === true, true);
        found[0].scrollIntoView({block: 'nearest', behavior: 'instant'});
      }
    }
    if (data.type === 'inspect/focus-handle' && canvasHost && mode && selected.length === 1) edits?.focus();
    if (data.type === 'inspect/relative' && mode) builder?.relative(data.direction);
    if (data.type === 'inspect/layer-destination' && canvasHost) {
      const current = mode && data.page === pageId() && data.revision === revision();
      const element = current && listedElements.get(data.id);
      builder?.showDestination(element, data.placement, data.reveal);
    }
    if (data.type === 'inspect/insertion-hint' && canvasHost) {
      const element = mode && data.placement && data.revision === revision() && selected[0];
      builder?.showDestination(element, data.placement, false);
    }
    if (data.type === 'inspect/pick-destination' || data.type === 'inspect/place-component') {
      if (!mode) setMode(true);
      builder?.nextDrop(data);
    }
    if (data.type === 'inspect/layout-target' && canvasHost) {
      // A repeated template, a different page or a newer revision must not redirect an edit.
      const matches = data.revision === revision() && data.page === pageId() && data.vsrc
        ? [...document.querySelectorAll('[data-vsrc]')].filter(el => el.getAttribute('data-vsrc') === data.vsrc) : [];
      const el = matches.length === 1 && matches[0];
      selected = []; expired = [];
      if (el && tagOf(el) === data.tag && !el.closest('[data-vgen]') && el.getClientRects().length) {
        if (!mode) setMode(true);
        choose(el, false, true);
        el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
      } else {
        schedule(); report(); post('dock/layout-missing');
      }
    }
    if (data.type === 'inspect/image-thumbnail' && mode && selected.length === 1 && data.revision === revision()) {
      const image = selected[0];
      if (tagOf(image) !== 'img' || selectorFor(image, env.count) !== data.selector || !image.naturalWidth) return;
      // Only the local inspector receives this thumbnail. Cross-origin images may forbid pixel reads.
      try {
        const canvas = document.createElement('canvas');
        const scale = Math.min(1, 420 / Math.max(image.naturalWidth, image.naturalHeight));
        canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        post('dock/image-thumbnail', { selector: data.selector, revision: revision(), url: canvas.toDataURL() });
      } catch { /* The position controls still work with the grid. */ }
    }
    if (data.type === 'inspect/motion-play' && canvasHost && !commenting) {
      const moving = selected.filter(element => element.isConnected);
      moving[0]?.scrollIntoView?.({block: 'nearest', inline: 'nearest', behavior: 'instant'});
      // The outline and the handles would hide the effect: they come back when it ends or the person clicks.
      const mask = document.createElement('style');
      mask.textContent = ':host{display:none!important}';
      const playing = window.__canvasMotionPreview?.play(moving, data.family);
      if (playing && root && mode) {
        root.append(mask);
        playing.finally(() => { mask.remove(); schedule(); });
      }
    }
    if (data.type === 'inspect/style-preview' && mode) {
      builder?.preview(data.styles, data.phase, data.maxWidth);
      if (data.phase === 'cancel') { schedule(); report(); }
    }
    if (data.type === 'inspect/palette') {
      if (data.component && !mode && data.phase !== 'cancel') setMode(true);
      builder?.setPalette(data.component, data.point, data.phase);
    }
    if (data.type === 'inspect/append-piece') {
      if (!mode) setMode(true);
      builder?.append(data.component);
    }
    if (data.type === 'inspect/recall' && Array.isArray(data.selectors)) {
      if (mode) recall(data);
      else waitingRecall = data;
    }
    if (data.type === 'inspect/edits-config') {
      hostLanguage = data.lang;
      hostTheme = data.theme;
      edits?.setLanguage(hostLanguage);
      edits?.setTheme(hostTheme);
      schedule();
    } else if (data.type === 'inspect/hello') {
      canvasHost = data.canvas === true;
      window.__canvasMotionPreview?.settle(active());
      const message = snapshot(); lastRevision = message.revision;
      publishContext(message.selection); post('dock/inspector-ready', message);
    }
    else if (data.type === 'inspect/read-start' && typeof data.id === 'string') {
      const node = document.querySelector('script#pulso-v1, script#estancia-v1');
      try {
        const {saved_settings, start_settings} = node.vitruviusStart();
        post('dock/result', {id: data.id, ok: true, result: {revision: revision(), saved_settings, start_settings}});
      } catch {
        post('dock/result', {id: data.id, ok: false, error: {code: 'no_start', message: 'No starting state.'}});
      }
    }
    else if (data.type === 'inspect/measure' && typeof data.id === 'string') {
      const selection = [];
      for (const selector of data.selectors || []) {
        let matches;
        try { matches = all(selector); } catch { continue; }
        if (matches.length === 1 && matches[0].getClientRects().length) {
          selection.push({...describeElement(matches[0], env), ...lookOf(matches[0]), selector, revision: revision()});
        }
      }
      if (data.reveal === true && performance.now() - lastTouch > 4000) bringIntoView(selection[0] && all(selection[0].selector)[0]);
      post('dock/result', {id: data.id, ok: true, result: {selection}});
    }
    else if (data.type === 'inspect/read-selection' && typeof data.id === 'string') {
      if (selected.length && (revision() !== lastRevision || selected.some(element => !element.isConnected))) settle();
      const selection = exposesSelection() ? snapshot().selection : [];
      post('dock/result', { id: data.id, ok: true, result: { selection, revision: revision(),
        updated_ts: exposesSelection() ? updatedTs : null } });
    }
    else if (data.type === 'inspect/mode') setMode(data.on, data.kind === 'comment' ? 'comment' : 'select', data.mode_request);
    else if (data.type === 'inspect/begin-area' && canvasHost && mode) areaCandidates = visibleAreaCandidates();
    else if (data.type === 'inspect/cancel-area' && canvasHost) areaCandidates = null;
    else if (data.type === 'inspect/select-area' && canvasHost && mode) chooseArea(data);
    else if (data.type === 'inspect/pick' && active() && Number.isFinite(data.x) && Number.isFinite(data.y) &&
      data.x >= 0 && data.y >= 0 && data.x < innerWidth && data.y < innerHeight) {
      pickElement(selectionAt({clientX: data.x, clientY: data.y}), data.additive === true);
    }
    else if (data.type === 'inspect/elements') {
      if (Number.isSafeInteger(data.limit)) layerLimit = Math.max(layerLimit, data.limit);
      listRequested = true; listKey = ''; scheduleElements();
    } else if (data.type === 'inspect/element-select' && data.page === pageId() && data.revision === revision()) {
      const element = listedElements.get(data.id);
      if (element?.isConnected && element.getClientRects().length) {
        if (!exposesSelection()) { selected = []; expired = []; }
        if (!mode) setMode(true);
        choose(element, data.additive === true, true);
        if (selected.includes(element)) element.scrollIntoView?.({block: 'nearest', behavior: reduced() ? 'auto' : 'smooth'});
      } else scheduleElements();
    } else if (data.type === 'inspect/pins') {
      const states = ['pending', 'seen', 'answered', 'resolved', 'dismissed']; const text = value => (typeof value === 'string' ? value : '');
      pins = (Array.isArray(data.pins) ? data.pins : []).slice(0, MAX_PINS).filter(pin => pin && typeof pin.id === 'string' && Number.isInteger(pin.n))
        .map(pin => ({id: pin.id, n: pin.n, status: states.includes(pin.status) ? pin.status : 'pending', selector: text(pin.selector), vsrc: text(pin.vsrc),
          own_vsrc: pin.own_vsrc === true, tag: text(pin.tag), text: text(pin.text), revision: text(pin.revision),
          attrs: pin.attrs && typeof pin.attrs === 'object' ? Object.fromEntries(IDENTITY_ATTRS.filter(name => typeof pin.attrs[name] === 'string').map(name => [name, pin.attrs[name]])) : {},
          parent: typeof pin.parent === 'string' ? pin.parent : undefined, index: Number.isInteger(pin.index) ? pin.index : 0}));
      ensureLayer(); anchorKey = ''; schedule();
    }
    else if (data.type === 'inspect/draft-clear') { draft = null; schedule(); }
    else if (data.type === 'inspect/pin-navigate' && typeof data.page === 'string' && data.page.startsWith('/')) {
      const target = new URL(data.page, location.origin);
      if (target.origin === location.origin && target.pathname + target.search !== pageId()) location.assign(target.href);
    } else if (data.type === 'inspect/pin-focus') {
      const pin = pins.find(entry => entry.id === data.id);
      const now = revision();
      const found = pin && locatePin(pin, all, now, verifiedTextEdits(now));
      post('dock/comment-jump', {id: data.id, found: Boolean(found?.element)});
      if (found && found.element) { found.element.scrollIntoView?.({block: 'center', behavior: reduced() ? 'auto' : 'smooth'}); flash = pin.id; clearTimeout(flashTimer); flashTimer = setTimeout(() => { flash = ''; schedule(); }, 1600); schedule(); }
    }
    else if (data.type === 'inspect/clear') { selected = []; expired = []; schedule(); report(); }
    else if (data.type === 'inspect/dismiss') { const at = Number(data.index); if (Number.isInteger(at) && at >= 0 && at < expired.length) { expired.splice(at, 1); report(); } }
    else if (data.type === 'inspect/remove') { const at = Number(data.index); if (Number.isInteger(at) && at >= 0 && at < selected.length) { selected.splice(at, 1); schedule(); report(); } }
    else if (data.type === 'inspect/restore') restore(data.items);
  }
  document.addEventListener('mousemove', onMove, true);
  document.addEventListener('mouseout', event => { if (!event.relatedTarget) updateHover(null); }, true);
  window.addEventListener('blur', () => updateHover(null));
  window.addEventListener('click', onClick, true);
  for (const type of ['mousedown', 'mouseup', 'pointerdown', 'pointerup', 'submit', 'dblclick', 'auxclick', 'contextmenu']) window.addEventListener(type, onBlock, true);
  document.addEventListener('keydown', onKey, true);
  for (const event of ['transitionend', 'transitioncancel']) document.addEventListener(event, e => {
    if (canvasHost && mode && selected.includes(e.target) && surfaceTransition(e.propertyName)) report();
  });
  window.addEventListener('wheel', onWheel, {passive: false, capture: true});
  window.addEventListener('scroll', event => { if (event.target === document) onScroll(); else schedule(); }, true);
  window.addEventListener('resize', () => {
    if (holdTop?.until > Date.now()) window.scrollTo({top: holdTop.top, behavior: 'instant'});
    else if (keepSelection > Date.now()) showSelection();
    schedule(); scheduleElements();
  });
  document.fonts?.addEventListener('loadingdone', schedule);
  // Send the updated selection before the refresh acknowledges the rendered revision.
  window.addEventListener('vitruvius:preview-updated', () => { if (selected.length) settle(); });
  window.__vitruviusInspector = {version: 1, core};
  function start() {
    // The proxy registers input capture during parsing. Wait for the complete DOM and preview metadata before talking to Canvas.
    window.addEventListener('message', onMessage);
    // Reattach a removed layer and reconcile the selection when the page or served revision changes.
    new MutationObserver(() => {
      if (layer && !layer.isConnected) document.documentElement.appendChild(layer);
      if ((selected.length || pins.length || draft) && !watcher) watcher = requestAnimationFrame(() => {
        watcher = 0;
        if (draft && !draft.isConnected) draft = null;
        if (selected.length && (selected.some(element => !element.isConnected) || revision() !== lastRevision)) settle();
        if (pins.length || draft) schedule();
      });
    }).observe(document.documentElement, {
      childList: true, characterData: true, subtree: true, attributes: true,
      attributeFilter: ['content', 'aria-label', 'aria-labelledby', 'role', 'alt', 'id', 'for'],
    });
    new MutationObserver(() => {
      scheduleElements();
      if (hovered || selected.length || draft) schedule();
    }).observe(document.documentElement, {
      childList: true, characterData: true, subtree: true, attributes: true,
      attributeFilter: ['content', 'class', 'style', 'hidden', 'aria-label', 'alt', 'title', 'id', 'open'],
    });
    try { const ancestor = location.ancestorOrigins && location.ancestorOrigins[0]; if (ancestor) { hostOrigin = ancestor; post('dock/inspector-ready', snapshot()); } } catch (_) { /* the host will say hello */ }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {once: true});
  else start();
})();
