"""Command line interface."""

import json
import os
import sys
from contextlib import contextmanager
from datetime import timedelta

import psycopg
import typer
from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from langsmith import trace
from rich.markup import escape
from rich.table import Table

from voice_agent import config
from voice_agent.channels import ScriptedChannel, TypedChannel, console, load_scripts
from voice_agent.db import postgres
from voice_agent.db.mongo import LogStore
from voice_agent.db.seed import seed as seed_database
from voice_agent.graph.call_graph import run_call
from voice_agent.graph.day_graph import build_day_graph
from voice_agent.graph.state import Services
from voice_agent.llm import Model
from voice_agent.report import write_report

app = typer.Typer(no_args_is_help=True, help="Repair visit confirmation agent.",
                  pretty_exceptions_show_locals=False)

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")  # Hindi text on Windows


def stop(message: str) -> None:
    console.print(f"[red]{escape(message)}[/]")
    raise typer.Exit(1)


@contextmanager
def database():
    """A connection, with a short message instead of a traceback for the usual setup mistakes."""
    try:
        with postgres.connect() as conn:
            yield conn
    except psycopg.OperationalError:
        stop("PostgreSQL is not reachable. Run: docker compose up -d --wait")
    except psycopg.errors.UndefinedTable:
        stop("The tables do not exist yet. Run: voice-agent seed")


def load_model(simulate_failure: bool = False) -> Model:
    provider = config.LLM_MODEL.split(":")[0]
    key = {"google_genai": "GOOGLE_API_KEY", "groq": "GROQ_API_KEY"}.get(provider)
    if key and not simulate_failure and not os.getenv(key):
        stop(f"{key} is missing. Add it to the .env file.")
    return Model(simulate_failure)


def scripted_channels():
    """One channel per visit, kept for the whole call."""
    scripts, opened = load_scripts(), {}

    def open_channel(visit_id: str):
        if visit_id not in opened:
            script = scripts[visit_id]
            case = f"test case {script['case']}: " if script["case"] else ""
            console.rule(f"{visit_id} - {case}{script['title']}")
            opened[visit_id] = ScriptedChannel(script["inputs"])
        return opened[visit_id]

    return open_channel


def day_config(day) -> dict:
    return {"configurable": {"thread_id": f"day-{day}"}, "run_name": f"day {day}",
            "recursion_limit": 200}


@app.command()
def seed() -> None:
    """Reset both databases to the starting mock data."""
    day = config.tomorrow()
    with database() as conn:
        seed_database(conn)
    with PostgresSaver.from_conn_string(config.POSTGRES_URL) as saver:
        saver.setup()
        saver.delete_thread(f"day-{day}")
    LogStore().clear()
    console.print("Loaded 10 visits, 3 technicians and 4 waiting customers.")


@app.command()
def call(
    visit_id: str,
    scripted: bool = typer.Option(False, help="Use the customer from data/scripts.json"),
    voice: bool = typer.Option(False, help="Use the microphone"),
    simulate_llm_failure: bool = typer.Option(False, help="Make every model call fail"),
) -> None:
    """Call one customer. You type the replies unless --scripted is given."""
    visit_id = visit_id.upper()
    model = load_model(simulate_llm_failure)
    if scripted:
        if visit_id not in load_scripts():
            stop(f"There is no script for {visit_id}")
        open_channel = scripted_channels()
    else:
        if voice:
            from voice_agent.voice import VoiceChannel  # optional packages
            channel = VoiceChannel()
        else:
            channel = TypedChannel()
        open_channel = lambda _: channel  # noqa: E731

    with database() as conn:
        services = Services(conn, LogStore(), model, open_channel)
        if postgres.get_visit(conn, visit_id) is None:
            stop(f"{visit_id} is not on the schedule")
        with trace(f"voice-agent call {visit_id}", inputs={"visit_id": visit_id}) as run:
            result = run_call(services, visit_id, config.tomorrow(), ["single-call"])
            failed = (result["handoff"] or {}).get("kind") == "system_error"
            # The customer is safely with a human, but the trace must show that the agent failed.
            run.end(outputs=result, error=result["handoff"]["reason"] if failed else None)
    wait_for_all_tracers()
    console.print_json(json.dumps(result, default=str, ensure_ascii=False))


@app.command()
def run_day() -> None:
    """Call all of tomorrow's customers and build the schedule."""
    day, model = config.tomorrow(), load_model()
    with database() as conn, PostgresSaver.from_conn_string(config.POSTGRES_URL) as saver:
        graph, run_config = build_day_graph(saver), day_config(day)
        services = Services(conn, LogStore(), model, scripted_channels())
        saved = graph.get_state(run_config)
        if saved.interrupts:
            stop("The calls are done. Cases wait for a human. Run: voice-agent review")
        if saved.values and not saved.next:
            stop("This day is already finished. Run: voice-agent seed, to start again")
        # A run that crashed halfway continues with the next customer.
        start = None if saved.next else {"day": day, "to_call": postgres.visits_to_call(conn, day)}
        if start and not start["to_call"]:
            stop(f"Nothing is scheduled for {day}. Run: voice-agent seed")
        result = graph.invoke(start, run_config, context=services)
    wait_for_all_tracers()
    print_decisions(result["decisions"])
    if result.get("human_queue"):
        console.print(f"{len(result['human_queue'])} cases wait for a human. Run: voice-agent review")


@app.command()
def review() -> None:
    """Decide the cases that were sent to a human. Stop any time and come back later."""
    day = config.tomorrow()
    with database() as conn, PostgresSaver.from_conn_string(config.POSTGRES_URL) as saver:
        graph, run_config = build_day_graph(saver), day_config(day)
        services = Services(conn, LogStore(), None, None)  # no calls are made from here on
        waiting = graph.get_state(run_config).interrupts
        if not waiting:
            stop("No case is waiting for a human.")
        while waiting:
            case = waiting[0].value
            console.rule(f"{case['visit_id']} - {case['customer']} - {case['handoff']['kind']}")
            console.print(escape(case["handoff"]["reason"]))
            if case["handoff"]["kind"] == "do_not_call":
                console.print("[red]Do not phone this customer.[/]")
            action = ""
            while action not in ("confirm", "cancel", "hold"):
                action = typer.prompt("confirm / cancel / hold", default="hold").strip().lower()
            result = graph.invoke(Command(resume=action), run_config, context=services)
            waiting = graph.get_state(run_config).interrupts
    wait_for_all_tracers()
    print_decisions(result["decisions"])
    show_schedule()


@app.command()
def show_schedule() -> None:
    """Show the schedule by technician, for tomorrow and the day after."""
    day = config.tomorrow()
    with database() as conn:
        days = {d: postgres.schedule_by_technician(conn, d) for d in (day, day + timedelta(days=1))}
    if not any(days.values()):
        stop(f"Nothing is scheduled for {day}. Run: voice-agent seed")
    for shown_day, rows in days.items():
        if not rows:
            continue
        table = Table(title=f"Schedule for {shown_day}")
        for heading in ("Technician", "Time", "Visit", "Customer", "Appliance", "Status", "Reason"):
            table.add_column(heading)
        for row in rows:
            table.add_row(
                row["technician"], config.SLOTS[row["slot_code"]], row["visit_id"],
                row["customer"], row["appliance"], row["status"], escape(row["reason"]),
            )
        console.print(table)


@app.command()
def show_logs() -> None:
    """Show one saved MongoDB document and the cases sent to a human."""
    day, logs = config.tomorrow(), LogStore()
    calls = logs.calls(day)
    if not calls:
        stop("No calls are saved yet. Run: voice-agent run-day")
    console.rule("One document from the calls collection")
    console.print_json(json.dumps(calls[0], default=str, ensure_ascii=False))
    console.rule(f'db.decision_logs.find({{decision: "human_handoff", run_date: "{day}"}})')
    for case in logs.human_cases(day):
        console.print(f"{case['visit_id']}  {case['rule']:<20} {escape(case['reason'])}")


@app.command()
def report() -> None:
    """Write docs/test-results.md from the saved calls."""
    passed, total = write_report(LogStore(), config.tomorrow())
    if not total:
        stop("No calls are saved yet. Run: voice-agent run-day")
    console.print(f"{passed} of {total} calls ended as expected. See docs/test-results.md")


def print_decisions(decisions: list[dict]) -> None:
    table = Table(title="Decisions")
    for heading in ("Case", "Decision", "Reason"):
        table.add_column(heading)
    for entry in decisions:
        table.add_row(entry["visit_id"], entry["decision"], escape(entry["reason"]))
    console.print(table)


if __name__ == "__main__":
    app()
