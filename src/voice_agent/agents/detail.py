"""Detail agent: ask for problem, landmark and slot, and turn the replies into JSON.

The model only reads the reply. The code here decides what to do about it.
"""

from datetime import date, timedelta

from langgraph.runtime import Runtime

from voice_agent import config, messages, rules
from voice_agent.agents.calling import handoff
from voice_agent.db import postgres
from voice_agent.graph.state import CallState, Services
from voice_agent.llm import ModelFailed
from voice_agent.rag.answer import answer_question

MAX_STRIKES = 2  # ask once, clarify once, then a human
MAX_TURNS = 8    # stops a call that never ends


def when(day: date, slot: str) -> str:
    return f"{day:%d %b} {config.SLOTS[slot]}"


def missing_fields(state: CallState) -> list[str]:
    details = state["details"]
    missing = [field for field in ("problem", "landmark") if not details.get(field)]
    if not details.get("preferred_slot"):
        missing.append("slot")
    elif state["not_home"] and not details.get("preferred_date"):
        missing.append("date")  # "tomorrow" cannot be assumed any more
    return missing


def ask_details(state: CallState, runtime: Runtime[Services]) -> dict:
    """Ask only for what is still missing."""
    language, visit = state["language"], state["visit"]
    if state["turns"] == 0:
        slot = config.SLOTS[visit["slot_code"]]
        question = messages.text(language, f"ask_{state['intent']}", slot=slot)
    else:
        parts = [state["lead"]] if state["lead"] else []
        for field in missing_fields(state):
            if field in ("slot", "date") and state["lead"]:
                continue  # the lead already asks for the time
            if field == "slot" and state["details"].get("slot_is_vague"):
                field = "vague"
            parts.append(messages.text(language, f"ask_{field}"))
        question = " ".join(parts)

    channel = runtime.context.open_channel(visit["id"])
    channel.say(question)
    reply = channel.listen()
    return {
        "question": question,
        "reply": reply,
        "lead": None,
        "turns": state["turns"] + 1,
        "transcript": [{"agent": question}, {"customer": reply}],
    }


def understand_reply(state: CallState, runtime: Runtime[Services]) -> dict:
    reply, visit = state["reply"], state["visit"]
    if reply is None:
        return _add_strikes(state, ["reply"])

    # Safety and opt-out come first and do not depend on the model.
    opted_out = rules.wants_no_calls(reply)
    if danger := rules.find_danger(reply):
        return _urgent(state, reply, f'"{danger}"', opted_out)
    if opted_out:
        return _opt_out(state["details"])

    try:
        found = runtime.context.model.extract(
            reply=reply, question=state["question"], intent=state["intent"],
            appliance=visit["appliance"], booked_date=visit["slot_date"],
            booked_slot=visit["slot_code"], tomorrow=state["tomorrow"],
        ).model_dump(mode="json")
    except ModelFailed as error:
        return handoff("system_error", f"The language model failed twice ({str(error)[:120]})")

    details = _merge(state["details"], found)
    if found["is_urgent"]:
        return _urgent(state, found["problem"] or reply, found["urgency_reason"] or "danger", False, details)
    if found["intent"] == "do_not_call":
        return _opt_out(details)
    if found["intent"] == "cancel":
        return {"outcome": "cancelled", "intent": "cancel", "details": details}

    update = {
        "details": details,
        "language": found["language"],
        "pending_question": found["customer_question"],
    }
    changed_mind = found["intent"] == "reschedule" and state["intent"] == "confirm"
    if changed_mind:
        # The keypress no longer counts. Ask for a new time unless one was given.
        update |= {"intent": "reschedule", "not_home": True}
        if not found["preferred_slot"]:
            # Forget a time agreed earlier in the call, or it would be booked again.
            details["preferred_slot"] = None
            details["preferred_date"] = found["preferred_date"]
            update["lead"] = messages.text(found["language"], "not_home")
    elif found["intent"] == "confirm" and state["intent"] == "reschedule":
        update |= {"intent": "confirm", "not_home": False}

    new_state = {**state, **update}
    if found["customer_question"] or changed_mind:
        return update  # the customer was clear, just not about the missing fields
    return update | _add_strikes(new_state, missing_fields(new_state))


def _merge(old: dict, new: dict) -> dict:
    """Keep earlier facts. A new time replaces the old one completely."""
    merged = {**old, **{key: value for key, value in new.items() if value is not None}}
    if new["preferred_slot"] or new["slot_is_vague"]:
        merged["preferred_slot"] = new["preferred_slot"]
        merged["preferred_date"] = new["preferred_date"] or old.get("preferred_date")
    if new["slot_is_vague"]:
        merged["preferred_slot"] = None
    return merged


def _add_strikes(state: CallState, fields: list[str]) -> dict:
    strikes = dict(state["strikes"])
    for field in fields:
        strikes[field] = strikes.get(field, 0) + 1
    failed = [field for field in fields if strikes[field] >= MAX_STRIKES]
    if failed:
        vague = "slot" in failed and state["details"].get("slot_is_vague")
        return {"strikes": strikes} | handoff(
            "vague_time" if vague else "unclear", f"No clear {', '.join(failed)} after {MAX_STRIKES} tries"
        )
    if state["turns"] >= MAX_TURNS:
        return {"strikes": strikes} | handoff("unclear", "The call went on too long")
    return {"strikes": strikes}


def _urgent(state: CallState, problem: str, danger: str, opted_out: bool, details=None) -> dict:
    details = {**(details or state["details"]),
               "problem": problem, "is_urgent": True, "urgency_reason": danger.strip('"')}
    return {"details": details, "opted_out": opted_out} | handoff(
        "urgent", f"Possible danger reported: {danger}"
    )


def _opt_out(details: dict) -> dict:
    return {"opted_out": True, "details": {**details, "intent": "do_not_call"}} | handoff(
        "do_not_call", "Customer asked us not to call again"
    )


def answer_from_faq(state: CallState, runtime: Runtime[Services]) -> dict:
    """RAG step. An unknown answer is admitted and passed to a human."""
    question, language = state["pending_question"], state["language"]
    if state["turns"] >= MAX_TURNS:
        return {"pending_question": None} | handoff("unclear", "The call went on too long")
    try:
        found = answer_question(runtime.context.model, question, language)
    except ModelFailed as error:
        return handoff("system_error", f"The language model failed twice ({str(error)[:120]})")

    text = found["answer"] if found else messages.text(language, "not_known")
    turn = {"agent": text, "source": found["source_id"] if found else None}
    runtime.context.open_channel(state["visit"]["id"]).say(text)
    return {
        "pending_question": None,
        "unanswered": state["unanswered"] + ([] if found else [question]),
        "transcript": [turn],
    }


def check_slot(state: CallState, runtime: Runtime[Services]) -> dict:
    """All details are known. Keep the slot, or move the booking if the new slot is free.

    The move happens during the call, so the customer is never promised a taken slot.
    """
    visit, details, conn = state["visit"], state["details"], runtime.context.conn
    day = date.fromisoformat(details["preferred_date"]) if details.get("preferred_date") else visit["slot_date"]
    slot = details["preferred_slot"]
    outcome = "confirmed"

    if (day, slot) != (visit["slot_date"], visit["slot_code"]):
        technician = _move(conn, visit, day, slot)
        if technician is None:
            return _offer_other_slots(state, conn, day, slot)
        conn.commit()
        visit = {**visit, "technician_id": technician, "slot_date": day, "slot_code": slot}
        outcome = "rescheduled"

    update = {"visit": visit, "details": {**details, "preferred_date": str(day)}, "outcome": outcome}
    if state["unanswered"]:
        questions = "; ".join(state["unanswered"])
        update |= handoff("unanswered_question", f"Question not in our documents: {questions}")
    return update


def _suitable_slots(conn, visit: dict, day: date) -> list[dict]:
    """Free slots of technicians who can repair this appliance, own technician first."""
    slots = [s for s in postgres.free_slots(conn, day) if visit["appliance"] in s["skills"]]
    return sorted(slots, key=lambda s: s["technician_id"] != visit["technician_id"])


def _move(conn, visit: dict, day: date, slot: str) -> str | None:
    for free in _suitable_slots(conn, visit, day):
        if free["slot_code"] == slot and postgres.move_slot(
            conn, visit["id"], free["technician_id"], day, slot, "Customer asked for this time"
        ):
            return free["technician_id"]
    return None


def _offer_other_slots(state: CallState, conn, day: date, slot: str) -> dict:
    strikes = {**state["strikes"], "full": state["strikes"].get("full", 0) + 1}
    wanted = when(day, slot)
    if strikes["full"] >= MAX_STRIKES:
        return {"strikes": strikes} | handoff("slot_full", f"Asked for full slots twice, last {wanted}")

    tomorrow, visit = state["tomorrow"], state["visit"]
    days = [tomorrow + timedelta(days=1)]
    if not state["not_home"] or day == tomorrow:
        days.insert(0, tomorrow)
    options = []
    for option_day in days:
        codes = sorted({s["slot_code"] for s in _suitable_slots(conn, visit, option_day)})
        options += [when(option_day, code) for code in codes]
    key = "slot_full" if options else "slot_full_none"
    lead = messages.text(state["language"], key, wanted=wanted, options=", ".join(options[:3]))
    details = {**state["details"], "preferred_slot": None, "preferred_date": None}
    return {"strikes": strikes, "lead": lead, "details": details}
