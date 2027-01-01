"""Protected dashboard shell and same-origin, non-cacheable JSON operations."""

import asyncio
import json
import sys
import time
from contextlib import aclosing
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

if sys.platform == "emscripten":
    import assistant
    import cases
    from access import administrator
else:
    from . import assistant, cases
    from .access import administrator

router = APIRouter()
HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'",
}
SHELL = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>BSCF | Administration</title><link rel="icon" href="/static/mark.svg">
<link rel="stylesheet" href="/static/admin.css?v=4"><script type="module" src="/static/admin.js?v=4"></script>
</head><body><div id="workspace"><main>Opening dashboard…</main></div>
<dialog aria-label="Enquiry details"></dialog><div id="notice" role="alert"></div></body></html>"""


@router.get("/admin")
@router.get("/admin/{page:path}")
async def dashboard(page: str = "", actor: str = Depends(administrator)):
    if page.strip("/") not in (
        "",
        "enquiries",
        "analytics",
        "assistant",
        "system",
        "activity",
        "settings",
    ):
        raise HTTPException(404)
    return HTMLResponse(SHELL, headers=HEADERS)


async def connection(settings):
    if not settings:
        return "Not configured"
    probe = assistant.Question(
        message="How can I prepare for travel to Bangalore?", language="en"
    )
    try:
        async with (
            asyncio.timeout(18),
            aclosing(assistant.provider_bytes(settings, probe)) as chunks,
        ):
            ids = [item async for item in assistant.stream_ids(chunks)]
            if not 1 <= len(ids) <= 4 or any(
                item not in assistant.ANSWERS for item in ids
            ):
                return "Invalid response"
            return "Connected"
    except assistant.ProviderHTTPError as exc:
        return {
            401: "Authentication failed",
            403: "Authentication failed",
            400: "Invalid request or model",
            404: "Model unavailable",
            429: "Rate limited",
        }.get(exc.status, "Unavailable")
    except (ValueError, TypeError, KeyError):
        return "Invalid response"
    except Exception:  # noqa: BLE001
        return "Timeout or unavailable"


async def diagnostic(db, op, data):
    settings = assistant.configuration(db.env)
    start = time.monotonic()
    events = []
    if op == "connection":
        outcome = await connection(settings)
        action = "Connection test"
    else:
        action = "Assistant test"
        guide_only = data.pop("guide_only", False)
        if not isinstance(guide_only, bool):
            raise HTTPException(422, "Invalid guide selection")
        question = assistant.Question.model_validate(data)
        events = [
            json.loads(line)
            async for line in assistant.chat_events(
                question, db.env, guide_only=guide_only
            )
        ][:-1]
        if guide_only:
            outcome = "Local guide only"
        elif assistant.classify(question)[2]:
            outcome = "Guide by design"
        elif not settings:
            outcome = "Guide only · unconfigured"
        elif any(e["mode"] == "ai" for e in events):
            outcome = "Provider selection"
        else:
            outcome = "Guide fallback · provider failed"
    ms = round((time.monotonic() - start) * 1000)
    if outcome == "Connected" and ms > 5000:
        outcome = "Slow response"
    await db.batch(db.log(action, 0, outcome, ms))
    return {"outcome": outcome, "ms": ms, "answers": events}


async def dispatch(db, op, data):
    if op == "session":
        (rows,) = await db.batch(
            (cases.CASES + "SELECT count(*) n FROM cases WHERE is_read=0",)
        )
        settings = assistant.configuration(db.env)
        return {
            "actor": db.actor,
            "local": db.env is None,
            "statuses": cases.STATUSES,
            "unread": rows[0]["n"],
            "provider": (
                "DeepSeek"
                if settings and settings[0] == assistant.DEEPSEEK
                else "Custom"
                if settings
                else "Not configured"
            ),
            "model": settings[1] if settings else "",
            "guide": bool(assistant.ANSWERS),
            "countries": {k: v[0] for k, v in assistant.GULF.items()},
            "answer_ids": sorted(assistant.ANSWERS),
        }
    if op == "overview":
        # Keep existing dashboard tabs using the old days parameter working.
        if set(data) == {"days"}:
            data = {"count": data["days"]}
        return await cases.overview(db, cases.Period.model_validate(data))
    if op == "list":
        return await cases.listing(db, cases.Filters.model_validate(data))
    if op == "detail":
        return await cases.detail(db, cases.Record.model_validate(data).id)
    if op == "save":
        return await cases.save(db, cases.Change.model_validate(data))
    if op == "activity":
        page = cases.Filters.model_validate(data).page
        (rows,) = await db.batch(
            (
                "SELECT * FROM admin_activity ORDER BY id DESC LIMIT 51 OFFSET ?",
                (page - 1) * 50,
            )
        )
        return {"rows": rows[:50], "more": len(rows) > 50}
    if op == "logout":
        await db.batch(db.log("Sign-out requested"))
        return {"ok": True}
    if op in ("connection", "playground"):
        if db.env is not None:
            limit = await db.env.CHAT_LIMIT.limit({"key": "admin-diagnostics"})
            if not limit.success:
                raise HTTPException(429)
        return await diagnostic(db, op, data)
    if op == "health":
        counts, last, success = await db.batch(
            ("SELECT count(*) n,max(received_utc) latest FROM enquiries",),
            (
                "SELECT * FROM admin_activity WHERE action='Connection test' ORDER BY id DESC LIMIT 1",
            ),
            (
                "SELECT created FROM admin_activity WHERE action='Connection test' AND outcome IN ('Connected','Slow response') ORDER BY id DESC LIMIT 1",
            ),
        )
        return dict(
            **counts[0],
            last=next(iter(last), None),
            success=next(iter(success), None),
            database="Cloudflare D1" if db.env is not None else "Local SQLite",
            checked=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
        )
    raise HTTPException(404)


@router.post("/api/admin/{op}")
async def operation(request: Request, op: str, actor: str = Depends(administrator)):
    headers = request.headers
    if (
        headers.get("origin") != str(request.base_url).rstrip("/")
        or headers.get("sec-fetch-site", "same-origin") != "same-origin"
        or headers.get("content-type") != "application/json"
        or headers.get("x-bscf-admin") != "1"
    ):
        raise HTTPException(403)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16384:
            raise HTTPException(413)
        body.extend(chunk)
    try:
        data = json.loads(body)
        if not isinstance(data, dict):
            raise HTTPException(422)
        result = await dispatch(cases.Database(request, actor), op, data)
        return JSONResponse(result, headers=HEADERS)
    except HTTPException:
        raise
    except (ValueError, RecursionError):
        raise HTTPException(422, "Invalid fields") from None
    except Exception:  # noqa: BLE001
        raise HTTPException(503, "Service unavailable") from None
