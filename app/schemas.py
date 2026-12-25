"""Pydantic v2 request and response schemas for KökenAPI."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class WordBase(BaseModel):
    kelime: str = Field(..., min_length=1, max_length=120)
    koken_dil: str = Field(..., min_length=1, max_length=64)
    giris_yili: int | None = Field(default=None, ge=500, le=2030)
    giris_donemi: str | None = Field(default=None, max_length=160)
    orijinal: str = Field(..., min_length=1, max_length=200)
    anlam: str = Field(..., min_length=1)
    aciklama: str = Field(..., min_length=1)
    ornek_cumle: str = Field(default="")
    akraba_kelimeler: list[str] = Field(default_factory=list, max_length=8)
    zorluk: int = Field(..., ge=1, le=3)
    kategori: str = Field(..., min_length=1, max_length=100)
    kaynak: str = Field(default="TDK / Wiktionary", min_length=1, max_length=120)

    @field_validator("akraba_kelimeler")
    @classmethod
    def _clean_akraba(cls, items: list[str]) -> list[str]:
        return [x.strip() for x in items if isinstance(x, str) and x.strip()]


class WordCreate(WordBase):
    pass


class WordUpdate(BaseModel):
    kelime: str | None = Field(default=None, min_length=1, max_length=120)
    koken_dil: str | None = Field(default=None, min_length=1, max_length=64)
    giris_yili: int | None = Field(default=None, ge=500, le=2030)
    giris_donemi: str | None = Field(default=None, max_length=160)
    orijinal: str | None = Field(default=None, min_length=1, max_length=200)
    anlam: str | None = Field(default=None, min_length=1)
    aciklama: str | None = Field(default=None, min_length=1)
    ornek_cumle: str | None = Field(default=None)
    akraba_kelimeler: list[str] | None = Field(default=None, max_length=8)
    zorluk: int | None = Field(default=None, ge=1, le=3)
    kategori: str | None = Field(default=None, min_length=1, max_length=100)
    kaynak: str | None = Field(default=None, min_length=1, max_length=120)

    @field_validator("akraba_kelimeler")
    @classmethod
    def _clean_akraba_opt(cls, items: list[str] | None) -> list[str] | None:
        if items is None:
            return None
        return [x.strip() for x in items if isinstance(x, str) and x.strip()]


class WordDeleteOut(BaseModel):
    deleted: bool
    id: int
    kelime: str


class WordOut(WordBase):
    id: int


class WordListOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[WordOut]


class CountItem(BaseModel):
    adet: int


class LanguageCount(CountItem):
    dil: str


class CategoryCount(CountItem):
    kategori: str


class RelatedWordSummary(BaseModel):
    id: int
    kelime: str
    koken_dil: str
    giris_yili: int | None = None
    giris_donemi: str | None = None
    anlam: str


class QuizQuestionOut(BaseModel):
    word_id: int
    mode: Literal["origin", "year", "odd_one_out", "older"]
    prompt: str
    kelime: str
    anlam: str
    options: list[str]
    correct_option: str | None = None
    koken_dil: str
    giris_yili: int | None = None
    giris_donemi: str | None = None
    orijinal: str
    aciklama: str
    ornek_cumle: str = ""
    akraba_kelimeler: list[str]
    zorluk: int
    kategori: str
    kaynak: str
    related_words: list[RelatedWordSummary] = Field(default_factory=list)


class RandomQuizOut(BaseModel):
    mode: str
    count: int
    questions: list[QuizQuestionOut]


class DailyQuizOut(BaseModel):
    date: str
    mode: str
    count: int
    questions: list[QuizQuestionOut]


class CheckAnswerIn(BaseModel):
    word_id: int
    mode: Literal["origin", "year", "odd_one_out", "older"] = "origin"
    answer: str = Field(..., min_length=1)


class CheckAnswerOut(BaseModel):
    correct: bool
    correct_answer: str
    word: WordOut


class ScoreCreate(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=128)
    player_name: str = Field(..., min_length=1, max_length=64)
    mode: Literal["daily", "classic", "origin", "year", "odd_one_out", "older", "mixed", "timed"] = "daily"
    score: int = Field(..., ge=0, le=1000000)
    correct_count: int = Field(..., ge=0, le=1000)
    total_count: int = Field(..., ge=1, le=1000)
    duration_ms: int = Field(default=0, ge=0, le=86400000)
    quiz_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class ScoreOut(BaseModel):
    id: int
    device_id: str
    player_name: str
    mode: str
    score: int
    correct_count: int
    total_count: int
    duration_ms: int
    quiz_date: str
    created_at: datetime
    rank: int | None = None
    current_streak: int | None = None


class LeaderboardRow(BaseModel):
    rank: int
    device_id: str
    player_name: str
    score: int
    correct_count: int
    total_count: int
    duration_ms: int
    quiz_date: str


class LeaderboardOut(BaseModel):
    mode: str
    period: str
    date: str | None = None
    items: list[LeaderboardRow]


class PlayerStatsOut(BaseModel):
    device_id: str
    player_name: str | None
    games_played: int
    best_score: int
    total_correct: int
    total_questions: int
    accuracy_pct: float
    current_streak: int
    best_streak: int
    recent_scores: list[ScoreOut]


class ExportOut(BaseModel):
    version: str
    count: int
    words: list[WordOut]


class PlayerNameUpdate(BaseModel):
    player_name: str = Field(..., min_length=1, max_length=64)


class PlayerNameOut(BaseModel):
    device_id: str
    player_name: str
    updated_scores: int


class VapidPublicKeyOut(BaseModel):
    enabled: bool
    public_key: str | None = None


class PushKeysIn(BaseModel):
    p256dh: str = Field(..., min_length=10, max_length=256)
    auth: str = Field(..., min_length=8, max_length=128)


class PushSubscribeIn(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=128)
    endpoint: str = Field(..., min_length=10, max_length=2048)
    keys: PushKeysIn
    timezone: str = Field(default="Europe/Istanbul", min_length=2, max_length=64)
    preferred_hour: int = Field(default=10, ge=0, le=23)


class PushUnsubscribeIn(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=128)
    endpoint: str | None = Field(default=None, max_length=2048)


class PushStatusOut(BaseModel):
    subscribed: bool
    enabled: bool
    preferred_hour: int
    timezone: str
    last_notified_date: str | None = None


class PushTestIn(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=128)


class PushTestOut(BaseModel):
    sent: bool
    detail: str


class PushDispatchOut(BaseModel):
    checked: int
    sent: int
    skipped_notified: int
    skipped_early: int
    skipped_solved: int
    removed_gone: int
    errors: int
