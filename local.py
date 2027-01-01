"""Local website and loopback-only administration with shared SQLite storage."""

import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles

from build import OUT, build
from src.access import administrator
from src.main import app as worker


def local_administrator(request: Request):
    # Only allow direct local connections, even if Uvicorn binds to a LAN address.
    if (
        "env" in request.scope
        or not request.client
        or request.client.host not in {"127.0.0.1", "::1"}
        or not re.fullmatch(
            r"(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]+)?",
            request.headers.get("host", "").lower(),
        )
        or any(
            name in {"forwarded", "cf-connecting-ip"} or name.startswith("x-forwarded-")
            for name in request.headers
        )
    ):
        raise HTTPException(403)
    return "Local administrator"


build()
# Keep the identity override off the Worker application, even in the same process.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(worker.router)
app.dependency_overrides[administrator] = local_administrator
app.state.database = os.getenv("BSCF_DB", "enquiries.sqlite3")
with closing(sqlite3.connect(app.state.database)) as db:
    db.execute("PRAGMA foreign_keys=ON")
    for migration in sorted(Path("migrations").glob("*.sql")):
        db.executescript(migration.read_text())
app.mount("/", StaticFiles(directory=OUT, html=True))
