from vitruvius_hoard.agent_tools import TOOLS
from vitruvius_hoard.look import service


def _fake(self_out):
    def look(**kw):
        (kw["out"] / "1440-dark.jpg").write_bytes(b"jpg")
        from vitruvius_hoard.look import report
        self_out.append(kw)
        return report([{"width": 1440, "height": 900, "scheme": "dark", "shot": str(kw["out"] / "1440-dark.jpg"),
                        "hits": [{"rule": "pill", "sel": "span.tag", "text": "Activo", "box": [1, 2, 60, 22], "got": {"radius": 11, "height": 22}}]}], lang=kw["lang"])
    return look


def test_reports_are_kept_and_read_in_the_language_asked(client):
    svc = client.app.state.services
    calls = []
    svc.app_browser.look = _fake(calls)
    body = client.post("/api/look", json={"url": "http://127.0.0.1:9/", "widths": [1440], "lang": "es"}).json()
    assert body["findings"][0]["title"] == "Píldora" and body["source"] == "http://127.0.0.1:9/"
    assert calls[0]["schemes"] == ["dark"] and calls[0]["limits_"] == {"profile": "hoard"} and body["profile"] == "hoard"
    again = client.get(f"/api/look/{body['id']}", params={"lang": "en"}).json()
    assert again["findings"][0]["title"] == "Pill" and "radius 11" in again["findings"][0]["sites"][0]["measured"]
    assert client.get(f"/api/look/{body['id']}/1440-dark.jpg").content == b"jpg"
    assert client.get("/api/look", params={"source": "http://127.0.0.1:9/"}).json()["looks"][0]["id"] == body["id"]
    assert client.get("/api/look/rules", params={"lang": "es"}).json()["profiles"]["hoard"]["type"]


def test_a_public_page_goes_through_the_guarded_browser(client):
    svc = client.app.state.services
    assert client.post("/api/look", json={"url": "http://10.0.0.8/"}).status_code == 400
    assert client.post("/api/look", json={}).status_code == 400
    assert service.latest(svc) == []
    names = {t.name for t in TOOLS}
    assert {"design_look_check", "design_look_reports"} <= names
