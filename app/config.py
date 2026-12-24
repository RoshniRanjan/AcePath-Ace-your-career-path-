"""All settings in one place. Values come from the .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

# Any OpenAI-compatible service works: Groq, Gemini, OpenAI, or Ollama on your laptop.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")

# auto = real embedding model if it can be loaded, else simple hashing. hash = always simple.
EMBEDDINGS = os.getenv("EMBEDDINGS", "auto")
DB_PATH = os.getenv("DB_PATH", str(ROOT / "reports.db"))
MAX_FILE_MB = 5
