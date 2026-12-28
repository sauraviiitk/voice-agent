"""One phone call as a graph: calling agent, detail agent, FAQ and saving."""

from datetime import date

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from voice_agent import messages
from voice_agent.agents import calling, detail
from voice_agent.db import postgres
from voice_agent.graph.state import CallState, Services


def after_menu(state: CallState) -> str:
    if state.get("outcome"):
        return "close_call"
    return "ask_details" if state.get("intent") else "call_customer"


def after_reply(state: CallState) -> str:
    if state.get("outcome"):
        return "close_call"
    if state.get("pending_question"):
        return "answer_from_faq"
    if state.get("reply") is None or detail.missing_fields(state) or state.get("lead"):
        return "ask_details"
    return "check_slot"


def after_slot_check(state: CallState) -> str:
    return "close_call" if state.get("outcome") else "ask_details"


def close_call(state: CallState, runtime: Runtime[Services]) -> dict:
    """Say goodbye and save. PostgreSQL first, then the MongoDB log."""
    services, visit = runtime.context, state["visit"]
    kind = state["handoff"]["kind"] if state.get("handoff") else None
    transcript = state["transcript"]
    goodbye = _goodbye(state, kind)
    if goodbye:
        services.open_channel(visit["id"]).say(goodbye)
        transcript = transcript + [{"agent": goodbye}]

    details = state["details"]
    postgres.save_call_result(
        services.conn, visit["id"], state["outcome"], details.get("problem"), details.get("landmark")
    )
    if state["opted_out"]:
        postgres.set_do_not_call(services.conn, visit["customer_id"])
    services.conn.commit()

    services.logs.save_call(state["tomorrow"], {
        "visit_id": visit["id"],
        "transcript": transcript,
        "extracted": details,
        "outcome": state["outcome"],
        "handoff": state.get("handoff"),
        "unanswered_questions": state["unanswered"],
        "model": services.model.name,
    })
    return {"transcript": [{"agent": goodbye}] if goodbye else []}


def _goodbye(state: CallState, kind: str | None) -> str | None:
    language, visit = state["language"], state["visit"]
    if kind == "no_answer" or visit["do_not_call"]:
        return None  # nobody is on the line
    if kind == "urgent":
        text = messages.text(language, "urgent")
        return f"{text} {messages.text(language, 'do_not_call')}" if state["opted_out"] else text
    if kind == "do_not_call":
        return messages.text(language, "do_not_call")
    if kind == "wrong_key":
        return messages.text(language, "wrong_key_final")
    if kind:
        return messages.text(language, "handoff")
    return messages.text(
        language, state["outcome"], when=detail.when(visit["slot_date"], visit["slot_code"])
    )


def build_call_graph():
    graph = StateGraph(CallState, context_schema=Services)
    graph.add_node("call_customer", calling.call_customer)
    graph.add_node("ask_details", detail.ask_details)
    graph.add_node("understand_reply", detail.understand_reply)
    graph.add_node("answer_from_faq", detail.answer_from_faq)
    graph.add_node("check_slot", detail.check_slot)
    graph.add_node("close_call", close_call)

    graph.add_edge(START, "call_customer")
    graph.add_conditional_edges("call_customer", after_menu, ["call_customer", "ask_details", "close_call"])
    graph.add_edge("ask_details", "understand_reply")
    next_steps = ["close_call", "answer_from_faq", "ask_details", "check_slot"]
    graph.add_conditional_edges("understand_reply", after_reply, next_steps)
    graph.add_conditional_edges("answer_from_faq", after_reply, next_steps)
    graph.add_conditional_edges("check_slot", after_slot_check, ["close_call", "ask_details"])
    graph.add_edge("close_call", END)
    # The day graph keeps the checkpoints. A call itself is never paused.
    return graph.compile(checkpointer=False, name="call")


CALL_GRAPH = build_call_graph()


def run_call(services: Services, visit_id: str, tomorrow: date, tags: list[str] = ()) -> dict:
    """Call one customer. Returns the short result the decision agent needs."""
    visit = postgres.get_visit(services.conn, visit_id)
    if visit is None:
        raise ValueError(f"{visit_id} is not on the schedule")
    start: CallState = {
        "visit": visit, "tomorrow": tomorrow, "language": visit["language"],
        "attempt": 0, "no_answers": 0, "wrong_keys": 0, "turns": 0,
        "details": {}, "strikes": {}, "unanswered": [], "transcript": [],
        "not_home": False, "opted_out": False, "lead": None,
    }
    end = CALL_GRAPH.invoke(
        start,
        {"run_name": f"call {visit_id}", "tags": [visit_id, *tags], "recursion_limit": 60},
        context=services,
    )
    return {
        "visit_id": visit_id,
        "customer": visit["customer"],
        "outcome": end["outcome"],
        "handoff": end.get("handoff"),
        "slot_date": end["visit"]["slot_date"],
        "slot_code": end["visit"]["slot_code"],
        "details": end["details"],
    }
