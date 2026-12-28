"""What each graph remembers, and the outside services the nodes may use."""

from dataclasses import dataclass
from datetime import date
from operator import add
from typing import Annotated, Any, Callable, TypedDict

import psycopg

from voice_agent.channels import Channel
from voice_agent.db.mongo import LogStore


@dataclass
class Services:
    """Passed to the graphs as context. It is not saved in checkpoints."""

    conn: psycopg.Connection
    logs: LogStore
    model: Any  # llm.Model, or the fake one in tests
    open_channel: Callable[[str], Channel]  # visit ID -> channel to that customer


class CallState(TypedDict, total=False):
    """One phone call."""

    visit: dict                 # visit, customer and booked slot, without the phone number
    tomorrow: date
    attempt: int                # calls and re-asked menus so far
    no_answers: int
    wrong_keys: int
    intent: str                 # confirm or reschedule; the latest statement wins
    language: str
    question: str               # what the agent asked last
    reply: str | None           # what the customer said last
    lead: str | None            # text to say before the next question
    details: dict               # merged ReplyDetails, the extracted JSON
    not_home: bool              # customer will not be home at the booked time
    strikes: dict[str, int]     # failed tries for each field
    turns: int
    pending_question: str | None
    unanswered: list[str]       # questions the FAQ could not answer
    transcript: Annotated[list[dict], add]
    opted_out: bool
    outcome: str | None         # confirmed, rescheduled, cancelled or needs_human
    handoff: dict | None        # {"kind", "reason"} when outcome is needs_human


class DayState(TypedDict, total=False):
    """The whole day: every call, then the schedule."""

    day: date
    to_call: list[str]
    results: Annotated[list[dict], add]
    human_queue: list[dict]
    decisions: Annotated[list[dict], add]
