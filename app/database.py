"""Database engine, session management, startup retry, and JSON seeding."""

from __future__ import annotations

from collections.abc import Generator
import json
from pathlib import Path
import time

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from .models import Base, Word, tr_lower


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine configured for PostgreSQL or SQLite."""
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if database_url != "sqlite:///:memory:" and database_url.startswith("sqlite:///"):
            db_file = Path(database_url[len("sqlite:///"):])
            db_file.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a configured sessionmaker bound to the engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def wait_for_db(engine: Engine, retries: int = 15, delay_seconds: float = 1.0) -> None:
    """Wait for database readiness (useful while PostgreSQL starts in Compose)."""
    last_exc: Exception | None = None
    for _ in range(retries):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(delay_seconds)
    if last_exc is not None:
        raise last_exc


def init_db(engine: Engine, session_factory: sessionmaker[Session], seed_path: Path) -> int:
    """Initialize tables and upsert any missing words from the JSON seed file."""
    wait_for_db(engine)
    Base.metadata.create_all(bind=engine)

    if not seed_path.exists():
        return 0

    items = json.loads(seed_path.read_text(encoding="utf-8"))
    inserted = 0
    with session_factory() as db:
        existing_keys = set(db.scalars(select(Word.kelime_lower)).all())
        new_rows: list[Word] = []
        for raw in items:
            kelime_norm = tr_lower(str(raw["kelime"]).strip())
            if kelime_norm in existing_keys:
                continue
            existing_keys.add(kelime_norm)
            new_rows.append(
                Word(
                    kelime=kelime_norm,
                    kelime_lower=kelime_norm,
                    koken_dil=str(raw["koken_dil"]).strip(),
                    giris_yili=int(raw["giris_yili"]),
                    giris_donemi=str(raw["giris_donemi"]).strip(),
                    orijinal=str(raw["orijinal"]).strip(),
                    anlam=str(raw["anlam"]).strip(),
                    aciklama=str(raw["aciklama"]).strip(),
                    ornek_cumle=str(raw["ornek_cumle"]).strip(),
                    akraba_kelimeler=[str(x).strip() for x in raw.get("akraba_kelimeler", [])],
                    zorluk=int(raw["zorluk"]),
                    kategori=str(raw["kategori"]).strip(),
                    kaynak=str(raw.get("kaynak", "TDK / Wiktionary")).strip(),
                )
            )
        if new_rows:
            db.add_all(new_rows)
            db.commit()
            inserted = len(new_rows)
    return inserted


def get_db_dependency(
    session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Yield a database session per request."""
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
