"""Optional: speak to the agent through the microphone. Needs pip install -e ".[voice]"."""

import pyttsx3
import sounddevice
from faster_whisper import WhisperModel

from voice_agent.channels import console

SAMPLE_RATE = 16_000
SECONDS = 8


class VoiceChannel:
    """The agent speaks. You press Enter and talk, or type a key such as 1."""

    def __init__(self) -> None:
        self.whisper = WhisperModel("small", device="cpu", compute_type="int8")

    def say(self, text: str) -> None:
        console.print(f"[cyan]Agent:[/]    {text}")
        speaker = pyttsx3.init()
        speaker.say(text)
        speaker.runAndWait()

    def listen(self) -> str | None:
        typed = console.input("[yellow]Key, or Enter to speak:[/] ").strip()
        if typed:
            return typed
        console.print(f"[dim]Listening for {SECONDS} seconds...[/]")
        audio = sounddevice.rec(SECONDS * SAMPLE_RATE, SAMPLE_RATE, channels=1, dtype="float32")
        sounddevice.wait()
        reply = transcribe(self.whisper, audio[:, 0])
        console.print(f"[yellow]Customer:[/] {reply or '(silence)'}")
        return reply


def transcribe(whisper: WhisperModel, audio) -> str | None:
    """Speech to text. Hindi and English are detected automatically."""
    segments, _ = whisper.transcribe(audio, vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments).strip() or None
