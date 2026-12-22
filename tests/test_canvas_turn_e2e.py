"""End to end: what the assistant's turn edits and what it is told about it.

They run wherever there is a browser (``VITRUVIUS_BROWSER_TESTS=0`` leaves them out) and the built client is in ``vitruvius_hoard/static``."""
import json
import threading
import urllib.error

import pytest

from test_canvas_copilot_e2e import FILE, call, instance, pytestmark  # noqa: F401 - the running app and its skip marks
from test_canvas_desk_e2e import TOP, agent, in_background

TOOL = "mcp__vitruvius__app_project_canvas_operate"


def test_a_turn_edits_what_was_selected_and_says_when_it_does_not_show(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url, world = instance["url"], instance["world"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Turno", "template": "custom", "lang": "es", "files": {FILE: (
        '<style>#fixed{background:#fff!important;border:1px solid #000!important;box-shadow:none!important;'
        'backdrop-filter:none!important}button,#fixed{padding:20px;margin:40px}</style><main><button id="save">Guardar</button>'
        '<button id="cancel">Cancelar</button><div id="fixed">Aviso</div></main>')}})["id"]
    call(f"{api}/{project}/preview", method="POST", body={"operation": "start"})
    call(f"{api}/{project}/agent-edits", method="POST", body={"mode": "direct"})   # proposed edits have their own tests
    moved, results = threading.Event(), []

    def turn(endpoint, handler, body):
        """The assistant edits «this» twice, and by then the person has selected something else."""
        world.start_stream(handler, "run-this")
        world.emit(handler, {"type": "delta", "delta": "Voy."})
        assert moved.wait(60)
        for operation in ({"op": "material", "value": "glass"}, {"op": "shape", "value": "pill"}):
            results.append(agent(instance, "app_project_canvas_operate", id=project, operations=[operation], lang="es"))
            world.emit(handler, {"type": "tool_output", "tool": TOOL, "call_id": f"c{len(results)}", "exit_code": 0,
                                 "output": json.dumps(results[-1])})
        world.emit(handler, "[DONE]")

    world.turn = turn
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="es-ES")
            page.add_init_script("localStorage.setItem('vitruvius-lang', 'es')")
            page.goto(f"{url}/design/#/canvas/{project}")
            frame = page.frame_locator(TOP)
            save, cancel, fixed = (frame.locator(name) for name in ("#save", "#cancel", "#fixed"))
            chat = page.locator("#canvas-conversation faustus-chat")
            ended = 0

            def ask(piece, text, wait=True):
                nonlocal ended
                piece.click()
                page.get_by_role("tab", name="Conversación").click()
                chat.get_by_role("textbox", name="Mensaje").fill(text)
                chat.get_by_role("button", name="Enviar").click()
                ended += 1
                if wait:
                    expect(chat).to_have_attribute("data-ended", str(ended), timeout=60000)

            expect(save).to_be_visible(timeout=15000)
            ask(save, "Dale un aire más cuidado, como te parezca mejor.", wait=False)
            expect(chat.get_by_role("log")).to_contain_text("Voy.", timeout=30000)
            cancel.click()
            page.wait_for_timeout(800)          # the new selection reaches the app
            moved.set()
            expect(chat).to_have_attribute("data-ended", "1", timeout=60000)
            assert [item["verified"]["changed_on_screen"] for item in results] == [True, True], results
            expect(save).to_have_css("border-top-left-radius", "999px")
            expect(save).not_to_have_css("backdrop-filter", "none")
            expect(cancel).to_have_css("backdrop-filter", "none")
            assert cancel.get_attribute("style") is None

            # With no turn under way, an agent's «this» is the live selection, which the turn's edits have not moved.
            result = in_background(page, lambda: agent(instance, "app_project_canvas_operate", id=project, lang="es",
                                                       operations=[{"op": "material", "value": "paper"}]))
            assert result["targets"] == ['[id="cancel"]'] and result["verified"]["changed_on_screen"], result
            expect(cancel).not_to_have_css("box-shadow", "none")

            # Nor does it fall back to the piece of a turn that ended: with nothing selected there is no «this».
            page.get_by_role("button", name="Navegar", exact=True).click()
            page.wait_for_timeout(800)
            with pytest.raises(urllib.error.HTTPError) as refused:
                agent(instance, "app_project_canvas_operate", id=project, lang="es", operations=[{"op": "shape", "value": "pill"}])
            assert "Selecciona" in refused.value.read().decode("utf-8")
            page.get_by_role("button", name="Seleccionar", exact=True).click()

            # The page's own rules win over the material: the conversation and the tool both say so.
            chat.evaluate("""el => { window.__replies = []; el.addEventListener('faustus:event', event =>
                event.detail.type === 'response_replace' && window.__replies.push(event.detail.text)); }""")
            ask(fixed, "de cristal")
            (reply,) = page.evaluate("window.__replies")
            assert "se ve igual que antes" in reply, reply
            result = in_background(page, lambda: agent(instance, "app_project_canvas_operate", id=project, lang="es",
                                                       targets=["#fixed"], operations=[{"op": "material", "value": "metal"}]))
            assert result["changed"] and result["verified"]["changed_on_screen"] is False
            assert "se ve igual que antes" in result["verified"]["note"]

            # With the app in English the reply is in English too.
            spoken = in_background(page, lambda: call(f"{api}/{project}/canvas/order", method="POST", headers={"Origin": url},
                                                      body={"text": "de papel", "lang": "en", "apply": True}))
            assert spoken["reply"].startswith("Applied to the container “Aviso” (now in paper material), but in the preview it looks"), spoken
        finally:
            browser.close()
