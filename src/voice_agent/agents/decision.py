"""Decision agent: build tomorrow's schedule from the call results.

Plain rules, no model, so the same calls always give the same schedule. Each reason is written
by the rule that fired.
"""

from datetime import date

from voice_agent import config
from voice_agent.agents.detail import when
from voice_agent.db import postgres
from voice_agent.db.mongo import LogStore

# Lower is reviewed first.
REVIEW_ORDER = {"urgent": 0, "system_error": 1}


def decide_visit(conn, logs: LogStore, day: date, result: dict) -> dict:
    """Turn one call result into a schedule change."""
    visit_id, outcome = result["visit_id"], result["outcome"]
    if outcome == "needs_human":
        kind = result["handoff"]["kind"]
        reason = f"{result['handoff']['reason']}; slot held until a human decides"
        postgres.set_schedule_status(conn, visit_id, "held", reason)
        decision = ("human_handoff", kind)
    elif outcome == "cancelled":
        postgres.free_slot(conn, visit_id)
        reason = f"Customer cancelled, {when(result['slot_date'], result['slot_code'])} is free again"
        decision = ("slot_freed", "cancelled")
    elif outcome == "rescheduled":
        reason = f"Customer asked for {when(result['slot_date'], result['slot_code'])} and it was free"
        postgres.set_schedule_status(conn, visit_id, "confirmed", reason)
        decision = ("moved", "rescheduled")
    else:
        reason = "Customer confirmed and gave all details"
        postgres.set_schedule_status(conn, visit_id, "confirmed", reason)
        decision = ("kept", "confirmed")
    conn.commit()
    return logs.save_decision(day, visit_id, *decision, reason)


def fill_freed_slots(conn, logs: LogStore, day: date) -> list[dict]:
    """Give each open slot to the best waiting customer.

    Best = the technician can repair the appliance and the customer accepts the time. Then lower
    priority number first, then the longest wait.
    """
    decisions = []
    for slot in postgres.free_slots(conn, day):
        time, name = config.SLOTS[slot["slot_code"]], slot["technician"]
        entry = postgres.next_waiting_customer(conn, slot["skills"], slot["slot_code"])
        if entry is None:
            continue
        appliance = entry["appliance"].replace("_", " ")
        waited = (day - entry["waiting_since"]).days
        reason = (
            f"Filled from waiting list: {name} repairs {appliance}, customer accepts {time}, "
            f"priority {entry['priority']}, waiting {waited} days"
        )
        if postgres.assign_waiting_customer(conn, entry, slot, reason):
            decisions.append(logs.save_decision(day, entry["id"], "slot_filled", "waiting_list", reason))
        conn.commit()
    return decisions


def explain_leftovers(conn, logs: LogStore, day: date) -> list[dict]:
    """A reason for every slot left open and every customer left waiting."""
    decisions = []
    for slot in postgres.free_slots(conn, day):
        reason = "Left open: no waiting customer matches this skill and time"
        subject = f"{slot['technician']} {slot['slot_code']}"
        decisions.append(logs.save_decision(day, subject, "slot_open", "no_match", reason))
    for entry in postgres.waiting_customers(conn):
        reason = "Still waiting: no freed slot is left that fits this appliance and time"
        decisions.append(logs.save_decision(day, entry["id"], "still_waiting", "no_match", reason))
    return decisions


def review_queue(results: list[dict]) -> list[dict]:
    """Cases for a human, dangerous ones first."""
    cases = [r for r in results if r["outcome"] == "needs_human"]
    return sorted(cases, key=lambda case: REVIEW_ORDER.get(case["handoff"]["kind"], 9))


def apply_review(conn, logs: LogStore, day: date, case: dict, action: str) -> dict:
    """Carry out what the human chose: confirm, cancel or hold."""
    visit_id, kind = case["visit_id"], case["handoff"]["kind"]
    if action == "confirm":
        reason = f"Human confirmed the visit after review ({kind})"
        postgres.set_schedule_status(conn, visit_id, "confirmed", reason)
        postgres.set_visit_status(conn, visit_id, "confirmed")
    elif action == "cancel":
        reason = f"Human cancelled the visit after review ({kind})"
        postgres.free_slot(conn, visit_id)
        postgres.set_visit_status(conn, visit_id, "cancelled")
    else:
        reason = f"Human kept the slot on hold ({kind})"
        postgres.set_schedule_status(conn, visit_id, "held", reason)
    conn.commit()
    return logs.save_decision(day, visit_id, f"human_{action}", kind, reason)
