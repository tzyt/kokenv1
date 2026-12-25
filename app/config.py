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

# Optional VAPID credentials for Web Push; if omitted, keys are auto-generated and persisted in DB.
VAPID_PUBLIC_KEY: str | None = os.environ.get("VAPID_PUBLIC_KEY") or None
VAPID_PRIVATE_KEY: str | None = os.environ.get("VAPID_PRIVATE_KEY") or None
VAPID_SUBJECT: str = os.environ.get("VAPID_SUBJECT", "mailto:koken@localhost")
PUSH_CHECK_INTERVAL_SECONDS: int = max(
    60, int(os.environ.get("PUSH_CHECK_INTERVAL_SECONDS", "900"))
)
