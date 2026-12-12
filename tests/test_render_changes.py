"""Pixel comparisons must use a shared viewport and include the whole capture."""
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.render_changes import compare_captures


def store(services, images):
    render = services.render(html="<h1>Test</h1>", widths=list(images))
    for item in render["files"]:
        images[item["width"]].save(item["path"])
    return render


def test_visual_changes_use_shared_width_and_separate_files(client, services):
    white = Image.new("RGB", (390, 125), "white")
    blue = white.copy()
    # Pure blue channel changes can vanish in a weighted greyscale difference.
    blue.putpixel((8, 24), (255, 255, 239))
    blue.putpixel((365, 99), (255, 255, 217))
    blue.putpixel((0, 0), (254, 254, 254))
    wide = Image.new("RGB", (768, 121))
    a = store(services, {320: Image.new("RGB", (320, 104)), 390: white, 768: wide})
    b = store(services, {768: wide, 390: blue})
    args = {"render_a": a["id"], "render_b": b["id"]}
    result = call_tool(services, "render_compare", args)
    assert result == client.post("/api/renders/compare", json={**args, "width": 390}).json()
    assert result["viewport_width"] == 390
    assert result["raw_changed_pixels"] == 3 and not result["exact_match"]
    assert result["changed_pixels"] == 2 and result["changed_bbox"] == [8, 24, 366, 100]
    assert result["regions"] == [{"bbox": [8, 24, 9, 25], "pixels": 1}, {"bbox": [365, 99, 366, 100], "pixels": 1}]
    large = services.render_compare(**args, width=768)
    assert large["exact_match"] and not large["regions"]
    assert large["diff_image"] != result["diff_image"] and large["mask_file"] != result["mask_file"]
    with Image.open(result["diff_image"]) as diff:
        assert diff.size == (390, 125) and diff.getpixel((8, 24)) == (0, 0, 16)
    response = client.get(f"/api/renders/{b['id']}/files/{result['mask_file']}")
    with Image.open(BytesIO(response.content)) as mask:
        alpha = mask.convert("RGBA").getchannel("A")
        assert alpha.getpixel((8, 24)) == 255 and alpha.getpixel((0, 0)) == 0
    missing = services.render_compare(**args, width=320)
    assert missing["error"] and missing["diff_pct"] is None and missing["common_widths"] == [390, 768]


@pytest.mark.parametrize("reverse", [True, False])
def test_added_or_removed_rows_cannot_disappear(services, reverse):
    a, b = [store(services, {320: Image.new("RGB", (320, height))}) for height in (900, 1200)]
    if reverse:
        a, b = b, a
    result = services.render_compare(a["id"], b["id"])
    assert result["height"] == 1200 and result["diff_pct"] == 25
    assert result["changed_pixels"] == result["unpaired_pixels"] == 96000
    assert result["changed_bbox"] == [0, 900, 320, 1200]
    assert result["size_b"][1] - result["size_a"][1] == (-300 if reverse else 300)
    assert not result["partial"] and not result["exact_match"]


def test_truncated_images_rounding_and_missing_files(services):
    original = Image.new("RGB", (320, 240))
    after = original.copy()
    after.putpixel((14, 14), (0, 1, 0))
    a, b = [store(services, {320: image}) for image in (original, after)]
    a["files"][0]["truncated"] = True
    result = compare_captures(services.config.renders_dir, a, b)
    assert result["partial"] and not result["exact_match"]
    assert result["max_channel_delta"] == 1 and result["raw_changed_pixels"] == 1
    assert result["changed_bbox"] is None and not result["regions"] and result["changed_pixels"] == 0
    Path(b["files"][0]["path"]).unlink()
    unavailable = services.render_compare(a["id"], b["id"])
    assert unavailable["error"] and unavailable["diff_pct"] is None


def test_union_does_not_count_absent_corners_and_regions_cover_every_change(services):
    original = Image.new("RGB", (320, 1024))
    after = Image.new("RGB", (325, 1018))
    a, b = [store(services, {320: image}) for image in (original, after)]
    result = services.render_compare(a["id"], b["id"])
    assert result["unpaired_pixels"] == 320 * 6 + 5 * 1018
    assert result["total_pixels"] == 320 * 1024 + 5 * 1018
    for y in range(0, 1024, 20):
        original.putpixel((160, y), (255, 0, 0))
    c = store(services, {320: original})
    result = services.render_compare(a["id"], c["id"])
    assert len(result["regions"]) == 12
    assert result["changed_pixels"] == sum(region["pixels"] for region in result["regions"]) == 52
