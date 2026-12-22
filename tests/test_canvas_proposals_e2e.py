"""End to end: what a turn of the conversation changes waits on the page until the person decides.

They run wherever there is a browser (``VITRUVIUS_BROWSER_TESTS=0`` leaves them out) and the built client is in ``vitruvius_hoard/static``."""
import json

from test_canvas_copilot_e2e import FILE, call, instance, pytestmark  # noqa: F401 - the running app and its skip marks
from test_canvas_desk_e2e import TOP, agent

PAGE = ('<main style="padding:40px"><h1 id="title">Pedidos</h1><p id="lead">Todo lo que sale esta semana.</p>'
        '<button id="save" style="padding:12px 20px">Guardar</button> <button id="cancel" style="padding:12px 20px">Cancelar</button></main>')


def test_a_turn_proposes_and_the_person_keeps_one_and_discards_another(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url, world = instance["url"], instance["world"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Pedidos", "template": "custom", "lang": "es", "files": {FILE: PAGE}})
    ident, first = project["id"], project["revision"]
    call(f"{api}/{ident}/preview", method="POST", body={"operation": "start"})
    results = []

    def turn(endpoint, handler, body):
        """The assistant works as always: it does not know that its edits wait."""
        world.start_stream(handler, "run-propose")
        for name, args in (("app_project_canvas_operate", {"targets": ['[id="save"]'], "operations": [{"op": "style", "styles": {"background": "rgb(138, 75, 47)", "color": "rgb(255, 255, 255)"}}]}),
                           ("app_project_patch", {"file": FILE, "old": "Todo lo que sale esta semana.", "new": "Doce encargos hasta el viernes."}),
                           ("app_project_canvas_operate", {"targets": ['[id="cancel"]'], "operations": [{"op": "delete"}]})):
            results.append(agent(instance, name, id=ident, expected_revision=first, lang="es", **args))
            world.emit(handler, {"type": "tool_output", "tool": "mcp__vitruvius__" + name, "call_id": f"c{len(results)}", "exit_code": 0, "output": json.dumps(results[-1])})
        world.emit(handler, {"type": "delta", "delta": "Listo."})
        world.emit(handler, "[DONE]")

    world.turn = turn
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="es-ES")
            page.add_init_script("localStorage.setItem('vitruvius-lang', 'es')")
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"{url}/design/#/canvas/{ident}")
            frame = page.frame_locator(TOP)
            save, cancel, lead = (frame.locator(name) for name in ("#save", "#cancel", "#lead"))
            expect(save).to_be_visible(timeout=20000)
            page.get_by_role("tab", name="Conversación").click()
            chat = page.locator("#canvas-conversation faustus-chat")
            chat.get_by_role("textbox", name="Mensaje").fill("Que se vea qué hay que hacer")
            chat.get_by_role("button", name="Enviar").click()
            expect(chat).to_have_attribute("data-ended", "1", timeout=60000)

            # Nothing reached the project, and the three changes are on the page.
            assert all(r.get("proposal") for r in results), [sorted(r) for r in results]
            assert call(f"{api}/{ident}")["revision"] == first
            expect(page.get_by_text("propone 3 cambios")).to_be_visible(timeout=20000)
            expect(save).to_have_css("background-color", "rgb(138, 75, 47)", timeout=15000)
            expect(lead).to_have_text("Doce encargos hasta el viernes.")
            page.get_by_role("button", name="Antes", exact=True).first.click()
            expect(lead).to_have_text("Todo lo que sale esta semana.")
            expect(save).not_to_have_css("background-color", "rgb(138, 75, 47)")
            page.get_by_role("button", name="Después", exact=True).first.click()
            expect(lead).to_have_text("Doce encargos hasta el viernes.")

            # They are still there after a reload; then one is kept and another discarded.
            page.reload(wait_until="domcontentloaded")
            expect(page.get_by_text("propone 3 cambios")).to_be_visible(timeout=30000)
            shown = call(f"{api}/{ident}/proposals?lang=es")["proposals"][0]["changes"]
            wanted = {c["n"]: c["label"] for c in shown if not c["support"]}
            text = next(n for n, label in wanted.items() if "texto" in label.lower() and "fondo" not in label.lower())
            gone = next(n for n, label in wanted.items() if label.startswith("Quitar"))
            page.get_by_role("tab", name="Cambios").click()
            panel = page.get_by_role("tabpanel", name="Cambios")

            def wait_for(n, status):
                for _ in range(80):
                    now = {c["n"]: c["status"] for p in call(f"{api}/{ident}/proposals")["proposals"] for c in p["changes"]}
                    if now.get(n) == status:
                        return
                    page.wait_for_timeout(250)
                page.screenshot(path=str(instance["base"] / "waiting.png"))
                raise AssertionError((n, status, now))

            for n, verb in ((text, "Conservar"), (gone, "Descartar")):
                panel.get_by_role("button", name=wanted[n]).first.click()
                panel.get_by_role("button", name=verb).first.click()
                wait_for(n, "kept" if verb == "Conservar" else "discarded")
            saved = call(f"{api}/{ident}")
            assert saved["revision"] != first
            assert "Doce encargos hasta el viernes." in saved["files"][FILE] and 'id="cancel"' in saved["files"][FILE] and "138, 75, 47" not in saved["files"][FILE]
            expect(cancel).to_be_visible(timeout=15000)
            expect(page.get_by_text("propone 1 cambio")).to_be_visible(timeout=15000)

            # The person's own edit goes on while one change still waits, and keeping it saves both.
            page.get_by_role("button", name="Conservar todo", exact=True).first.click()
            expect(page.get_by_text("propone 1 cambio")).to_have_count(0, timeout=20000)
            assert "138, 75, 47" in call(f"{api}/{ident}")["files"][FILE]
            assert errors == []
        finally:
            browser.close()


def test_keys_the_page_and_the_phone_decide_too_and_a_reason_reaches_the_agent(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Orders", "template": "custom", "lang": "en", "files": {FILE: PAGE}})
    ident, first = project["id"], project["revision"]
    call(f"{api}/{ident}/preview", method="POST", body={"operation": "start"})
    token = (instance["data"] / "mcp-token").read_text(encoding="utf-8").strip()

    def propose(name, **arguments):
        return call(url + "/api/agent/call", method="POST", headers={"Authorization": "Bearer " + token}, body={"name": name, "arguments": arguments, "mode": "propose", "caller": "faustus"})
    for name, args in (("app_project_canvas_operate", {"targets": ['[id="save"]'], "operations": [{"op": "style", "styles": {"background": "rgb(138, 75, 47)"}}]}),
                       ("app_project_canvas_operate", {"targets": ['[id="lead"]'], "operations": [{"op": "delete"}]}),
                       ("app_project_canvas_operate", {"targets": ['[id="cancel"]'], "operations": [{"op": "delete"}]})):
        opened = propose(name, id=ident, expected_revision=first, lang="en", **args)["proposal"]
    opened = opened if isinstance(opened, str) else opened["id"]
    agent(instance, "proposal_ready", proposal=opened)

    def states():
        return {c["n"]: c["status"] for p in call(f"{api}/{ident}/proposals?lang=en")["proposals"] for c in p["changes"] if not c["support"]}

    def until(page, check):
        for _ in range(80):
            if check(states()):
                return
            page.wait_for_timeout(250)
        raise AssertionError(states())

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            page.add_init_script("localStorage.setItem('vitruvius-lang', 'en')")
            page.goto(f"{url}/design/#/canvas/{ident}")
            expect(page.get_by_text("proposes 3 changes")).to_be_visible(timeout=30000)
            labels = [c["label"] for p in call(f"{api}/{ident}/proposals?lang=en")["proposals"] for c in p["changes"]]
            assert any(label.startswith("Remove") for label in labels) and not any("Quitar" in label for label in labels), labels
            frame = page.frame_locator(TOP)
            expect(frame.locator("#save")).to_have_css("background-color", "rgb(138, 75, 47)", timeout=20000)
            order = sorted(states())
            page.locator("h1").first.click()                 # the keys work with nothing being typed
            page.keyboard.press("x")                          # the first one goes
            until(page, lambda s: list(s.values()).count("discarded") == 1)
            page.get_by_role("tab", name="Changes").click()
            reason = page.get_by_label("Why not")
            reason.fill("The colour is not ours")
            page.keyboard.press("Enter")
            expect(page.get_by_text("Discarded: The colour is not ours")).to_be_visible(timeout=15000)
            told = agent(instance, "proposal_get", proposal=opened)
            assert any(c.get("why") == "The colour is not ours" for c in told["changes"]), told
            page.locator("h1").first.click()
            page.keyboard.press("z")                          # and comes back
            until(page, lambda s: set(s.values()) == {"pending"})

            # On a phone the decision is on the element, inside the page.
            phone = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB", has_touch=True, is_mobile=True).new_page()
            phone.add_init_script("localStorage.setItem('vitruvius-lang', 'en')")
            phone.goto(f"{url}/design/#/canvas/{ident}")
            expect(phone.get_by_text("proposes 3 changes")).to_be_visible(timeout=30000)
            keep = phone.frame_locator(TOP).get_by_role("button", name="Keep").first
            expect(keep).to_be_visible(timeout=20000)
            assert keep.bounding_box()["height"] >= 36
            keep.tap()
            until(phone, lambda s: list(s.values()).count("kept") == 1)
            assert call(f"{api}/{ident}")["revision"] != first and len(order) == 3
        finally:
            browser.close()


def test_a_change_of_another_page_says_where_it_is_and_opens_it(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    nav = '<nav><a href="/">Inicio</a> <a href="/contacto">Contacto</a></nav>'
    project = call(api, method="POST", body={"name": "Dos", "template": "custom", "lang": "es", "files": {
        FILE: nav + '<main><h1 id="one">Inicio</h1></main>', "pages/contacto.html": nav + '<main><h1 id="two">Contacto</h1><p id="hours">Abierto</p></main>'}})
    ident, first = project["id"], project["revision"]
    call(f"{api}/{ident}/preview", method="POST", body={"operation": "start"})
    token = (instance["data"] / "mcp-token").read_text(encoding="utf-8").strip()
    for file, old, new in ((FILE, ">Inicio</h1>", ">Taller Arcilla</h1>"), ("pages/contacto.html", ">Abierto<", ">De martes a sábado<")):
        made = call(url + "/api/agent/call", method="POST", headers={"Authorization": "Bearer " + token}, body={
            "name": "app_project_patch", "mode": "propose", "arguments": {"id": ident, "expected_revision": first, "file": file, "old": old, "new": new, "lang": "es"}})["proposal"]
    agent(instance, "proposal_ready", proposal=made if isinstance(made, str) else made["id"])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="es-ES")
            page.add_init_script("localStorage.setItem('vitruvius-lang', 'es')")
            page.goto(f"{url}/design/#/canvas/{ident}")
            frame = page.frame_locator(TOP)
            expect(frame.locator("#one")).to_have_text("Taller Arcilla", timeout=30000)
            page.get_by_role("tab", name="Cambios").click()
            panel = page.get_by_role("tabpanel", name="Cambios")
            there = panel.get_by_role("button", name="Contacto").first
            expect(there).to_be_visible()                     # it says which page it is on
            there.click()
            expect(frame.locator("#hours")).to_have_text("De martes a sábado", timeout=20000)
            expect(page.locator(".site-page-name")).to_have_text("Contacto")
            panel.get_by_role("button", name="Conservar").first.click()
            expect(frame.locator("#one")).to_have_text("Taller Arcilla", timeout=30000)       # the one that is left, on its page
            saved = call(f"{api}/{ident}")["files"]
            assert "De martes a sábado" in saved["pages/contacto.html"] and "Taller Arcilla" not in saved[FILE]
        finally:
            browser.close()


def test_the_family_theme_is_seen_on_the_page_before_it_is_saved(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    css = "body{margin:0;background:#f4f3ed;color:#222d30;font:16px/1.6 Georgia,serif}h1{font:48px Georgia,serif}.card{background:#fff;border-radius:24px;padding:40px}#save{background:#355c9d;color:#fff;border-radius:99px;padding:14px 30px}.muted{color:#777}"
    project = call(api, method="POST", body={"name": "Pedidos", "template": "custom", "lang": "es", "files": {
        "layout.html": '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{{name}}</title><link rel="stylesheet" href="/assets/style.css"></head><body>{{content}}</body></html>',
        FILE: '<main class="card"><h1 id="title">Pedidos</h1><p class="muted">Doce encargos</p><button id="save">Guardar</button></main>', "assets/style.css": css}})
    ident, first = project["id"], project["revision"]
    call(f"{api}/{ident}/preview", method="POST", body={"operation": "start"})
    token = (instance["data"] / "mcp-token").read_text(encoding="utf-8").strip()
    made = call(url + "/api/agent/call", method="POST", headers={"Authorization": "Bearer " + token}, body={"name": "design_house_apply", "arguments": {"id": ident, "expected_revision": first, "lang": "es"}, "mode": "propose", "caller": "faustus"})
    opened = made["proposal"] if isinstance(made["proposal"], str) else made["proposal"]["id"]
    agent(instance, "proposal_ready", proposal=opened)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="es-ES")
            page.add_init_script("localStorage.setItem('vitruvius-lang', 'es')")
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"{url}/design/#/canvas/{ident}")
            frame = page.frame_locator(TOP)
            body, save, title = frame.locator("body"), frame.locator("#save"), frame.locator("#title")
            expect(body).to_have_css("background-color", "rgb(33, 33, 32)", timeout=20000)
            expect(save).to_have_css("background-color", "rgb(236, 184, 79)")
            expect(save).to_have_css("color", "rgb(29, 21, 3)")
            expect(title).to_have_css("font-size", "19px")
            expect(page.get_by_text("propone 1 cambio")).to_be_visible()
            page.screenshot(path=str(instance["base"] / "dressed.png"))
            page.get_by_role("button", name="Antes", exact=True).first.click()
            expect(body).to_have_css("background-color", "rgb(244, 243, 237)")
            expect(title).to_have_css("font-size", "48px")
            assert call(f"{api}/{ident}")["revision"] == first
            page.get_by_role("tab", name="Cambios").click()
            expect(page.get_by_role("tabpanel", name="Cambios").get_by_text("Vestir style.css con el tema de la familia").first).to_be_visible()
            page.get_by_role("button", name="Conservar todo", exact=True).first.click()
            expect(body).to_have_css("background-color", "rgb(33, 33, 32)", timeout=20000)
            for _ in range(80):
                saved = call(f"{api}/{ident}")
                if saved["revision"] != first and "assets/hoard-theme.css" in saved["files"] and "--hoard-base" in saved["files"]["assets/style.css"]:
                    break
                page.wait_for_timeout(250)
            assert "hoard-theme.css" in saved["files"]["layout.html"] and "--hoard-base" in saved["files"]["assets/style.css"]
            assert errors == []
        finally:
            browser.close()
