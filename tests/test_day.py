"""The day graph: schedule, waiting list, human review and restart."""

import pytest
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from voice_agent import config
from voice_agent.db import postgres
from voice_agent.db.mongo import LogStore
from voice_agent.graph.day_graph import build_day_graph
from voice_agent.report import write_report

DAY = config.tomorrow()
RUN = {"configurable": {"thread_id": "test"}, "recursion_limit": 200}


@pytest.fixture
def saver(conn, db_url):
    with PostgresSaver.from_conn_string(db_url) as saver:
        saver.setup()
        saver.delete_thread("test")
        yield saver


def start(graph, services):
    visits = postgres.visits_to_call(services.conn, DAY)
    return graph.invoke({"day": DAY, "to_call": visits}, RUN, context=services)


def schedule(conn):
    return {row["visit_id"]: row for row in postgres.schedule_by_technician(conn, DAY)}


def test_freed_slots_go_to_the_right_waiting_customers(conn, saver, make_services):
    result = start(build_day_graph(saver), make_services())
    rows = schedule(conn)
    # W02 fits Asha S2. W01 and W04 both fit Asha S4, W01 has waited longer.
    assert (rows["V-W02"]["technician"], rows["V-W02"]["slot_code"]) == ("Asha", "S2")
    assert (rows["V-W01"]["technician"], rows["V-W01"]["slot_code"]) == ("Asha", "S4")
    assert {w["id"] for w in postgres.waiting_customers(conn)} == {"W03", "W04"}
    assert all(row["reason"] for row in rows.values())
    assert all(d["reason"] and "\n" not in d["reason"] for d in result["decisions"])


def test_human_cases_are_held_and_the_urgent_one_is_first(conn, saver, make_services, logs):
    result = start(build_day_graph(saver), make_services())
    assert [case["visit_id"] for case in result["human_queue"]] == ["V07", "V03", "V05", "V08", "V09"]
    assert all(schedule(conn)[v]["status"] == "held" for v in ("V03", "V05", "V07", "V08", "V09"))
    assert len(logs.human_cases(DAY)) == 5


def test_review_survives_a_restart_and_refills_a_cancelled_slot(conn, saver, make_services):
    services = make_services()
    start(build_day_graph(saver), services)
    graph = build_day_graph(saver)  # a new process would build the graph again
    for action in ("confirm", "cancel", "hold", "confirm", "confirm"):
        result = graph.invoke(Command(resume=action), RUN, context=services)
    assert not graph.get_state(RUN).next
    rows = schedule(conn)
    assert rows["V07"]["status"] == "confirmed"
    assert "V03" not in rows  # cancelled by the human: Imran S2, which fits the geyser of W03
    assert rows["V-W03"]["slot_code"] == "S2"
    assert rows["V05"]["status"] == "held"
    assert result["decisions"][-1]["decision"] == "still_waiting"


def test_crash_in_the_middle_continues_with_the_next_customer(conn, saver, make_services):
    graph, services = build_day_graph(saver), make_services()
    working = services.open_channel

    def crash(visit_id):
        if visit_id == "V03":
            raise RuntimeError("power cut")
        return working(visit_id)

    services.open_channel = crash
    with pytest.raises(RuntimeError):
        start(graph, services)
    services.open_channel = working
    result = graph.invoke(None, RUN, context=services)
    assert [r["visit_id"] for r in result["results"]] == [f"V{n:02}" for n in range(1, 11)]
    calls = conn.execute("SELECT count(*) AS n FROM call_responses WHERE visit_id = 'V01'").fetchone()
    assert calls["n"] == 1


def test_do_not_call_waiting_customer_is_skipped(conn, saver, make_services):
    postgres.set_do_not_call(conn, "C11")  # W01, so W04 is next
    start(build_day_graph(saver), make_services())
    assert schedule(conn)["V-W04"]["slot_code"] == "S4"


def test_bookings_are_right_when_mongodb_is_down(conn, saver, make_services):
    services = make_services()
    services.logs = LogStore("mongodb://127.0.0.1:1/?serverSelectionTimeoutMS=200")
    start(build_day_graph(saver), services)
    assert {"V-W01", "V-W02"} <= set(schedule(conn))


def test_report(saver, make_services, logs, tmp_path):
    start(build_day_graph(saver), make_services())
    path = tmp_path / "results.md"
    assert write_report(logs, DAY, path) == (10, 10)
    assert "fake model" in path.read_text(encoding="utf-8")
