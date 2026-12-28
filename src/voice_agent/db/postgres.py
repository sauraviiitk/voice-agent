"""PostgreSQL access: connection, tables and the slot booking functions."""

from datetime import date
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from voice_agent import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def connect(url: str | None = None) -> psycopg.Connection:
    """Open a connection. Used with `with`, it commits on success and rolls back on error."""
    return psycopg.connect(
        url or config.POSTGRES_URL, row_factory=dict_row, connect_timeout=5
    )


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def book_slot(
    conn: psycopg.Connection,
    visit_id: str,
    technician_id: str,
    slot_date: date,
    slot_code: str,
    status: str,
    reason: str,
) -> bool:
    """Book a slot. Returns False if the slot is taken or the visit already has one.

    The check and the insert are one statement, so two callers cannot both succeed.
    """
    row = conn.execute(
        """
        INSERT INTO schedule (visit_id, technician_id, slot_date, slot_code, status, reason)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
        RETURNING visit_id
        """,
        (visit_id, technician_id, slot_date, slot_code, status, reason),
    ).fetchone()
    return row is not None


def move_slot(
    conn: psycopg.Connection,
    visit_id: str,
    technician_id: str,
    slot_date: date,
    slot_code: str,
    reason: str,
) -> bool:
    """Move a visit to another slot. Returns False, keeping the old slot, if it is taken."""
    try:
        with conn.transaction():
            cursor = conn.execute(
                """
                UPDATE schedule
                SET technician_id = %s, slot_date = %s, slot_code = %s,
                    status = 'confirmed', reason = %s
                WHERE visit_id = %s
                """,
                (technician_id, slot_date, slot_code, reason, visit_id),
            )
    except psycopg.errors.UniqueViolation:
        return False
    return cursor.rowcount == 1


def free_slot(conn: psycopg.Connection, visit_id: str) -> bool:
    """Remove a visit from the schedule so its slot can be used again."""
    return (
        conn.execute("DELETE FROM schedule WHERE visit_id = %s", (visit_id,)).rowcount
        == 1
    )


def free_slots(conn: psycopg.Connection, slot_date: date) -> list[dict]:
    """Slots a technician works on that date that nobody has booked."""
    return conn.execute(
        """
        SELECT ts.technician_id, t.name AS technician, t.skills, ts.slot_date, ts.slot_code
        FROM technician_slots ts
        JOIN technicians t ON t.id = ts.technician_id
        LEFT JOIN schedule s USING (technician_id, slot_date, slot_code)
        WHERE ts.slot_date = %s AND s.visit_id IS NULL
        ORDER BY ts.slot_code, t.name
        """,
        (slot_date,),
    ).fetchall()


def schedule_by_technician(conn: psycopg.Connection, slot_date: date) -> list[dict]:
    """The demo query: one day's schedule, grouped by technician."""
    return conn.execute(
        """
        SELECT t.name AS technician, s.slot_code, v.id AS visit_id, c.name AS customer,
               v.appliance, s.status, s.reason
        FROM schedule s
        JOIN technicians t ON t.id = s.technician_id
        JOIN visits v      ON v.id = s.visit_id
        JOIN customers c   ON c.id = v.customer_id
        WHERE s.slot_date = %s
        ORDER BY t.name, s.slot_code
        """,
        (slot_date,),
    ).fetchall()


def get_visit(conn: psycopg.Connection, visit_id: str) -> dict | None:
    """A scheduled visit. The phone number is left out, so it never reaches traces or logs."""
    return conn.execute(
        """
        SELECT v.id, v.customer_id, v.appliance, c.name AS customer, c.language, c.do_not_call,
               s.technician_id, s.slot_date, s.slot_code
        FROM visits v
        JOIN customers c ON c.id = v.customer_id
        JOIN schedule s  ON s.visit_id = v.id
        WHERE v.id = %s
        """,
        (visit_id,),
    ).fetchone()


def visits_to_call(conn: psycopg.Connection, slot_date: date) -> list[str]:
    rows = conn.execute(
        "SELECT visit_id FROM schedule WHERE slot_date = %s ORDER BY visit_id", (slot_date,)
    ).fetchall()
    return [row["visit_id"] for row in rows]


def save_call_response(
    conn: psycopg.Connection, visit_id: str, attempt: int, key: str | None, outcome: str
) -> None:
    conn.execute(
        """
        INSERT INTO call_responses (visit_id, attempt, key_pressed, outcome)
        VALUES (%s, %s, %s, %s)
        """,
        (visit_id, attempt, key, outcome),
    )


def save_call_result(
    conn: psycopg.Connection, visit_id: str, status: str, problem: str | None, landmark: str | None
) -> None:
    conn.execute(
        "UPDATE visits SET status = %s, problem = %s, landmark = %s WHERE id = %s",
        (status, problem, landmark, visit_id),
    )


def set_visit_status(conn: psycopg.Connection, visit_id: str, status: str) -> None:
    conn.execute("UPDATE visits SET status = %s WHERE id = %s", (status, visit_id))


def set_schedule_status(conn: psycopg.Connection, visit_id: str, status: str, reason: str) -> None:
    conn.execute(
        "UPDATE schedule SET status = %s, reason = %s WHERE visit_id = %s",
        (status, reason, visit_id),
    )


def set_do_not_call(conn: psycopg.Connection, customer_id: str) -> None:
    conn.execute("UPDATE customers SET do_not_call = TRUE WHERE id = %s", (customer_id,))


def waiting_customers(conn: psycopg.Connection) -> list[dict]:
    """Best first: priority, then longest wait. Customers who refused calls are left out."""
    return conn.execute(
        """
        SELECT w.* FROM waiting_list w
        JOIN customers c ON c.id = w.customer_id
        WHERE w.status = 'waiting' AND NOT c.do_not_call
        ORDER BY w.priority, w.waiting_since, w.id
        """
    ).fetchall()


def next_waiting_customer(conn: psycopg.Connection, skills: list[str], slot_code: str) -> dict | None:
    for entry in waiting_customers(conn):
        if entry["appliance"] in skills and slot_code in entry["accepted_slots"]:
            return entry
    return None


def assign_waiting_customer(conn: psycopg.Connection, entry: dict, slot: dict, reason: str) -> bool:
    """Create a visit for a waiting customer and book the slot, or change nothing."""
    visit_id = f"V-{entry['id']}"
    with conn.transaction() as tx:
        conn.execute(
            "INSERT INTO visits (id, customer_id, appliance) VALUES (%s, %s, %s)",
            (visit_id, entry["customer_id"], entry["appliance"]),
        )
        if not book_slot(
            conn, visit_id, slot["technician_id"], slot["slot_date"], slot["slot_code"], "filled", reason
        ):
            raise psycopg.Rollback(tx)
        conn.execute("UPDATE waiting_list SET status = 'assigned' WHERE id = %s", (entry["id"],))
        return True
    return False
