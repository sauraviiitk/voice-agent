"""Stands in for the language model: fixed answers for the replies used in the tests.

This tests our own logic. How well a real model reads the replies is shown by a real run,
saved in docs/test-results.md.
"""

from datetime import timedelta

from voice_agent.schemas import FaqAnswer, ReplyDetails

BLANK = {name: None for name in ReplyDetails.model_fields} | {
    "intent": "confirm", "language": "en", "slot_is_vague": False, "is_urgent": False,
}

# Start of the reply -> what the model reads in it. DAY_AFTER is replaced by a date.
READINGS = {
    "एसी ठंडा": dict(language="hi", problem="not cooling", landmark="Shiv Mandir", preferred_slot="S1"),
    "The washing machine is not": dict(problem="not draining", landmark="City Mall", preferred_slot="S2"),
    "Actually, I will not": dict(intent="reschedule"),
    "Please come the day after": dict(intent="reschedule", problem="not cooling", landmark="State Bank",
                                      preferred_slot="S1", preferred_date="DAY_AFTER"),
    "Come sometime after": dict(intent="unclear", slot_is_vague=True),
    "Pata nahi": dict(language="hinglish", problem="not heating", landmark="Ganesh Chowk", slot_is_vague=True),
    "Can you come tomorrow": dict(intent="reschedule", problem="loud noise", landmark="Green Park gate 2",
                                  preferred_slot="S3"),
    "Okay, then keep": dict(preferred_slot="S1"),
    "How much will": dict(intent="question", customer_question="How much will the repair cost?"),
    "How can I pay": dict(intent="question", customer_question="How can I pay?"),
    "The AC is leaking": dict(problem="leaking water", landmark="post office", preferred_slot="S3"),
    "It trips": dict(problem="trips the breaker", is_urgent=True, urgency_reason="electrical fault"),
    "Forget it": dict(intent="cancel"),
    "Leave me alone": dict(intent="do_not_call"),
    "Make it 11 to 1": dict(intent="reschedule", problem="loud noise", landmark="park", preferred_slot="S2"),
    "Hmm": dict(intent="unclear"),
}


class FakeModel:
    name = "fake model"

    def __init__(self) -> None:
        self.extract_calls = 0

    def extract(self, *, reply, tomorrow, intent, **_) -> ReplyDetails:
        self.extract_calls += 1
        reading = next(value for start, value in READINGS.items() if reply.startswith(start))
        values = {**BLANK, "intent": intent, **reading}
        if values["preferred_date"] == "DAY_AFTER":
            values["preferred_date"] = tomorrow + timedelta(days=1)
        return ReplyDetails(**values)

    def answer(self, *, question, entries, language) -> FaqAnswer:
        if question == "How can I pay?":
            return FaqAnswer(answerable=True, answer="UPI, card or cash.", source_id="F05")
        return FaqAnswer(answerable=False, answer=None, source_id=None)
