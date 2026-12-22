"""End to end: library blocks and saved pieces from the drawer, the piece menu and the clipboard.

They run wherever there is a browser (``VITRUVIUS_BROWSER_TESTS=0`` leaves them out) and the built client is in ``vitruvius_hoard/static``."""
from test_canvas_blocks import record
from test_canvas_copilot_e2e import FILE, call, instance, pytestmark  # noqa: F401 - the running app and its skip marks

TOP = ".canvas-stage iframe:not([aria-hidden=true])"


def test_blocks_and_pieces_travel_between_applications(instance):  # noqa: F811
    from playwright.sync_api import expect, sync_playwright

    record(instance["data"] / "design")
    url = instance["url"]
    api = url + "/design/api/app-projects"

    def project(name, markup):
        made = call(api, method="POST", body={"name": name, "template": "static-page", "lang": "en",
                                             "files": {FILE: f"<main>{markup}</main>"}})
        call(f"{api}/{made['id']}/preview", method="POST", body={"operation": "start"})
        return made["id"]

    home = project("Home", '<section id="one" style="padding:30px"><h2 id="title">One</h2></section>'
                           '<section id="two" style="padding:30px"><h2>Two</h2></section>')
    other = project("Other", '<section id="here" style="padding:30px"><h2 id="spot">Here</h2></section>')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"{url}/design/#/canvas/{home}")
            frame = page.frame_locator(TOP)
            expect(frame.locator("#title")).to_be_visible(timeout=15000)

            # Dragged between two sections, the block lands there, selected, and its script sees only itself.
            page.get_by_role("button", name="Pieces", exact=True).click()
            drawer = page.locator(".canvas-drawer")
            tile = drawer.get_by_role("button", name="Plans and pricing")
            expect(tile).to_be_visible()
            page.wait_for_timeout(700)      # the drawer slides in and the page is fitted to the room left
            start, target = tile.bounding_box(), frame.locator("#two").bounding_box()
            page.mouse.move(start["x"] + 30, start["y"] + 30)
            page.mouse.down()
            page.mouse.move(start["x"] + 90, start["y"] + 60, steps=4)
            page.mouse.move(target["x"] + 60, target["y"] + 6, steps=8)
            page.mouse.up()
            block = frame.locator("#two").locator("xpath=preceding-sibling::*[1][@data-block]")
            expect(block).to_have_attribute("data-block", "kit-planes", timeout=15000)
            expect(page.locator(".canvas-inspector")).to_contain_text("Plans and pricing")
            expect(block.locator("a.btn")).to_have_attribute("data-ready", "1")

            # The piece menu fits on the screen and keeps the block for later.
            block.locator("h3").click(button="right")
            menu = page.get_by_role("menu", name="Element actions")
            box = menu.bounding_box()
            assert box["y"] >= 0 and box["y"] + box["height"] <= 900
            assert menu.evaluate("el => el.scrollHeight <= el.clientHeight")
            menu.get_by_role("menuitem", name="Select parent").click()
            block.locator("h3").click(button="right")
            menu.get_by_role("menuitem", name="Save to My pieces").click()
            drawer.get_by_role("button", name="My pieces", exact=True).click()
            expect(drawer.locator(".block-tile")).to_have_count(1)
            drawer.get_by_role("button", name="Rename").click()
            drawer.get_by_role("textbox", name="Piece name").fill("Plan title")
            drawer.get_by_role("button", name="Save", exact=True).click()
            expect(drawer.locator(".block-name")).to_have_text("Plan title")
            frame.locator("#title").click()
            page.keyboard.press("Control+c")
            expect(page.locator(".canvas-inspector")).to_contain_text("Copied: One")

            # Another application receives both.
            page.goto(f"{url}/design/#/canvas/{other}")
            page.reload()
            expect(frame.locator("#spot")).to_be_visible(timeout=15000)
            frame.locator("#spot").click()
            page.keyboard.press("Control+v")
            expect(frame.locator("h2", has_text="One")).to_be_visible(timeout=15000)
            page.get_by_role("button", name="Pieces", exact=True).click()
            drawer.get_by_role("button", name="Plan title").click()
            expect(frame.locator("[data-block] h3", has_text="Plan")).to_be_visible(timeout=15000)
            drawer.get_by_role("button", name="Remove", exact=True).click()
            drawer.get_by_role("button", name="Delete", exact=True).click()
            expect(drawer.locator(".block-tile")).to_have_count(0)
            assert errors == []
        finally:
            browser.close()
