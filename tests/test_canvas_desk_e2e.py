"""End to end: the canvas as a desk. Entry in Select, one row of tools, zoom inside and outside the page, and the phone view.

They run wherever there is a browser (``VITRUVIUS_BROWSER_TESTS=0`` leaves them out) and the built client is in ``vitruvius_hoard/static``."""
import threading
from pathlib import Path

from test_canvas_copilot_e2e import FILE, call, instance, pytestmark  # noqa: F401 - the running app and its skip marks

SECTIONS = "".join(f'<section id="s{n}" style="min-height:300px;padding:20px"><h2 id="h{n}">Block {n}</h2><p>Copy {n}</p></section>'
                   for n in range(1, 7))
TOP = ".canvas-stage iframe:not([aria-hidden=true])"


def agent(instance, name, **arguments):
    token = Path(instance["data"] / "mcp-token").read_text(encoding="utf-8").strip()
    return call(instance["url"] + "/api/agent/call", method="POST", headers={"Authorization": "Bearer " + token},
                body={"name": name, "arguments": arguments})


def in_background(page, work):
    """Run a blocking agent call while the page keeps answering it."""
    result = {}
    thread = threading.Thread(target=lambda: result.update(value=work()))
    thread.start()
    while thread.is_alive():
        page.wait_for_timeout(100)
    assert "value" in result, "the agent call failed"
    return result["value"]


def test_the_desk_zooms_edits_at_any_scale_and_mirrors_the_phone(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Desk", "template": "static-page", "lang": "en",
                                            "files": {FILE: "<main>" + SECTIONS + "</main>"}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(TOP)
            mode = lambda name: page.get_by_role("button", name=name, exact=True)  # noqa: E731
            percent = page.locator(".canvas-zoom-value > span")

            # It opens ready to edit, fills the window and keeps its layout in every mode.
            expect(mode("Select")).to_have_attribute("aria-pressed", "true")
            expect(page.get_by_role("tab", name="Design")).to_have_attribute("aria-selected", "true")
            tops = []
            for name in ("Navigate", "Comment", "Select"):
                mode(name).click()
                expect(mode(name)).to_have_attribute("aria-pressed", "true")
                tops.append(page.locator(".canvas-stage").bounding_box())
            assert tops[0] == tops[1] == tops[2]
            assert page.evaluate("document.documentElement.scrollHeight <= innerHeight")

            # A handle moves page pixels at half size, and keeps its size on screen.
            page.get_by_role("combobox", name="Zoom level").select_option("50")
            expect(percent).to_have_text("50 %")
            heading = frame.locator("#h1")
            heading.click()
            handle = frame.locator('.canvas-handle[data-property="height"]:not([hidden])')
            box = handle.bounding_box()
            assert 21 <= box["width"] <= 23
            before = heading.evaluate("el => el.offsetHeight")
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x, y + 30, steps=5)
            page.mouse.up()
            page.wait_for_timeout(1500)
            assert abs(heading.evaluate("el => el.offsetHeight") - before - 60) <= 2

            # The context menu opens under the pointer.
            box = heading.bounding_box()
            x, y = box["x"] + box["width"] / 3, box["y"] + box["height"] / 2
            page.mouse.click(x, y, button="right")
            menu = page.get_by_role("menu", name="Element actions").bounding_box()
            assert abs(menu["x"] - x) <= 2 and abs(menu["y"] - y) <= 2
            page.keyboard.press("Escape")

            # Ctrl+wheel over the page zooms the canvas around the pointer, never the browser.
            page.get_by_role("combobox", name="Zoom level").select_option("100")
            expect(percent).to_have_text("100 %")
            under = """([x, y]) => { const f = document.querySelector('.canvas-stage iframe'), r = f.getBoundingClientRect(),
                s = r.width / f.offsetWidth; return [(x - r.left) / s, (y - r.top) / s]; }"""
            inner = page.locator(TOP).element_handle().content_frame()
            point = [700, 600]
            seen = lambda: [a + b for a, b in zip(page.evaluate(under, point), inner.evaluate("[scrollX, scrollY]"))]  # noqa: E731
            held = seen()
            page.mouse.move(*point)
            page.keyboard.down("Control")
            page.mouse.wheel(0, -100)
            page.keyboard.up("Control")
            expect(percent).to_have_text("122 %")
            page.wait_for_timeout(300)
            assert all(abs(a - b) <= 2 for a, b in zip(seen(), held)), (seen(), held)
            assert page.evaluate("devicePixelRatio") == 1
            heading.click()
            page.keyboard.press("Control+0")
            expect(percent).to_have_text("100 %")

            # The phone view follows the agent's edit, hands its pick over and is not a second target for the agent.
            mode("Phone beside").click()
            phone = page.frame_locator(".canvas-companion iframe:not([aria-hidden=true])")
            expect(phone.locator("#h1")).to_be_visible(timeout=15000)
            assert phone.locator("body").evaluate("innerWidth") == 390
            edit = in_background(page, lambda: agent(
                instance, "app_project_canvas_operate", id=project["id"], targets=["#h2"],
                operations=[{"op": "style", "styles": {"color": "#b3261e"}}]))
            assert edit["changed"]
            for view in (frame, phone):
                expect(view.locator("#h2")).to_have_css("color", "rgb(179, 38, 30)", timeout=15000)
            view = in_background(page, lambda: agent(instance, "app_project_canvas_view", id=project["id"]))
            assert view["ok"], view
            phone.locator("#s2 p").click()
            expect(page.locator(".piece-heading strong")).to_have_text("Copy 2")
            selected = in_background(page, lambda: agent(instance, "app_project_selection", id=project["id"]))
            assert [item["text"] for item in selected["selection"]] == ["Copy 2"]

            # The pieces drawer takes the phone view's place in this window, and a piece lands next to the selection.
            mode("Pieces").click()
            expect(page.locator(".canvas-companion")).to_have_count(0)
            page.locator(".canvas-drawer").get_by_role("button", name="Basic", exact=True).click()
            page.locator(".canvas-drawer").get_by_role("button", name="Button", exact=True).click()
            expect(frame.locator("#s2 button")).to_have_count(1, timeout=15000)

            # The folded sections come back with the person's choice.
            assert page.locator(".app-navigation").bounding_box()["width"] < 80
            page.get_by_role("button", name="Show section names").click()
            page.reload()
            expect(page.get_by_role("button", name="Show section icons only")).to_be_visible()
            assert page.locator(".app-navigation").bounding_box()["width"] > 180
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})
