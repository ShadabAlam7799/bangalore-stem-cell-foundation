import runpy

import pytest
from fastapi.testclient import TestClient
from test_site import ENQUIRY

import build
from src.main import app as worker

ORIGIN = "http://127.0.0.1:8000"
HEADERS = {"origin": ORIGIN, "x-bscf-admin": "1"}


@pytest.fixture
def local_app(tmp_path, monkeypatch):
    monkeypatch.setenv("BSCF_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(build, "OUT", tmp_path / "dist")
    return runpy.run_module("local")["app"]


def test_local_enquiry_flow(local_app):
    with TestClient(
        local_app, base_url=ORIGIN, client=("127.0.0.1", 54321), headers=HEADERS
    ) as client:
        assert client.get("/").status_code == 200
        assert client.get("/admin").status_code == 200
        assert client.get("/admin/enquiries").status_code == 200
        assert client.post("/api/admin/session", json={}).json()["local"] is True
        assert client.post("/api/enquiries", json=ENQUIRY).status_code == 201
        result = client.post("/api/admin/list", json={}).json()
        assert result["total"] == 1
        assert result["rows"][0]["name"] == ENQUIRY["name"]
        for headers in [
            {"host": "external.example"},
            {"x-forwarded-for": "127.0.0.1"},
            {"forwarded": "for=192.0.2.1"},
        ]:
            assert client.get("/admin", headers=headers).status_code == 403
        assert (
            client.post(
                "/api/admin/list", headers={"origin": "http://localhost:9000"}, json={}
            ).status_code
            == 403
        )
    with TestClient(worker, base_url=ORIGIN, client=("127.0.0.1", 54321)) as client:
        assert client.get("/admin").status_code == 403


def test_local_admin_rejects_remote_client(local_app):
    with TestClient(
        local_app, base_url=ORIGIN, client=("192.0.2.1", 54321), headers=HEADERS
    ) as client:
        assert client.get("/admin").status_code == 403
        assert client.post("/api/admin/list", json={}).status_code == 403
