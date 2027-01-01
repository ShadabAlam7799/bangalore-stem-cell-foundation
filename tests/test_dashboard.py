import asyncio
import base64
import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from test_site import ENQUIRY

from src import access, assistant, cases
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
            db.executescript(Path("migrations/0003_visitors.sql").read_text())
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


def test_public_counter_and_admin_report(client):
    headers = {"x-bscf-analytics": "1"}
    url = "/api/visit"
    payload = {"visitor": "a" * 32}
    assert client.post(url, json=payload).status_code == 403
    assert client.get(url).status_code == 405
    assert (
        client.post(
            url, json=payload, headers={**headers, "sec-fetch-site": "cross-site"}
        ).status_code
        == 403
    )
    for invalid in ({"visitor": "bad"}, {**payload, "email": "test@example.org"}):
        assert client.post(url, json=invalid, headers=headers).status_code == 422
    for visitor in ("a", "a", "b"):
        assert (
            client.post(
                url, json={"visitor": visitor * 32}, headers=headers
            ).status_code
            == 204
        )
    data = client.post("/api/admin/overview", json={"count": 1}).json()
    assert (data["visitors"], data["views"]) == (2, 3)
    assert data["trend"][0]["visitors"] == 2
    assert "a" * 32 not in str(data)


@pytest.mark.parametrize(
    ("unit", "count", "start"),
    [
        ("days", 120, "2023-11-02"),
        ("weeks", 2, "2024-02-16"),
        ("months", 1, "2024-02-01"),
        ("years", 1, "2023-03-01"),
    ],
)
def test_period_includes_today(unit, count, start):
    first, stop, _ = cases.Period(unit=unit, count=count).bounds(date(2024, 2, 29))
    assert str(first) == start
    assert str(stop) == "2024-03-01"


def test_history_and_distinct_counts(client, monkeypatch):
    monkeypatch.setattr(cases, "today", lambda: date(2026, 1, 6))
    with closing(sqlite3.connect(app.state.database)) as db, db:
        db.execute("UPDATE visitor_tracking SET started='2024-01-01'")
        db.executemany(
            "INSERT INTO visitor_days VALUES(?,?,?)",
            [
                ("2024-01-01", "a", 3),
                ("2025-12-31", "a", 1),
                ("2026-01-01", "a", 2),
                ("2026-01-05", "b", 1),
            ],
        )
        db.execute("UPDATE enquiries SET received_utc='2025-12-31 19:00:00'")

    def report(**fields):
        return client.post("/api/admin/overview", json=fields)

    r = report(count=3, unit="years", interval="year").json()
    assert r["visitors"] == 2 and r["views"] == 7
    assert [(x["visitors"], x["n"]) for x in r["trend"]] == [
        (None, 0),
        (1, 0),
        (1, 0),
        (2, 2),
    ]
    r = report(count=2, unit="weeks", interval="week").json()
    assert [x["visitors"] for x in r["trend"]] == [0, 1, 1]
    assert r["trend"][1]["views"] == 3
    assert r["trend"][0]["day"] == "2025-12-24"
    assert r["trend"][-1]["end"] == "2026-01-06"
    r = report(count=14, unit="months", interval="month").json()
    assert len(r["trend"]) == 15
    assert r["trend"][-1]["visitors"] == 2
    assert report(count=100, unit="years").json()["interval"] == "year"
    for invalid in (
        {"count": 0},
        {"count": 1.2},
        {"count": 101, "unit": "years"},
        {"unit": "seconds"},
        {"count": 401, "interval": "day"},
    ):
        assert report(**invalid).status_code == 422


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


def test_playground_local_experiment(client, monkeypatch):
    def forbidden(*args):
        pytest.fail("Local guide test contacted the AI provider")

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(assistant, "provider_bytes", forbidden)
    session = client.post("/api/admin/session", json={}).json()
    assert session["answer_ids"] == sorted(assistant.ANSWERS)
    data = {
        "language": "en",
        "message": "Check visa requirements before travel",
        "country": "qatar",
        "topic": "travel",
        "previous": "skin",
        "guide_only": True,
    }
    result = client.post("/api/admin/playground", json=data).json()
    assert result["outcome"] == "Local guide only"
    assert [a["topic"] for a in result["answers"]] == ["visa", "travel", "qatar"]
    assert all(
        a["mode"] == "guide" and a["interest"] == "skin" for a in result["answers"]
    )
    assert data["message"] not in client.post("/api/admin/activity", json={}).text
    for override in ({"guide_only": "false"}, {"previous": "invalid"}):
        response = client.post("/api/admin/playground", json={**data, **override})
        assert response.status_code == 422
    assert client.post("/api/chat", json=data).status_code == 422


def test_playground_country_time(client, monkeypatch):
    async def provider(*args):
        yield b'data: {"choices":[{"delta":{"content":"travel\\nvisa\\nstay\\nbahrain"}}]}\n\ndata: [DONE]\n\n'

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(assistant, "provider_bytes", provider)
    with patch("src.assistant.datetime") as clock:
        clock.now.return_value = datetime(2027, 1, 1, 14, 30, tzinfo=UTC)
        result = client.post(
            "/api/admin/playground",
            json={"language": "en", "message": "How do I travel from Bahrain?"},
        ).json()
    answer = result["answers"][-1]
    assert answer["topic"] == "bahrain" and answer["mode"] == "ai"
    assert "17:30 in Manama and 20:00 in Bangalore" in answer["text"]
    assert "+973" in answer["text"]
