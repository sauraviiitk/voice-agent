from voice_agent.rag.answer import MIN_SIMILARITY, answer_question
from voice_agent.rag.index import load_entries, search
from voice_agent.schemas import FaqAnswer


class Answers:
    """A model that always claims to know, from the given entry."""

    def __init__(self, source_id):
        self.source_id = source_id

    def answer(self, **_):
        return FaqAnswer(answerable=True, answer="Sure.", source_id=self.source_id)


def test_all_entries_are_loaded():
    assert len(load_entries()) == 20


def test_right_entry_is_found_first():
    for question, entry_id in {
        "How can I pay?": "F05", "What is the visit charge?": "P01", "Is there a warranty on the repair?": "F06",
    }.items():
        entry, score = search(question)[0]
        assert entry.metadata["id"] == entry_id and score >= MIN_SIMILARITY


def test_unrelated_question_never_reaches_the_model():
    assert answer_question(None, "Who won the cricket match?", "en") is None


def test_answer_from_an_entry_that_was_not_retrieved_is_refused():
    assert answer_question(Answers("F05"), "How can I pay?", "en")["source_id"] == "F05"
    assert answer_question(Answers("X99"), "How can I pay?", "en") is None
