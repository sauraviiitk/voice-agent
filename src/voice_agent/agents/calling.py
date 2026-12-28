"""Calling agent: dial, play the menu, react to the key. No model is used here."""

from langgraph.runtime import Runtime

from voice_agent import config, messages, rules
from voice_agent.db import postgres
from voice_agent.graph.state import CallState, Services

MAX_NO_ANSWERS = 2
MAX_WRONG_KEYS = 2
INTENT_BY_KEY = {"1": "confirm", "2": "cancel", "3": "reschedule"}


def handoff(kind: str, reason: str) -> dict:
    return {"outcome": "needs_human", "handoff": {"kind": kind, "reason": reason}}


def call_customer(state: CallState, runtime: Runtime[Services]) -> dict:
    """One attempt. The graph comes back here after no answer or a wrong key."""
    visit = state["visit"]
    if visit["do_not_call"]:
        return handoff("do_not_call", "Customer asked for no calls, so we did not dial")

    services = runtime.context
    channel = services.open_channel(visit["id"])
    attempt = state["attempt"] + 1
    menu = messages.MENU
    if not state["wrong_keys"]:  # after a wrong key we are still on the same call
        greeting = messages.text(
            state["language"], "greeting", name=visit["customer"],
            appliance=visit["appliance"].replace("_", " "), slot=config.SLOTS[visit["slot_code"]],
        )
        menu = f"{greeting} {menu}"
    else:
        menu = f"{messages.text(state['language'], 'wrong_key')} {menu}"

    channel.say(menu)
    reply = channel.listen()
    update, saved_outcome = _react(state, reply)

    key = reply if reply and reply.isdigit() else None
    postgres.save_call_response(services.conn, visit["id"], attempt, key, saved_outcome)
    services.conn.commit()  # an attempt is kept even if a later step fails

    return {
        **update,
        "attempt": attempt,
        "transcript": [{"agent": menu}, {"customer": reply}],
    }


def _react(state: CallState, reply: str | None) -> tuple[dict, str]:
    """State change and the outcome to save for this attempt."""
    if reply is None:
        count = state["no_answers"] + 1
        update = {"no_answers": count}
        if count >= MAX_NO_ANSWERS:
            update |= handoff("no_answer", f"No answer after {count} attempts")
        return update, "no_answer"

    if reply in INTENT_BY_KEY:
        intent = INTENT_BY_KEY[reply]
        return {"intent": intent, "outcome": "cancelled" if intent == "cancel" else None}, intent

    # The customer may speak instead of pressing a key.
    opted_out = rules.wants_no_calls(reply)
    if danger := rules.find_danger(reply):
        update = handoff("urgent", f'Possible danger reported: "{danger}"')
        return update | {"opted_out": opted_out, "details": {"problem": reply}}, "urgent"
    if opted_out:
        return handoff("do_not_call", "Customer asked us not to call again") | {
            "opted_out": True
        }, "do_not_call"

    count = state["wrong_keys"] + 1
    update = {"wrong_keys": count}
    if count >= MAX_WRONG_KEYS:
        update |= handoff("wrong_key", f"No valid key after {count} tries")
    return update, "wrong_key"
