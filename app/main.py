"""FastAPI application for KökenAPI v2 (PostgreSQL + SQLAlchemy)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager, suppress
import datetime
from pathlib import Path
import threading
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, func, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from . import __version__
from .config import (
    ADMIN_API_KEY,
    DATABASE_URL,
    PUSH_CHECK_INTERVAL_SECONDS,
    SEED_FILE,
    VAPID_PRIVATE_KEY,
    VAPID_PUBLIC_KEY,
    VAPID_SUBJECT,
)
from .database import build_engine, build_session_factory, get_db_dependency, init_db
from .models import PushSubscription, ScoreEntry, Word, tr_lower
from .playground import PLAYGROUND_HTML
from .push import (
    VapidConfig,
    dispatch_due_notifications,
    ensure_vapid_config,
    normalize_timezone,
    send_web_push,
)
from .quiz import check_answer, generate_daily_quiz, generate_quiz
from .schemas import (
    CategoryCount,
    CheckAnswerIn,
    CheckAnswerOut,
    DailyQuizOut,
    ExportOut,
    LanguageCount,
    LeaderboardOut,
    LeaderboardRow,
    PlayerNameOut,
    PlayerNameUpdate,
    PlayerStatsOut,
    PushDispatchOut,
    PushStatusOut,
    PushSubscribeIn,
    PushTestIn,
    PushTestOut,
    PushUnsubscribeIn,
    RandomQuizOut,
    ScoreCreate,
    ScoreOut,
    VapidPublicKeyOut,
    WordCreate,
    WordDeleteOut,
    WordListOut,
    WordOut,
    WordUpdate,
)


def _compute_streaks(dates: list[str]) -> tuple[int, int]:
    """Return (current_streak, best_streak) from ISO date strings."""
    if not dates:
        return 0, 0
    unique_days = sorted({datetime.date.fromisoformat(d) for d in dates})
    best = 1
    run = 1
    for i in range(1, len(unique_days)):
        if (unique_days[i] - unique_days[i - 1]).days == 1:
            run += 1
            best = max(best, run)
        else:
            run = 1

    today = datetime.date.today()
    latest = unique_days[-1]
    if (today - latest).days > 1:
        current = 0
    else:
        current = 1
        for i in range(len(unique_days) - 1, 0, -1):
            if (unique_days[i] - unique_days[i - 1]).days == 1:
                current += 1
            else:
                break
    return current, best


def create_app(
    database_url: str | None = None,
    seed_file: Path | None = None,
    admin_api_key: str | None = None,
    enable_push_scheduler: bool = True,
) -> FastAPI:
    """Application factory enabling clean testing with isolated databases."""
    resolved_url = database_url or DATABASE_URL
    resolved_seed = seed_file or SEED_FILE
    resolved_admin_key = ADMIN_API_KEY if admin_api_key is None else admin_api_key

    engine: Engine = build_engine(resolved_url)
    session_factory: sessionmaker[Session] = build_session_factory(engine)
    db_kind = "postgresql" if resolved_url.startswith("postgresql") else "sqlite"

    cache_lock = threading.Lock()
    cached_words: list[dict[str, Any]] | None = None
    vapid_holder: dict[str, VapidConfig | None] = {"cfg": None}

    def get_cached_words(db: Session) -> list[dict[str, Any]]:
        nonlocal cached_words
        with cache_lock:
            if cached_words is not None:
                return cached_words
        rows = [w.to_dict() for w in db.scalars(select(Word).order_by(Word.id.asc())).all()]
        with cache_lock:
            cached_words = rows
            return cached_words

    def invalidate_word_cache() -> None:
        nonlocal cached_words
        with cache_lock:
            cached_words = None

    def get_db() -> Generator[Session, None, None]:
        yield from get_db_dependency(session_factory)

    def require_admin(x_api_key: str | None = Header(default=None)) -> None:
        if resolved_admin_key and x_api_key != resolved_admin_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Gecersiz veya eksik X-API-Key.",
            )

    async def _push_scheduler_loop() -> None:
        while True:
            try:
                await asyncio.to_thread(
                    dispatch_due_notifications,
                    session_factory,
                    vapid_holder["cfg"],
                )
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(PUSH_CHECK_INTERVAL_SECONDS)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(engine, session_factory, resolved_seed)
        with session_factory() as db:
            get_cached_words(db)
        vapid_holder["cfg"] = ensure_vapid_config(
            session_factory,
            VAPID_PUBLIC_KEY,
            VAPID_PRIVATE_KEY,
            VAPID_SUBJECT,
        )
        scheduler_task: asyncio.Task[None] | None = None
        if enable_push_scheduler and vapid_holder["cfg"] is not None:
            scheduler_task = asyncio.create_task(_push_scheduler_loop())
        yield
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task
        invalidate_word_cache()
        engine.dispose()

    application = FastAPI(
        title="KökenAPI",
        version=__version__,
        description=(
            "10.000 kelimelik Türkçe etimoloji, Türkçeye giriş yılı, örnek cümle, akraba kelimeler "
            "ve çok modlu bilgi yarışması API'si."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_dir = Path(__file__).resolve().parent.parent / "static"
    if static_dir.exists():
        application.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @application.get("/", include_in_schema=False)
    def pwa_home() -> FileResponse:
        return FileResponse(
            static_dir / "index.html",
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    @application.get("/manifest.webmanifest", include_in_schema=False)
    def pwa_manifest() -> FileResponse:
        return FileResponse(
            static_dir / "manifest.webmanifest",
            media_type="application/manifest+json",
        )

    @application.get("/sw.js", include_in_schema=False)
    def pwa_sw() -> FileResponse:
        return FileResponse(
            static_dir / "sw.js",
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    @application.get("/playground", response_class=HTMLResponse, include_in_schema=False)
    def playground() -> HTMLResponse:
        return HTMLResponse(content=PLAYGROUND_HTML)

    @application.get("/health")
    def health(db: Session = Depends(get_db)) -> dict[str, Any]:
        total = int(db.scalar(select(func.count(Word.id))) or 0)
        return {
            "status": "ok",
            "database": db_kind,
            "word_count": total,
            "version": __version__,
        }

    @application.get(
        "/api/v1/words",
        response_model=WordListOut,
        dependencies=[Depends(require_admin)],
    )
    def list_words(
        lang: str | None = Query(default=None),
        difficulty: int | None = Query(default=None, ge=1, le=3),
        category: str | None = Query(default=None),
        year_from: int | None = Query(default=None),
        year_to: int | None = Query(default=None),
        q: str | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        stmt = select(Word)
        count_stmt = select(func.count(Word.id))
        filters = []

        if lang:
            lang_norm = tr_lower(lang.strip())
            # Match case-insensitively on Turkish language name
            all_langs = db.scalars(select(Word.koken_dil).distinct()).all()
            matched_langs = [l for l in all_langs if tr_lower(l) == lang_norm]
            if matched_langs:
                filters.append(Word.koken_dil.in_(matched_langs))
            else:
                filters.append(Word.koken_dil == lang.strip())
        if difficulty is not None:
            filters.append(Word.zorluk == difficulty)
        if category:
            cat_norm = tr_lower(category.strip())
            all_cats = db.scalars(select(Word.kategori).distinct()).all()
            matched_cats = [c for c in all_cats if tr_lower(c) == cat_norm]
            if matched_cats:
                filters.append(Word.kategori.in_(matched_cats))
            else:
                filters.append(Word.kategori == category.strip())
        if year_from is not None:
            filters.append(Word.giris_yili >= year_from)
        if year_to is not None:
            filters.append(Word.giris_yili <= year_to)
        if q and q.strip():
            q_lower = f"%{tr_lower(q.strip())}%"
            q_raw = f"%{q.strip()}%"
            filters.append(
                or_(
                    Word.kelime_lower.like(q_lower),
                    Word.anlam.ilike(q_raw),
                    Word.aciklama.ilike(q_raw),
                    Word.ornek_cumle.ilike(q_raw),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)
        rows = db.scalars(stmt.order_by(Word.id.asc()).limit(limit).offset(offset)).all()
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [r.to_dict() for r in rows],
        }

    def _find_word(db: Session, id_or_word: str) -> Word | None:
        clean = id_or_word.strip()
        if clean.isdigit():
            return db.scalar(select(Word).where(Word.id == int(clean)))
        return db.scalar(select(Word).where(Word.kelime_lower == tr_lower(clean)))

    @application.get(
        "/api/v1/words/{id_or_word}",
        response_model=WordOut,
        dependencies=[Depends(require_admin)],
    )
    def get_word(id_or_word: str, db: Session = Depends(get_db)) -> dict[str, Any]:
        row = _find_word(db, id_or_word)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kelime bulunamadi.")
        return row.to_dict()

    @application.post(
        "/api/v1/words",
        response_model=WordOut,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin)],
    )
    def create_word(payload: WordCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
        kelime_norm = tr_lower(payload.kelime.strip())
        existing = db.scalar(select(Word).where(Word.kelime_lower == kelime_norm))
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{kelime_norm}' kelimesi zaten kayitli.",
            )
        row = Word(
            kelime=kelime_norm,
            kelime_lower=kelime_norm,
            koken_dil=payload.koken_dil.strip(),
            giris_yili=payload.giris_yili,
            giris_donemi=payload.giris_donemi.strip() if payload.giris_donemi else None,
            orijinal=payload.orijinal.strip(),
            anlam=payload.anlam.strip(),
            aciklama=payload.aciklama.strip(),
            ornek_cumle=payload.ornek_cumle.strip(),
            akraba_kelimeler=payload.akraba_kelimeler,
            zorluk=payload.zorluk,
            kategori=payload.kategori.strip(),
            kaynak=payload.kaynak.strip(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        invalidate_word_cache()
        return row.to_dict()

    @application.patch(
        "/api/v1/words/{id_or_word}",
        response_model=WordOut,
        dependencies=[Depends(require_admin)],
    )
    def patch_word(
        id_or_word: str,
        payload: WordUpdate,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        row = _find_word(db, id_or_word)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kelime bulunamadi.")

        updates = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Guncellenecek en az bir alan gonderilmelidir.",
            )

        if "kelime" in updates:
            kelime_norm = tr_lower(updates.pop("kelime").strip())
            conflict = db.scalar(
                select(Word).where(Word.kelime_lower == kelime_norm, Word.id != row.id)
            )
            if conflict is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"'{kelime_norm}' kelimesi zaten kayitli.",
                )
            row.kelime = kelime_norm
            row.kelime_lower = kelime_norm

        for field, val in updates.items():
            setattr(row, field, val.strip() if isinstance(val, str) else val)

        db.commit()
        db.refresh(row)
        invalidate_word_cache()
        return row.to_dict()

    @application.put(
        "/api/v1/words/{id_or_word}",
        response_model=WordOut,
        dependencies=[Depends(require_admin)],
    )
    def put_word(
        id_or_word: str,
        payload: WordCreate,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        row = _find_word(db, id_or_word)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kelime bulunamadi.")

        kelime_norm = tr_lower(payload.kelime.strip())
        conflict = db.scalar(
            select(Word).where(Word.kelime_lower == kelime_norm, Word.id != row.id)
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{kelime_norm}' kelimesi zaten kayitli.",
            )

        row.kelime = kelime_norm
        row.kelime_lower = kelime_norm
        row.koken_dil = payload.koken_dil.strip()
        row.giris_yili = payload.giris_yili
        row.giris_donemi = payload.giris_donemi.strip() if payload.giris_donemi else None
        row.orijinal = payload.orijinal.strip()
        row.anlam = payload.anlam.strip()
        row.aciklama = payload.aciklama.strip()
        row.ornek_cumle = payload.ornek_cumle.strip()
        row.akraba_kelimeler = payload.akraba_kelimeler
        row.zorluk = payload.zorluk
        row.kategori = payload.kategori.strip()
        row.kaynak = payload.kaynak.strip()

        db.commit()
        db.refresh(row)
        invalidate_word_cache()
        return row.to_dict()

    @application.delete(
        "/api/v1/words/{id_or_word}",
        response_model=WordDeleteOut,
        dependencies=[Depends(require_admin)],
    )
    def delete_word(id_or_word: str, db: Session = Depends(get_db)) -> dict[str, Any]:
        row = _find_word(db, id_or_word)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kelime bulunamadi.")
        deleted_info = {"deleted": True, "id": row.id, "kelime": row.kelime}
        db.delete(row)
        db.commit()
        invalidate_word_cache()
        return deleted_info

    @application.get("/api/v1/languages", response_model=list[LanguageCount])
    def list_languages(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
        rows = db.execute(
            select(Word.koken_dil, func.count(Word.id).label("adet"))
            .group_by(Word.koken_dil)
            .order_by(func.count(Word.id).desc(), Word.koken_dil.asc())
        ).all()
        return [{"dil": dil, "adet": int(adet)} for dil, adet in rows]

    @application.get("/api/v1/categories", response_model=list[CategoryCount])
    def list_categories(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
        rows = db.execute(
            select(Word.kategori, func.count(Word.id).label("adet"))
            .group_by(Word.kategori)
            .order_by(func.count(Word.id).desc(), Word.kategori.asc())
        ).all()
        return [{"kategori": kat, "adet": int(adet)} for kat, adet in rows]

    @application.get("/api/v1/quiz/random", response_model=RandomQuizOut)
    def quiz_random(
        count: int = Query(default=10, ge=1, le=50),
        mode: str = Query(default="origin"),
        difficulty: int | None = Query(default=None, ge=1, le=3),
        exclude_ids: str | None = Query(default=None, description="Virgulle ayrilmis kelime ID'leri"),
        hide_answers: bool = Query(default=False),
        seed: int | None = Query(default=None),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        excluded: set[int] = set()
        if exclude_ids:
            for part in exclude_ids.split(","):
                p = part.strip()
                if p:
                    if not p.isdigit():
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="exclude_ids yalnizca tamsayi icermelidir.",
                        )
                    excluded.add(int(p))

        words = get_cached_words(db)
        try:
            questions = generate_quiz(
                words,
                count=count,
                mode=mode,
                difficulty=difficulty,
                exclude_ids=excluded,
                hide_answers=hide_answers,
                seed=seed,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        return {"mode": mode, "count": len(questions), "questions": questions}

    @application.get("/api/v1/quiz/daily", response_model=DailyQuizOut)
    def quiz_daily(
        date: str | None = Query(default=None, description="YYYY-MM-DD"),
        count: int = Query(default=10, ge=1, le=50),
        mode: str = Query(default="mixed"),
        hide_answers: bool = Query(default=False),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        words = get_cached_words(db)
        try:
            return generate_daily_quiz(
                words,
                date_str=date,
                count=count,
                mode=mode,
                hide_answers=hide_answers,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Gecersiz parametre: {exc}",
            ) from exc

    @application.post("/api/v1/quiz/check", response_model=CheckAnswerOut)
    def quiz_check(payload: CheckAnswerIn, db: Session = Depends(get_db)) -> dict[str, Any]:
        word = db.scalar(select(Word).where(Word.id == payload.word_id))
        if word is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kelime bulunamadi.")
        try:
            return check_answer(word.to_dict(), payload.mode, payload.answer)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @application.post("/api/v1/scores", response_model=ScoreOut, status_code=status.HTTP_201_CREATED)
    def submit_score(payload: ScoreCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
        q_date = payload.quiz_date or datetime.date.today().isoformat()
        entry = ScoreEntry(
            device_id=payload.device_id.strip(),
            player_name=payload.player_name.strip(),
            mode=payload.mode,
            score=payload.score,
            correct_count=payload.correct_count,
            total_count=payload.total_count,
            duration_ms=payload.duration_ms,
            quiz_date=q_date,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)

        # Compute rank within same mode & date
        better_count = int(
            db.scalar(
                select(func.count(ScoreEntry.id)).where(
                    ScoreEntry.mode == entry.mode,
                    ScoreEntry.quiz_date == entry.quiz_date,
                    or_(
                        ScoreEntry.score > entry.score,
                        (ScoreEntry.score == entry.score) & (ScoreEntry.duration_ms < entry.duration_ms),
                    ),
                )
            )
            or 0
        )
        dates = list(
            db.scalars(
                select(ScoreEntry.quiz_date).where(ScoreEntry.device_id == entry.device_id)
            ).all()
        )
        current_streak, _ = _compute_streaks(dates)

        return {
            "id": entry.id,
            "device_id": entry.device_id,
            "player_name": entry.player_name,
            "mode": entry.mode,
            "score": entry.score,
            "correct_count": entry.correct_count,
            "total_count": entry.total_count,
            "duration_ms": entry.duration_ms,
            "quiz_date": entry.quiz_date,
            "created_at": entry.created_at,
            "rank": better_count + 1,
            "current_streak": current_streak,
        }

    @application.get("/api/v1/leaderboard", response_model=LeaderboardOut)
    def leaderboard(
        mode: str = Query(default="daily"),
        period: str = Query(default="all", pattern="^(daily|weekly|all)$"),
        date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
        limit: int = Query(default=20, ge=1, le=100),
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        stmt = select(ScoreEntry)
        if mode != "all":
            stmt = stmt.where(ScoreEntry.mode == mode)

        effective_date = date
        if date is not None:
            stmt = stmt.where(ScoreEntry.quiz_date == date)
            period = "daily"
        elif period == "daily":
            effective_date = datetime.date.today().isoformat()
            stmt = stmt.where(ScoreEntry.quiz_date == effective_date)
        elif period == "weekly":
            week_ago = (datetime.date.today() - datetime.timedelta(days=6)).isoformat()
            stmt = stmt.where(ScoreEntry.quiz_date >= week_ago)

        rows = db.scalars(
            stmt.order_by(ScoreEntry.score.desc(), ScoreEntry.duration_ms.asc(), ScoreEntry.id.asc())
        ).all()

        # Keep best entry per device_id
        best_by_device: dict[str, ScoreEntry] = {}
        for r in rows:
            if r.device_id not in best_by_device:
                best_by_device[r.device_id] = r

        ranked = list(best_by_device.values())[:limit]
        return {
            "mode": mode,
            "period": period,
            "date": effective_date,
            "items": [
                LeaderboardRow(
                    rank=idx + 1,
                    device_id=r.device_id,
                    player_name=r.player_name,
                    score=r.score,
                    correct_count=r.correct_count,
                    total_count=r.total_count,
                    duration_ms=r.duration_ms,
                    quiz_date=r.quiz_date,
                ).model_dump()
                for idx, r in enumerate(ranked)
            ],
        }

    @application.get("/api/v1/players/{device_id}/stats", response_model=PlayerStatsOut)
    def player_stats(device_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
        rows = db.scalars(
            select(ScoreEntry)
            .where(ScoreEntry.device_id == device_id.strip())
            .order_by(ScoreEntry.created_at.desc(), ScoreEntry.id.desc())
        ).all()
        if not rows:
            return {
                "device_id": device_id,
                "player_name": None,
                "games_played": 0,
                "best_score": 0,
                "total_correct": 0,
                "total_questions": 0,
                "accuracy_pct": 0.0,
                "current_streak": 0,
                "best_streak": 0,
                "recent_scores": [],
            }

        total_correct = sum(r.correct_count for r in rows)
        total_questions = sum(r.total_count for r in rows)
        best_score = max(r.score for r in rows)
        accuracy = round((total_correct / total_questions) * 100.0, 1) if total_questions else 0.0
        current_streak, best_streak = _compute_streaks([r.quiz_date for r in rows])

        return {
            "device_id": device_id,
            "player_name": rows[0].player_name,
            "games_played": len(rows),
            "best_score": best_score,
            "total_correct": total_correct,
            "total_questions": total_questions,
            "accuracy_pct": accuracy,
            "current_streak": current_streak,
            "best_streak": best_streak,
            "recent_scores": [
                {
                    "id": r.id,
                    "device_id": r.device_id,
                    "player_name": r.player_name,
                    "mode": r.mode,
                    "score": r.score,
                    "correct_count": r.correct_count,
                    "total_count": r.total_count,
                    "duration_ms": r.duration_ms,
                    "quiz_date": r.quiz_date,
                    "created_at": r.created_at,
                }
                for r in rows[:10]
            ],
        }

    @application.patch("/api/v1/players/{device_id}/name", response_model=PlayerNameOut)
    def update_player_name(
        device_id: str,
        payload: PlayerNameUpdate,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        clean_name = payload.player_name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Oyuncu adi bos olamaz.",
            )
        clean_device = device_id.strip()
        res = db.execute(
            update(ScoreEntry)
            .where(ScoreEntry.device_id == clean_device)
            .values(player_name=clean_name)
        )
        db.commit()
        return {
            "device_id": clean_device,
            "player_name": clean_name,
            "updated_scores": int(res.rowcount or 0),
        }

    @application.get("/api/v1/push/vapid-public-key", response_model=VapidPublicKeyOut)
    def push_vapid_public_key() -> dict[str, Any]:
        cfg = vapid_holder["cfg"]
        return {
            "enabled": cfg is not None,
            "public_key": cfg.public_key if cfg is not None else None,
        }

    @application.get("/api/v1/push/status/{device_id}", response_model=PushStatusOut)
    def push_status(device_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
        sub = db.scalar(
            select(PushSubscription)
            .where(PushSubscription.device_id == device_id.strip())
            .order_by(PushSubscription.updated_at.desc(), PushSubscription.id.desc())
        )
        if sub is None:
            return {
                "subscribed": False,
                "enabled": False,
                "preferred_hour": 10,
                "timezone": "Europe/Istanbul",
                "last_notified_date": None,
            }
        return {
            "subscribed": True,
            "enabled": bool(sub.enabled),
            "preferred_hour": int(sub.preferred_hour),
            "timezone": sub.timezone,
            "last_notified_date": sub.last_notified_date,
        }

    @application.post(
        "/api/v1/push/subscribe",
        response_model=PushStatusOut,
        status_code=status.HTTP_201_CREATED,
    )
    def push_subscribe(payload: PushSubscribeIn, db: Session = Depends(get_db)) -> dict[str, Any]:
        clean_device = payload.device_id.strip()
        clean_endpoint = payload.endpoint.strip()
        clean_tz = normalize_timezone(payload.timezone)
        now_utc = datetime.datetime.now(datetime.timezone.utc)

        existing = db.scalar(
            select(PushSubscription).where(PushSubscription.endpoint == clean_endpoint)
        )
        if existing is not None:
            existing.device_id = clean_device
            existing.p256dh = payload.keys.p256dh.strip()
            existing.auth = payload.keys.auth.strip()
            existing.timezone = clean_tz
            existing.preferred_hour = int(payload.preferred_hour)
            existing.enabled = True
            existing.updated_at = now_utc
            sub = existing
        else:
            # Remove stale endpoints for the same device so a device never gets duplicate notifications
            stale = db.scalars(
                select(PushSubscription).where(PushSubscription.device_id == clean_device)
            ).all()
            for old in stale:
                db.delete(old)
            sub = PushSubscription(
                device_id=clean_device,
                endpoint=clean_endpoint,
                p256dh=payload.keys.p256dh.strip(),
                auth=payload.keys.auth.strip(),
                timezone=clean_tz,
                preferred_hour=int(payload.preferred_hour),
                enabled=True,
                created_at=now_utc,
                updated_at=now_utc,
            )
            db.add(sub)
        db.commit()
        db.refresh(sub)
        return {
            "subscribed": True,
            "enabled": bool(sub.enabled),
            "preferred_hour": int(sub.preferred_hour),
            "timezone": sub.timezone,
            "last_notified_date": sub.last_notified_date,
        }

    @application.post("/api/v1/push/unsubscribe", response_model=PushStatusOut)
    def push_unsubscribe(
        payload: PushUnsubscribeIn,
        db: Session = Depends(get_db),
    ) -> dict[str, Any]:
        stmt = select(PushSubscription).where(
            PushSubscription.device_id == payload.device_id.strip()
        )
        if payload.endpoint:
            stmt = stmt.where(PushSubscription.endpoint == payload.endpoint.strip())
        rows = db.scalars(stmt).all()
        for row in rows:
            db.delete(row)
        db.commit()
        return {
            "subscribed": False,
            "enabled": False,
            "preferred_hour": 10,
            "timezone": "Europe/Istanbul",
            "last_notified_date": None,
        }

    @application.post("/api/v1/push/test", response_model=PushTestOut)
    def push_test(payload: PushTestIn, db: Session = Depends(get_db)) -> dict[str, Any]:
        cfg = vapid_holder["cfg"]
        if cfg is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Web Push sunucuda aktif degil.",
            )
        sub = db.scalar(
            select(PushSubscription)
            .where(
                PushSubscription.device_id == payload.device_id.strip(),
                PushSubscription.enabled.is_(True),
            )
            .order_by(PushSubscription.updated_at.desc(), PushSubscription.id.desc())
        )
        if sub is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Bu cihaz icin aktif bildirim aboneligi bulunamadi.",
            )
        res = send_web_push(
            sub,
            cfg,
            title="Köken — Bildirimler Aktif!",
            body="Her gün seçtiğin saatte en fazla 1 günlük yarışma hatırlatması alacaksın.",
            url="/",
            tag="koken-test",
        )
        if res == "gone":
            db.delete(sub)
            db.commit()
            return {"sent": False, "detail": "Abonelik süresi dolmuş; lütfen tekrar açın."}
        if res != "sent":
            return {"sent": False, "detail": "Bildirim şu an iletilemedi."}
        return {"sent": True, "detail": "Test bildirimi gönderildi!"}

    @application.post(
        "/api/v1/push/dispatch-daily",
        response_model=PushDispatchOut,
        dependencies=[Depends(require_admin)],
    )
    def push_dispatch_daily() -> dict[str, int]:
        return dispatch_due_notifications(session_factory, vapid_holder["cfg"])

    @application.get(
        "/api/v1/export",
        response_model=ExportOut,
        dependencies=[Depends(require_admin)],
    )
    def export_words(db: Session = Depends(get_db)) -> dict[str, Any]:
        words = get_cached_words(db)
        return {"version": __version__, "count": len(words), "words": words}

    application.state.session_factory = session_factory
    application.state.vapid_holder = vapid_holder

    return application


app = create_app()
