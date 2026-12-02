import pytest

from vitruvius_hoard.app_projects import AppProjects, write_json_atomic
from vitruvius_hoard.hoard_link.agentkit import AppError


@pytest.fixture
def projects(tmp_path):
    with_projects = AppProjects(tmp_path, host_port=39587)
    try:
        yield with_projects
    finally:
        with_projects.close()


def edit(projects, project, name, value):
    return projects.update(project["id"], {name: value}, project["revision"])


def restore(projects, project, revision):
    return projects.undo(project["id"], project["revision"], project["updated_ts"], revision)


def undo_step(projects, project, step):
    return projects.undo_change(project["id"], step, project["revision"], project["updated_ts"])


def test_later_reapply_blocks_selective_undo_without_changing_project(projects):
    base = projects.create("History", files={"a.txt": "A", "other.txt": "X"})
    first = edit(projects, base, "a.txt", "B")
    earlier = first["history"][-1]["id"]
    second = edit(projects, first, "a.txt", "C")
    current = edit(projects, second, "a.txt", "B")

    assert current["revision"] == first["revision"]
    with pytest.raises(AppError) as rejected:
        undo_step(projects, current, earlier)
    assert rejected.value.code == "conflict"
    assert rejected.value.details == {"files": ["a.txt"]}
    assert projects.get(current["id"])["history"] == current["history"]
    assert projects.get(current["id"])["files"]["a.txt"] == "B"


def test_repeated_revisions_follow_the_active_undo_chain(projects):
    original = projects.create("History", files={"a.txt": "A"})
    first_b = edit(projects, original, "a.txt", "B")
    c = edit(projects, first_b, "a.txt", "C")
    second_b = edit(projects, c, "a.txt", "B")
    d = edit(projects, second_b, "a.txt", "D")

    previous = d
    for target, next_target in ((second_b, c), (c, first_b), (first_b, original)):
        restored = restore(projects, previous, previous["history"][-1]["undo_revision"])
        assert restored["files"]["a.txt"] == target["files"]["a.txt"]
        assert restored["history"][-1]["undo_revision"] == next_target["revision"]
        previous = restored

    # The current predecessor is also repaired when reading an older saved index.
    root, index = projects._load_index(previous["id"])
    assert index["history"][-1]["undo_revision"] == original["revision"]
    index["history"][-1]["undo_revision"] = c["revision"]
    write_json_atomic(root / "project-index.json", index)
    assert projects.get(previous["id"])["history"][-1]["undo_revision"] == original["revision"]

    undone = restore(projects, previous, original["revision"])
    assert undone["files"]["a.txt"] == "A"
    redone = restore(projects, undone, first_b["revision"])
    assert redone["files"]["a.txt"] == "B"
    assert redone["history"][-1]["undo_revision"] == original["revision"]


def test_selective_undos_keep_unrelated_later_changes(projects):
    base = projects.create("History", files={"a.txt": "A", "other.txt": "X"})
    first = edit(projects, base, "a.txt", "B")
    second = edit(projects, first, "a.txt", "C")
    unrelated = edit(projects, second, "other.txt", "Y")

    restored_b = undo_step(projects, unrelated, second["history"][-1]["id"])
    retry = undo_step(projects, restored_b, second["history"][-1]["id"])
    assert retry["already_undone"]
    restored_a = undo_step(projects, restored_b, first["history"][-1]["id"])
    assert restored_a["files"]["a.txt"] == "A"
    assert restored_a["files"]["other.txt"] == "Y"


def test_redo_of_a_repeated_snapshot_returns_to_the_step_it_left(projects):
    state = projects.create("History", files={"a.txt": "initial"})
    for value in ("step 0", "step 1", "repeat", "between", "repeat"):
        state = edit(projects, state, "a.txt", value)
    older, between, newer = state["history"][-3:]
    assert older["revision"] == newer["revision"] and older["id"] != newer["id"]

    undone = restore(projects, state, between["revision"])
    assert undone["files"]["a.txt"] == "between"
    redone = projects.undo(undone["id"], undone["revision"], undone["updated_ts"], newer["revision"], redo=True)
    assert redone["files"]["a.txt"] == "repeat"
    assert redone["history"][-1]["undo_revision"] == between["revision"]
    again = restore(projects, redone, redone["history"][-1]["undo_revision"])
    assert again["files"]["a.txt"] == "between"
    # Read back from disk, the published target is the same.
    assert projects.get(redone["id"])["history"][-2]["undo_revision"] == between["revision"]


def test_two_undos_then_two_redos_walk_back_the_same_steps(projects):
    state = projects.create("History", files={"a.txt": "A"})
    for value in ("B", "C", "B", "D"):
        state = edit(projects, state, "a.txt", value)
    seen = [state["revision"]]
    for _ in range(2):
        state = restore(projects, state, state["history"][-1]["undo_revision"])
        seen.append(state["revision"])
    for expected in reversed(seen[:-1]):
        state = projects.undo(state["id"], state["revision"], state["updated_ts"], expected, redo=True)
        assert state["revision"] == expected
    assert state["files"]["a.txt"] == "D"
    assert state["history"][-1]["undo_revision"] == seen[1]


def test_redo_flag_reaches_the_tool_and_the_route():
    from vitruvius_hoard.agent_tools import AppUndoArgs

    args = AppUndoArgs(id="p", revision="r", expected_revision="e", expected_updated_ts=1.0, redo=True)
    assert args.model_dump()["redo"] is True
    assert AppUndoArgs(id="p", expected_revision="e", expected_updated_ts=1.0).redo is False
