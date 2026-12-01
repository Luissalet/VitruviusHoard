"""The design connector reports the same identity as the open panel."""

import json

import httpx
import pytest

from vitruvius_hoard.agent_tools import tool_catalog
from vitruvius_hoard.compat_mcp import call_native, native_catalog
from vitruvius_hoard.software.host import create_app
from vitruvius_hoard.software.runtime import Runtime


@pytest.mark.asyncio
async def test_connected_design_space_matches_panel_without_project_data(tmp_path, monkeypatch):
    base = "http://127.0.0.1:56145"
    token_file = tmp_path / "mcp-token"
    token_file.write_text("test-only-token", encoding="utf-8")
    monkeypatch.setenv("VITRUVIUS_PROFILE_DIR", str(tmp_path))
    monkeypatch.setenv("VITRUVIUS_PORT", "56145")
    monkeypatch.setenv("VITRUVIUS_URL", base)
    monkeypatch.setenv("VITRUVIUS_TOKEN_FILE", str(token_file))
    monkeypatch.setenv("VITRUVIUS_EMBED", "none")
    runtime = Runtime()
    app = create_app(runtime)
    transport = httpx.ASGITransport(app=app)

    try:
        assert (await runtime.set_module("design", True, False))["state"] == "on"
        async with httpx.AsyncClient(transport=transport, base_url=base) as client:
            info = await client.get("/design/api/copilot/info")
            assert info.status_code == 200
            host_tools = (await client.get("/api/agent/tools")).json()["tools"]
        registered = [row for row in host_tools if row["name"] == "app_copilot_space_get"]
        assert len(registered) == 1
        tool = registered[0]
        export = next(row for row in native_catalog("design") if row["name"] == tool["name"])
        native_tool = next(row for row in tool_catalog() if row["name"] == tool["name"])
        assert tool == export == native_tool
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["inputSchema"]["properties"] == {}

        def client_factory(**kwargs):
            return httpx.AsyncClient(transport=transport, **kwargs)

        native = await call_native(
            "design", tool["name"], {},
            client_factory=client_factory,
        )
        assert not native.isError, native
        payload = json.loads(native.content[0].text)
        assert payload == {"data_space_id": info.json()["data_space_id"]}
        assert payload["data_space_id"]

        identity_path = tmp_path / "design" / "copilot-space-id"
        identity_path.unlink()
        unavailable = await call_native("design", tool["name"], {}, client_factory=client_factory)
        assert unavailable.isError
        assert not identity_path.exists()
    finally:
        await runtime.close()
