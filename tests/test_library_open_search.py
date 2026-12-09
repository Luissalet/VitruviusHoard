def test_library_search_links_to_the_exact_saved_passage(client):
    db = client.svc.db
    db.execute("INSERT INTO sources(id) VALUES ('garden')")
    document = db.execute("INSERT INTO documents(source_id, path, title) VALUES ('garden', 'guide.md', 'Greenhouse')").lastrowid
    passage = db.execute("INSERT INTO chunks(document_id, ordinal, heading, text) VALUES (?, 1, 'Seeds', 'Borage sprouts')",
                         (document,)).lastrowid
    reply = client.get("/api/library/search", params={"query": "borage"})
    assert reply.status_code == 200
    assert reply.json()["items"][0]["open_path"] == f"#/library/item?kind=document&id={document}&chunk={passage}"
