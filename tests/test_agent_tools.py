import pytest

from vitruvius_hoard.agent_tools import AGENT_INSTRUCTIONS, TOOLS, TOOLS_BY_NAME, call_tool, tool_catalog


def test_catalog_has_all_native_tools():
    assert sorted(tool["name"] for tool in tool_catalog()) == sorted(tool.name for tool in TOOLS)


def test_tool_names_are_unique():
    names = [t.name for t in TOOLS]
    assert len(names) == len(set(names))


def test_agent_instructions_length():
    assert len(AGENT_INSTRUCTIONS) <= 900


def test_every_tool_first_line_at_most_110_chars():
    for t in TOOLS:
        first_line = t.description.split("\n", 1)[0]
        assert len(first_line) <= 110, (t.name, len(first_line))


def test_every_tool_first_line_has_english_and_spanish():
    for t in TOOLS:
        first_line = t.description.split("\n", 1)[0]
        # Heuristic: a Spanish clause after an em dash or period, or an accented char / ¿ present somewhere.
        assert ("." in first_line or "¿" in first_line or any(c in first_line for c in "áéíóúñ")), t.name


def test_read_only_hints_correct():
    read_only_names = {"app_cover_preview", "app_templates", "app_project_list", "app_project_get", "app_project_canvas_view", "design_patterns", "design_pattern", "reference_collections", "design_search", "design_brief", "design_rules", "styles_search", "palettes_search",
                       "fonts_search", "design_lint", "design_rules_list", "theme_list", "theme_deal", "theme_check", "theme_memory", "page_kept", "page_assay", "page_check", "render_compare", "tokens_get", "tokens_list",
                       "reference_search", "reference_get", "sources_list", "source_status", "vitruvius_status", "motion_templates", "motion_list", "motion_get", "motion_sound_plan", "site_audit_reports", "mark_reports",
                       "diagram_atlas_projects", "diagram_types", "diagram_get", "diagram_list", "diagram_brands", "diagram_document_list", "diagram_document_get", "diagram_document_history", "diagram_document_compare", "diagram_style_list", "diagram_style_get", "protocol_check",
                       "design_direction_brief", "design_preset_list", "design_pick_themes",
                       "design_alternatives_list", "design_alternatives_get", "design_alternatives_analyze", "instrument_list", "instrument_get", "instrument_compute", "instrument_explain",
                       "visual_parity_get", "visual_parity_list", "design_galleries", "remake_get", "remake_list", "remake_code", "remake_fidelity"}
    write_names = {"app_project_create", "app_project_update", "app_project_patch", "app_project_archive", "app_project_delete", "app_project_undo", "app_project_preview", "app_project_canvas_act", "app_project_export", "app_project_render", "app_project_call", "reference_import_collection", "render_preview", "design_critique", "tokens_generate", "tokens_preview", "tokens_delete",
                  "reference_add", "reference_delete", "source_add", "source_ingest", "motion_save", "motion_render", "motion_sound_render", "site_audit", "mark_audit", "mark_test_sheet",
                  "diagram_render", "diagram_delete", "diagram_brand_onboard", "diagram_brand_delete", "diagram_document_link", "diagram_document_publish", "diagram_document_save", "diagram_document_edit", "diagram_document_undo", "diagram_document_import", "diagram_style_save", "diagram_style_remove", "diagram_style_apply",
                  "design_slop_audit", "design_preset_apply", "design_figma_import",
                  "design_alternatives_create", "design_alternatives_add", "design_alternatives_evaluate", "design_alternatives_criteria", "design_alternatives_decide",
                  "instrument_create", "instrument_update", "instrument_check", "instrument_export",
                  "visual_parity", "visual_parity_delete", "design_gallery_ingest",
                  "remake_start", "remake_continue", "remake_stop", "remake_delete"}
    read_only_names.update({"benchmark_catalog", "benchmark_get", "benchmark_list", "benchmark_compare"})
    read_only_names.update({"app_copilot_space_get", "app_project_selection", "app_project_comments"})
    write_names.update({"app_project_comment_ack", "app_project_comment_resolve", "app_project_comment_reply", "app_project_comment_dismiss", "app_project_comment_undo"})
    write_names.update({"benchmark_start", "benchmark_stop", "benchmark_resume"})
    read_only_names.update({"app_project_source_count", "app_transfer_assistant_assets"})
    write_names.add("app_project_refresh_voice_assistant")
    write_names.update({"app_project_edit_source", "app_project_edit_template_data",
                        "app_project_canvas_edit", "app_project_change_undo"})
    read_only_names.update({"app_template_catalog_search", "app_template_catalog_get", "app_template_catalog_recommend", "app_canvas_blocks"})
    write_names.add("app_canvas_piece_save")
    write_names.update({"app_project_add_voice_assistant", "app_project_canvas_operate", "app_template_catalog_create"})
    read_only_names.update({"design_look_reports", "design_house_system"})
    write_names.update({"design_look_check", "design_look_family", "design_look_fix", "design_house_apply"})
    read_only_names.update({"app_project_critique_loop", "app_project_compare", "family_memory_search"})
    write_names.update({"app_project_variant", "app_project_publish", "app_project_workspace"})
    write_names.update({"app_project_critique_round", "app_project_critique_round_undo", "app_project_fonts"})
    read_only_names.add("app_site")
    write_names.update({"app_site_page", "app_site_link", "app_site_piece", "app_site_content"})
    assert read_only_names | write_names == set(TOOLS_BY_NAME)
    for name in read_only_names:
        assert TOOLS_BY_NAME[name].annotations["readOnlyHint"] is True
    for name in write_names:
        assert TOOLS_BY_NAME[name].annotations["readOnlyHint"] is False


def test_destructive_hints_on_tools_that_can_delete():
    destructive = {name for name, t in TOOLS_BY_NAME.items() if t.annotations["destructiveHint"]}
    assert destructive == {"app_project_delete", "app_project_call", "app_project_canvas_act", "tokens_delete", "reference_delete", "diagram_delete", "diagram_brand_delete", "visual_parity_delete", "remake_delete"}


def test_tool_catalog_matches_tools():
    catalog = tool_catalog()
    assert len(catalog) == len(TOOLS)
    names = {c["name"] for c in catalog}
    assert names == set(TOOLS_BY_NAME)
    for c in catalog:
        assert "inputSchema" in c and "properties" in c["inputSchema"] or c["inputSchema"].get("type") == "object"


def test_every_arg_model_validates_empty_or_minimal(services):
    for t in TOOLS:
        schema = t.input_model.model_json_schema()
        required = schema.get("required", [])
        args = {}
        for field_name in required:
            prop = schema["properties"][field_name]
            if prop.get("enum"):
                args[field_name] = prop["enum"][0]
            elif prop.get("type") == "object":
                args[field_name] = {}
            elif prop.get("type") == "string":
                args[field_name] = "demo"
            elif prop.get("type") == "number":
                args[field_name] = 1
            elif prop.get("type") == "integer":
                args[field_name] = prop.get("minimum", 1)
            elif prop.get("type") == "array":
                args[field_name] = []
        if t.name == "app_project_canvas_operate":
            args["operations"] = [{"op": "material", "value": "glass"}]
        if t.name == "app_project_canvas_edit":
            args["change"] = {"kind": "style", "property": "width", "pixels": 24}
        if t.name == "app_project_patch":
            args["replacements"] = [{"file": "assets/style.css", "old": "red", "new": "blue"}]
        if t.name == "app_project_edit_source":
            args["change"] = {"kind": "text", "value": "Demo"}
        if t.name == 'motion_save':
            args['composition'] = {'title':'Demo','scenes':[{'name':'Demo','layers':[{'text':'Demo'}]}]}
        if t.name == 'diagram_render':
            args['source'] = 'graph TD\n A-->B'
        if t.name in ('diagram_get', 'diagram_delete'):
            args['id'] = 'a' * 12
        if t.name.startswith('diagram_document_') and 'id' in required:
            args['id'] = 'a' * 12
        if t.name.startswith('diagram_style_') and 'id' in required:
            args['id'] = 'a' * 12
        if t.name == 'diagram_style_apply':
            args['style_id'] = 'b' * 12
            args['node_ids'] = ['shape']
        if t.name == 'diagram_brand_onboard':
            args['colors'] = {'accent': '#123456'}
        if t.name in ('motion_get','motion_render'):
            args['id'] = 'a' * 32
        if t.name.startswith('benchmark_'):
            for field in ('id', 'before', 'after'):
                if field in required:
                    args[field] = 'a' * 12
        try:
            t.input_model.model_validate(args)
        except Exception as error:  # noqa: BLE001
            pytest.fail(f"{t.name} failed to validate minimal args {args}: {error}")


def test_call_tool_unknown_name_raises_keyerror(services):
    with pytest.raises(KeyError):
        call_tool(services, "no_such_tool", {})


def test_call_tool_vitruvius_status(services):
    result = call_tool(services, "vitruvius_status", {})
    assert result["service"] == "vitruvius-hoard"


def test_call_tool_design_search_empty_library(services):
    result = call_tool(services, "design_search", {"query": "contrast"})
    assert result["count"] == 0


def test_call_tool_render_preview(services):
    result = call_tool(services, "render_preview", {"html": "<html></html>"})
    assert result["id"]
    assert "bytes" not in (result["files"][0].keys() if result["files"] else [])


def test_call_tool_tokens_roundtrip(services):
    created = call_tool(services, "tokens_generate", {"name": "Demo", "base_color": "#3355ff"})
    got = call_tool(services, "tokens_get", {"id": created["id"], "format": "css"})
    assert got["content"].startswith(":root")
    listed = call_tool(services, "tokens_list", {})
    assert listed["count"] == 1
    deleted = call_tool(services, "tokens_delete", {"id": created["id"]})
    assert deleted["ok"] is True


def test_tokens_roles_in_get_and_compact_list_and_tokens_id_alias(services):
    created = call_tool(services, "tokens_generate", {"name": "Roles", "base_color": "#3355ff"})
    full = call_tool(services, "tokens_get", {"tokens_id": created["id"]})  # the family's spelling of `id`
    assert full["id"] == created["id"] and full["tokens"]["color"]
    assert full["roles"]["light"]["background"] and full["roles"]["dark"]["text"] and full["roles"]["fonts"]["body"]
    assert full["roles"]["radius"]["lg"]
    compact = call_tool(services, "tokens_list", {"compact": True})["design_systems"][0]
    assert set(compact) == {"id", "name", "created_ts", "roles"} and compact["roles"] == full["roles"]
    plain = call_tool(services, "tokens_list", {})["design_systems"][0]
    assert "css" in plain and "roles" in plain and "tokens" not in plain


def test_call_tool_sources_list_and_add(services):
    listed = call_tool(services, "sources_list", {})
    before = listed["count"]
    call_tool(services, "source_add", {"url": "https://example.com/repo.git"})
    listed2 = call_tool(services, "sources_list", {})
    assert listed2["count"] == before + 1


def test_call_tool_reference_add_and_delete(services):
    added = call_tool(services, "reference_add", {"html": "<html></html>", "video": False, "analyze": False})
    fetched = call_tool(services, "reference_get", {"id": added["id"]})
    assert fetched["id"] == added["id"]
    deleted = call_tool(services, "reference_delete", {"id": added["id"]})
    assert deleted["ok"] is True


def test_render_and_lint_accept_a_page_on_disk(services, tmp_path):
    page = tmp_path / "site" / "index.html"
    page.parent.mkdir()
    page.write_text("<html><body><h1>Pan del día</h1></body></html>", encoding="utf-8")
    by_file = call_tool(services, "render_preview", {"path": str(page)})
    by_folder = call_tool(services, "design_lint", {"path": str(page.parent)})
    assert "id" in by_file and "findings" in by_folder


@pytest.mark.parametrize(("root", "warns"), [
    ('<html lang="es">', False),
    ("<HTML data-other='>' LANG=es>", False),
    ('<html lang="  ">', True),
    ('<!-- <html lang="es"> --><html>', True),
])
def test_static_design_lint_reads_document_language(services, root, warns):
    html = f"<!doctype html>{root}<body><h1 lang='es'>Las Trojes</h1></body></html>"
    result = call_tool(services, "design_lint", {"html": html, "packs": ["core"], "engines": ["static"]})

    assert any(item["check_id"] == "a11y.no-lang" for item in result["findings"]) == warns


def test_local_page_errors_are_clear(tmp_path):
    from vitruvius_hoard.agent_tools import read_local_page
    import pytest

    with pytest.raises(ValueError, match="No such page"):
        read_local_page(str(tmp_path / "missing.html"))
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(ValueError, match="Not an HTML file"):
        read_local_page(str(tmp_path / "notes.txt"))


def test_software_catalog_explains_measured_heading_balance():
    from vitruvius_hoard.software.host import catalog

    native = next(row for row in tool_catalog() if row["name"] == "app_project_render")
    bundled = next(row for row in catalog() if row["name"] == native["name"])
    assert bundled == native
    assert "balance.styles" in bundled["description"] and "ratio_pct" in bundled["description"]


def test_software_catalog_explains_style_groups_and_target_locks():
    from vitruvius_hoard.software.host import catalog

    native = next(row for row in tool_catalog() if row["name"] == "app_project_selection")
    bundled = next(row for row in catalog() if row["name"] == native["name"])
    assert bundled == native
    assert "style_groups" in bundled["description"] and "style_locks" in bundled["description"]


def test_patch_catalog_explains_retry_for_the_whole_batch():
    from importlib.resources import files
    import json

    card = next(row for row in tool_catalog() if row["name"] == "app_project_patch")
    bundled = json.loads(files("vitruvius_hoard.software").joinpath("catalog.json").read_text(encoding="utf-8"))
    software_card = next(row for row in bundled if row["name"] == card["name"])
    assert software_card["description"] == card["description"]
    assert software_card["inputSchema"] == card["inputSchema"]
    properties = card["inputSchema"]["properties"]
    for key in ("file", "old", "new"):
        assert properties[key]["type"] == "string" and "anyOf" not in properties[key]
    assert "replacements" not in card["inputSchema"]["required"]
    assert "retry_with" in card["description"]
    assert "Keep the rest of the batch" in card["description"]
    assert "Conserva el resto del lote" in card["description"]
    schema = card["inputSchema"]["$defs"]["AppLiteralReplacement"]["properties"]["occurrence"]
    assert {"minimum": 1, "type": "integer"} in schema["anyOf"]
    removal = card["inputSchema"]["$defs"]["FormControlRemoval"]["properties"]
    assert "label:" in removal["control"]["description"]
    assert "original form" in removal["control"]["description"]
    assert "@" not in removal["control"]["description"]
    assert "@" in removal["form"]["description"]
    assert "@N" not in card["description"]
