"""How we talk to a customer. The agents only use say() and listen()."""

import json
from typing import Protocol

from rich.console import Console

from voice_agent import config

console = Console()


class Channel(Protocol):
    def say(self, text: str) -> None: ...

    def listen(self) -> str | None:
        """A key or a sentence. None means no answer or silence."""


class ScriptedChannel:
    """Plays a customer from data/scripts.json."""

    def __init__(self, inputs: list[str | None], show: bool = True) -> None:
        self.inputs = list(inputs)
        self.show = show

    def say(self, text: str) -> None:
        if self.show:
            console.print(f"[cyan]Agent:[/]    {text}")

    def listen(self) -> str | None:
        reply = self.inputs.pop(0) if self.inputs else None
        if self.show:
            console.print(f"[yellow]Customer:[/] {reply or '(no answer)'}")
        return reply


class TypedChannel:
    """You play the customer. An empty line means no answer."""

    def say(self, text: str) -> None:
        console.print(f"[cyan]Agent:[/]    {text}")

    def listen(self) -> str | None:
        return console.input("[yellow]Customer:[/] ").strip() or None


def load_scripts() -> dict[str, dict]:
    return json.loads((config.DATA_DIR / "scripts.json").read_text(encoding="utf-8"))
