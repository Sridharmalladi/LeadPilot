"""Load explicitly located environment files without storing session keys."""
import os
from pathlib import Path
import sys
from dotenv import load_dotenv
from storage import application_dir

DEFAULT_MODEL = "openai/gpt-4.1-mini"


def load_settings():
    folder = application_dir() if getattr(sys, "frozen", False) else Path(__file__).parent
    load_dotenv(folder / ".env", override=False)
    return os.environ.get("OPENROUTER_API_KEY", ""), os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL)
