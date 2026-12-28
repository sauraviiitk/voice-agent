"""MongoDB access: call transcripts with their extracted JSON, and agent decision logs.

PostgreSQL is always written first. If MongoDB is down we lose log entries, never bookings,
so errors here are printed as a warning and the run goes on.
"""

import logging
from datetime import UTC, date, datetime

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from voice_agent import config

log = logging.getLogger(__name__)


class LogStore:
    def __init__(self, url: str | None = None, db_name: str = config.MONGO_DB) -> None:
        self.client = MongoClient(url or config.MONGO_URL, serverSelectionTimeoutMS=3000)
        self.db = self.client[db_name]
        self.available = True

    def _save(self, collection: str, key: str, document: dict) -> None:
        """Replace by key, so running the same step again does not create a duplicate."""
        if not self.available:
            return
        document = {**document, "saved_at": datetime.now(UTC)}
        try:
            self.db[collection].replace_one({"_id": key}, document, upsert=True)
        except PyMongoError as error:
            self.available = False  # do not wait for the timeout on every later write
            log.warning("MongoDB is not available, logs are not being saved: %s", error)

    def save_call(self, day: date, call: dict) -> None:
        self._save("calls", f"{day}:{call['visit_id']}", {"run_date": str(day), **call})

    def save_decision(self, day: date, subject: str, decision: str, rule: str, reason: str) -> dict:
        """`subject` is a visit ID, a waiting list ID or an open slot."""
        entry = {"visit_id": subject, "decision": decision, "rule": rule, "reason": reason}
        self._save("decision_logs", f"{day}:{subject}:{decision}", {"run_date": str(day), **entry})
        return entry

    def calls(self, day: date) -> list[dict]:
        return list(self.db.calls.find({"run_date": str(day)}).sort("visit_id", 1))

    def human_cases(self, day: date) -> list[dict]:
        """The demo query: cases sent to a human."""
        return list(
            self.db.decision_logs.find({"decision": "human_handoff", "run_date": str(day)})
            .sort("visit_id", 1)
        )

    def clear(self) -> None:
        self.db.calls.drop()
        self.db.decision_logs.drop()
