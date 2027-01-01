-- One row per consenting browser per IST day, separate from enquiry records.
CREATE TABLE IF NOT EXISTS visitor_days (
    day TEXT NOT NULL,
    browser_id TEXT NOT NULL,
    views INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (day, browser_id)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS visitor_tracking (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    started TEXT NOT NULL
);
INSERT OR IGNORE INTO visitor_tracking (id, started)
VALUES (1, date('now', '+330 minutes'));
