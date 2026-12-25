"""Database engine, session management, startup retry, schema migration, and JSON seeding."""

from __future__ import annotations

from collections.abc import Generator
import json
from pathlib import Path
import time

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from .models import Base, Word, tr_lower

_INSERT_CHUNK_SIZE = 1000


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


def _migrate_nullable_year_columns(engine: Engine) -> None:
    """Ensure legacy databases allow NULL for giris_yili and giris_donemi."""
    dialect = engine.dialect.name
    if dialect == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE words ALTER COLUMN giris_yili DROP NOT NULL"))
            conn.execute(text("ALTER TABLE words ALTER COLUMN giris_donemi DROP NOT NULL"))
    elif dialect == "sqlite":
        with engine.begin() as conn:
            cols = conn.execute(text("PRAGMA table_info(words)")).all()
            notnull_map = {row[1]: row[3] for row in cols}
            if notnull_map.get("giris_yili") == 1 or notnull_map.get("giris_donemi") == 1:
                conn.execute(text("ALTER TABLE words RENAME TO words_legacy_mig"))
                Base.metadata.tables["words"].create(bind=conn)
                conn.execute(
                    text(
                        "INSERT INTO words (id, kelime, kelime_lower, koken_dil, giris_yili, giris_donemi, "
                        "orijinal, anlam, aciklama, ornek_cumle, akraba_kelimeler, zorluk, kategori, kaynak) "
                        "SELECT id, kelime, kelime_lower, koken_dil, giris_yili, giris_donemi, "
                        "orijinal, anlam, aciklama, ornek_cumle, akraba_kelimeler, zorluk, kategori, kaynak "
                        "FROM words_legacy_mig"
                    )
                )
                conn.execute(text("DROP TABLE words_legacy_mig"))


def init_db(engine: Engine, session_factory: sessionmaker[Session], seed_path: Path) -> int:
    """Initialize tables, migrate nullable columns, and upsert missing words from JSON."""
    wait_for_db(engine)
    Base.metadata.create_all(bind=engine)
    _migrate_nullable_year_columns(engine)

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
            raw_year = raw.get("giris_yili")
            raw_donem = raw.get("giris_donemi")
            new_rows.append(
                Word(
                    kelime=kelime_norm,
                    kelime_lower=kelime_norm,
                    koken_dil=str(raw["koken_dil"]).strip(),
                    giris_yili=int(raw_year) if raw_year is not None else None,
                    giris_donemi=str(raw_donem).strip() if isinstance(raw_donem, str) and raw_donem.strip() else None,
                    orijinal=str(raw["orijinal"]).strip(),
                    anlam=str(raw["anlam"]).strip(),
                    aciklama=str(raw["aciklama"]).strip(),
                    ornek_cumle=str(raw.get("ornek_cumle") or "").strip(),
                    akraba_kelimeler=[str(x).strip() for x in raw.get("akraba_kelimeler", [])],
                    zorluk=int(raw["zorluk"]),
                    kategori=str(raw["kategori"]).strip(),
                    kaynak=str(raw.get("kaynak", "TDK / Wiktionary")).strip(),
                )
            )
        for i in range(0, len(new_rows), _INSERT_CHUNK_SIZE):
            chunk = new_rows[i : i + _INSERT_CHUNK_SIZE]
            db.add_all(chunk)
            db.commit()
            inserted += len(chunk)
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
