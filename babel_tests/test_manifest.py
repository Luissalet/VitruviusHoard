from pathlib import Path

import pytest

from babel_tests.faustus_manifest import ManifestError, check_repo, validate

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("folder,plugin_id", [(".", "vitruvius"), ("compatibility/babel", "babel"), ("compatibility/theseus", "theseus")])
def test_manifest_passes_faustus_checks(folder, plugin_id):
    data = check_repo(REPO_ROOT / folder)
    assert data["id"] == plugin_id
    assert data["mcp"]["transport"] == "stdio"


BASE = {"schema": 1, "id": "demo", "name": "Demo", "mcp": {"command": "python"}}


def test_skills_block_follows_the_faustus_rules():
    assert validate({**BASE, "skills": {"slugs": ["a"], "tags": ["b"], "categories": [], "limit": 0}})
    for bad in ({"slugs": "a"}, {"limit": -1}, {"limit": True}, {"other": []}):
        with pytest.raises(ManifestError):
            validate({**BASE, "skills": bad})
