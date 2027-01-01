"""Local preview with SQLite. Only the generated site is served."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from build import build
from src.main import app

build()
app.state.database = os.getenv("BSCF_DB", "enquiries.sqlite3")
with closing(sqlite3.connect(app.state.database)) as db:
    db.execute("PRAGMA foreign_keys=ON")
    for migration in sorted(Path("migrations").glob("*.sql")):
        db.executescript(migration.read_text())
app.mount("/", StaticFiles(directory="dist", html=True))
