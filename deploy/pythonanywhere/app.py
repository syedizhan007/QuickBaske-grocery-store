"""PythonAnywhere ASGI entry point with a stable data directory."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
load_dotenv(ROOT / ".env")

from copilot.api import create_app  # noqa: E402

app = create_app()
