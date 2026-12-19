CREATE TABLE IF NOT EXISTS accounts(
    id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('customer','staff')),
    tier TEXT NOT NULL, password TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
    id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), expires DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS threads(
    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES accounts(id),
    created DOUBLE PRECISION NOT NULL, ownership TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS turns(
    id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES threads(id),
    message_id TEXT NOT NULL, question TEXT NOT NULL, channel TEXT NOT NULL,
    created DOUBLE PRECISION NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
    reason TEXT NOT NULL DEFAULT '', reply TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
    draft TEXT NOT NULL DEFAULT '', trace TEXT NOT NULL DEFAULT '{}',
    reviewer TEXT REFERENCES accounts(id), revision INTEGER NOT NULL DEFAULT 0,
    lease TEXT, due DOUBLE PRECISION NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
    finished DOUBLE PRECISION, UNIQUE(thread_id,message_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_turn ON turns(thread_id) WHERE state IN ('queued','running');
CREATE INDEX IF NOT EXISTS pending_turn ON turns(state,due,created);
CREATE INDEX IF NOT EXISTS thread_history ON turns(thread_id,created);
CREATE TABLE IF NOT EXISTS heartbeat(id TEXT PRIMARY KEY, updated DOUBLE PRECISION NOT NULL);
