"""Settings, read from the environment or a local .env file."""

import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
MODEL_CACHE = ROOT / ".cache" / "models"

load_dotenv(ROOT / ".env")

POSTGRES_URL = os.getenv(
    "POSTGRES_URL", "postgresql://voice:voice@127.0.0.1:5433/voice_agent"
)
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
MONGO_DB = "voice_agent"

# "provider:model", as LangChain's init_chat_model expects it.
LLM_MODEL = os.getenv("LLM_MODEL") or "google_genai:gemini-flash-lite-latest"
LLM_REQUESTS_PER_MINUTE = float(os.getenv("LLM_REQUESTS_PER_MINUTE") or 10)

# Tracing turns on by itself once a LangSmith key is present.
if os.getenv("LANGSMITH_API_KEY"):
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", "voice-agent")

SLOTS = {
    "S1": "09:00-11:00",
    "S2": "11:00-13:00",
    "S3": "14:00-16:00",
    "S4": "16:00-18:00",
}


def tomorrow() -> date:
    return date.today() + timedelta(days=1)
