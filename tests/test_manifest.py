"""faustus-plugin.json stays in sync with the code."""

import json
from pathlib import Path

from vitruvius_hoard import SERVICE
from vitruvius_hoard.agent_tools import TOOLS
from vitruvius_hoard.config import DEFAULT_PORT

ROOT = Path(__file__).resolve().parent.parent


def test_manifest_matches_code():
    manifest = json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))
    assert manifest["id"] == "vitruvius" and manifest["name"] == "Vitruvius's Hoard"
    assert manifest["app"]["health"]["expect"]["service"] == SERVICE
    assert manifest["app"]["url_default"].endswith(f":{DEFAULT_PORT}")
    assert manifest["app"]["launch_hint"]["env"]["PORT_STRICT"] == "1"
    readme = (ROOT / "README.md").read_text(encoding="utf-8") + (ROOT / "README.es.md").read_text(encoding="utf-8")
    for tool in TOOLS:
        assert f"`{tool.name}`" in readme


def test_compiled_client_is_mounted_under_design():
    manifest = json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))
    ui = manifest["x-family"]["compiled_ui"]
    assert ui["route"] == ui["asset_base"] == "/design/"
    assert ui["output"] == "vitruvius_hoard/static"
    assert {"client", "vite.config.js", "package-lock.json"} <= set(ui["sources"])


def test_manifest_has_only_allowed_top_level_keys():
    manifest = json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))
    allowed = {"schema", "id", "name", "purpose", "capabilities", "placeholders", "defaults", "app", "mcp", "notes", "x-family", "skills"}
    assert set(manifest.keys()) <= allowed


def test_manifest_never_mentions_other_products():
    manifest_text = (ROOT / "faustus-plugin.json").read_text(encoding="utf-8").lower()
    for banned in ("chatgpt", "claude", "openai", "anthropic", "lm studio", "odysseus"):
        assert banned not in manifest_text


def test_status_paths_name_module_health_routes_that_never_start_a_module():
    """The hub's central memory panel reads x-family.status_path; a module that is off answers 409 and stays off."""
    from fastapi.testclient import TestClient
    from vitruvius_hoard.software.host import create_app
    from vitruvius_hoard.software.runtime import Runtime
    manifest = json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))
    paths = manifest["x-family"]["status_path"]
    assert paths == {"design": "/design/api/health", "docs": "/babel/api/health"}
    runtime = Runtime()
    client = TestClient(create_app(runtime), base_url="http://127.0.0.1")     # no lifespan: every module stays off
    for path in paths.values():
        module = runtime.modules[path.split("/")[1]]
        response = client.get(path)
        assert response.status_code == 409 and response.json()["module"] == module.name
        assert module.state == "off" and module.app is None
