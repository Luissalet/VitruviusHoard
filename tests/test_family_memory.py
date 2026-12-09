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
