"""Report only measured colour pairs and suggest one safe ink for the saved page."""
import os
from pathlib import Path

from PIL import Image
import pytest

from vitruvius_hoard.app_project_results import layout_report
from vitruvius_hoard.canvas_contrast import confirm_backgrounds
from vitruvius_hoard.tokens import contrast_ratio


def sample(**changes):
    return {"text": "Book a visit", "size": 16, "weight": 400, "el": "p#lead", "simple": True,
            "target": {"tag": "p", "vsrc": "pages/index.html:1:1"}, "fg": "#aaaaaa", "bg": "#ffffff", **changes}


def layout(width, *pairs, **changes):
    return {"width": width, "page": "/", "overflow_px": 0, "clipped": [], "overlaps": [],
            "contrast": {"pairs": pairs, "total": len(pairs) + 1, "limited": False}, **changes}


def report(*layouts):
    return layout_report({"widths": [data["width"] for data in layouts], "app_project": {"revision": "saved"},
                          "_probe": {"layout": {str(data["width"]): data for data in layouts}}})


def test_one_color_satisfies_every_width_including_previously_passing_large_text():
    mobile = layout(320, sample(bg="#fffcf2"))
    wide = layout(1440, sample(bg="#ffffff", size=28, fg="#aaaaaa"))
    rows = report(mobile, wide)
    assert rows == report(mobile, wide)
    issue = rows[0]["contrast"]["findings"][0]
    assert issue["target"] == {**sample()["target"], "revision": "saved"}
    ink = issue["suggestion"]["color"]
    assert ink == rows[1]["contrast"]["findings"][0]["suggestion"]["color"]
    assert contrast_ratio(ink, "#fffcf2") >= 4.5
    assert contrast_ratio(ink, "#ffffff") >= 3
    assert rows[0]["issues"] == [] and rows[0]["contrast"]["skipped"] == 1
    # A proposal on mobile must not make previously passing desktop text illegible.
    desktop = layout(1440, sample(bg="#111111"))
    rows = report(mobile, desktop)
    assert rows[1]["contrast"]["count"] == 0
    assert "suggestion" not in rows[0]["contrast"]["findings"][0]


@pytest.mark.parametrize("other", [
    layout(1440, sample(simple=False)), layout(1440, sample(target=None)), layout(1440, sample(text="New wording")),
    layout(1440, sample(fg="#cccccc")), layout(1440, sample(), page="/other"), layout(1440),
    layout(1440, sample(), error="navigation"), {"width": 1440},
])
def test_unconfirmed_match_never_suggests_a_global_edit(other):
    first, _ = report(layout(320, sample()), other)
    assert "suggestion" not in first["contrast"]["findings"][0]


def test_font_thresholds_and_bounded_worst_first():
    pairs = [sample(fg="#777777", size=24), sample(fg="#777777", size=19, weight=700),
             sample(fg="#777777", size=18, weight=700, simple=False), sample(fg="#767676")]
    result = report(layout(320, *pairs))[0]["contrast"]
    assert result["count"] == 1
    assert result["findings"][0]["ratio"] == 4.47
    many = [sample(fg="#999999", target=None) for _ in range(10)] + [sample(fg="#ededed", target=None)]
    result = report(layout(320, *many))[0]["contrast"]
    assert result["count"] == 11 and len(result["findings"]) == 8
    first = result["findings"][0]
    assert first["foreground"] == "#ededed" and "target" not in first and "suggestion" not in first


def test_reject_occlusion_wrong_scale_and_unrelated_paint(tmp_path: Path):
    png = tmp_path / "capture.png"
    image = Image.new("RGB", (320, 100), "white")
    image.paste("#aaaaaa", (5, 0, 10, 10))
    image.paste("red", (0, 20, 10, 30))
    image.save(png)
    def candidate(y):
        return sample(samples=[[0, y, 10, y + 10]])

    probe = {"candidates": [candidate(y) for y in [0, 10, 20, 100]], "total": 4, "limited": False}
    data = {"width": 320, "contrast": probe}
    confirm_backgrounds(data, png)
    assert data["contrast"] == {"pairs": [sample()], "total": 4, "limited": False}
    data = {"width": 390, "contrast": probe}
    confirm_backgrounds(data, png)
    assert "contrast" not in data


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chrome")
def test_cascade_exclusions_and_closed_disclosure_in_clipping_container(tmp_path):
    from playwright.sync_api import sync_playwright
    from vitruvius_hoard.browser import LAYOUT_JS

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 900})
            page.set_content("""<style>
              body {color:#111; font:16px Arial; background:#fff} p {color:#aaa}
              @media (max-width:480px) { .pinned {color:#aaa !important} }
              .same {background:currentColor}
            </style>
            <div style="overflow:hidden"><details><summary>Read more</summary><p>Closed disclosure</p></details></div>
            <p class="pinned" data-vsrc="pages/index.html:1:1">Pinned</p>
            <p class="same" data-vsrc="pages/index.html:2:1">Same</p>
            <p data-vsrc="pages/index.html:3:1">Normal</p>""")
            layouts = []
            for width in (320, 390, 768, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                data = page.evaluate(LAYOUT_JS, True)
                png = tmp_path / f"{width}.png"
                page.screenshot(path=str(png))
                confirm_backgrounds(data, png)
                layouts.append(data)
            for row in report(*layouts):
                assert row["issues"] == []
                issues = {item["text"]: "suggestion" in item for item in row["contrast"]["findings"]}
                assert issues == {"Normal": True, "Same": False, "Pinned": False}
            page.locator("summary").click()
            data = page.evaluate(LAYOUT_JS, True)
            assert "Closed disclosure" in {item["text"] for item in data["contrast"]["candidates"]}
        finally:
            browser.close()
