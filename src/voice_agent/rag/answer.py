"""Answer a customer question from the FAQ, or say that we do not know."""

from langsmith import traceable

from voice_agent.rag.index import search

# Below this the entries are about something else, so the model is not even asked.
# Measured on sample questions: unrelated ones score under 0.1, real ones 0.28 and up.
MIN_SIMILARITY = 0.25


@traceable(run_type="chain", name="faq_answer")
def answer_question(model, question: str, language: str) -> dict | None:
    """Returns {"answer", "source_id"}, or None when the documents do not answer it."""
    found = [(entry, score) for entry, score in search(question) if score >= MIN_SIMILARITY]
    if not found:
        return None
    entries = "\n".join(f"[{entry.metadata['id']}] {entry.page_content}" for entry, _ in found)
    result = model.answer(question=question, entries=entries, language=language)
    allowed = {entry.metadata["id"] for entry, _ in found}
    if not result.answerable or not result.answer or result.source_id not in allowed:
        return None
    return {"answer": result.answer, "source_id": result.source_id}
