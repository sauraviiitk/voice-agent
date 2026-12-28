"""Write docs/test-results.md from what was really saved in MongoDB."""

from datetime import date
from pathlib import Path

from voice_agent import config
from voice_agent.channels import load_scripts
from voice_agent.db.mongo import LogStore

OUTPUT = config.ROOT / "docs" / "test-results.md"


def write_report(logs: LogStore, day: date, path: Path = OUTPUT) -> tuple[int, int]:
    """Returns (cases that behaved as expected, cases)."""
    calls = {call["visit_id"]: call for call in logs.calls(day)}
    scripts = {visit_id: s for visit_id, s in load_scripts().items() if visit_id in calls}
    cases = sorted(scripts.items(), key=lambda item: item[1]["case"] or 99)
    models = sorted({call["model"] for call in calls.values()})

    summary = ["| Case | Customer behaviour | Visit | Outcome | Why | As expected |", "|---|---|---|---|---|---|"]
    details, passed = [], 0
    for visit_id, script in cases:
        call = calls[visit_id]
        handoff = call["handoff"] or {}
        ok = script["expect"] == {"outcome": call["outcome"], "handoff": handoff.get("kind")}
        passed += ok
        case = script["case"] or "extra"
        why = handoff.get("reason", "-").replace("|", "/")
        summary.append(
            f"| {case} | {script['title']} | {visit_id} | {call['outcome']} | {why} | {'Yes' if ok else 'NO'} |"
        )
        details += ["", f"### Case {case}: {script['title']} ({visit_id})", ""]
        for turn in call["transcript"]:
            speaker, said = ("Agent", turn["agent"]) if "agent" in turn else ("Customer", turn["customer"])
            details.append(f"- **{speaker}:** {said or '(no answer)'}")

    text = [
        "# Results for the 8 test cases", "",
        f"Written by `voice-agent report` from the calls saved in MongoDB for {day}.",
        f"Model used: {', '.join(models)}. {passed} of {len(cases)} calls ended as expected.", "",
        *summary, "", "## Transcripts", *details, "",
    ]
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(text), encoding="utf-8")
    return passed, len(cases)
