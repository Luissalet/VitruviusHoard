"""The things of this app, as the rest of the family sees them."""
import json
from pathlib import Path

from vitruvius_hoard.agent_tools import TOOLS_BY_NAME
from vitruvius_hoard.family_materials import KINDS
from vitruvius_hoard.hoard_link import fam_materials as fm

ROOT = Path(__file__).resolve().parent.parent
FAMILY = json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))["x-family"]


def test_the_declaration_matches_the_tools_and_the_kinds():
    declared = fm.read_declaration(FAMILY, app="vitruvius")
    assert not declared["errors"]
    assert {t["kind"] for t in FAMILY["materials"]["things"]} == set(KINDS)
    for row in [*FAMILY["materials"]["accepts"], *FAMILY["materials"]["delivers"]]:
        fields = TOOLS_BY_NAME[row["tool"]].input_model.model_fields
        assert set(row["args"]) <= set(fields)
    openable = {o["uri"] for o in FAMILY["open"]}
    assert all(f"hoard://vitruvius/{kind}/{{id}}" in openable for kind in KINDS)


def test_news_are_short_and_in_both_languages():
    for item in FAMILY["news"]:
        assert set(item["says"]) == {"es", "en"} and all(len(v) <= 120 for v in item["says"].values())


def test_a_project_and_a_system_are_listed_seen_and_exported(client):
    made = client.post("/api/app-projects", json={"name": "Vivero", "description": "Plantas y pedidos", "template": "static-page", "lang": "es"}).json()
    system = client.post("/api/tokens", json={"name": "Vivero", "base_color": "#2f6b3a"}).json()
    rows = client.get("/api/family/things", params={"kind": "project"}).json()["things"]
    assert [r["title"] for r in rows] == ["Vivero"] and rows[0]["revision"] == made["revision"] and rows[0]["type"] == "design"
    uri = f"hoard://vitruvius/design-system/{system['id']}"
    seen = client.get("/api/family/things/preview", params={"uri": uri}).json()
    assert seen["blocks"][0]["as"] == "colors" and all(i["value"].startswith("#") for i in seen["blocks"][0]["items"])
    css = client.get("/api/family/material", params={"uri": uri, "type": "style/css"}).json()
    assert "--" in css["text"]
    page = client.get("/api/family/material", params={"uri": rows[0]["uri"], "type": "design/html"}).json()["text"]
    assert "<h1>Vivero</h1>" in page and "<style>" in page and 'href="/assets' not in page
    assert client.get("/api/family/material", params={"uri": "hoard://vitruvius/project/00000000deadbeef"}).status_code == 404
