"""Web Push (VAPID) key management, delivery, and strictly once-daily scheduler."""

from __future__ import annotations

import base64
from collections.abc import Callable
from dataclasses import dataclass
import datetime
import json
import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .models import AppSetting, PushSubscription, ScoreEntry

logger = logging.getLogger("koken.push")

DEFAULT_TIMEZONE = "Europe/Istanbul"
_KEY_VAPID_PUBLIC = "vapid_public_key"
_KEY_VAPID_PRIVATE = "vapid_private_key"

try:
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    from pywebpush import WebPushException, webpush

    WEBPUSH_AVAILABLE = True
except Exception:  # noqa: BLE001
    WEBPUSH_AVAILABLE = False
    WebPushException = Exception  # type: ignore[assignment,misc]
    Vapid = None  # type: ignore[assignment,misc]
    webpush = None  # type: ignore[assignment]
    serialization = None  # type: ignore[assignment]


@dataclass(frozen=True)
class VapidConfig:
    public_key: str
    private_key: str
    subject: str


def normalize_timezone(tz_name: str | None) -> str:
    """Validate an IANA timezone string, falling back to Europe/Istanbul."""
    if not tz_name or not isinstance(tz_name, str):
        return DEFAULT_TIMEZONE
    clean = tz_name.strip()
    try:
        ZoneInfo(clean)
        return clean
    except ZoneInfoNotFoundError:
        return DEFAULT_TIMEZONE


def _generate_vapid_keypair() -> tuple[str, str]:
    """Generate an EC P-256 VAPID keypair returning (urlsafe_b64_pub, private_pem)."""
    if not WEBPUSH_AVAILABLE or Vapid is None or serialization is None:
        raise RuntimeError("pywebpush paketi yuklu degil.")
    vapid = Vapid()
    vapid.generate_keys()
    raw_pub = vapid.public_key.public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    pub_b64 = base64.urlsafe_b64encode(raw_pub).rstrip(b"=").decode("ascii")
    priv_pem = vapid.private_pem().decode("ascii")
    return pub_b64, priv_pem


def ensure_vapid_config(
    session_factory: sessionmaker[Session],
    env_public: str | None,
    env_private: str | None,
    subject: str,
) -> VapidConfig | None:
    """Resolve VAPID keys from env vars or persist auto-generated keys in app_settings."""
    if env_public and env_private:
        return VapidConfig(
            public_key=env_public.strip(),
            private_key=env_private.strip(),
            subject=subject,
        )

    if not WEBPUSH_AVAILABLE:
        logger.warning("pywebpush kurulu degil; Web Push devre disi.")
        return None

    with session_factory() as db:
        pub_row = db.get(AppSetting, _KEY_VAPID_PUBLIC)
        priv_row = db.get(AppSetting, _KEY_VAPID_PRIVATE)
        if pub_row and priv_row and pub_row.value and priv_row.value:
            return VapidConfig(
                public_key=pub_row.value,
                private_key=priv_row.value,
                subject=subject,
            )

        pub_b64, priv_pem = _generate_vapid_keypair()
        db.merge(AppSetting(key=_KEY_VAPID_PUBLIC, value=pub_b64))
        db.merge(AppSetting(key=_KEY_VAPID_PRIVATE, value=priv_pem))
        db.commit()
        logger.info("Yeni VAPID anahtar cifti uretildi ve veritabanina kaydedildi.")
        return VapidConfig(public_key=pub_b64, private_key=priv_pem, subject=subject)


def send_web_push(
    sub: PushSubscription,
    vapid: VapidConfig,
    *,
    title: str,
    body: str,
    url: str = "/",
    tag: str = "koken-daily",
) -> str:
    """Send a single Web Push message. Returns 'sent', 'gone', or 'error'."""
    if not WEBPUSH_AVAILABLE or webpush is None:
        return "error"

    subscription_info = {
        "endpoint": sub.endpoint,
        "keys": {
            "p256dh": sub.p256dh,
            "auth": sub.auth,
        },
    }
    payload = json.dumps(
        {
            "title": title,
            "body": body,
            "url": url,
            "tag": tag,
        },
        ensure_ascii=False,
    )

    try:
        webpush(
            subscription_info=subscription_info,
            data=payload,
            vapid_private_key=vapid.private_key,
            vapid_claims={"sub": vapid.subject},
            ttl=3600 * 6,
        )
        return "sent"
    except WebPushException as exc:
        resp = getattr(exc, "response", None)
        status_code = getattr(resp, "status_code", None)
        if status_code in (404, 410):
            return "gone"
        logger.warning("Web Push gonderim hatasi (status=%s): %s", status_code, exc)
        return "error"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Web Push beklenmeyen hata: %s", exc)
        return "error"


def evaluate_daily_eligibility(
    sub: PushSubscription,
    now_utc: datetime.datetime,
    solved_daily_pairs: set[tuple[str, str]],
) -> tuple[str, str]:
    """Return (decision, local_date) where decision is 'due', 'disabled', 'already_notified', 'too_early', or 'already_solved'."""
    tz_name = normalize_timezone(sub.timezone)
    now_local = now_utc.astimezone(ZoneInfo(tz_name))
    local_date = now_local.date().isoformat()

    if not sub.enabled:
        return "disabled", local_date
    if sub.last_notified_date == local_date:
        return "already_notified", local_date
    if now_local.hour < int(sub.preferred_hour):
        return "too_early", local_date
    if (sub.device_id, local_date) in solved_daily_pairs:
        return "already_solved", local_date
    return "due", local_date


PushSenderFn = Callable[..., str]


def dispatch_due_notifications(
    session_factory: sessionmaker[Session],
    vapid: VapidConfig | None,
    *,
    now_utc: datetime.datetime | None = None,
    sender: PushSenderFn | None = None,
) -> dict[str, int]:
    """Check all enabled subscriptions and send at most 1 daily reminder per day."""
    stats = {
        "checked": 0,
        "sent": 0,
        "skipped_notified": 0,
        "skipped_early": 0,
        "skipped_solved": 0,
        "removed_gone": 0,
        "errors": 0,
    }
    if vapid is None:
        return stats

    now = now_utc or datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    send_fn = sender or send_web_push

    # Window covering yesterday..tomorrow UTC to encompass all IANA timezones (UTC-12..UTC+14)
    date_window = {
        (now.date() + datetime.timedelta(days=delta)).isoformat()
        for delta in (-1, 0, 1)
    }

    with session_factory() as db:
        subs = db.scalars(
            select(PushSubscription).where(PushSubscription.enabled.is_(True))
        ).all()
        if not subs:
            return stats

        solved_rows = db.execute(
            select(ScoreEntry.device_id, ScoreEntry.quiz_date)
            .where(
                ScoreEntry.mode == "daily",
                ScoreEntry.quiz_date.in_(date_window),
            )
            .distinct()
        ).all()
        solved_pairs = {(dev, qd) for dev, qd in solved_rows}

        for sub in subs:
            stats["checked"] += 1
            decision, local_date = evaluate_daily_eligibility(sub, now, solved_pairs)
            if decision == "already_notified":
                stats["skipped_notified"] += 1
                continue
            if decision == "too_early":
                stats["skipped_early"] += 1
                continue
            if decision == "already_solved":
                stats["skipped_solved"] += 1
                continue
            if decision != "due":
                continue

            result = send_fn(
                sub,
                vapid,
                title="Köken — Günün 10 Kelimesi Hazır!",
                body="Günlük kelime kökeni yarışması seni bekliyor. Serini koru!",
                url="/",
                tag=f"koken-daily-{local_date}",
            )
            if result == "sent":
                sub.last_notified_date = local_date
                sub.updated_at = datetime.datetime.now(datetime.timezone.utc)
                db.commit()
                stats["sent"] += 1
            elif result == "gone":
                db.delete(sub)
                db.commit()
                stats["removed_gone"] += 1
            else:
                stats["errors"] += 1

    return stats
