-- Leave original submissions immutable. A missing case row means new and unread.
CREATE TABLE IF NOT EXISTS enquiry_cases (
    enquiry_id INTEGER PRIMARY KEY REFERENCES enquiries(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    spam INTEGER NOT NULL DEFAULT 0,
    due TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 0,
    edit_id TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS enquiry_notes (
    id INTEGER PRIMARY KEY,
    enquiry_id INTEGER NOT NULL REFERENCES enquiries(id) ON DELETE CASCADE,
    actor TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS notes_by_case ON enquiry_notes(enquiry_id,id);
CREATE TABLE IF NOT EXISTS admin_activity (
    id INTEGER PRIMARY KEY,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    enquiry_id INTEGER,
    outcome TEXT NOT NULL DEFAULT 'OK',
    latency_ms INTEGER
);
CREATE INDEX IF NOT EXISTS activity_by_case ON admin_activity(enquiry_id,id);
CREATE INDEX IF NOT EXISTS activity_by_action ON admin_activity(action,id);

-- This marker makes the backfill safe on repeated local startup.
INSERT OR IGNORE INTO enquiry_cases(enquiry_id,status)
SELECT id,'Existing' FROM enquiries
WHERE NOT EXISTS (SELECT 1 FROM admin_activity WHERE action='Dashboard initialized');
INSERT INTO admin_activity(actor,action)
SELECT 'System','Dashboard initialized'
WHERE NOT EXISTS (SELECT 1 FROM admin_activity WHERE action='Dashboard initialized');
