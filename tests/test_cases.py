"""The 8 cases from the assignment, plus the edge cases around them."""

import pytest

from voice_agent import config, messages
from voice_agent.channels import load_scripts
from voice_agent.db import postgres
from voice_agent.graph.call_graph import run_call
from voice_agent.llm import Model

DAY = config.tomorrow()


def responses(conn, visit_id):
    rows = conn.execute(
        "SELECT key_pressed, outcome FROM call_responses WHERE visit_id = %s ORDER BY id", (visit_id,)
    ).fetchall()
    return [(row["key_pressed"], row["outcome"]) for row in rows]


def booking(conn, visit_id):
    visit = postgres.get_visit(conn, visit_id)
    return visit["technician_id"], visit["slot_date"], visit["slot_code"]


def said(logs, visit_id):
    call = next(c for c in logs.calls(DAY) if c["visit_id"] == visit_id)
    return " ".join(turn["agent"] for turn in call["transcript"] if "agent" in turn)


@pytest.mark.parametrize("visit_id", load_scripts())
def test_every_script_ends_as_expected(make_services, visit_id):
    result = run_call(make_services(), visit_id, DAY)
    kind = result["handoff"]["kind"] if result["handoff"] else None
    assert {"outcome": result["outcome"], "handoff": kind} == load_scripts()[visit_id]["expect"]


def test_case_1_wrong_key_is_saved_and_asked_again(make_services, conn, logs):
    run_call(make_services(), "V02", DAY)
    assert responses(conn, "V02") == [("7", "wrong_key"), ("1", "confirm")]
    assert said(logs, "V02").count(messages.MENU) == 2


def test_two_wrong_keys_go_to_a_human(make_services):
    result = run_call(make_services(V02=["7", "9"]), "V02", DAY)
    assert result["handoff"]["kind"] == "wrong_key"


def test_case_2_no_answer_is_saved_twice_and_slot_stays(make_services, conn):
    before = booking(conn, "V03")
    run_call(make_services(), "V03", DAY)
    assert responses(conn, "V03") == [(None, "no_answer"), (None, "no_answer")]
    assert booking(conn, "V03") == before


def test_case_3_change_of_mind_beats_the_keypress(make_services, conn):
    result = run_call(make_services(), "V04", DAY)
    assert result["slot_date"] > DAY
    assert [s["slot_code"] for s in postgres.free_slots(conn, DAY)] == ["S2"]


def test_change_of_mind_forgets_the_time_agreed_before(make_services, conn):
    """Agrees to 9-11 but gives no landmark, then will not be home. 9-11 must not be booked."""
    services = make_services(V06=["1", "Okay, then keep", "Actually, I will not be home", None, None])
    result = run_call(services, "V06", DAY)
    assert result["outcome"] == "needs_human"


def test_case_4_vague_time_is_never_guessed(make_services, logs):
    result = run_call(make_services(), "V05", DAY)
    assert result["details"]["preferred_slot"] is None
    assert "2-4" in said(logs, "V05")


def test_case_5_full_slot_offers_others_and_keeps_the_old_one(make_services, conn, logs):
    before = booking(conn, "V06")
    run_call(make_services(), "V06", DAY)
    assert "already full" in said(logs, "V06")
    assert booking(conn, "V06") == before


def test_moving_to_a_free_slot_tomorrow(make_services, conn):
    postgres.free_slot(conn, "V04")  # opens Asha S2
    result = run_call(make_services(V06=["3", "Make it 11 to 1"]), "V06", DAY)
    assert result["outcome"] == "rescheduled"
    assert booking(conn, "V06") == ("T1", DAY, "S2")


def test_case_6_danger_is_caught_without_the_model(make_services, logs):
    services = make_services()
    run_call(services, "V07", DAY)
    assert services.model.extract_calls == 0
    assert messages.HI["urgent"] in said(logs, "V07")


def test_danger_seen_only_by_the_model_is_urgent_too(make_services):
    result = run_call(make_services(V07=["1", "It trips every time"]), "V07", DAY)
    assert result["handoff"]["kind"] == "urgent"


def test_case_7_unknown_price_is_admitted(make_services, logs):
    result = run_call(make_services(), "V08", DAY)
    assert messages.EN["not_known"] in said(logs, "V08")
    assert "How much will the repair cost?" in result["handoff"]["reason"]


def test_known_question_is_answered_and_the_call_goes_on(make_services, logs):
    result = run_call(make_services(V08=["1", "How can I pay?", "The AC is leaking"]), "V08", DAY)
    assert result["outcome"] == "confirmed"
    assert "UPI, card or cash." in said(logs, "V08")


def test_case_8_customer_is_never_dialled_again(make_services, conn):
    run_call(make_services(), "V09", DAY)
    run_call(make_services(), "V09", DAY)
    assert len(responses(conn, "V09")) == 1
    assert postgres.get_visit(conn, "V09")["do_not_call"]


def test_opt_out_at_the_menu_and_by_model(make_services, conn):
    run_call(make_services(V01=["Don't call me again."]), "V01", DAY)
    run_call(make_services(V02=["1", "Leave me alone"]), "V02", DAY)
    assert all(postgres.get_visit(conn, v)["do_not_call"] for v in ("V01", "V02"))


def test_cancel_after_confirming(make_services):
    assert run_call(make_services(V01=["1", "Forget it"]), "V01", DAY)["outcome"] == "cancelled"


def test_silence_and_unclear_replies_end_with_a_human(make_services):
    assert run_call(make_services(V01=["1"]), "V01", DAY)["handoff"]["kind"] == "unclear"
    assert run_call(make_services(V02=["1", "Hmm", "Hmm"]), "V02", DAY)["handoff"]["kind"] == "unclear"


def test_endless_questions_end_with_a_human(make_services):
    result = run_call(make_services(V01=["1"] + ["How can I pay?"] * 20), "V01", DAY)
    assert result["handoff"]["kind"] == "unclear"


def test_model_failure_goes_to_a_human(make_services, conn):
    before = booking(conn, "V01")
    result = run_call(make_services(Model(simulate_failure=True)), "V01", DAY)
    assert result["handoff"]["kind"] == "system_error"
    assert booking(conn, "V01") == before


def test_phone_number_is_not_logged(make_services, logs):
    run_call(make_services(), "V01", DAY)
    assert "+91" not in str(logs.calls(DAY))
