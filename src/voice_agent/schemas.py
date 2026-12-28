"""The JSON format shared by the detail agent, the tests and the fine-tuning samples."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["confirm", "cancel", "reschedule", "question", "do_not_call", "unclear"]
SlotCode = Literal["S1", "S2", "S3", "S4"]


class ReplyDetails(BaseModel):
    """What one customer reply says. Anything not said stays null."""

    model_config = ConfigDict(extra="forbid")

    intent: Intent = Field(description="What the customer wants after this reply")
    language: Literal["hi", "en", "hinglish"] = Field(
        description="hi = Devanagari Hindi, hinglish = Hindi in Latin letters, en = English"
    )
    appliance: str | None = Field(description="Appliance named by the customer, in English")
    problem: str | None = Field(description="The fault, as a short English phrase")
    landmark: str | None = Field(description="Place near the address, in English letters")
    preferred_date: date | None = Field(description="Date asked for, only if the customer gave one")
    preferred_slot: SlotCode | None = Field(description="Only if the reply points to exactly one slot")
    slot_is_vague: bool = Field(description="A time was mentioned but it fits several slots or is unsure")
    is_urgent: bool = Field(description="Any danger: burning smell, smoke, sparks, shock, fire, gas")
    urgency_reason: str | None = Field(description="The danger, as a short English phrase")
    customer_question: str | None = Field(
        description="A question the customer asked about the service, in short English"
    )


class FaqAnswer(BaseModel):
    """The model's answer to a question, using only the retrieved entries."""

    answerable: bool = Field(description="True only if the entries directly answer the question")
    answer: str | None = Field(description="One or two short sentences in the customer's language")
    source_id: str | None = Field(description="ID of the entry used, for example F05")
