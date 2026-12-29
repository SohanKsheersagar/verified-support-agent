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
CREATE TABLE IF NOT EXISTS orders(
    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES accounts(id),
    membership TEXT NOT NULL, placed TEXT NOT NULL, currency TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS customer_orders ON orders(customer_id,placed);
CREATE TABLE IF NOT EXISTS order_lines(
    id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
    item TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
    unit_cents INTEGER NOT NULL CHECK(unit_cents>0), final_sale INTEGER NOT NULL,
    shipment TEXT NOT NULL, status TEXT NOT NULL, delivered TEXT, tracking TEXT
);
CREATE TABLE IF NOT EXISTS service_cases(
    id TEXT PRIMARY KEY, line_id TEXT NOT NULL REFERENCES order_lines(id),
    kind TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
    reason TEXT NOT NULL, state TEXT NOT NULL, fee_cents INTEGER NOT NULL,
    policy_version TEXT NOT NULL, created DOUBLE PRECISION NOT NULL,
    decision_by TEXT REFERENCES accounts(id), decision_note TEXT, decided DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS line_cases ON service_cases(line_id);
CREATE TABLE IF NOT EXISTS refunds(
    id TEXT PRIMARY KEY, case_id TEXT UNIQUE NOT NULL REFERENCES service_cases(id),
    cents INTEGER NOT NULL CHECK(cents>=0), status TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS service_events(
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES service_cases(id),
    actor TEXT NOT NULL REFERENCES accounts(id), action TEXT NOT NULL,
    note TEXT NOT NULL, created DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS graph_pauses(
    turn_id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,
    snapshot TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS identities(
    issuer TEXT NOT NULL, subject TEXT NOT NULL, account_id TEXT NOT NULL REFERENCES accounts(id),
    PRIMARY KEY(issuer,subject)
);

CREATE TABLE IF NOT EXISTS support_tickets(
    id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    opened DOUBLE PRECISION NOT NULL, closed DOUBLE PRECISION, closed_by TEXT REFERENCES accounts(id),
    priority TEXT NOT NULL CHECK(priority IN ('standard','urgent')), reason TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS open_ticket ON support_tickets(thread_id) WHERE closed IS NULL;
CREATE TABLE IF NOT EXISTS ticket_turns(
    turn_id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,
    ticket_id TEXT NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ticket_messages ON ticket_turns(ticket_id);

CREATE TABLE IF NOT EXISTS reply_feedback(
    turn_id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,
    rating TEXT NOT NULL CHECK(rating IN ('helpful','incorrect','incomplete')),
    updated DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback_reviews(
    turn_id TEXT NOT NULL REFERENCES reply_feedback(turn_id) ON DELETE CASCADE,
    rating_time DOUBLE PRECISION NOT NULL, reviewer TEXT NOT NULL REFERENCES accounts(id),
    finding TEXT NOT NULL, reviewed DOUBLE PRECISION NOT NULL,
    PRIMARY KEY(turn_id,rating_time)
);
