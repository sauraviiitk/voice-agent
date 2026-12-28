-- PostgreSQL holds the facts that must be correct and must not conflict.

CREATE TABLE IF NOT EXISTS customers (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL,
    language    TEXT NOT NULL CHECK (language IN ('hi', 'en', 'hinglish')),
    address     TEXT NOT NULL,
    do_not_call BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS technicians (
    id     TEXT PRIMARY KEY,
    name   TEXT NOT NULL,
    skills TEXT[] NOT NULL
);

-- The slots each technician actually works.
CREATE TABLE IF NOT EXISTS technician_slots (
    technician_id TEXT NOT NULL REFERENCES technicians (id),
    slot_date     DATE NOT NULL,
    slot_code     TEXT NOT NULL CHECK (slot_code IN ('S1', 'S2', 'S3', 'S4')),
    PRIMARY KEY (technician_id, slot_date, slot_code)
);

CREATE TABLE IF NOT EXISTS visits (
    id          TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers (id),
    appliance   TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'booked' CHECK (
        status IN ('booked', 'confirmed', 'rescheduled', 'cancelled', 'needs_human')
    ),
    landmark    TEXT,
    problem     TEXT
);

CREATE TABLE IF NOT EXISTS waiting_list (
    id             TEXT PRIMARY KEY,
    customer_id    TEXT NOT NULL REFERENCES customers (id),
    appliance      TEXT NOT NULL,
    accepted_slots TEXT[] NOT NULL,
    priority       INTEGER NOT NULL DEFAULT 2,  -- 1 is served before 2
    waiting_since  DATE NOT NULL,
    status         TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'assigned'))
);

-- One row per call attempt, including no answer and wrong key.
CREATE TABLE IF NOT EXISTS call_responses (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    visit_id    TEXT NOT NULL REFERENCES visits (id),
    attempt     INTEGER NOT NULL,
    key_pressed TEXT,  -- NULL when no key was pressed
    outcome     TEXT NOT NULL,
    called_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS schedule (
    visit_id      TEXT PRIMARY KEY REFERENCES visits (id),  -- a visit has one slot
    technician_id TEXT NOT NULL,
    slot_date     DATE NOT NULL,
    slot_code     TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'booked' CHECK (
        status IN ('booked', 'confirmed', 'held', 'filled')
    ),
    reason        TEXT NOT NULL,

    -- The same technician slot cannot be booked twice.
    CONSTRAINT one_visit_per_slot UNIQUE (technician_id, slot_date, slot_code),

    -- A visit cannot be booked when the technician is not working.
    CONSTRAINT technician_works_slot
        FOREIGN KEY (technician_id, slot_date, slot_code)
        REFERENCES technician_slots (technician_id, slot_date, slot_code)
);
