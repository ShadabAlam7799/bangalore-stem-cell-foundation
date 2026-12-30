import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

import pytest
import yaml
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

import build
from src.main import app

ENQUIRY = {
    "name": "Example Visitor",
    "country": "عُمان",
    "email": "test@example.org",
    "dial": "+968",
    "phone": "12345678",
    "language": "ar",
    "method": "email",
    "interest": "other",
    "kind": "international",
    "message": "سؤال عام عن المؤسسة",
    "consent": True,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "test.sqlite3"
    monkeypatch.setattr(app.state, "database", db, raising=False)
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(Path("migrations/0001_enquiries.sql").read_text())
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("kind", ["international", "research", "general"])
def test_submission(client, kind):
    assert client.get("/api/health").status_code == 200
    assert (
        client.post("/api/enquiries", json={**ENQUIRY, "kind": kind}).status_code == 201
    )
    with closing(sqlite3.connect(app.state.database)) as conn:
        row = conn.execute("SELECT kind,message,consent FROM enquiries").fetchone()
        assert row == (kind, ENQUIRY["message"], 1)
    assert client.get("/api/enquiries").status_code == 405


@pytest.mark.parametrize(
    "changes",
    [
        {"consent": False},
        {"consent": "true"},
        {"email": "invalid"},
        {"phone": "12"},
        {"phone": "9" * 14},
        {"message": " "},
        {"website": "spam"},
        {"unknown": True},
    ],
)
def test_rejection(client, changes):
    res = client.post("/api/enquiries", json={**ENQUIRY, **changes})
    assert res.status_code == 422
    assert ENQUIRY["email"] not in res.text
    with closing(sqlite3.connect(app.state.database)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM enquiries").fetchone() == (0,)


def test_limits(client):
    assert (
        client.post(
            "/api/enquiries", json=ENQUIRY, headers={"sec-fetch-site": "cross-site"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/enquiries",
            content=b"x" * 17000,
            headers={"content-type": "application/json"},
        ).status_code
        == 413
    )
    assert client.post("/api/enquiries", data={"abc": "test"}).status_code == 415


def test_content_and_sitemap(tmp_path, monkeypatch):
    paths = set(
        re.findall(
            r"^\* (/\S*)",
            Path("website-plan.md").read_text(encoding="utf8"),
            re.MULTILINE,
        )
    )
    assert paths == set(build.ROUTES.values())
    for entry in yaml.safe_load(Path(".pages.yml").read_text(encoding="utf8"))[
        "content"
    ]:
        assert {p.stem for p in Path(entry["path"]).glob("*.json")} == set(build.ROUTES)
    out = tmp_path / "dist"
    monkeypatch.setattr(build, "OUT", out)
    build.build()
    expected = paths | {"/ar" + p for p in paths}
    urls = ElementTree.parse(out / "sitemap.xml").findall(".//{*}loc")
    assert {node.text for node in urls} == {build.ROOT + path for path in expected}
    anchors = {}
    targets = []
    for path in expected:
        html = (out / path.strip("/") / "index.html").read_text(encoding="utf8")
        page = BeautifulSoup(html, "html.parser")
        ar = path.startswith("/ar/")
        assert page.html["lang"] == ("ar" if ar else "en")
        assert page.html["dir"] == ("rtl" if ar else "ltr")
        assert len(page.find_all("h1")) == 1
        assert len(page.select("#patient-launch")) == 1
        assert len(page.select("#patient-dialog button[disabled]")) == 2
        assert not page.select("#patient-dialog a[href^='tel:']")
        assert bool(page.select("#patient-assistant")) == (path in {"/", "/ar/"})
        assert page.select_one('link[rel="canonical"]')["href"] == build.ROOT + path
        assert page.select_one('meta[name="description"]')["content"]
        assert {a["hreflang"] for a in page.select("link[hreflang]")} == {
            "ar",
            "en",
            "x-default",
        }
        graph = json.loads(
            page.select_one('script[type="application/ld+json"]').string
        )["@graph"]
        assert graph
        prefix = "/ar" if ar else ""
        if path in {prefix + "/", prefix + build.ROUTES["about"]}:
            card = page.select_one(".doctor-card")
            assert card.a["href"] == prefix + build.ROUTES["leadership"]
            assert card.img["src"].endswith("/dr-v-rao-portrait.webp")
        if path == prefix + build.ROUTES["leadership"]:
            profile = next(item for item in graph if item["@type"] == "ProfilePage")
            doctor = next(item for item in graph if item["@type"] == "Person")
            assert profile["mainEntity"]["@id"] == doctor["@id"]
            assert page.h1.get_text(strip=True) == doctor["name"]
            assert (
                doctor["image"]
                == build.ROOT + page.select_one(".profile-feature img")["src"]
            )
            assert (
                page.select_one('meta[property="og:image"]')["content"]
                == doctor["image"]
            )
            assert "1998" in page.article.get_text()
            assert page.select_one('a[href^="tel:"]')["href"] == "tel:+919483538500"
            assert (
                page.select_one('a[href^="mailto:"]')["href"]
                == "mailto:drraocenter@gmail.com"
            )
        assert all("alt" in image.attrs for image in page.find_all("img"))
        anchors[path] = {tag["id"] for tag in page.select("[id]")}
        for tag in page.select("[src],a[href],link[rel=stylesheet]"):
            url = urlsplit(tag.get("src") or tag["href"])
            if url.scheme in {"tel", "mailto"}:
                assert tag.name == "a" and url.path
                continue
            if url.netloc:
                assert url.scheme == "https"
                continue
            if url.path.startswith("/static/"):
                assert (out / url.path.lstrip("/")).is_file()
            else:
                dest = url.path or path
                assert dest in expected
                if url.fragment:
                    targets.append((dest, url.fragment))
    for path, fragment in targets:
        assert fragment in anchors[path]
