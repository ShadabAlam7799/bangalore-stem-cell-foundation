"""Shared SQL for Workers D1 and the local SQLite preview."""

from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

IST = timezone(timedelta(hours=5, minutes=30))
STATUSES = [
    "Existing",
    "New",
    "Reviewed",
    "Contacted",
    "Follow-up required",
    "Resolved",
    "Archived",
]
FIELDS = ["country", "language", "interest", "kind", "method", "status"]
CASES = """WITH cases AS (
 SELECT e.*, coalesce(c.status,'New') status, coalesce(c.is_read,0) is_read,
 coalesce(c.spam,0) spam, coalesce(c.due,'') due, coalesce(c.version,0) version
 FROM enquiries e LEFT JOIN enquiry_cases c ON c.enquiry_id=e.id
) """
SUMMARY = "id,name,country,language,interest,kind,received_utc,status,is_read,spam,due"
RECEIVED = "date(received_utc,'+330 minutes')"
PENDING = "due<>'' AND status NOT IN ('Resolved','Archived') AND spam=0"


class Database:
    def __init__(self, request, actor):
        self.env = request.scope.get("env")
        self.actor = actor
        self.app = request.app

    async def batch(self, *queries):
        if self.env is not None:
            db = self.env.DB
            statements = []
            for sql, *values in queries:
                statement = db.prepare(sql)
                statements.append(statement.bind(*values) if values else statement)
            results = await db.batch(statements)
            return [item.results for item in results]
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(self.app.state.database)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN")
            return [
                [dict(row) for row in db.execute(sql, values)]
                for sql, *values in queries
            ]

    def log(self, action, record=0, outcome="OK", ms=0):
        return (
            "INSERT INTO admin_activity(actor,action,enquiry_id,outcome,latency_ms) VALUES(?,?,nullif(?,0),?,?)",
            self.actor,
            action,
            record,
            outcome,
            ms,
        )


class Filters(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=254
    )
    page: int = Field(default=1, ge=1, le=1000000)
    search: str = ""
    country: str = ""
    language: str = ""
    interest: str = ""
    kind: str = ""
    method: str = ""
    status: str = ""
    start: date | None = None
    end: date | None = None
    view: str = Field(default="", pattern="^(|Unread|Pending|Today|Overdue|Spam)$")


def today():
    return datetime.now(IST).date()


async def listing(db, f):
    conditions = ["1"]
    args = []
    for field in FIELDS:
        if value := getattr(f, field):
            conditions.append(field + "=?")
            args.append(value)
    if f.search:
        conditions.append("""(id=? OR instr(lower(name),lower(?)) OR instr(lower(email),lower(?))
           OR instr(dial||phone,?))""")
        args.extend(
            [f.search.lstrip("#"), f.search, f.search, f.search.replace(" ", "")]
        )
    for op, d in [(">=", f.start), ("<=", f.end)]:
        if d:
            conditions.append(RECEIVED + op + "?")
            args.append(str(d))
    if f.view in ("Today", "Overdue", "Pending"):
        conditions.append(PENDING)
        if f.view != "Pending":
            conditions.append(
                "due < ?" if f.view == "Overdue" else "substr(due,1,10)=?"
            )
            args.append(
                datetime.now(IST).strftime("%Y-%m-%dT%H:%M")
                if f.view == "Overdue"
                else str(today())
            )
    elif f.view:
        conditions.append("is_read=0" if f.view == "Unread" else "spam=1")
    where = " FROM cases WHERE " + " AND ".join(conditions)
    order = "due,id" if PENDING in conditions else "id DESC"
    count, rows, _ = await db.batch(
        (CASES + "SELECT count(*) n" + where, *args),
        (
            CASES
            + "SELECT "
            + SUMMARY
            + where
            + " ORDER BY "
            + order
            + " LIMIT 20 OFFSET ?",
            *args,
            (f.page - 1) * 20,
        ),
        db.log("Listed enquiries"),
    )
    return {"total": count[0]["n"], "rows": rows}


def shift_months(day, offset):
    year, month = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    count: int = Field(default=30, ge=1, le=36600)
    unit: Literal["days", "weeks", "months", "years"] = "days"
    interval: Literal["auto", "day", "week", "month", "year"] = "auto"

    def bounds(self, current):
        # Count backwards from tomorrow so the result always includes today.
        end = current + timedelta(days=1)
        if self.unit in ("days", "weeks"):
            start = end - timedelta(
                days=self.count * (7 if self.unit == "weeks" else 1)
            )
        else:
            start = shift_months(end, -self.count * (12 if self.unit == "years" else 1))
        if start < shift_months(end, -1200):
            raise ValueError
        days = (end - start).days
        interval = self.interval
        if interval == "auto":
            interval = next(
                k
                for k, limit in (
                    ("day", 90),
                    ("week", 730),
                    ("month", 3653),
                    ("year", 36600),
                )
                if days <= limit
            )
        return start, end, interval


def bucket_sql(column, interval):
    # Monday starts a week. YYYY-MM-DD keys also sort chronologically.
    return {
        "day": column,
        "week": f"date({column},'-6 days','weekday 1')",
        "month": f"date({column},'start of month')",
        "year": f"date({column},'start of year')",
    }[interval]


def buckets(start, end, interval):
    cursor = start
    if interval == "week":
        cursor -= timedelta(days=start.weekday())
    elif interval == "month":
        cursor = start.replace(day=1)
    elif interval == "year":
        cursor = start.replace(month=1, day=1)
    while cursor < end:
        if interval in ("day", "week"):
            following = cursor + timedelta(days=7 if interval == "week" else 1)
        else:
            following = shift_months(cursor, 12 if interval == "year" else 1)
        yield (
            str(cursor),
            str(max(start, cursor)),
            str(min(following, end) - timedelta(days=1)),
        )
        cursor = following


async def overview(db, period):
    current = today()
    first, stop, interval = period.bounds(current)
    spans = []
    for span in buckets(first, stop, interval):
        if len(spans) >= 400:
            raise HTTPException(422, "Choose a larger grouping or Auto.")
        spans.append(span)
    start, end = str(first), str(stop)
    totals, recent, due, trend, traffic, overall, *groups = await db.batch(
        (
            CASES
            + f"""SELECT count(*) total,count(*) FILTER(WHERE status='New') fresh,
        count(*) FILTER(WHERE {PENDING}) pending,count(*) FILTER(WHERE status='Resolved') resolved,
        count(*) FILTER(WHERE is_read=0) unread,max(received_utc) latest FROM cases""",
        ),
        (CASES + "SELECT " + SUMMARY + " FROM cases ORDER BY id DESC LIMIT 5",),
        (
            CASES
            + "SELECT "
            + SUMMARY
            + " FROM cases WHERE "
            + PENDING
            + " AND due<? ORDER BY due LIMIT 10",
            str(current + timedelta(days=1)),
        ),
        (
            f"""SELECT {bucket_sql(RECEIVED, interval)} bucket,count(*) n
                FROM enquiries WHERE {RECEIVED}>=? AND {RECEIVED}<? GROUP BY bucket""",
            start,
            end,
        ),
        (
            f"""SELECT {bucket_sql("day", interval)} bucket,
                count(DISTINCT browser_id) visitors, sum(views) views
                FROM visitor_days WHERE day>=? AND day<? GROUP BY bucket""",
            start,
            end,
        ),
        (
            """SELECT count(DISTINCT browser_id) visitors, coalesce(sum(views),0) views,
                (SELECT started FROM visitor_tracking WHERE id=1) started
                FROM visitor_days WHERE day>=? AND day<?""",
            start,
            end,
        ),
        *(
            (
                f"SELECT {field} label,count(*) n FROM enquiries WHERE {RECEIVED}>=? AND {RECEIVED}<? GROUP BY {field} ORDER BY n DESC,label LIMIT 10",
                start,
                end,
            )
            for field in FIELDS[:4]
        ),
        db.log("Viewed overview"),
    )
    counts = {row["bucket"]: row["n"] for row in trend}
    traffic_by_date = {row["bucket"]: row for row in traffic}
    series = []
    for key, day, last in spans:
        row = traffic_by_date.get(key, {})
        default = None if last < overall[0]["started"] else 0
        series.append(
            {
                "day": day,
                "end": last,
                "n": counts.get(key, 0),
                "visitors": row.get("visitors", default),
                "views": row.get("views", default),
            }
        )
    return dict(
        **totals[0],
        **overall[0],
        recent=recent,
        due=due,
        trend=series,
        interval=interval,
        groups=dict(zip(FIELDS[:4], groups)),
        today=str(current),
    )


class Record(BaseModel):
    id: int = Field(gt=0, le=2**53 - 1)


class Change(Record):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(ge=0, lt=2**31)
    status: str
    is_read: bool
    spam: bool
    due: str = ""
    note: str = Field(default="", max_length=2000)


async def detail(db, record):
    rows, notes, history, _ = await db.batch(
        (CASES + "SELECT * FROM cases WHERE id=?", record),
        (
            "SELECT created,actor,note FROM enquiry_notes WHERE enquiry_id=? ORDER BY id DESC",
            record,
        ),
        (
            "SELECT created,actor,action FROM admin_activity WHERE enquiry_id=? ORDER BY id DESC LIMIT 50",
            record,
        ),
        db.log("Opened enquiry", record),
    )
    if not rows:
        raise HTTPException(404)
    return {"item": rows[0], "notes": notes, "history": history}


async def save(db, c):
    if c.status not in STATUSES:
        raise ValueError
    if (
        c.due
        and datetime.strptime(c.due, "%Y-%m-%dT%H:%M").strftime("%Y-%m-%dT%H:%M")
        != c.due
    ):
        raise ValueError
    if c.status in ("Resolved", "Archived") or c.spam:
        c.due = ""
    elif c.status == "Follow-up required" and not c.due:
        raise ValueError
    # One D1 transaction. The revision check and all dependent writes share a
    # unique edit ID, so a stale form cannot append a note or overwrite a case.
    import secrets

    edit = secrets.token_hex(16)
    match = " FROM enquiry_cases WHERE enquiry_id=? AND edit_id=?"
    statements = [
        (
            """INSERT INTO enquiry_cases(enquiry_id,status,is_read,spam,due,version,edit_id)
        SELECT id,?,?,?,?,?,? FROM enquiries WHERE id=? AND
        coalesce((SELECT version FROM enquiry_cases WHERE enquiry_id=?),0)=?
        ON CONFLICT(enquiry_id) DO UPDATE SET status=excluded.status,is_read=excluded.is_read,
        spam=excluded.spam,due=excluded.due,version=excluded.version,edit_id=excluded.edit_id
        RETURNING version""",
            c.status,
            int(c.is_read),
            int(c.spam),
            c.due,
            c.version + 1,
            edit,
            c.id,
            c.id,
            c.version,
        )
    ]
    action = f"{c.status} · {'Read' if c.is_read else 'Unread'} · {'Spam' if c.spam else 'Not spam'} · Due {c.due or 'none'}"
    if c.note:
        statements.append(
            (
                "INSERT INTO enquiry_notes(enquiry_id,actor,note) SELECT enquiry_id,?,?"
                + match,
                db.actor,
                c.note,
                c.id,
                edit,
            )
        )
        action += " · Note added"
    statements.append(
        (
            "INSERT INTO admin_activity(enquiry_id,actor,action) SELECT enquiry_id,?,?"
            + match,
            db.actor,
            action,
            c.id,
            edit,
        )
    )
    results = await db.batch(*statements)
    if not results[0]:
        raise HTTPException(409)
    return {"saved": True}
