from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest

from voice_agent import config
from voice_agent.db import postgres

DAY = config.tomorrow()


def slot_of(conn, visit_id):
    return conn.execute(
        "SELECT technician_id, slot_code FROM schedule WHERE visit_id = %s", (visit_id,)
    ).fetchone()


def test_seed_fills_tomorrow_completely(conn):
    assert len(postgres.schedule_by_technician(conn, DAY)) == 10
    assert postgres.free_slots(conn, DAY) == []


def test_taken_slot_cannot_be_booked(conn):
    postgres.free_slot(conn, "V02")
    # V01 already has Asha (T1) in S1.
    assert not postgres.book_slot(conn, "V02", "T1", DAY, "S1", "booked", "test")


def test_two_connections_race_for_one_slot(conn, db_url):
    """Both try at the same moment. The database lets exactly one win."""
    postgres.free_slot(conn, "V01")
    postgres.free_slot(conn, "V02")
    conn.commit()
    barrier = Barrier(2)

    def book(visit_id):
        with postgres.connect(db_url) as own_conn:
            barrier.wait(timeout=10)
            return postgres.book_slot(own_conn, visit_id, "T1", DAY, "S1", "booked", "race")

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(book, ["V01", "V02"]))

    assert sorted(results) == [False, True]


def test_moving_to_a_full_slot_keeps_the_old_one(conn):
    before = slot_of(conn, "V06")
    assert not postgres.move_slot(conn, "V06", "T2", DAY, "S3", "test")
    assert slot_of(conn, "V06") == before


def test_moving_frees_the_old_slot(conn):
    postgres.free_slot(conn, "V10")  # opens Asha (T1) S4
    assert postgres.move_slot(conn, "V04", "T1", DAY, "S4", "test")
    assert [s["slot_code"] for s in postgres.free_slots(conn, DAY)] == ["S2"]


def test_cannot_book_when_technician_is_not_working(conn):
    postgres.free_slot(conn, "V02")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        postgres.book_slot(conn, "V02", "T2", DAY, "S4", "booked", "test")  # Ravi has no S4
    conn.rollback()
