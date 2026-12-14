"""Regression coverage for the preview bridge and the real Chromium Tab walk."""
import os
from pathlib import Path

import pytest

from vitruvius_hoard.keyboard import walk
from vitruvius_hoard.hoard_link.app_bridge import BRIDGE_JS


pytestmark = pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1",
                                reason="Set VITRUVIUS_BROWSER_TESTS=1 to run the Chrome regression tests")

ORIGIN = "https://preview.interactions.invalid"
SCRIPT = Path(__file__).resolve().parents[1] / "vitruvius_hoard" / "preview_scripts" / "preview-refresh.js"


@pytest.fixture
def page():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--use-angle=swiftshader"])
        try:
            yield browser.new_page(viewport={"width": 390, "height": 850})
        finally:
            browser.close()


def preview_frame(page, *, tail="", extra=""):
    view = {"revision": "before", "template": "Antes", "extra": extra, "tail": tail}
    script = SCRIPT.read_text(encoding="utf-8")

    def route(request):
        url = request.request.url
        if url == ORIGIN + "/":
            return request.fulfill(content_type="text/html", body='<iframe src="/preview"></iframe>')
        if url == ORIGIN + "/assistant.css":
            return request.fulfill(content_type="text/css", body="main { color: rgb(25, 65, 105) }")
        if url == ORIGIN + "/assistant.js":
            return request.fulfill(content_type="application/javascript",
                                   body="window.assistantStarts = (window.assistantStarts || 0) + 1")
        if url != ORIGIN + "/preview":
            return request.abort()
        body = f"""<!doctype html><meta name="hoard-bridge-namespace" content="vitruvius"><meta name="hoard-bridge-source-attribute" content="data-vsrc">
          <meta name="vitruvius-preview-revision" content="{view['revision']}">
          <main id="schedule" data-vsrc="pages/index.html:1:1">
            <template id="entry" data-vsrc="pages/index.html:2:1"><p>{view['template']}</p>
              <script>window.inertScriptRan = true;</script>
            </template>
            <section id="first" data-vsrc="pages/index.html:5:1">Programa</section>
            <input id="draft" aria-label="Borrador" data-vsrc="pages/index.html:7:1" {view.get('draft_attrs', '')}>
            {view['extra']}
          </main>{view['tail']}<script>{script}</script>"""
        return request.fulfill(content_type="text/html", body=body, headers={"X-Vitruvius-Revision": view["revision"]})

    page.route("**/*", route)
    page.goto(ORIGIN + "/", wait_until="load")
    iframe = page.locator("iframe").element_handle()
    frame = iframe.content_frame()
    frame.locator("#schedule").wait_for()
    frame.evaluate("() => window.documentStamp = 'original'")

    def message(type_, **kwargs):
        return page.evaluate("""message => new Promise((resolve, reject) => {
          const frame = document.querySelector('iframe').contentWindow;
          const timer = setTimeout(() => reject(new Error(message.type)), 6000);
          function receive(event) {
            if (event.source !== frame || event.data?.type !== message.type + '/result') return;
            clearTimeout(timer);
            window.removeEventListener('message', receive);
            resolve(event.data.result);
          }
          window.addEventListener('message', receive);
          frame.postMessage(message, location.origin);
        })""", {"type": type_, "hoardDock": 1, "request": "test", **kwargs})

    assert message("canvas/state")["route"] == "/preview"

    def refresh(previous, next_, **values):
        view.update(values, revision=next_)
        return message("canvas/refresh", mode="html", change={
            "previous_revision": previous, "revision": next_, "files": ["pages/index.html"],
        })

    return frame, refresh


def test_section_appended_beside_template_preserves_the_document(page):
    frame, refresh = preview_frame(page)
    draft = frame.locator("#draft")
    draft.fill("Working copy")
    draft.evaluate("""el => {
      window.original = el;
      el.setSelectionRange(1, 4, 'backward');
      el.addEventListener('input', () => el.dataset.seen = el.value);
    }""")
    result = refresh("before", "after", extra='<section id="booking" data-vsrc="pages/index.html:6:1">Reserva</section>')
    assert result["applied"]
    assert frame.locator("#booking").inner_text() == "Reserva"
    assert frame.evaluate("window.documentStamp") == "original"
    assert frame.evaluate("Boolean(window.inertScriptRan)") is False
    assert frame.locator('meta[name="vitruvius-preview-revision"]').get_attribute("content") == "after"
    original = '<section id="booking" data-vsrc="pages/index.html:6:1">Reserva</section>'
    duplicate = '<section id="booking-copy" data-vsrc="pages/index.html:6:55">Reserva</section>'
    assert refresh("after", "copied", extra=original + duplicate)["applied"]
    assert frame.locator("#booking + #booking-copy").count() == 1
    assert refresh("copied", "removed", extra=duplicate)["applied"]
    assert frame.locator("#booking").count() == 0
    assert refresh("removed", "restored", extra=original + duplicate)["applied"]
    assert frame.locator("#booking + #booking-copy").count() == 1
    assert draft.evaluate("""el => [el === window.original, el === document.activeElement,
      el.value, el.selectionStart, el.selectionEnd, el.selectionDirection]""") == [
        True, True, "Working copy", 1, 4, "backward"]
    draft.fill("Updated")
    assert draft.get_attribute("data-seen") == "Updated"


def test_inserting_and_removing_a_top_level_piece_preserves_the_adjacent_form(page):
    frame, refresh = preview_frame(page)
    draft = frame.locator("#draft")
    draft.fill("Top-level draft")
    draft.evaluate("el => window.original = el")
    button = '<button data-vid="action" data-vsrc="pages/index.html:12:1">Action</button>'
    assert refresh("before", "inserted", tail=button)["applied"]
    assert frame.locator("main + button").inner_text() == "Action"
    assert refresh("inserted", "deleted", tail="")["applied"]
    assert frame.locator("main + button").count() == 0
    assert draft.evaluate("el => el === window.original && el === document.activeElement")
    assert draft.input_value() == "Top-level draft"


def test_text_refresh_keeps_the_live_control_and_its_children(page):
    original = ('<button id="save" data-vsrc="pages/index.html:8:1">Save '
                '<span data-vsrc="pages/index.html:8:40">3</span> items</button>')
    edited = original.replace("Save ", "Store ").replace("items", "tickets").replace(":8:40", ":8:41")
    frame, refresh = preview_frame(page, extra=original)
    button = frame.locator("#save")
    button.evaluate("""el => {
      window.saved = el;
      window.count = el.firstElementChild;
      window.count.textContent = '7';
      el.focus();
      el.onclick = () => el.dataset.label = el.textContent;
      el.addEventListener('click', () => el.dataset.clicks = Number(el.dataset.clicks || 0) + 1);
    }""")
    for previous, revision, html, label, clicks in [
        ("before", "after", edited, "Store 7 tickets", "1"),
        ("after", "undo", original, "Save 7 items", "2"),
        ("undo", "redo", edited, "Store 7 tickets", "3"),
    ]:
        result = refresh(previous, revision, extra=html)
        assert result["applied"] and "#save" in result["targets"]["selectors"]
        assert button.evaluate("""el => el === window.saved && el === document.activeElement &&
          el.firstElementChild === window.count""")
        assert button.locator("span").get_attribute("data-vsrc") in html
        button.click()
        assert button.get_attribute("data-label") == label
        assert button.get_attribute("data-clicks") == clicks


@pytest.mark.parametrize("prefix", ["text", "element"])
def test_text_refresh_preserves_runtime_prefixes(page, prefix):
    button = '<button id="save" data-vsrc="pages/index.html:8:1">Save</button>'
    frame, refresh = preview_frame(page, extra=button)
    control = frame.locator("#save")
    control.evaluate("""(el, kind) => {
      window.saved = el;
      const prefix = kind === 'text' ? document.createTextNode('') : document.createElement('span');
      prefix.textContent = '3: ';
      el.prepend(prefix);
      el.focus();
      el.onclick = () => prefix.textContent = '4: ';
    }""", prefix)
    assert refresh("before", "after", extra=button.replace("Save", "Store"))["applied"]
    assert control.text_content() == "3: Store"
    assert control.evaluate("el => el === window.saved && el === document.activeElement")
    control.click()
    assert control.text_content() == "4: Store"
    assert refresh("after", "undo", extra=button)["applied"]
    assert control.text_content() == "4: Save"


def test_text_refresh_keeps_a_button_when_the_label_is_cleared(page):
    empty = '<button aria-label="Save" data-vsrc="pages/index.html:8:1"></button>'
    frame, refresh = preview_frame(page, extra=empty)
    button = frame.locator("button")
    button.evaluate("el => window.saved = el")
    assert refresh("before", "after", extra=empty.replace("</button>", "Save &amp; exit</button>"))["applied"]
    assert button.text_content() == "Save & exit"
    assert refresh("after", "undo", extra=empty)["applied"]
    assert button.evaluate("el => el === window.saved && !el.hasChildNodes()")


def test_styling_a_live_control_preserves_its_listener_value_and_runtime_style(page):
    frame, refresh = preview_frame(page, tail="<script>document.getElementById('draft').setAttribute('aria-invalid', 'false')</script>")
    field = frame.locator("#draft")
    field.fill("Working copy")
    field.evaluate("""el => {
      window.originalField = el;
      el.style.setProperty('--runtime', '2');
      el.addEventListener('input', () => el.dataset.valid = String(el.value === 'Updated'));
    }""")
    result = refresh("before", "painted", draft_attrs='data-vid="field" style="background:var(--tint, teal);padding:4px"')
    assert result["applied"]
    assert field.evaluate("el => el === window.originalField && el === document.activeElement")
    assert field.input_value() == "Working copy"
    assert field.get_attribute("aria-invalid") == "false"
    assert field.get_attribute("data-vid") == "field"
    assert field.evaluate("el => el.style.getPropertyValue('--runtime')") == "2"
    assert field.evaluate("el => el.style.background") == "var(--tint, teal)"
    field.fill("Updated")
    assert field.get_attribute("data-valid") == "true"
    assert refresh("painted", "cleared", draft_attrs='style="padding:8px"')["applied"]
    assert field.get_attribute("data-vid") is None
    assert field.evaluate("el => [el.style.background, el.style.padding, el.style.getPropertyValue('--runtime')]") == ["", "8px", "2"]


@pytest.mark.parametrize(("initially_keyed", "move_mode"), [(True, "native"), (False, "native"),
                                                             (True, "fallback"), (True, "collapsed")])
def test_reparent_and_reorder_keep_the_live_field_and_its_focus(page, initially_keyed, move_mode):
    def panels(left, right):
        return (f'<section id="left" data-vsrc="pages/index.html:8:1">{left}</section>'
                f'<section id="right" data-vsrc="pages/index.html:10:1">{right}</section>')

    def field(line, keyed=True):
        identity = ' data-vid="note"' if keyed else ""
        return f'<input aria-label="Note"{identity} data-vsrc="pages/index.html:{line}:2">'

    button = '<button id="save" data-vsrc="pages/index.html:11:2">Save</button>'
    frame, refresh = preview_frame(page, extra=panels("A " + field(9, initially_keyed) + " B", button))
    if move_mode == "fallback":
        frame.evaluate("() => { Element.prototype.moveBefore = undefined }")
    elif move_mode == "collapsed":
        frame.evaluate("""() => {
          const move = Element.prototype.moveBefore;
          Element.prototype.moveBefore = function (child, anchor) {
            move.call(this, child, anchor);
            if (child.contains(document.activeElement)) document.activeElement.setSelectionRange(0, 0, 'forward');
          };
        }""")
    control = frame.get_by_role("textbox", name="Note")
    control.fill("Work in progress")
    control.evaluate("""el => {
      window.original = el;
      el.setSelectionRange(2, 7, 'backward');
      el.addEventListener('input', () => el.dataset.seen = el.value);
    }""")
    for previous, revision, markup, index in [
        ("before", "nested", panels("A  B", button + field(12)), 1),
        ("nested", "reordered", panels("A  B", field(13) + button), 0),
        ("reordered", "returned", panels("A " + field(9, initially_keyed) + " B", button), 0),
    ]:
        assert refresh(previous, revision, extra=markup)["applied"]
        parent = "#left" if revision == "returned" else "#right"
        assert frame.locator(parent).locator(":scope > *").nth(index).get_attribute("aria-label") == "Note"
        assert control.evaluate("""el => [el === window.original, el === document.activeElement,
          el.value, el.selectionStart, el.selectionEnd, el.selectionDirection]""") == [
            True, True, "Work in progress", 2, 7, "backward"]
        assert frame.locator("#left").text_content() == "A  B"
    control.fill("Edited")
    assert control.get_attribute("data-seen") == "Edited"


def test_template_contents_are_refreshed_and_stay_inert(page):
    frame, refresh = preview_frame(page)
    frame.locator("#draft").fill("Pendiente")
    result = refresh("before", "after", template="Después")
    assert result["applied"]
    assert frame.locator("#entry").evaluate("template => template.content.querySelector('p').textContent") == "Después"
    assert frame.locator("#draft").input_value() == "Pendiente"
    assert frame.evaluate("window.documentStamp") == "original"
    assert frame.evaluate("Boolean(window.inertScriptRan)") is False

    blocked = refresh("after", "script", extra='<script data-vsrc="pages/index.html:6:1">window.activeScriptRan = true</script>')
    assert not blocked["applied"]
    assert frame.evaluate("Boolean(window.activeScriptRan)") is False


def test_section_before_assistant_assets_refreshes_without_document_loads(page):
    def assistant_block(line, *, href="/assistant.css", src="/assistant.js", style="main { margin: 1rem }"):
        return f"""
          <link id="assistant-sheet" rel="stylesheet" href="{href}" data-vsrc="pages/index.html:{line}:1">
          <span hidden data-voice-assistant data-vsrc="pages/index.html:{line + 1}:1"></span>
          <script id="assistant-module" type="module" src="{src}" data-vsrc="pages/index.html:{line + 2}:1"></script>
          <style id="assistant-style" data-vsrc="pages/index.html:{line + 3}:1">{style}</style>"""

    frame, refresh = preview_frame(page, tail=assistant_block(10))
    full_document_loads = []
    page.on("framenavigated", lambda loaded: full_document_loads.append(loaded.url))
    selector = "#assistant-sheet, #assistant-module, #assistant-style"
    frame.evaluate("selector => { window.assistantAssets = [...document.querySelectorAll(selector)] }", selector)
    assert frame.evaluate("window.assistantStarts") == 1

    section = '<section id="booking" data-vsrc="pages/index.html:8:1">Reserva</section>'
    result = refresh("before", "after", extra=section, tail=assistant_block(11))
    assert result["applied"]
    assert frame.locator("#booking").inner_text() == "Reserva"
    assert frame.evaluate("window.documentStamp") == "original"
    assert len(full_document_loads) == 0
    assert frame.locator(selector).evaluate_all(
        "(nodes) => nodes.every((node, index) => node === window.assistantAssets[index])"
    )
    assert frame.evaluate("window.assistantStarts") == 1
    assert frame.locator("#assistant-sheet").get_attribute("data-vsrc") == "pages/index.html:11:1"
    assert frame.locator("#assistant-module").get_attribute("data-vsrc") == "pages/index.html:13:1"
    assert frame.locator("#assistant-style").get_attribute("data-vsrc") == "pages/index.html:14:1"
    assert frame.locator('meta[name="vitruvius-preview-revision"]').get_attribute("content") == "after"

    for change in ({"href": "/other.css"}, {"src": "/other.js"}, {"style": "main { margin: 2rem }"}):
        blocked = refresh("after", "asset-change", extra=section, tail=assistant_block(12, **change))
        assert not blocked["applied"]
        assert frame.locator("#assistant-sheet").get_attribute("data-vsrc") == "pages/index.html:11:1"
        assert frame.locator('meta[name="vitruvius-preview-revision"]').get_attribute("content") == "after"


def test_date_focus_segments_do_not_end_the_tab_walk(page):
    page.set_content("""<!doctype html><html lang="es"><style>
      :focus-visible {outline: 4px solid #365993}
      </style><form>
      <label>Concierto <input id="concierto"></label>
      <label>Fecha <input id="fecha" type="date"></label>
      <label>Plazas <input id="plazas" type="number"></label>
      <label>Grupo <input id="grupo"></label>
      <button id="pedir">Pedir reserva</button>
      </form></html>""")
    result = walk(page)
    assert result["complete"] and result["unreached"] == []
    assert [s["label"] for s in result["stops"]] == [
        "input#concierto", "input#fecha", "input#plazas", "input#grupo", "button#pedir",
    ]
    assert all(s["ring"] for s in result["stops"])

def test_identically_named_date_fields_remain_distinct_when_focus_wraps(page):
    page.set_content("""<!doctype html><form>
      <input type="date" aria-label="Fecha" name="salida">
      <input type="date" aria-label="Fecha" name="regreso">
      <button id="pedir">Pedir reserva</button>
      </form><script>
        document.querySelector('button').addEventListener('keydown', event => {
          if (event.key !== 'Tab') return;
          event.preventDefault();
          document.querySelector('input').focus();
        });
      </script>""")
    result = walk(page)
    assert result["complete"] and result["unreached"] == []
    assert [(stop["label"], stop["name"], stop["mark"]) for stop in result["stops"]] == [
        ("input", "Fecha", "1"),
        ("input", "Fecha", "2"),
        ("button#pedir", "Pedir reserva", "3"),
    ]


def test_highlight_finds_svg_and_figure_by_accessible_name(page):
    title = "Lámpara Lumbre: globo de vidrio sobre pie de latón"
    preview = f"""<!doctype html><meta charset="utf-8"><main>
      <figure aria-label="Producto principal">
        <svg role="img" aria-labelledby="piece-title" aria-label="Fallback" width="100" height="80">
          <title id="piece-title">{title}</title><circle cx="40" cy="40" r="30"/>
        </svg>
      </figure>
      <svg width="80" height="60"><title>Detalle del latón</title><rect width="40" height="40"/></svg>
      <svg hidden style="display:none" width="80" height="60"><title>{title}</title></svg>
    </main><script>{BRIDGE_JS}</script>"""

    def route(request):
        if request.request.url == ORIGIN + "/":
            return request.fulfill(content_type="text/html", body='<iframe src="/preview" width="370" height="640"></iframe>')
        if request.request.url == ORIGIN + "/preview":
            return request.fulfill(content_type="text/html; charset=utf-8", body=preview)
        return request.abort()

    page.emulate_media(reduced_motion="reduce")
    page.route("**/*", route)
    page.goto(ORIGIN + "/", wait_until="load")

    def highlight(label):
        return page.evaluate("""label => new Promise((resolve, reject) => {
          const frame = document.querySelector("iframe").contentWindow;
          const timer = setTimeout(() => reject(new Error(label)), 6000);
          function receive(event) {
            if (event.source !== frame || event.data?.type !== "dock/result" || event.data.id !== "highlight") return;
            clearTimeout(timer);
            window.removeEventListener("message", receive);
            resolve(event.data);
          }
          window.addEventListener("message", receive);
          frame.postMessage({hoardDock: 1, type: "dock/hello", host: "faustus"}, location.origin);
          frame.postMessage({hoardDock: 1, type: "dock/call", id: "highlight", tool: "app_highlight",
            args: {label, note: "Pieza de la página"}}, location.origin);
        })""", label)

    for name in (title, "Detalle del latón", "Producto principal"):
        reply = highlight(name)
        assert reply["ok"], (name, reply.get("error"))
        assert reply["result"]["highlighted"] == name
