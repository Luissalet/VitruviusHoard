"""The conversation credits the assistant only with removals made by its own turn."""
import json
import re
import shutil
import subprocess

import pytest

from vitruvius_hoard.copilot_canvas_page import PAGE_JS as LAUNCHER_JS

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")


def published(turn_lang, history_after):
    source = re.search(r"  async function publishControlRemovals\(turn, after\) \{.*?\n  \}\n", LAUNCHER_JS, re.S)[0]
    script = (
        "const out = [];\n"
        "function publishConversation(turn, role, text, speaker, part) { out.push({role, text, speaker, part}); }\n"
        + source
        + "\nconst turn = {editLang: " + json.dumps(turn_lang) + ", journal: Promise.resolve([{id: 'old'}])};\n"
        + "publishControlRemovals(turn, " + json.dumps(history_after) + ")"
        + ".then(() => publishControlRemovals(turn, " + json.dumps(history_after) + "))"
        + ".then(() => process.stdout.write(JSON.stringify(out)));\n"
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, encoding="utf-8", timeout=60)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def step(ident, control, author):
    return {"id": ident, "removed_controls": [{"form": "signup", "control": control}], "author": author}


def test_only_the_panel_credited_removal_is_announced_as_the_assistant():
    after = [
        {"id": "old"},
        step("external", "company", {"kind": "agent", "id": "external-editor", "name": "Equipo externo"}),
        step("panel", "phone", {"kind": "agent", "id": "agent", "via": "copilot"}),
        step("anonymous", "postal", {"kind": "agent", "id": "agent"}),
    ]
    rows = published("es", after)
    assert [row["text"] for row in rows] == ["El asistente quitó el control phone (formulario signup) a petición."]
    assert rows[0]["part"] == "removal:panel:0"


def test_english_text_and_no_repeat():
    rows = published("en", [step("panel", "phone", {"kind": "agent", "via": "copilot"})])
    assert [row["text"] for row in rows] == ["The assistant removed control phone (form signup) as requested."]


def test_uncredited_removal_is_not_announced():
    assert published("es", [step("external", "company", {"kind": "agent", "id": "x"})]) == []
