def test_project_comparison_reads_saved_revisions_through_api_and_tools(client):
    project = client.post("/api/app-projects", json={"name": "Greenhouse"}).json()
    path = "/api/app-projects/" + project["id"]
    updated = client.put(path, json={"files": {"notes.txt": "New notes\n"}, "expected_revision": project["revision"]})
    assert updated.status_code == 200
    args = {"base_revision": project["revision"], "target_revision": updated.json()["revision"], "path": "notes.txt"}
    response = client.get(path + "/compare", params=args)
    assert response.status_code == 200
    assert response.json()["changes"] == [{"path": "notes.txt", "status": "added"}]
    assert response.json()["diff"] == ["--- /dev/null", "+++ b/notes.txt", "@@ -0,0 +1 @@", "+New notes"]
    from vitruvius_hoard.agent_tools import AppProjectCompareArgs, run_app_project_compare
    tool_result = run_app_project_compare(client.svc, AppProjectCompareArgs(id=project["id"], **args))
    assert tool_result == response.json()
    assert client.get(path).json()["revision"] == updated.json()["revision"]


def test_creating_a_variant_starts_from_the_chosen_revision(client):
    project = client.post("/api/app-projects", json={"name": "Greenhouse"}).json()
    path = "/api/app-projects/" + project["id"]
    updated = client.put(path, json={"files": {"notes.txt": "Later notes"}, "expected_revision": project["revision"]})
    assert updated.status_code == 200
    response = client.post(path + "/variants", json={"revision": project["revision"], "name": "Seed bank"})
    assert response.status_code == 201
    variant = response.json()
    assert variant["id"] != project["id"] and variant["name"] == "Seed bank"
    assert variant["files"]["pages/index.html"] == project["files"]["pages/index.html"]
    assert "notes.txt" not in variant["files"]
    assert client.get(path).json()["files"]["notes.txt"] == "Later notes"
