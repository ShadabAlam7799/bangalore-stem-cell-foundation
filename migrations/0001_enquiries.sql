CREATE TABLE IF NOT EXISTS enquiries (
    id INTEGER PRIMARY KEY,
    received_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    country TEXT NOT NULL,
    email TEXT NOT NULL,
    dial TEXT NOT NULL,
    phone TEXT NOT NULL,
    language TEXT NOT NULL,
    interest TEXT NOT NULL,
    method TEXT NOT NULL,
    message TEXT NOT NULL,
    consent INTEGER NOT NULL CHECK (consent = 1)
);
