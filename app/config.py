"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_URL: str = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{_PROJECT_ROOT / 'koken.db'}",
)
SEED_FILE: Path = Path(
    os.environ.get("SEED_FILE", str(_PROJECT_ROOT / "data" / "words.json"))
)
ADMIN_API_KEY: str | None = os.environ.get("ADMIN_API_KEY") or None
