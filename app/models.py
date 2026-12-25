"""SQLAlchemy 2.0 ORM models and Turkish text helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def tr_lower(text: str) -> str:
    """Lowercase text following Turkish dotted/dotless I rules."""
    return text.replace("İ", "i").replace("I", "ı").lower()


class Base(DeclarativeBase):
    """Declarative base class for ORM models."""


class Word(Base):
    """Turkish etymology word entry."""

    __tablename__ = "words"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kelime: Mapped[str] = mapped_column(String(120), nullable=False)
    kelime_lower: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    koken_dil: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    giris_yili: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    giris_donemi: Mapped[str | None] = mapped_column(String(160), nullable=True)
    orijinal: Mapped[str] = mapped_column(String(200), nullable=False)
    anlam: Mapped[str] = mapped_column(Text, nullable=False)
    aciklama: Mapped[str] = mapped_column(Text, nullable=False)
    ornek_cumle: Mapped[str] = mapped_column(Text, nullable=False, default="")
    akraba_kelimeler: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    zorluk: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    kategori: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    kaynak: Mapped[str] = mapped_column(String(120), nullable=False, default="TDK / Wiktionary")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": int(self.id),
            "kelime": self.kelime,
            "koken_dil": self.koken_dil,
            "giris_yili": int(self.giris_yili) if self.giris_yili is not None else None,
            "giris_donemi": self.giris_donemi,
            "orijinal": self.orijinal,
            "anlam": self.anlam,
            "aciklama": self.aciklama,
            "ornek_cumle": self.ornek_cumle,
            "akraba_kelimeler": list(self.akraba_kelimeler or []),
            "zorluk": int(self.zorluk),
            "kategori": self.kategori,
            "kaynak": self.kaynak,
        }


class ScoreEntry(Base):
    """Player score record for daily/classic leaderboards and streaks."""

    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    player_name: Mapped[str] = mapped_column(String(64), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    score: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quiz_date: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AppSetting(Base):
    """Persistent key-value settings (e.g., auto-generated VAPID keys)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class PushSubscription(Base):
    """Web Push subscription for strictly once-daily quiz reminders."""

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    endpoint: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(256), nullable=False)
    auth: Mapped[str] = mapped_column(String(128), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Europe/Istanbul")
    preferred_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    enabled: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=True)
    last_notified_date: Mapped[str | None] = mapped_column(String(10), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
