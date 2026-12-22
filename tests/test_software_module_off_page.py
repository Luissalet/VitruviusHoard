"""A browser that opens an address of a module that is off gets a small page that says so and offers to turn the
module on (an explicit click); API calls keep the runtime's JSON 409."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from vitruvius_hoard.software import module_off
from vitruvius_hoard.software.runtime import Module

HTML = {"accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
WEB = Path(module_off.__file__).resolve().parent / "web"


def mounted(name):
    host = FastAPI()
    host.mount("/" + name, Module(name))
    return TestClient(host)


def test_a_navigation_to_an_off_module_gets_the_explaining_page():
    for name, label in (("design", "Diseño"), ("babel", "Documentación")):
        r = mounted(name).get(f"/{name}/library/item-1", headers={**HTML, "accept-language": "es-ES,es;q=0.9"})
        assert r.status_code == 409 and r.headers["content-type"].startswith("text/html")
        assert r.headers["cache-control"] == "no-store"
        body = r.text
        assert f'data-module="{name}"' in body and 'data-state="off"' in body
        assert f"{label} no está en marcha" in body and "Encender y abrir" in body and 'id="enable"' in body
        assert "/workbench/module-off.js" in body and 'href="/modules"' in body
        assert '"error"' not in body                     # not the runtime's raw JSON


def test_the_page_speaks_english_when_asked():
    r = mounted("babel").get("/babel/", headers={**HTML, "accept-language": "en-GB,en;q=0.9"})
    assert r.status_code == 409 and "Documentation is not running" in r.text and "Turn on and open" in r.text and 'lang="en"' in r.text


def test_api_calls_and_non_html_requests_keep_the_json_409():
    client = mounted("design")
    for path, headers in (("/design/api/projects", HTML), ("/design/", {"accept": "application/json"}),
                          ("/design/assets/app.js", HTML)):
        r = client.get(path, headers=headers)
        assert r.status_code == 409 and r.json() == {"error": "Module is off", "module": "design", "controls": "/modules"}
    assert client.post("/design/", headers=HTML).json()["error"] == "Module is off"


def test_a_module_that_is_not_off_offers_a_retry_not_an_enable():
    html = module_off.page("design", "starting", False, "es")
    assert 'id="enable"' not in html and 'id="reload"' in html and "arrancando" in html


def test_the_button_uses_the_workbench_control_and_keeps_the_address():
    script = (WEB / "module-off.js").read_text(encoding="utf-8")
    assert "'/api/ui/call'" in script and "software_module_set" in script and "enabled: true" in script
    assert "location.reload()" in script                 # the same address, hash included, once the module is on
    assert "addEventListener('click'" in script          # only an explicit click turns anything on
