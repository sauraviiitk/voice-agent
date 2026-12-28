import json

from voice_agent import config
from voice_agent.llm import EXTRACT_PROMPT
from voice_agent.schemas import ReplyDetails


def test_finetune_samples_match_the_schema_and_the_live_prompt():
    lines = (config.DATA_DIR / "finetune.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 10
    system = EXTRACT_PROMPT.messages[0].prompt.template
    languages = set()
    for line in lines:
        first, user, answer = json.loads(line)["messages"]
        assert [first["role"], user["role"], answer["role"]] == ["system", "user", "assistant"]
        assert first["content"] == system
        languages.add(ReplyDetails.model_validate_json(answer["content"]).language)
    assert languages == {"hi", "en", "hinglish"}
