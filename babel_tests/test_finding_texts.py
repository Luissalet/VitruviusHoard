"""What the checker says has a Spanish form in the interface."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parent.parent / "babel_client/src/finding.ts"
CODE = """
import json
import shutil
from json import nothing_here
import json.absent

class Mine(json.JSONEncoder):
    pass

json.dump_all({})
json.JSONEncoder().missing()
Mine().missing()
shutil.copyfile("a")
shutil.copyfile("a", "b", "c", "d")
shutil.copyfile("a", "b", wrong=1)
"""


def spanish(messages):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"import {{ findingText }} from {json.dumps(SOURCE.as_uri())}; console.log(JSON.stringify({json.dumps(messages)}.map((m) => findingText('es', m))));"
    done = subprocess.run([node, "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if "bad option" in done.stderr or "Unknown file extension" in done.stderr:
        pytest.skip("this node does not read TypeScript")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_base_class_is_told_apart():
    [text] = spanish(["'x' does not exist on 'C': the class does not define it and its base 'a.B' in lib 1.2 has no such member."])
    assert text == "«x» no existe en «C»: la clase no lo define y su base «a.B», en lib 1.2, tampoco."


def test_a_note_of_the_library_stays_as_it_is():
    assert spanish(["Use other() instead."]) == ["Use other() instead."]


def test_every_message_of_the_checker_has_a_spanish_form(conn, builtin_env):
    from babels_hoard import checker

    found = checker.api_check_code(conn, CODE, env_row=builtin_env)["findings"]
    assert {f["code"] for f in found} >= {"unknown_attribute", "unknown_module", "unexpected_keyword", "too_many_positional", "missing_required"}
    for finding, text in zip(found, spanish([f["message"] for f in found])):
        assert "«" in text or ", en " in text, finding["message"]
        assert " does not " not in text and " is " not in text, text
