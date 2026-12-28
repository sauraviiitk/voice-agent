"""Load the mock data. Dates are relative to today, so the demo works on any day."""

import json
from datetime import date, timedelta

import psycopg

from voice_agent import config
from voice_agent.db import postgres


def seed(conn: psycopg.Connection, tomorrow: date | None = None) -> None:
    """Reset every table to the starting mock data."""
    tomorrow = tomorrow or config.tomorrow()
    data = json.loads((config.DATA_DIR / "seed.json").read_text(encoding="utf-8"))

    postgres.create_tables(conn)
    conn.execute(
        """
        TRUNCATE schedule, call_responses, waiting_list, visits,
                 technician_slots, technicians, customers RESTART IDENTITY
        """
    )

    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO customers (id, name, phone, language, address)
            VALUES (%(id)s, %(name)s, %(phone)s, %(language)s, %(address)s)
            """,
            data["customers"],
        )
        for tech in data["technicians"]:
            cur.execute(
                "INSERT INTO technicians (id, name, skills) VALUES (%s, %s, %s)",
                (tech["id"], tech["name"], tech["skills"]),
            )
            # Tomorrow starts full. The day after is empty, for customers who reschedule.
            for day in (tomorrow, tomorrow + timedelta(days=1)):
                cur.executemany(
                    "INSERT INTO technician_slots VALUES (%s, %s, %s)",
                    [(tech["id"], day, code) for code in tech["slots"]],
                )
        for visit in data["visits"]:
            cur.execute(
                "INSERT INTO visits (id, customer_id, appliance) VALUES (%s, %s, %s)",
                (visit["id"], visit["customer_id"], visit["appliance"]),
            )
            booked = postgres.book_slot(
                conn, visit["id"], visit["technician_id"], tomorrow, visit["slot_code"],
                status="booked", reason="Original booking, not confirmed yet",
            )
            if not booked:
                raise ValueError(f"seed.json books the slot of {visit['id']} twice")
        for entry in data["waiting_list"]:
            cur.execute(
                """
                INSERT INTO waiting_list
                    (id, customer_id, appliance, accepted_slots, priority, waiting_since)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    entry["id"], entry["customer_id"], entry["appliance"],
                    entry["accepted_slots"], entry["priority"],
                    tomorrow - timedelta(days=entry["waiting_days"]),
                ),
            )
