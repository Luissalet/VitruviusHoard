from vitruvius_hoard import family_memory, project_family


def test_family_memory_search_returns_the_address_and_passage(client, monkeypatch):
    item = {
        "uri": "hoard://links/link/sample",
        "title": "Greenhouse planning",
        "snippet": "Use a north-facing panel.",
        "locator": "section:lighting",
    }

    def recall(query, *, limit, timeout_s):
        assert query == "greenhouse" and limit == 12
        return {"ok": True, "result": {"hits": [item]}}

    monkeypatch.setattr(family_memory.fam_know, "recall", recall)
    response = client.get("/api/family/memory", params={"query": "greenhouse"})
    assert response.status_code == 200
    assert response.json() == {"ok": True, "items": [{**item, "app": "links"}], "cached": False}


def test_publishing_a_project_card_has_a_stable_address_and_request_key(client, monkeypatch):
    sends = []

    def remember(item, *, idempotency_key, timeout_s):
        sends.append((item, idempotency_key))
        return {"ok": True}

    monkeypatch.setattr(family_memory.fam_know, "remember", remember)
    project = client.post("/api/app-projects", json={"name": "Greenhouse", "description": "Catalog of seeds"}).json()
    path = "/api/app-projects/" + project["id"] + "/publish"
    for _ in range(2):
        response = client.post(path)
        assert response.status_code == 200 and response.json()["ok"]
    uri = "hoard://vitruvius/project/" + project["id"]
    assert sends[0] == sends[1]
    assert sends[0][0] == {
        "uri": uri, "kind": "project", "title": "Greenhouse", "text": "Catalog of seeds", "by_app": "vitruvius",
    }


def test_shared_workspace_retries_the_backlink_without_creating_a_second_project(client, monkeypatch):
    calls = []

    def call(app, tool, args, *, timeout):
        assert app == "atlas"
        calls.append((tool, args))
        if tool == "atlas_project_create":
            return {"ok": True, "result": {"project": {"id": "workspace", "name": "Greenhouse"}}}
        return {"ok": len(calls) == 3, "result": {"ok": len(calls) == 3}}

    monkeypatch.setattr(project_family.family, "call", call)
    project = client.post("/api/app-projects", json={"name": "Greenhouse"}).json()
    path = "/api/app-projects/" + project["id"] + "/shared-workspace"
    first = client.post(path).json()
    assert first == {"ok": False, "uri": "hoard://atlas/project/workspace", "title": "Greenhouse", "linked": False}
    assert client.post(path).json()["linked"]
    assert client.post(path).json()["linked"]
    assert client.get(path).json()["uri"] == first["uri"]
    assert [tool for tool, _ in calls] == ["atlas_project_create", "atlas_family_reference_save", "atlas_family_reference_save"]
    assert calls[-1][1]["uri"] == "hoard://vitruvius/project/" + project["id"]
