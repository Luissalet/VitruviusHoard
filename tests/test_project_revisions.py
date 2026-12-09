def test_project_comparison_reads_saved_revisions_through_api_and_tools(client):
    project = client.post("/api/app-projects", json={"name": "Greenhouse"}).json()
    path = "/api/app-projects/" + project["id"]
    updated = client.put(path, json={"files": {"notes.txt": "New notes\n"}, "expected_revision": project["revision"]})
    assert updated.status_code == 200
    args = {"base_revision": project["revision"], "target_revision": updated.json()["revision"], "path": "notes.txt"}
    response = client.get(path + "/compare", params=args)
    assert response.status_code == 200
    assert response.json()["changes"] == [{"path": "notes.txt", "status": "added"}]
    assert "+New notes" in response.json()["diff"]
    from vitruvius_hoard.agent_tools import AppProjectCompareArgs, run_app_project_compare
    tool_result = run_app_project_compare(client.svc, AppProjectCompareArgs(id=project["id"], **args))
    assert tool_result == response.json()
    assert client.get(path).json()["revision"] == updated.json()["revision"]
