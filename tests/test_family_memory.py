from vitruvius_hoard import family_memory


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
