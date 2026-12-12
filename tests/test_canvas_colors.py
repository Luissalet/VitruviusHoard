"""Sampled palettes use the same guarded project edits as catalogue colours."""

from base64 import b64encode
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.canvas_colors import colors_for, seed_colors
from vitruvius_hoard.canvas_palette import palette_source, sample_palette
from vitruvius_hoard.template_catalog.catalog import content, ORIGINALS
from vitruvius_hoard.tokens import contrast_ratio

FILE = "assets/starter-tokens.css"
ASSETS = Path(__file__).resolve().parents[1] / "vitruvius_hoard" / "showcase" / "assets"


def data_url(data, mime="png"):
    return f"data:image/{mime};base64," + b64encode(data).decode()


def logo(blank=False):
    image = Image.new("RGBA", (90, 60), (255, 0, 0, 0))
    if not blank:
        image.paste("#234678", (12, 12, 36, 36))
        image.paste("#eeb400", (48, 12, 72, 36))
    with BytesIO() as data:
        image.save(data, format="PNG")
        return data_url(data.getvalue())


def test_rank_visible_colours_without_transparent_padding_or_blended_edges():
    seeds = seed_colors(data_url=logo())
    assert sorted(seeds) == ["#234678", "#eeb400"]
    assert seed_colors(data_url=logo()) == seeds
    assert seed_colors("AbC") == ["#aabbcc"]
    for file, mime in (("coast.jpg", "jpeg"), ("library-gallery-desktop.webp", "webp")):
        url = data_url((ASSETS / file).read_bytes(), mime)
        seeds = seed_colors(data_url=url)
        assert 2 <= len(seeds) == len(set(seeds)) <= 6
        assert seed_colors(data_url=url) == seeds


@pytest.mark.parametrize("color", ["#000000", "#ffffff", "#777777", "#0011ee", "#eecc00", "#f5268f",
                                    "#007755", "#00ffff", "#14ff04", "#fe1200", "#cc00cc"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_contrast_uses_rounded_hex_on_every_surface(color, scheme):
    roles = colors_for(color, scheme)
    surfaces = [roles[role] for role in ("bg", "panel", "soft")]
    for role in ("fg", "primary", "muted"):
        assert all(contrast_ratio(roles[role], bg) >= 4.5 for bg in surfaces)
    assert contrast_ratio(roles["on-primary"], roles["primary"]) >= 4.5
    if all(contrast_ratio(color, bg) >= 4.5 for bg in surfaces):
        assert roles["primary"] == color


def test_both_modes_round_trip_on_each_original():
    for record, _, _ in ORIGINALS.values():
        files = content(None, record, "original")
        project = {"id": "test", "selected_revision": "a", "files": files}
        result = sample_palette(project, color="#efca43", patches=True)
        assert result == sample_palette(project, color="EFCA43", patches=True)
        assert [row["scheme"] for row in result["options"]] == ["light", "dark"]
        for row in result["options"]:
            assert row["adjusted"] == (row["scheme"] == "light")
            patch = row["patch"]
            edited = files[FILE].replace(patch["old"], patch["new"])
            assert palette_source({FILE: edited})[3] == row["values"]


def test_image_preview_api_patch_zip_conflict_and_undo(services, client):
    def tool(name, /, **arguments):
        return call_tool(services, name, arguments)

    first, second = [tool("app_template_catalog_create", id="veredas", name="Ribera") for _ in range(2)]
    url = "/api/app-projects/" + first["id"]
    for project in (first, second):
        edit = tool("app_project_patch", id=project["id"], expected_revision=project["revision"],
                    file="pages/index.html", old="Senderos del valle", new="Caminos de la costa")
    before = client.get(url).json()
    revision = before["revision"]
    assert revision == edit["revision"]
    sample = url + "/palette/sample"
    for invalid in ({}, {"color": "white"}, {"color": "#fff", "data_url": logo()},
                    {"data_url": logo(blank=True)}, {"data_url": "data:image/png;base64,abc"}):
        assert client.post(sample, json=invalid).status_code == 400
    result = client.post(sample, json={"data_url": logo()}).json()
    assert result["revision"] == client.get(url).json()["revision"] == revision
    assert len(result["options"]) == 4 and "data:image" not in str(result)
    row = next(item for item in result["options"] if item["seed"] == "#234678" and item["scheme"] == "dark")
    assert row == client.post(sample, json={"color": "#234678"}).json()["options"][1]
    args = {"expected_revision": revision, "choice": row["id"]}
    saved = client.post(url + "/palette", json=args).json()
    assert client.post(url + "/palette", json=args).status_code == 409
    repeat = client.post(url + "/palette", json={**args, "expected_revision": saved["revision"]}).json()
    assert repeat["revision"] == saved["revision"] and not repeat["changed"]
    other = services.app_projects.get(second["id"])
    patch = sample_palette(other, color=row["seed"], patches=True)["options"][1]["patch"]
    assert tool("app_project_patch", **patch)["revision"] == saved["revision"]
    after = client.get(url).json()
    assert [path for path, value in before["files"].items() if after["files"][path] != value] == [FILE]
    archive = tool("app_project_export", id=second["id"])
    with ZipFile(archive["path"]) as z:
        assert z.read(FILE).decode() == after["files"][FILE]
        assert all(logo().encode() not in z.read(name) for name in z.namelist())
    assert tool(saved["undo"]["tool"], **saved["undo"]["arguments"])["revision"] == revision
