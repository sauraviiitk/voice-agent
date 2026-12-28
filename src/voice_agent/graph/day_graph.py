"""The whole day as a graph: call everyone, decide, let a human review, finish the schedule."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from voice_agent.agents import decision
from voice_agent.graph.call_graph import run_call
from voice_agent.graph.state import DayState, Services


def call_next(state: DayState, runtime: Runtime[Services]) -> dict:
    visit_id, *rest = state["to_call"]
    return {"results": [run_call(runtime.context, visit_id, state["day"])], "to_call": rest}


def decide(state: DayState, runtime: Runtime[Services]) -> dict:
    services, day = runtime.context, state["day"]
    decisions = [decision.decide_visit(services.conn, services.logs, day, r) for r in state["results"]]
    decisions += decision.fill_freed_slots(services.conn, services.logs, day)
    return {"decisions": decisions, "human_queue": decision.review_queue(state["results"])}


def human_review(state: DayState, runtime: Runtime[Services]) -> dict:
    """Pause for one case. On resume this function restarts, so nothing is written before
    interrupt() returns."""
    case, *rest = state["human_queue"]
    action = interrupt(case)
    services = runtime.context
    entry = decision.apply_review(services.conn, services.logs, state["day"], case, action)
    return {"human_queue": rest, "decisions": [entry]}


def finish(state: DayState, runtime: Runtime[Services]) -> dict:
    """The human may have cancelled visits, so try the waiting list once more."""
    services, day = runtime.context, state["day"]
    return {
        "decisions": decision.fill_freed_slots(services.conn, services.logs, day)
        + decision.explain_leftovers(services.conn, services.logs, day)
    }


def build_day_graph(checkpointer):
    graph = StateGraph(DayState, context_schema=Services)
    graph.add_node("call_next", call_next)
    graph.add_node("decide", decide)
    graph.add_node("human_review", human_review)
    graph.add_node("finish", finish)

    graph.add_edge(START, "call_next")
    graph.add_conditional_edges(
        "call_next", lambda s: "call_next" if s["to_call"] else "decide", ["call_next", "decide"]
    )
    for node in ("decide", "human_review"):
        graph.add_conditional_edges(
            node, lambda s: "human_review" if s["human_queue"] else "finish", ["human_review", "finish"]
        )
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer, name="day")
