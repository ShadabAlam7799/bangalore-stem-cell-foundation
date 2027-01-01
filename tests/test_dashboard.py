import asyncio
import base64
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from test_site import ENQUIRY

from src import access, assistant
from src.main import app

HEADERS = {"origin": "http://testserver", "x-bscf-admin": "1"}


def test_closed():
    with TestClient(app) as client:
        for path in ("/admin", "/admin/", "/admin/enquiries"):
            assert (
                client.get(
                    path,
                    headers={"Cf-Access-Authenticated-User-Email": "admin@example.org"},
                ).status_code
                == 403
            )
        assert (
            client.post("/api/admin/list", json={}, headers=HEADERS).status_code == 403
        )


def test_assertion(monkeypatch):
    env = SimpleNamespace(
        ACCESS_TEAM_DOMAIN="demo.cloudflareaccess.com",
        ADMIN_HOST="example.org",
        ACCESS_AUD="aud",
        ADMIN_EMAIL="staff@example.org",
    )

    async def keys(issuer):
        return {"1": {"kty": "RSA"}}

    async def verify(key, data, signature):
        return signature == b"valid"

    monkeypatch.setattr(access, "signing_keys", keys)
    monkeypatch.setattr(access, "verify_signature", verify)

    def check(host=b"example.org", sig=b"valid", **values):
        def encode(data):
            return base64.urlsafe_b64encode(data).rstrip(b"=")

        claims = {
            "aud": ["aud"],
            "iss": "https://demo.cloudflareaccess.com",
            "email": "staff@example.org",
            "sub": "subject",
            "iat": 100,
            "exp": 4000000000,
            **values,
        }
        token = b".".join(
            [
                encode(b'{"kid":"1","alg":"RS256"}'),
                encode(json.dumps(claims).encode()),
                encode(sig),
            ]
        )
        request = Request(
            {
                "type": "http",
                "path": "/admin",
                "scheme": "https",
                "env": env,
                "headers": [(b"host", host), (b"cf-access-jwt-assertion", token)],
            }
        )
        return asyncio.run(access.administrator(request))

    assert check() == env.ADMIN_EMAIL
    for args in [
        {"iss": "invalid"},
        {"aud": ["other"]},
        {"exp": 1},
        {"nbf": 4000000000},
        {"sig": b"bad"},
        {"email": "other@example.org"},
        {"host": b"x.workers.dev"},
    ]:
        with pytest.raises(HTTPException) as error:
            check(**args)
        assert error.value.status_code == 403


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "private.sqlite3"
    monkeypatch.setattr(app.state, "database", path, raising=False)
    monkeypatch.setitem(
        app.dependency_overrides, access.administrator, lambda: "staff@example.org"
    )
    with TestClient(app, headers=HEADERS) as client:
        with closing(sqlite3.connect(path)) as db:
            db.executescript(Path("migrations/0001_enquiries.sql").read_text())
            assert client.post("/api/enquiries", json=ENQUIRY).status_code == 201
            migration = Path("migrations/0002_admin.sql").read_text()
            db.executescript(migration)
            assert client.post("/api/enquiries", json=ENQUIRY).status_code == 201
            db.executescript(migration)
        yield client


def test_workflow(client):
    def call(op, **data):
        response = client.post("/api/admin/" + op, json=data)
        assert response.status_code == 200
        return response.json()

    shell = client.get("/admin/enquiries")
    assert "no-store" in shell.headers["cache-control"]
    assert (
        client.post(
            "/api/admin/list", headers={"origin": "https://example.org"}, json={}
        ).status_code
        == 403
    )
    assert call("session")["unread"] == 2
    assert call("overview", days=7)["fresh"] == 1
    assert call("list", search="#1")["rows"][0]["status"] == "Existing"
    assert (
        call("list", language="ar", search=ENQUIRY["email"], status="New")["total"] == 1
    )
    item = call("detail", id=2)["item"]
    assert item["message"] == ENQUIRY["message"]
    assert not item["is_read"]
    change = {
        "id": 2,
        "status": "Follow-up required",
        "is_read": True,
        "spam": False,
        "version": 0,
        "due": "2020-01-01T12:00",
        "note": "private staff text",
    }
    call("save", **change)
    assert client.post("/api/admin/save", json=change).status_code == 409
    assert call("session")["unread"] == 1
    assert call("list", view="Overdue")["total"] == 1
    assert call("overview")["pending"] == 1
    call("save", **{**change, "version": 1, "note": "", "status": "Archived"})
    result = call("detail", id=2)
    assert len(result["notes"]) == 1
    assert result["item"]["due"] == ""
    assert result["item"]["message"] == item["message"]
    assert call("overview")["pending"] == 0
    audit = str(call("activity"))
    assert (
        "Archived" in audit
        and change["note"] not in audit
        and item["email"] not in audit
    )


def test_pagination_and_private_filters(client):
    for _ in range(20):
        assert client.post("/api/enquiries", json=ENQUIRY).status_code == 201
    response = client.post("/api/admin/list", json={"page": 2, "method": "email"})
    assert "no-store" in response.headers["cache-control"]
    assert response.json()["total"] == 22
    assert [row["id"] for row in response.json()["rows"]] == [2, 1]
    assert ENQUIRY["message"] not in response.text
    assert ENQUIRY["email"] not in response.text
    for invalid in ({"page": 0}, {"start": "invalid"}, {"view": "other"}):
        assert client.post("/api/admin/list", json=invalid).status_code == 422
    assert (
        client.post("/api/admin/list", json={"search": "' OR 1=1 --"}).json()["total"]
        == 0
    )
    assert client.post("/api/admin/logout", json={}).status_code == 200
    assert "Sign-out requested" in client.post("/api/admin/activity", json={}).text


def test_diagnostics(client, monkeypatch):
    async def failed(*args):
        raise assistant.ProviderHTTPError(401)
        yield

    monkeypatch.setattr(assistant, "provider_bytes", failed)
    monkeypatch.setattr(
        assistant,
        "configuration",
        lambda env: (assistant.DEEPSEEK, "model", "secret-test-key"),
    )
    assert (
        client.post("/api/admin/connection", json={}).json()["outcome"]
        == "Authentication failed"
    )
    assert (
        client.post("/api/admin/health", json={}).json()["last"]["outcome"]
        == "Authentication failed"
    )
    result = client.post(
        "/api/admin/playground",
        json={"language": "ar", "message": "كيف أسافر إلى بنغالور؟", "country": "uae"},
    ).json()
    assert "fallback" in result["outcome"]
    assert all(answer["mode"] == "guide" for answer in result["answers"])
    assert result["answers"][0]["language"] == "ar"
    assert "secret-test-key" not in client.post("/api/admin/session", json={}).text


def test_playground_answer_sources(client, monkeypatch):
    async def provider(*args):
        yield b'data: {"choices":[{"delta":{"content":"travel"}}]}\n\ndata: [DONE]\n\n'

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(assistant, "provider_bytes", provider)
    result = client.post(
        "/api/admin/playground",
        json={
            "language": "en",
            "message": "How do I prepare for travel?",
            "country": "uae",
        },
    ).json()
    assert [(a["topic"], a["mode"]) for a in result["answers"]] == [
        ("travel", "ai"),
        ("uae", "guide"),
    ]
