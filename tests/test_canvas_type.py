"""Responsive heading measurements and bounded recommendations."""
import os

import pytest

from vitruvius_hoard.app_project_results import layout_report
from vitruvius_hoard.canvas_type import fluid_size

TARGET = {"vsrc": "pages/index.html:1:1", "tag": "h1"}


def sample(width, cap, **changes):
    heading = {"el": "h1", "size": 96, "space": width - 32, "lines": 2 if width == 320 else 1,
               "needs_fit": width == 320, "target": TARGET, "text": "Street atlas", "cap": cap, **changes}
    return {"width": width, "page": "/", "overflow_px": 0, "clipped": [], "overlaps": [], "headings": [heading]}


def report(*data):
    return layout_report({"widths": [item["width"] for item in data], "app_project": {"revision": "origin"},
                          "_probe": {"layout": {str(item["width"]): item for item in data}}})


def test_fit_includes_every_width_and_uses_the_same_css_as_the_editor():
    mobile, wide = sample(320, 42), sample(1440, 96)
    rows = report(wide, mobile, sample(390, 51), sample(768, 96))
    item = rows[1]["headings"][0]
    assert item["lines"] == 2 and item["target"] == {**TARGET, "revision": "origin"}
    assert item["fit"]["styles"]["font-size"] == "clamp(42px, calc(26.571429px + 4.821429vw), 96px)"
    assert all(row["issues"] == [] and row["headings"][0]["fit"] == item["fit"] for row in rows)
    # A new column at tablet width limits both endpoints.
    tablet = report(wide, mobile, sample(768, 35))[0]["headings"][0]["fit"]
    low, high = tablet["from_px"], tablet["to_px"]
    assert 20 <= low <= high <= 96 and low <= 42 and low + (high - low) * .4 <= 35
    assert fluid_size(320, 1440, 24, 24) == "24px"


@pytest.mark.parametrize("wide", [
    sample(1440, 19), sample(1440, 90, target=None), sample(1440, 90, text="Different"),
    {**sample(1440, 90), "page": "/other"}, {"width": 1440, "error": "failed"},
])
def test_do_not_suggest_when_unreadable_or_not_the_same_measured_heading(wide):
    assert "fit" not in report(sample(320, 45), wide)[0]["headings"][0]


def test_wrapping_is_not_an_error_and_fit_requires_two_widths():
    assert "fit" not in report(sample(320, 40))[0]["headings"][0]
    assert "fit" not in report(sample(320, 40, needs_fit=False), sample(1440, 80))[0]["headings"][0]


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chrome")
def test_measure_rendered_lines_skip_protected_and_nested_titles(tmp_path):
    from playwright.sync_api import sync_playwright
    from vitruvius_hoard.browser import LAYOUT_JS
    from vitruvius_hoard.canvas_contrast import confirm_backgrounds

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page()
            page.set_content("""<style>body{margin:0;padding:5vw;font-family:Arial}h1{font-size:96px}
              h3{font-size:70px!important}h4{font-size:80px;text-overflow:ellipsis;overflow:hidden;white-space:nowrap}</style>
              <h1 data-vsrc="pages/index.html:1:1">Órbita sonora</h1>
              <h2>Title <em>and detail</em></h2>
              <h3 data-vsrc="pages/index.html:3:1">Held by cascade</h3>
              <h4 data-vsrc="pages/index.html:4:1">Intentional ellipsis</h4>
              <details><summary>More</summary><h2>Closed</h2></details>""")
            assert "headings" not in page.evaluate(LAYOUT_JS)
            source = page.content()

            def audit():
                layouts = []
                for width in (320, 390, 768, 1440):
                    page.set_viewport_size({"width": width, "height": 900})
                    data = page.evaluate(LAYOUT_JS, True)
                    path = tmp_path / f"{width}.png"
                    page.screenshot(path=str(path), full_page=True)
                    confirm_backgrounds(data, path)
                    layouts.append(data)
                return report(*layouts)

            before = audit()
            assert before == audit() and page.content() == source
            lead, protected, truncated = before[0]["headings"]
            assert lead["lines"] > 1 and "target" not in protected and "fit" not in truncated
            size = lead["fit"]["styles"]["font-size"]
            page.locator("h1").evaluate("(e,size) => e.style.fontSize = size", size)
            after = [row["headings"][0] for row in audit()]
            assert all(item["lines"] == 1 and "fit" not in item for item in after)
            assert after[-1]["font_px"] == 96
            page.evaluate("() => { HTMLCanvasElement.prototype.getContext = () => { throw Error('disabled'); }; }")
            fallback = page.evaluate(LAYOUT_JS, True)
            assert fallback["headings"][0]["lines"] == 1 and "cap" not in fallback["headings"][0]
            assert fallback["overflow_px"] == 0 and "contrast" in fallback
        finally:
            browser.close()
