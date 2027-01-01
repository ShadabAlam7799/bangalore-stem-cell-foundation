import sys
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError

if sys.platform == "emscripten":
    from pyodide.ffi import JsException as StorageError

    from assistant import Question, chat_events
    from dashboard import router
else:
    from sqlite3 import Error as StorageError

    from .assistant import Question, chat_events
    from .dashboard import router

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)


class Enquiry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["general", "research", "international"]
    name: str = Field(min_length=2, max_length=100, pattern=r"^[^\x00-\x1f]+$")
    country: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$")
    dial: str = Field(pattern=r"^\+[1-9][0-9]{0,3}$")
    phone: str = Field(pattern=r"^[0-9]{6,14}$")
    language: Literal["en", "ar"]
    interest: Literal["neuro", "pancreas", "fertility", "skin", "other"]
    method: Literal["email", "phone"]
    message: str = Field(min_length=5, max_length=1500)
    consent: StrictBool
    website: Literal[""] = ""


INSERT = """INSERT INTO enquiries
(kind,name,country,email,dial,phone,language,interest,method,message,consent)
VALUES (?,?,?,?,?,?,?,?,?,?,1)"""


@app.get("/api/health")
async def health():
    return {"status": "ok"}


async def read_submission(request: Request, model, limit_name: str, size: int):
    if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        raise HTTPException(403)
    if (
        request.headers.get("content-type", "").split(";")[0].lower()
        != "application/json"
    ):
        raise HTTPException(415)
    env = request.scope.get("env")
    if env is not None:
        from js import Object
        from pyodide.ffi import to_js

        ip = request.headers.get("cf-connecting-ip", "local")
        result = await getattr(env, limit_name).limit(
            to_js({"key": ip}, dict_converter=Object.fromEntries)
        )
        if not result.success:
            raise HTTPException(429)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > size:
            raise HTTPException(413)
        body.extend(chunk)
    try:
        return model.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid submission") from None


class PageView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visitor: str = Field(pattern=r"^[0-9a-f]{32}$")


@app.post("/api/visit", status_code=204)
async def visit(request: Request):
    if request.headers.get("x-bscf-analytics") != "1":
        raise HTTPException(403)
    view = await read_submission(request, PageView, "VISIT_LIMIT", 128)
    sql = """INSERT INTO visitor_days(day,browser_id)
             VALUES(date('now','+330 minutes'),?)
             ON CONFLICT(day,browser_id) DO UPDATE SET views=views+1"""
    env = request.scope.get("env")
    try:
        if env is not None:
            await env.DB.prepare(sql).bind(view.visitor).run()
        else:
            import sqlite3
            from contextlib import closing

            with closing(sqlite3.connect(request.app.state.database)) as db, db:
                db.execute(sql, (view.visitor,))
    except StorageError:
        raise HTTPException(503, "Visitor statistics unavailable") from None


@app.post("/api/chat")
async def answer(request: Request):
    question = await read_submission(request, Question, "CHAT_LIMIT", 4096)
    return StreamingResponse(
        chat_events(question, request.scope.get("env")),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-store, no-transform",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post("/api/enquiries", status_code=201)
async def submit(request: Request):
    data = await read_submission(request, Enquiry, "ENQUIRY_LIMIT", 16384)
    env = request.scope.get("env")
    if not data.consent or len(data.dial + data.phone) > 16:
        raise HTTPException(422, "Invalid enquiry")
    values = (
        data.kind,
        data.name,
        data.country,
        data.email,
        data.dial,
        data.phone,
        data.language,
        data.interest,
        data.method,
        data.message,
    )
    try:
        if env is not None:
            await env.DB.prepare(INSERT).bind(*values).run()
        else:
            import sqlite3
            from contextlib import closing

            with closing(sqlite3.connect(request.app.state.database)) as db, db:
                db.execute(INSERT, values)
    except StorageError:
        raise HTTPException(503, "Enquiry storage unavailable") from None
    return {"received": True}


if sys.platform == "emscripten":
    from workers import asgi

    Default = asgi.entrypoint(app)
