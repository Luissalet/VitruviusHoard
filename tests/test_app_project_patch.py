"""Literal project patches through the agent write path."""
from hashlib import sha256
import json
from urllib.request import urlopen
from uuid import uuid4

import pytest

from vitruvius_hoard.hoard_link.agentkit import AppError

CSS = ".card { padding: 12px; }\n"
FILES = {
    "assets/style.css": CSS,
    "assets/logo.png": "iVBORw0KGgo=",
    "notes.md": "aaa\n",
    "pages/index.html": "<h1>Initial</h1>\n",
}


@pytest.fixture
def project(client):
    projects = client.svc.app_projects
    created = projects.create("Patch example", files=FILES)
    return projects.get(created["id"])


def call(client, name, arguments):
    return client.post("/api/agent/call", headers={
        "Authorization": f"Bearer {client.svc.token}", "X-Agent-Id": "patch-author",
    }, json={"name": name, "arguments": arguments})


def patch(client, project, replacements, **options):
    return call(client, "app_project_patch", {
        "id": project["id"], "expected_revision": project["revision"],
        "replacements": replacements, **options,
    })


def replacement(file, old, new):
    return {"file": file, "old": old, "new": new}


def test_simple_patch_keeps_html_quotes_and_can_be_undone(client, project):
    source = '<h1 id="heading">Revised</h1><p title="Details">Text</p>'
    response = call(client, "app_project_patch", {
        "id": project["id"], "expected_revision": project["revision"],
        **replacement("pages/index.html", "<h1>Initial</h1>", source),
    })
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt["changed_files"][0]["bytes"] == len(source.encode("utf-8")) + 1
    assert client.svc.app_projects.get(project["id"])["files"]["pages/index.html"] == source + "\n"
    restored = call(client, receipt["undo"]["tool"], receipt["undo"]["arguments"])
    assert restored.status_code == 200
    assert restored.json()["files"] == project["files"]


def test_simple_retry_is_callable_and_preserves_empty_replacement(client, project):
    args = {"id": project["id"], "expected_revision": project["revision"], "lang": "es",
            **replacement("notes.md", "aa", "")}
    response = call(client, "app_project_patch", args)
    assert response.status_code == 400
    error = response.json()
    assert error["code"] == "literal_match"
    assert error["occurrences"] == 2
    assert error["retry_with"] == {**args, "occurrence": 1}
    [record] = client.svc.app_projects.edit_rejections(project["id"])["rejections"]
    assert record["replacements"] == [replacement("notes.md", "aa", "")]
    assert call(client, "app_project_patch", {**error["retry_with"], "occurrence": 2}).status_code == 200
    assert client.svc.app_projects.get(project["id"])["files"]["notes.md"] == "a\n"


@pytest.mark.parametrize(("fields", "message"), [
    ({}, "missing file, old, new"),
    ({"file": "notes.md", "old": "aaa"}, "missing new"),
    ({"old": "aaa", "new": ""}, "missing file"),
    ({"file": "notes.md", "new": ""}, "missing old"),
    ({"file": "notes.md", "replacements": [replacement("notes.md", "aaa", "b")]}, "not both"),
    ({"occurrence": 1, "replacements": [replacement("notes.md", "aaa", "b")]}, "not both"),
])
def test_simple_patch_rejects_mixed_and_incomplete_forms(client, project, fields, message):
    response = call(client, "app_project_patch", {
        "id": project["id"], "expected_revision": project["revision"], **fields,
    })
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_arguments"
    assert message in response.json()["error"]
    assert client.svc.app_projects.get(project["id"]) == project


def test_one_literal_patch_updates_live_preview_and_returns_undo(client, project):
    projects = client.svc.app_projects
    opened = projects.preview(project["id"])
    new_css = CSS.replace("12px", "16px") + "/* edición */\n"
    response = patch(client, project, [replacement("assets/style.css", CSS, new_css)])
    assert response.status_code == 200, response.text
    receipt = response.json()
    content = new_css.encode("utf-8")
    assert receipt["changed"] and receipt["revision"] != project["revision"]
    assert receipt["bytes"] == len(content)
    assert receipt["changed_files"] == [{
        "path": "assets/style.css", "bytes": len(content), "sha256": sha256(content).hexdigest(),
    }]
    assert "files" not in receipt and "history" not in receipt
    current = projects.get(project["id"])
    assert current["preview"] == receipt["preview"]
    assert current["preview"]["revision"] == receipt["revision"]
    assert all(current["preview"][key] == opened[key] for key in ("url", "session"))
    with urlopen(opened["url"] + "/assets/style.css", timeout=5) as asset:
        assert asset.read() == content
        assert asset.headers["X-Vitruvius-Revision"] == receipt["revision"]
    assert current["history"][-1]["author"] == {"kind": "agent", "id": "patch-author", "name": "patch-author"}
    undo = receipt["undo"]
    restored = call(client, undo["tool"], undo["arguments"])
    assert restored.status_code == 200, restored.text
    assert restored.json()["files"] == project["files"]
    assert restored.json()["preview"]["revision"] == project["revision"]


@pytest.mark.parametrize(("old", "new", "code"), [
    ("<h1>", 'X"titulo-taller">', "invalid_html"),
    ("<h1>Initial</h1>", "<h2>Initial</h2>", "missing_h1"),
    ("<h1>Initial</h1>", "<h1>Initial</h1><section>", "invalid_html"),
    ("<h1>Initial</h1>", "<!-- <h1>Initial</h1> --><script>const heading = '<h1>Initial</h1>';</script>",
     "missing_h1"),
])
def test_damaged_heading_patch_leaves_the_saved_revision_untouched(client, project, old, new, code):
    projects = client.svc.app_projects
    revisions = projects.root / project["id"] / "revisions"
    before = sorted(path.name for path in revisions.iterdir())
    response = patch(client, project, [
        replacement("assets/style.css", "12px", "16px"),
        replacement("pages/index.html", old, new),
    ], lang="es")
    assert response.status_code == 400, response.text
    assert response.json()["code"] == code
    assert response.json()["file"] == "pages/index.html"
    assert projects.get(project["id"]) == project
    assert sorted(path.name for path in revisions.iterdir()) == before


def test_patch_checks_final_markup_and_accepts_omitted_html_end_tags(client, project):
    response = patch(client, project, [
        replacement("pages/index.html", "<h1>", "UNFINISHED"),
        replacement("pages/index.html", "UNFINISHEDInitial</h1>",
                    '<h1>Revised</h1><ul><li>One<li>Two</ul><p>Summary<hr><svg><path d="M0 0"/></svg>'),
    ])
    assert response.status_code == 200, response.text
    assert client.svc.app_projects.get(project["id"])["files"]["pages/index.html"].startswith("<h1>Revised</h1>")


def test_patch_can_move_heading_into_shared_layout(client, project):
    response = patch(client, project, [
        replacement("pages/index.html", "<h1>Initial</h1>", "<p>Details</p>"),
        replacement("layout.html", "{{content}}", "<h1>Initial</h1>{{content}}"),
    ])
    assert response.status_code == 200, response.text
    current = client.svc.app_projects.get(project["id"])
    assert "<h1>Initial</h1>" in current["files"]["layout.html"]
    assert "<h1>" not in current["files"]["pages/index.html"]


def test_patch_keeps_heading_on_other_pages_when_editing_shared_layout(client):
    projects = client.svc.app_projects
    project = projects.create("Shared heading", files={
        "layout.html": "<main><h1>Shared</h1>{{content}}</main>",
        "pages/index.html": "<p>Home</p>", "pages/other.html": "<p>Other</p>",
    })
    response = patch(client, project, [
        replacement("layout.html", "<h1>Shared</h1>", ""),
        replacement("pages/index.html", "<p>Home</p>", "<h1>Home</h1>"),
    ])
    assert response.status_code == 400, response.text
    assert response.json()["code"] == "missing_h1"
    assert response.json()["file"] == "pages/other.html"
    assert projects.get(project["id"])["revision"] == project["revision"]


def test_multiple_replacements_are_ordered_and_saved_together(client, project):
    response = patch(client, project, [
        replacement("assets/style.css", "12px", "16px"),
        replacement("pages/index.html", "Initial", "Revised"),
        replacement("assets/style.css", "16px", "20px"),
    ])
    assert response.status_code == 200, response.text
    receipt = response.json()
    current = client.svc.app_projects.get(project["id"])
    assert current["history"][:-1] == project["history"]
    assert current["files"]["assets/style.css"] == CSS.replace("12px", "20px")
    assert current["files"]["pages/index.html"] == "<h1>Revised</h1>\n"
    assert current["preview"]["state"] == "stopped"
    assert [file["path"] for file in receipt["changed_files"]] == ["assets/style.css", "pages/index.html"]
    assert receipt["bytes"] == sum(file["bytes"] for file in receipt["changed_files"])


@pytest.mark.parametrize(("old", "matches"), [("missing", 0), ("aa", 2)])
def test_match_error_counts_occurrences_and_rolls_back_prior_entries(client, project, old, matches):
    response = patch(client, project, [
        replacement("assets/style.css", "12px", "16px"),
        replacement("notes.md", old, "b"),
    ], lang="es")
    assert response.status_code == 400, response.text
    result = response.json()
    assert result["file"] == "notes.md" and result["replacement"] == 2
    assert result["occurrences"] == matches
    assert str(matches) + " apariciones" in result["error"]
    assert client.svc.app_projects.get(project["id"]) == project


def test_stale_patch_conflicts_even_with_disjoint_files(client, project):
    projects = client.svc.app_projects
    latest = projects.update(project["id"], {"notes.md": "Updated\n"}, project["revision"])
    response = patch(client, project, [replacement("assets/style.css", "12px", "16px")])
    assert response.status_code == 409
    assert response.json()["revision"] == latest["revision"]
    assert projects.get(project["id"])["files"] == latest["files"]


@pytest.mark.parametrize(("path", "new", "status", "code"), [
    ("assets/logo.png", "ignored", 400, "unsupported_file"),
    ("../notes.md", "ignored", 400, "invalid_path"),
    ("C:/notes.md", "ignored", 400, "invalid_path"),
    ("/notes.md", "ignored", 400, "invalid_path"),
    ("assets/new.css", "ignored", 404, "not_found"),
    ("assets/style.css", "\0binary", 400, "invalid_text"),
])
def test_rejects_binary_missing_files_and_paths_outside_project(client, project, path, new, status, code):
    response = patch(client, project, [replacement(path, "12px", new)])
    assert response.status_code == status, response.text
    assert response.json()["code"] == code
    assert client.svc.app_projects.get(project["id"]) == project


def test_no_effective_change_has_zero_bytes_and_no_undo(client, project):
    response = patch(client, project, [
        replacement("assets/style.css", "12px", "16px"),
        replacement("assets/style.css", "16px", "12px"),
    ])
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt["revision"] == project["revision"]
    assert not receipt["changed"] and receipt["bytes"] == 0 and receipt["changed_files"] == []
    assert "undo" not in receipt
    assert client.svc.app_projects.get(project["id"]) == project


FORM_FIELD = '<label>Nombre <input name="name"></label>'
FORM_BUTTON = '<button>Enviar inscripción</button>'
EXTRA_FIELD = '<label>Ciudad <input name="city"></label>'


def registration_project(client, *, button=FORM_BUTTON, suffix=""):
    return client.svc.app_projects.create("Taller de papel", files={
        "pages/index.html": f'<h1>Taller de papel</h1><form id="enrol">{FORM_FIELD}{button}</form>{suffix}',
    })


def test_agent_patch_keeps_the_form_button_when_adding_a_field(client):
    projects = client.svc.app_projects
    project = registration_project(client)
    path = "pages/index.html"
    projects.preview(project["id"])
    current = projects.get(project["id"])
    cursor, _, _ = projects.revision_cursor(project["id"], current["revision"])

    response = patch(client, current, [replacement(path, FORM_BUTTON, EXTRA_FIELD)], lang="es")

    assert response.status_code == 400, response.text
    assert response.json()["code"] == "form_control_removed"
    assert response.json()["file"] == path
    assert response.json()["form"] == "enrol"
    assert "enviar" in response.json()["error"]
    assert response.json()["preserve_fragment"] == FORM_BUTTON
    assert projects.get(project["id"]) == current
    assert projects.revision_cursor(project["id"], current["revision"])[0] == cursor


def test_agent_update_cannot_move_the_button_to_an_unrelated_form(client):
    project = registration_project(client, suffix='<form id="other"></form>')
    path = "pages/index.html"
    source = project["files"][path].replace(FORM_BUTTON, "").replace(
        '<form id="other">', '<form id="other">' + FORM_BUTTON,
    )
    response = call(client, "app_project_update", {"id": project["id"], "files": {path: source},
                                                   "expected_revision": project["revision"]})
    assert response.status_code == 400, response.text
    assert response.json()["code"] == "form_control_removed"
    assert response.json()["form"] == "enrol"


def test_agent_patch_can_switch_button_element_or_move_it_outside_its_form(client):
    project = registration_project(client)
    response = patch(client, project, [
        replacement("pages/index.html", FORM_BUTTON, EXTRA_FIELD),
        replacement("pages/index.html", "</form>", '</form><input type="submit" form="enrol" value="Enviar">'),
    ])
    assert response.status_code == 200, response.text
    assert response.json()["revision"] != project["revision"]


def test_agent_patch_keeps_a_named_field_when_adding_another_field_of_the_same_type(client):
    project = registration_project(client)
    response = patch(client, project, [replacement("pages/index.html", FORM_FIELD, EXTRA_FIELD)])
    assert response.status_code == 400, response.text
    assert response.json()["code"] == "form_control_removed"
    assert response.json()["name"] == "name"


@pytest.mark.parametrize("swap", [False, True])
def test_agent_patch_matches_anonymous_forms_without_relying_on_order_or_count(client, swap):
    path = "pages/index.html"
    registration = f"<form>{FORM_FIELD}{FORM_BUTTON}</form>"
    newsletter = '<form><input type="email" name="newsletter"><button type="button">Preferences</button></form>'
    old = registration + newsletter if swap else registration
    new = newsletter + registration if swap else registration.replace(FORM_BUTTON, EXTRA_FIELD) + newsletter
    projects = client.svc.app_projects
    project = projects.create("Registration and newsletter", files={path: "<h1>Workshop</h1>" + old})
    before = projects.get(project["id"])

    response = patch(client, before, [replacement(path, old, new)])

    if swap:
        assert response.status_code == 200, response.text
        assert projects.get(project["id"])["files"][path] == "<h1>Workshop</h1>" + new
    else:
        assert response.status_code == 400, response.text
        assert response.json()["code"] == "form_control_removed"
        assert response.json()["control"] == "submit"
        assert projects.get(project["id"]) == before


def test_agent_patch_ignores_hidden_template_buttons_and_keeps_other_controls(client):
    project = registration_project(client, button='<template><button>Ejemplo</button></template>')
    path = "pages/index.html"
    response = patch(client, project, [replacement(path, FORM_FIELD, "")], lang="en")
    assert response.status_code == 400, response.text
    assert response.json()["control"] == "input:text"
    assert "text field" in response.json()["error"]
    response = patch(client, project, [replacement(path, "<button>Ejemplo</button>", "")])
    assert response.status_code == 200, response.text


def test_person_can_remove_a_button_from_a_form(client):
    project = registration_project(client)
    path = "pages/index.html"
    revised = client.svc.app_projects.update(project["id"], {
        path: project["files"][path].replace(FORM_BUTTON, ""),
    }, project["revision"])
    assert FORM_BUTTON not in revised["files"][path]


def test_canvas_rejections_keep_turn_language_and_leave_source_history_untouched(client):
    project = registration_project(client)
    id = project["id"]
    revision = project["revision"]
    turn = "45110000-0000-4000-8000-000000000001"
    api = f"/api/app-projects/{id}"
    assert client.post(api + "/edit-turn", json={"turn": turn, "lang": "es"}).json()["active"]
    path = "pages/index.html"

    removed = patch(client, project, [replacement(path, FORM_FIELD, EXTRA_FIELD)], lang="en").json()
    assert removed["code"] == "form_control_removed" and removed["error"].startswith("La edición")
    assert removed["preserve_fragment"] == '<input name="name">'
    absent = patch(client, project, [replacement(path, "Taller de papal", "Otro")]).json()
    assert absent["code"] == "literal_match" and absent["occurrences"] == 0
    assert absent["closest_literal"] == "Taller de papel"
    again = patch(client, project, [replacement(path, "Taller de papal", "Otro")]).json()
    assert again["retry_limit_reached"] is True
    assert again["hint"] == "Deja de editar en este turno. Explica a la persona qué intentaste cambiar y por qué se rechazó."
    rows = client.get(api + "/edit-rejections", params={"turn": turn}).json()["rejections"]
    assert [row["id"] for row in rows] == [error["rejection_id"] for error in (removed, absent, again)]
    assert [row["consecutive"] for row in rows] == [1, 2, 3]
    assert rows[0]["replacements"] == [replacement(path, FORM_FIELD, EXTRA_FIELD)]
    assert client.svc.app_projects.get(id)["revisions"] == [revision]

    saved = patch(client, project, [replacement(path, FORM_FIELD, FORM_FIELD + EXTRA_FIELD)]).json()
    assert saved["changed"]
    retry = patch(client, {**project, "revision": saved["revision"]},
                  [replacement(path, "Taller de papal", "Otro")]).json()
    assert "retry_limit_reached" not in retry
    assert client.get(api + "/edit-rejections", params={"turn": turn}).json()["rejections"][-1]["consecutive"] == 1


def test_newest_canvas_turn_gets_rejections_and_retries_preserve_its_count(client):
    project = registration_project(client)
    api = f"/api/app-projects/{project['id']}"
    older, active = str(uuid4()), str(uuid4())

    def bind(turn, lang, opened=True):
        return client.post(api + "/edit-turn", json={"turn": turn, "lang": lang, "active": opened}).json()["active"]

    assert bind(older, "es")
    assert bind(active, "en")
    edits = [replacement("pages/index.html", "Taller de papal", "Otro")]
    first = patch(client, project, edits, lang="es").json()
    assert bind(older, "es")  # An older tab retrying the same registration doesn't take over.
    second = patch(client, project, edits).json()
    assert bind(active, "en")  # An active tab retrying registration keeps its streak.
    third = patch(client, project, edits).json()
    assert third["retry_limit_reached"] is True
    assert third["hint"] == "Stop editing in this turn. Explain what you tried to change and why the edit was rejected."
    assert client.get(api + "/edit-rejections", params={"turn": older}).json()["rejections"] == []
    rows = client.get(api + "/edit-rejections", params={"turn": active}).json()["rejections"]
    assert [row["id"] for row in rows] == [item["rejection_id"] for item in (first, second, third)]
    assert [row["consecutive"] for row in rows] == [1, 2, 3]
    assert not bind(active, "en", opened=False)
    fallback = patch(client, project, edits).json()
    rows = client.get(api + "/edit-rejections", params={"turn": older}).json()["rejections"]
    assert [(row["id"], row["consecutive"]) for row in rows] == [(fallback["rejection_id"], 1)]


@pytest.mark.parametrize("threshold,generation_size", [("entries", 32), ("bytes", 3)])
def test_edit_rejection_journal_rotates_and_keeps_accepting_new_rows(client, threshold, generation_size):
    projects = client.svc.app_projects
    id = registration_project(client)["id"]
    turn = str(uuid4())
    projects.bind_edit_turn(id, turn, "en", True)
    error = AppError("literal_match", "The original text is missing")
    edits = ({"replacements": [replacement("pages/index.html", "á" * 300, "ñ" * 300)] * 64}
             if threshold == "bytes" else {})
    saved = []
    for _ in range(2 * generation_size + 2):
        saved.append(projects.record_edit_rejection(id, "app_project_patch", edits, error, turn))

    previous, current = projects._diagnostic_paths(projects.root / id)
    generations = []
    for journal in previous, current:
        assert journal.stat().st_size <= 768 * 1024
        generations.append([json.loads(line) for line in journal.read_bytes().splitlines()])
    assert generations == [saved[generation_size:2 * generation_size], saved[-2:]]
    if threshold == "bytes":
        assert previous.stat().st_size + len(current.read_bytes().splitlines(keepends=True)[0]) > 768 * 1024
    kept = projects.edit_rejections(id, turn)["rejections"]
    assert kept == saved[generation_size:]
    assert kept[-1]["consecutive"] == 2 * generation_size + 2

IDENTIFIED_BUTTON = '<button id="enviar" type="submit">Enviar inscripción</button>'
CONTACT_FORM = {"file": "pages/index.html", "form": "enrol", "control": "enviar"}


def test_explicit_control_removal_saves_an_undoable_history_step(client):
    project = registration_project(client, button=IDENTIFIED_BUTTON)
    edits = [replacement(CONTACT_FORM["file"], IDENTIFIED_BUTTON, "")]

    rejected = patch(client, project, edits, lang="es")
    assert rejected.status_code == 400
    assert rejected.json()["preserve_fragment"] == IDENTIFIED_BUTTON
    assert rejected.json()["removal_example"] == {"remove_controls": [CONTACT_FORM]}
    assert "Si la persona ha pedido quitar este control" in rejected.json()["error"]
    accepted = patch(client, project, edits, **rejected.json()["removal_example"])
    assert accepted.status_code == 200, accepted.text
    saved = client.svc.app_projects.get(project["id"])
    assert 'id="enviar"' not in saved["files"][CONTACT_FORM["file"]]
    assert FORM_FIELD in saved["files"][CONTACT_FORM["file"]]
    assert saved["history"][-1]["removed_controls"] == [CONTACT_FORM]
    undo = accepted.json()["undo"]
    restored = call(client, undo["tool"], undo["arguments"])
    assert restored.status_code == 200, restored.text
    assert IDENTIFIED_BUTTON in client.svc.app_projects.get(project["id"])["files"][CONTACT_FORM["file"]]


def test_explicit_permission_does_not_allow_removing_another_control(client):
    project = registration_project(client, button=IDENTIFIED_BUTTON)
    path = CONTACT_FORM["file"]
    edits = [replacement(path, FORM_FIELD + IDENTIFIED_BUTTON, "")]
    result = patch(client, project, edits, remove_controls=[CONTACT_FORM])
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "form_control_removed"
    assert result.json()["removal_example"]["remove_controls"][0]["control"] == "name"
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


@pytest.mark.parametrize("case", ["missing", "retained", "renamed", "hidden", "disabled", "noop", "duplicate"])
def test_remove_controls_must_identify_an_actual_removal(client, case):
    project = registration_project(client, button=IDENTIFIED_BUTTON)
    path = CONTACT_FORM["file"]
    new = {
        "missing": "", "retained": IDENTIFIED_BUTTON.replace("Enviar inscripción", "Continuar"),
        "renamed": IDENTIFIED_BUTTON.replace('id="enviar"', 'id="continuar"'),
        "hidden": IDENTIFIED_BUTTON.replace("<button ", "<button hidden "),
        "disabled": IDENTIFIED_BUTTON.replace("<button ", "<button disabled "),
        "noop": IDENTIFIED_BUTTON, "duplicate": "",
    }[case]
    declared = [dict(CONTACT_FORM, control="inexistente")] if case == "missing" else [CONTACT_FORM]
    if case == "duplicate":
        declared.append(CONTACT_FORM)
    result = patch(client, project, [replacement(path, IDENTIFIED_BUTTON, new)], remove_controls=declared)
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_remove_controls"
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_add_phone_and_change_visibility_do_not_require_removal_permission(client):
    project = registration_project(client, button=IDENTIFIED_BUTTON)
    path = CONTACT_FORM["file"]
    phone = '<label>Teléfono <input type="tel" name="phone"></label>'
    hidden = IDENTIFIED_BUTTON.replace("<button ", "<button hidden disabled ")
    result = patch(client, project, [
        replacement(path, FORM_FIELD, FORM_FIELD + phone),
        replacement(path, IDENTIFIED_BUTTON, hidden),
    ])
    assert result.status_code == 200, result.text
    saved = client.svc.app_projects.get(project["id"])
    assert FORM_FIELD + phone + hidden in saved["files"][path]
    assert "removed_controls" not in saved["history"][-1]


def test_explicit_removal_preserves_other_identified_controls_of_the_same_kind(client):
    path = CONTACT_FORM["file"]
    secondary = '<button type="submit" id="secondary">Continue</button>'
    project = registration_project(client, button=IDENTIFIED_BUTTON + secondary)
    result = patch(client, project, [
        replacement(path, IDENTIFIED_BUTTON, ""),
        replacement(path, secondary, secondary.replace('id="secondary"', 'id="other"')),
    ], remove_controls=[CONTACT_FORM])
    assert result.status_code == 400
    assert result.json()["code"] == "form_control_removed"
    assert result.json()["removal_example"]["remove_controls"][0]["control"] == "secondary"
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_anonymous_form_error_suggests_its_position_and_the_control_label(client):
    path = CONTACT_FORM["file"]
    button = f"<label>Send{FORM_BUTTON}</label>"
    source = f"<h1>Workshop</h1><form>{FORM_FIELD}{button}</form>"
    project = client.svc.app_projects.create("Anonymous form", files={path: source})
    edits = [replacement(path, button, "")]
    denied = patch(client, project, edits, lang="en")
    assert denied.status_code == 400
    details = denied.json()["removal_example"]
    assert details == {"remove_controls": [{"file": path, "form": "@1", "control": "label:Send"}]}
    assert "If the person asked to remove this control" in denied.json()["error"]
    allowed = patch(client, project, edits, **details)
    assert allowed.status_code == 200, allowed.text


def test_update_accepts_form_and_control_names_and_edit_source_rejects_unused_permission(client):
    path = CONTACT_FORM["file"]
    button = '<button id="send-button" name="send" type="submit">Enviar</button>'
    source = f'<h1>Workshop</h1><form id="signup" name="contact">{FORM_FIELD}{button}</form>'
    project = client.svc.app_projects.create("Signup", files={path: source})
    base = {"id": project["id"], "expected_revision": project["revision"],
            "remove_controls": [{"form": "contact", "control": "send"}]}
    no_removal = call(client, "app_project_edit_source", {
        **base, "vsrc": f"{path}:1:{source.index(button) + 1}", "tag": "button",
        "change": {"kind": "text", "value": "Continuar"},
    })
    assert no_removal.status_code == 400
    assert no_removal.json()["code"] == "invalid_remove_controls"
    result = call(client, "app_project_update", {**base, "files": {path: source.replace(button, "")}})
    assert result.status_code == 200, result.text
    assert result.json()["history"][-1]["removed_controls"] == [
        {"file": path, "form": "signup", "control": "send-button"},
    ]


def test_removal_example_identifies_the_removed_button_when_another_button_changes(client):
    path = CONTACT_FORM["file"]
    alternate = '<button id="volver" type="submit">Volver</button>'
    project = registration_project(client, button=alternate + IDENTIFIED_BUTTON)
    edits = [
        replacement(path, alternate, alternate.replace("Volver", "Regresar")),
        replacement(path, IDENTIFIED_BUTTON, ""),
    ]
    rejected = patch(client, project, edits)
    assert rejected.status_code == 400
    assert rejected.json()["removal_example"] == {"remove_controls": [CONTACT_FORM]}
    assert patch(client, project, edits, remove_controls=[CONTACT_FORM]).status_code == 200


def test_explicit_removal_does_not_accept_retyping_an_input_as_hidden(client):
    project = registration_project(client, button=IDENTIFIED_BUTTON)
    path = CONTACT_FORM["file"]
    result = patch(client, project, [
        replacement(path, '<input name="name">', '<input type="hidden" name="name">'),
    ], remove_controls=[dict(CONTACT_FORM, control="name")])
    assert result.status_code == 400
    assert result.json()["code"] == "invalid_remove_controls"


@pytest.mark.parametrize("old", [
    '<input id=»persona» name=»persona»>',
    'id=»persona» name=»persona»',
])
def test_patch_recovers_legacy_attribute_quotes(client, project, old):
    projects = client.svc.app_projects
    path = "pages/index.html"
    original = '<h1>Initial</h1><input id="persona" name="persona">'
    project = projects.update(project["id"], {path: original}, project["revision"])
    replacement_html = old.replace('id=»persona»', 'id=“persona”').replace('name=»persona»', 'name=«nombre»')
    result = patch(client, project, [replacement(path, old, replacement_html)])
    assert result.status_code == 200, result.text
    assert result.json()["quotes_normalized"] == 8
    saved = projects.get(project["id"])
    assert saved["files"][path] == original.replace('name="persona"', 'name="nombre"')
    assert "quotes_normalized" not in saved["history"][-1]


def test_patch_uses_original_offsets_for_the_unique_translated_literal(client, project):
    path = "pages/index.html"
    projects = client.svc.app_projects
    original = '<h1>«Initial»</h1><i title="x">«Literal»</i>'
    project = projects.update(project["id"], {path: original}, project["revision"])
    result = patch(client, project, [replacement(
        path, '<i title=»x»>"Literal"</i>', '<i title=«nuevo»>«Literal»</i>',
    )])
    assert result.status_code == 200, result.text
    assert result.json()["quotes_normalized"] == 6
    saved = projects.get(project["id"])
    assert saved["files"][path] == original.replace('title="x"', 'title="nuevo"')


def test_patch_rejects_overlapping_translated_matches(client, project):
    path = "pages/index.html"
    projects = client.svc.app_projects
    project = projects.update(project["id"], {path: "<h1>Initial</h1><p>«««</p>"}, project["revision"])
    result = patch(client, project, [replacement(path, "««", "Más")])
    assert result.status_code == 400
    assert result.json()["code"] == "literal_match"
    assert result.json()["occurrences"] == 2
    assert projects.get(project["id"])["revision"] == project["revision"]


def test_patch_rejects_ambiguous_translated_literals(client, project):
    projects = client.svc.app_projects
    path = "pages/index.html"
    source = ('<h1>Initial</h1><i class="x"></i><i class="x"></i>'
              '<p>«Cómo nos conociste»</p><p>“Cómo nos conociste”</p>')
    project = projects.update(project["id"], {path: source}, project["revision"])
    project = projects.get(project["id"])
    for old, count in [('<i class=«x»>', 2), ('<p>«Cómo nos conociste»</p>', 2), ('<p>Missing</p>', 0)]:
        result = patch(client, project, [replacement(path, old, "<p>Other</p>")])
        assert result.status_code == 400
        assert result.json()["code"] == "literal_match"
        assert result.json()["occurrences"] == count
    assert projects.get(project["id"]) == project


def test_html_update_recovers_attribute_delimiters_and_preserves_literal_quotes(client, project):
    path = "pages/index.html"
    html = ('<h1>«Cómo nos conociste»</h1><label for=«answer»>«Texto»</label>'
            '<input id=“answer” aria-label=»Respuesta» title="Texto «literal»">'
            '<script>const example = "<i class=«x»>";</script>'
            '<style>.x::after { content: "<i title=»x»>"; }</style>'
            '<!-- <i class=«x»> -->')
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "files": {path: html},
    })
    assert result.status_code == 200, result.text
    assert result.json()["quotes_normalized"] == 6
    saved = client.svc.app_projects.get(project["id"])
    assert saved["files"][path] == html.replace('for=«answer»', 'for="answer"').replace(
        'id=“answer”', 'id="answer"').replace('aria-label=»Respuesta»', 'aria-label="Respuesta"')
    assert "quotes_normalized" not in saved["history"][-1]


@pytest.mark.parametrize(("tag", "attribute", "value"), [
    ("p", "title", '«Dijo «hola»>allí»'),
    ("img", "alt", '“Dijo «uno» y “dos””'),
    ("input", "value", '»Elegí «sí» ayer»'),
    ("p", "title", '«Dijo &quot;algo&quot; y "otra cosa"»'),
])
def test_html_update_rejects_typographic_delimiters_with_complex_values(client, project, tag, attribute, value):
    path = "pages/index.html"
    tail = "Texto</p>" if tag == "p" else ""
    html = f"<h1>Initial</h1>\n<{tag} {attribute}={value}>{tail}"
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "files": {path: html}, "lang": "es",
    })
    assert result.status_code == 400, result.text
    receipt = result.json()
    assert receipt["code"] == "invalid_attribute_quotes"
    assert receipt["attribute"] == attribute
    assert receipt["line"] == 2
    assert receipt["example"] == f'{attribute}="value"'
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_html_patch_rejects_nested_typographic_quotes_in_new(client, project):
    result = patch(client, project, [replacement(
        "pages/index.html", "<h1>Initial</h1>", "<h1>Initial</h1><img alt=«Pieza «bruñida»»>",
    )], lang="es")
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_attribute_quotes"
    assert result.json()["attribute"] == "alt"
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


@pytest.mark.parametrize("attributes", [
    'title="antes» data-note="después"',
    'title="antes» data-note=" después"',
    """title='antes» data-note='después'""",
    'title="antes» data-note=después',
])
def test_html_update_rejects_mixed_delimiters_before_a_following_attribute(client, project, attributes):
    path = "pages/index.html"
    html = f"<h1>Initial</h1>\n<p {attributes}>Texto</p>"
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "files": {path: html}, "lang": "es",
    })
    assert result.status_code == 400, result.text
    receipt = result.json()
    assert receipt["code"] == "invalid_attribute_quotes"
    assert receipt["attribute"] == "title"
    assert receipt["line"] == 2
    assert receipt["example"] == 'title="value"'
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_html_update_preserves_a_valid_straight_value_with_attribute_like_text(client, project):
    path = "pages/index.html"
    html = '<h1>Initial</h1><p title="Dijo «hola» data-note=">Texto</p>'
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "files": {path: html},
    })
    assert result.status_code == 200, result.text
    assert "quotes_normalized" not in result.json()
    assert client.svc.app_projects.get(project["id"])["files"][path] == html


def test_html_update_rejects_missing_outer_close_even_after_a_nested_close(client, project):
    path = "pages/index.html"
    html = "<h1>Initial</h1><p title=«Dijo «hola»>allí>Texto</p>"
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "files": {path: html}, "lang": "es",
    })
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_attribute_quotes"
    assert result.json()["attribute"] == "title"
    assert result.json()["example"] == 'title="value"'
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


@pytest.mark.parametrize("value", ["«answer", '"answer»'])
def test_html_update_rejects_unclosed_typographic_attribute_delimiters(client, project, value):
    result = call(client, "app_project_update", {
        "id": project["id"], "expected_revision": project["revision"], "lang": "es",
        "files": {"pages/index.html": f"<h1>Initial</h1><input id={value}>"},
    })
    assert result.status_code == 400
    assert result.json()["code"] == "invalid_attribute_quotes"
    assert result.json()["example"]
    assert client.svc.app_projects.get(project["id"]) == project


def test_positional_html_edit_repairs_legacy_delimiters_without_changing_literal_text(client, monkeypatch):
    projects = client.svc.app_projects
    path = "pages/index.html"
    source = ('<h1>«Cómo nos conociste»</h1><form id="form"><label class="input label">«Visible»</label>'
              '<input id="persona" name="persona"></form>')
    legacy = source.replace('class="input label"', 'class=«input label»').replace(
        'id="form"', 'id=“form”').replace('id="persona"', 'id=»persona»')
    # Persist a legacy snapshot using the previous revision validator.
    with monkeypatch.context() as before_guard:
        before_guard.setattr("vitruvius_hoard.app_markup.validate_attribute_quotes", lambda *args: None)
        project = projects.create("Legacy page", template="static-page", files={path: legacy})
    result = call(client, "app_project_edit_source", {
        "id": project["id"], "expected_revision": project["revision"],
        "vsrc": f"{path}:1:{source.index('<label') + 1}", "tag": "label",
        "change": {"kind": "attribute", "name": "title", "value": "«Literal»"},
    })
    assert result.status_code == 200, result.text
    assert result.json()["quotes_normalized"] == 6
    saved = projects.get(project["id"])
    assert saved["files"][path] == source.replace('<label class=', '<label title="«Literal»" class=')
    assert "quotes_normalized" not in saved["history"][-1]
    undo = result.json()["undo"]
    restored = call(client, undo["tool"], undo["arguments"])
    assert restored.status_code == 200, restored.text
    assert restored.json()["files"][path] == legacy


AMBIGUOUS = ('<h1>Reserva</h1>\n<form id="r">\n<label class="campo">Nombre <input name="nombre"></label>\n'
             '<label class="campo">Teléfono <input name="telefono"></label>\n'
             '<label class="campo">Email <input name="email"></label>\n'
             '<label class="campo">Notas <input name="notas"></label>\n<button>Enviar</button>\n</form>\n')


def ambiguous_project(client, project):
    projects = client.svc.app_projects
    return projects.update(project["id"], {"pages/index.html": AMBIGUOUS}, project["revision"])


@pytest.mark.parametrize("lang", ["es", "en"])
def test_an_ambiguous_literal_lists_each_occurrence_and_a_valid_retry(client, project, lang):
    project = ambiguous_project(client, project)
    wanted = replacement("pages/index.html", '<label class="campo">', '<label class="campo grande">')
    result = patch(client, project, [wanted], lang=lang)
    assert result.status_code == 400, result.text
    body = result.json()
    assert body["code"] == "literal_match" and body["occurrences"] == 4
    assert [match["occurrence"] for match in body["matches"]] == [1, 2, 3, 4]
    assert [match["line"] for match in body["matches"]] == [3, 4, 5, 6]
    assert "Teléfono" in body["matches"][1]["context"]
    assert body["retry_with"] == {**wanted, "occurrence": 1}
    assert ("occurrence (1-4)" in body["error"]) and ("retry_with" in body["error"])
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_the_chosen_occurrence_is_the_only_one_replaced(client, project):
    project = ambiguous_project(client, project)
    wanted = replacement("pages/index.html", '<label class="campo">', '<label class="campo grande">')
    result = patch(client, project, [{**wanted, "occurrence": 2}])
    assert result.status_code == 200, result.text
    saved = client.svc.app_projects.get(project["id"])["files"]["pages/index.html"]
    assert saved.count('<label class="campo grande">') == 1
    assert '<label class="campo grande">Teléfono' in saved
    assert saved.replace('<label class="campo grande">', '<label class="campo">', 1) == AMBIGUOUS


@pytest.mark.parametrize(("old", "occurrence", "count"), [
    ('<label class="campo">', 5, 4), ("<h1>Reserva</h1>", 2, 1), ("<p>missing</p>", 1, 0)])
def test_an_occurrence_that_does_not_exist_saves_nothing(client, project, old, occurrence, count):
    project = ambiguous_project(client, project)
    result = patch(client, project, [{**replacement("pages/index.html", old, "<p>x</p>"), "occurrence": occurrence}])
    assert result.status_code == 400, result.text
    body = result.json()
    assert body["code"] == "literal_match" and body["occurrences"] == count
    assert ("retry_with" in body) == (count > 0)
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_a_unique_literal_accepts_occurrence_one(client, project):
    project = ambiguous_project(client, project)
    result = patch(client, project, [{**replacement("pages/index.html", "<h1>Reserva</h1>", "<h1>Reserva hoy</h1>"),
                                      "occurrence": 1}])
    assert result.status_code == 200, result.text


@pytest.mark.parametrize("occurrence", [0, -1, "two", 1.5])
def test_occurrence_must_be_a_positive_integer(client, project, occurrence):
    project = ambiguous_project(client, project)
    result = patch(client, project, [{**replacement("pages/index.html", "<h1>Reserva</h1>", "<h1>X</h1>"),
                                      "occurrence": occurrence}])
    assert result.status_code == 400
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_occurrence_with_typographic_quotes_counts_only_that_occurrence(client, project):
    projects = client.svc.app_projects
    path = "pages/index.html"
    source = '<h1>Initial</h1><i class="x">uno</i><i class="x">dos</i>'
    project = projects.update(project["id"], {path: source}, project["revision"])
    result = patch(client, project, [{**replacement(path, '<i class=«x»>dos', '<i class=«y»>dos'), "occurrence": 1}])
    assert result.status_code == 200, result.text
    assert result.json()["quotes_normalized"] == 4  # two in old at that occurrence, two in new
    assert projects.get(project["id"])["files"][path] == source.replace('<i class="x">dos', '<i class="y">dos')
    ambiguous = patch(client, projects.get(project["id"]), [replacement(path, '<i class=«', '<b class=«')])
    assert ambiguous.json()["occurrences"] == 2


def test_each_replacement_counts_occurrences_in_the_text_left_by_the_previous_one(client, project):
    project = ambiguous_project(client, project)
    path = "pages/index.html"
    result = patch(client, project, [
        {**replacement(path, '<label class="campo">', '<label>'), "occurrence": 1},
        {**replacement(path, '<label class="campo">', '<label>'), "occurrence": 3},
    ])
    assert result.status_code == 200, result.text
    saved = client.svc.app_projects.get(project["id"])["files"][path]
    assert '<label>Nombre' in saved and '<label>Notas' in saved
    assert '<label class="campo">Teléfono' in saved and '<label class="campo">Email' in saved


@pytest.mark.parametrize("path", ["notes.md", "pages/index.html"])
def test_match_count_and_selection_beyond_ten_thousand(client, path):
    prefix = "<h1>Title</h1>\n<p>" if path.endswith(".html") else ""
    suffix = "</p>" if prefix else ""
    source = prefix + "x" * 10_003 + suffix
    projects = client.svc.app_projects
    project = projects.create("Repeated literal", files={path: source})
    edit = replacement(path, "x", "Z")

    rejected = patch(client, project, [edit])
    assert rejected.status_code == 400
    details = rejected.json()
    assert details["occurrences"] == 10_003
    assert len(details["matches"]) == 10
    assert details["retry_with"] == dict(edit, occurrence=1)
    assert projects.get(project["id"])["revision"] == project["revision"]

    result = patch(client, project, [dict(edit, occurrence=10_001)])
    assert result.status_code == 200, result.text
    assert projects.get(project["id"])["files"][path] == prefix + "x" * 10_000 + "Zxx" + suffix
    undo = result.json()["undo"]
    assert call(client, undo["tool"], undo["arguments"]).status_code == 200
    assert projects.get(project["id"])["files"][path] == source


@pytest.mark.parametrize("value", [True, False, "2", 2.0])
def test_occurrence_does_not_coerce_json_values(client, project, value):
    # A unique literal distinguishes validation from a literal_match rejection.
    edit = replacement("notes.md", "aaa", "b")
    result = patch(client, project, [dict(edit, occurrence=value)])
    assert result.status_code == 400, result.text
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_retry_replaces_only_the_rejected_entry_in_a_batch(client, project):
    edits = [
        replacement("assets/style.css", "12px", "24px"),
        replacement("notes.md", "a", "Z"),
        replacement("pages/index.html", "Initial", "Finished"),
    ]
    first = patch(client, project, edits)
    assert first.status_code == 400, first.text
    projects = client.svc.app_projects
    assert projects.get(project["id"])["files"]["assets/style.css"] == CSS
    retry = dict(first.json()["retry_with"], occurrence=2)
    assert patch(client, project, [edits[0], retry, edits[2]]).status_code == 200
    saved = projects.get(project["id"])["files"]
    assert (saved["assets/style.css"], saved["notes.md"], saved["pages/index.html"]) == (
        CSS.replace("12px", "24px"), "aZa\n", "<h1>Finished</h1>\n",
    )


def anonymous_removal_project(client, target, sibling):
    path = "pages/index.html"
    source = f'<h1>Workshop</h1><form id="signup">{target}{sibling}<button>Send</button></form>'
    return client.svc.app_projects.create("Anonymous fields", files={path: source}), path, source


@pytest.mark.parametrize(("markup", "wrapped"), [
    ('<input type="text">', False),
    ('<select><option>Same</option></select>', True),
    ("<textarea></textarea>", False),
])
def test_remove_anonymous_control_by_label(client, markup, wrapped):
    def field(label):
        if wrapped:
            return f'<div><label><span>{label}</span>{markup}</label></div>'
        return f'<div><label>{label}</label>{markup}</div>'

    target, sibling = field("Organisation"), field("City")
    project, path, source = anonymous_removal_project(client, target, sibling)
    result = patch(client, project, [replacement(path, target, "")],
                   remove_controls=[{"file": path, "form": "#signup", "control": "label:Organisation"}])
    assert result.status_code == 200, result.text
    projects = client.svc.app_projects
    saved = projects.get(project["id"])
    assert saved["files"][path] == source.replace(target, "")
    assert saved["history"][-1]["removed_controls"] == [
        {"file": path, "form": "signup", "control": "label:Organisation"},
    ]
    undo = result.json()["undo"]
    assert call(client, undo["tool"], undo["arguments"]).status_code == 200
    assert projects.get(project["id"])["files"][path] == source


def test_anonymous_removal_suggests_actual_control(client):
    first = "<div><label>City</label><input></div>"
    second = "<div><label>Organisation</label><input></div>"
    project, path, _ = anonymous_removal_project(client, second, first)
    result = patch(client, project, [replacement(path, second, "")])
    assert result.status_code == 400
    assert result.json()["code"] == "form_control_removed"
    assert result.json()["removal_example"] == {
        "remove_controls": [{"file": path, "form": "signup", "control": "label:Organisation"}],
    }


@pytest.mark.parametrize(("target", "sibling", "reference"), [
    ("<label>Organisation</label><input>", "<label>City</label><input>", "@2"),
    ("<label>Organisation</label><input>", "<label>City</label><input>", "label:City"),
    ("<label>Shared</label><input>", "<label>Shared</label><input>", "label:Shared"),
    ("<label>Shared</label><input>", '<label for="other">Shared</label><input id="other">', "label:Shared"),
    ('<label for="other">Organisation</label><input>', "<input>", "label:Organisation"),
])
def test_anonymous_removal_rejects_wrong_or_ambiguous_reference(client, target, sibling, reference):
    target, sibling = f'<div class="first">{target}</div>', f'<div class="second">{sibling}</div>'
    project, path, _ = anonymous_removal_project(client, target, sibling)
    result = patch(client, project, [replacement(path, target, "")],
                   remove_controls=[{"file": path, "form": "signup", "control": reference}])
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_remove_controls"
    if reference == "@2":
        assert "label:" in result.json()["error"]
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


@pytest.mark.parametrize("new", [
    '<div><label>Organisation</label><input hidden></div>',
    '<div><label>Organisation</label><input type="hidden"></div>',
    '<div><label>Organisation</label><input disabled></div>',
    '<div><label>Organisation</label><input placeholder="Company"></div>',
    '<div><label>Organisation<textarea></textarea></label></div>',
])
def test_anonymous_removal_rejects_a_retained_label(client, new):
    target = "<div><label>Organisation</label><input></div>"
    sibling = "<div><label>City</label><input></div>"
    project, path, _ = anonymous_removal_project(client, target, sibling)
    result = patch(client, project, [replacement(path, target, new)],
                   remove_controls=[{"file": path, "form": "signup", "control": "label:Organisation"}])
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_remove_controls"
    assert client.svc.app_projects.get(project["id"])["revision"] == project["revision"]


def test_long_overlaps_are_counted_across_separated_runs(client):
    path = "notes.md"
    literal = "ab" * 10_000
    run = literal + "ab" * 10_002
    source = run + "!" + literal
    projects = client.svc.app_projects
    project = projects.create("Overlapping runs", files={path: source})
    edit = replacement(path, literal, "chosen")

    rejected = patch(client, project, [edit])
    assert rejected.status_code == 400
    assert rejected.json()["occurrences"] == 10_004
    chosen = patch(client, project, [dict(edit, occurrence=10_004)])
    assert chosen.status_code == 200, chosen.text
    assert projects.get(project["id"])["files"][path] == run + "!chosen"


REVIEW_FIELDS = {
    label: f"<label>{label}<input required></label>" for label in ("Alpha", "Beta", "Gamma", "New")
}


def create_removal_fixture(client, fields, form_id="signup"):
    path = "pages/index.html"
    form = f'<form id="{form_id}">' if form_id else "<form>"
    button = "<button>Send</button>"
    source = f"<h1>Workshop</h1>{form}{fields}{button}</form>"
    projects = client.svc.app_projects
    created = projects.create("Form controls", files={path: source})
    return projects, projects.get(created["id"]), path


def removal_references(path, form, *controls):
    return [{"file": path, "form": form, "control": control} for control in controls]


@pytest.mark.parametrize("form", ["signup", "@1"])
def test_remove_original_control_after_inserting_a_new_peer(client, form):
    alpha, beta, gamma, new = REVIEW_FIELDS.values()
    projects, project, path = create_removal_fixture(client, alpha + beta + gamma, None if form == "@1" else form)
    result = patch(client, project, [
        replacement(path, alpha, new + alpha),
        replacement(path, beta, ""),
    ], remove_controls=removal_references(path, form, "label:Beta"))
    assert result.status_code == 200, result.text
    saved = projects.get(project["id"])
    assert saved["files"][path] == project["files"][path].replace(alpha + beta + gamma, new + alpha + gamma)
    assert saved["history"][-1]["removed_controls"] == removal_references(path, form, "label:Beta")
    undo = result.json()["undo"]
    assert call(client, undo["tool"], undo["arguments"]).status_code == 200
    assert projects.get(project["id"])["files"] == project["files"]


@pytest.mark.parametrize("change_gamma", ["remove", "change-attribute", "change-label"])
def test_label_permission_preserves_the_installed_control_check(client, change_gamma):
    alpha, beta, gamma = (REVIEW_FIELDS[label] for label in ("Alpha", "Beta", "Gamma"))
    projects, project, path = create_removal_fixture(client, alpha + beta + gamma)
    changed_gamma = {
        "remove": "",
        "change-attribute": gamma.replace("required", "required maxlength=4"),
        "change-label": gamma.replace("Gamma", "Other"),
    }[change_gamma]
    result = patch(client, project, [
        replacement(path, beta, ""),
        replacement(path, gamma, changed_gamma),
    ], remove_controls=removal_references(path, "signup", "label:Beta"))
    if change_gamma != "remove":
        assert result.status_code == 200, result.text
        assert changed_gamma in projects.get(project["id"])["files"][path]
        return
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "form_control_removed"
    assert result.json()["removal_example"] == {
        "remove_controls": removal_references(path, "signup", "label:Gamma"),
    }
    assert projects.get(project["id"]) == project


@pytest.mark.parametrize(("replacement_control", "status"), [
    ("<textarea></textarea>", 400),
    ('<input type="hidden">', 400),
    ('<input type="submit" value="Send">', 200),
])
def test_removing_a_label_does_not_authorize_losing_a_submit(client, replacement_control, status):
    beta, gamma = (REVIEW_FIELDS[label] for label in ("Beta", "Gamma"))
    submit = '<label>Send request<button type="submit">Send</button></label>'
    other = f"<label>Send request{replacement_control}</label>"
    path = "pages/index.html"
    source = f'<form id="signup">{beta}{submit}{gamma}</form>'
    projects = client.svc.app_projects
    created = projects.create("Submit protection", files={path: source})
    project = projects.get(created["id"])
    result = patch(client, project, [replacement(path, beta + submit + gamma, gamma + other)],
                   remove_controls=removal_references(path, "signup", "label:Beta"))
    assert result.status_code == status, result.text
    if status == 200:
        assert projects.get(project["id"])["files"][path] == source.replace(beta + submit + gamma, gamma + other)
        return
    assert result.json()["code"] == "form_control_removed"
    assert result.json()["control"] == "submit"
    assert projects.get(project["id"]) == project


@pytest.mark.parametrize("lang", ["en", "es"])
def test_explicit_removal_rejects_anonymous_control_positions(client, lang):
    first = '<div class="first"><input required></div>'
    second = '<div class="second"><input required></div>'
    projects, project, path = create_removal_fixture(client, first + second)
    result = patch(client, project, [replacement(path, second, "")], lang=lang,
                   remove_controls=removal_references(path, "signup", "@2"))
    assert result.status_code == 400, result.text
    assert result.json()["code"] == "invalid_remove_controls"
    assert "label:" in result.json()["error"]
    assert projects.get(project["id"]) == project


def test_associated_label_is_independent_of_attribute_order(client):
    old = '<label for="alpha">Alpha &amp; peers</label><input id="alpha" required name="alpha" type="text">'
    equivalent = "<label for='alpha'>Alpha &#38; peers</label><INPUT TYPE='TEXT' NAME=alpha REQUIRED=required ID='alpha'>"
    beta = REVIEW_FIELDS["Beta"]
    projects, project, path = create_removal_fixture(client, beta + old)
    result = patch(client, project, [replacement(path, beta, ""), replacement(path, old, equivalent)],
                   remove_controls=removal_references(path, "signup", "label:Beta"))
    assert result.status_code == 200, result.text
    assert equivalent in projects.get(project["id"])["files"][path]


def test_preserves_the_actual_control_when_its_linked_label_changes(client):
    old = '<input name="alpha" id="alpha"><label for="alpha">Alpha</label>'
    updated = old.replace(">Alpha<", ">Unrelated<")
    beta = REVIEW_FIELDS["Beta"]
    projects, project, path = create_removal_fixture(client, beta + old)
    result = patch(client, project, [replacement(path, beta, ""), replacement(path, old, updated)],
                   remove_controls=removal_references(path, "signup", "label:Beta"))
    assert result.status_code == 200, result.text
    assert updated in projects.get(project["id"])["files"][path]


@pytest.mark.parametrize("existing", [False, True])
def test_hidden_peer_does_not_replace_the_original_control(client, existing):
    old = '<label>Beta<input required></label>'
    hidden = '<div class="hidden"><input type="hidden" required></div>'
    projects, project, path = create_removal_fixture(client, old + (hidden if existing else ""))
    updated = "" if existing else old.replace("required", 'type="hidden" required')
    result = patch(client, project, [replacement(path, old, updated)],
                   remove_controls=removal_references(path, "signup", "label:Beta"))
    saved = projects.get(project["id"])
    if existing:
        assert result.status_code == 200, result.text
        assert saved["files"][path] == project["files"][path].replace(old, "")
    else:
        assert result.status_code == 400, result.text
        assert result.json()["code"] == "invalid_remove_controls"
        assert saved == project


def test_equivalent_submit_retains_its_function_during_an_authorised_removal(client):
    beta = REVIEW_FIELDS["Beta"]
    projects, project, path = create_removal_fixture(client, beta)
    result = patch(client, project, [
        replacement(path, beta, ""),
        replacement(path, "<button>Send</button>", '<input type="submit" value="Send">'),
    ], remove_controls=removal_references(path, "signup", "label:Beta"))
    assert result.status_code == 200, result.text
    saved = projects.get(project["id"])
    assert saved["files"][path] == project["files"][path].replace(beta, "").replace(
        "<button>Send</button>", '<input type="submit" value="Send">',
    )
    assert saved["history"][-1]["removed_controls"] == removal_references(path, "signup", "label:Beta")


@pytest.mark.parametrize("nulls", [
    {"occurrence": None},
    {"file": None, "old": None, "new": None, "occurrence": None},
], ids=["occurrence", "all-simple-fields"])
def test_explicit_null_simple_fields_count_as_absent_in_a_batch(client, project, nulls):
    item = {**replacement("notes.md", "aaa", "b"), "occurrence": None}
    response = patch(client, project, [item], **nulls)
    assert response.status_code == 200, response.text
    assert client.svc.app_projects.get(project["id"])["files"]["notes.md"] == "b\n"


def test_explicit_null_occurrence_and_replacements_count_as_absent_in_a_single_change(client, project):
    response = call(client, "app_project_patch", {
        "id": project["id"], "expected_revision": project["revision"],
        **replacement("notes.md", "aaa", "b"), "occurrence": None, "replacements": None,
    })
    assert response.status_code == 200, response.text
    assert client.svc.app_projects.get(project["id"])["files"]["notes.md"] == "b\n"


def test_explicit_null_keeps_the_incomplete_form_message(client, project):
    response = call(client, "app_project_patch", {
        "id": project["id"], "expected_revision": project["revision"],
        "file": "notes.md", "old": "aaa", "new": None,
    })
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_arguments"
    assert "missing new" in response.json()["error"]