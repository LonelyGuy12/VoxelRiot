"""SQLite engine management, PRAGMA tuning, and schema migrations."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from voxelriot.database.models import Base, SchemaMigrationRecord

MIGRATIONS: list[tuple[str, str]] = [
    ("0001_initial", "Create initial 14 VoxelRiot core tables"),
    ("0002_voxelriot_2_0", "Add AI usage, provider state, visual QA, and benchmark tables"),
]


class DatabaseManager:
    """Manages SQLAlchemy engine, WAL pragmas, and transactional sessions."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        if database_url.startswith("sqlite:///"):
            db_file = Path(database_url.removeprefix("sqlite:///"))
            if str(db_file) != ":memory:":
                db_file.parent.mkdir(parents=True, exist_ok=True)

        self.engine: Engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False} if database_url.startswith("sqlite") else {},
            future=True,
        )

        if database_url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA synchronous=NORMAL;")
                cursor.execute("PRAGMA foreign_keys=ON;")
                cursor.execute("PRAGMA busy_timeout=5000;")
                cursor.close()

        self._session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )

    def init_db(self) -> None:
        """Create tables and record idempotent schema migrations."""
        Base.metadata.create_all(self.engine)
        with self.session() as db:
            for version, desc in MIGRATIONS:
                existing = db.get(SchemaMigrationRecord, version)
                if existing is None:
                    db.add(SchemaMigrationRecord(version=version, description=desc))

    def health_check(self) -> bool:
        """Verify database connectivity via a lightweight query."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a transactional SQLAlchemy session with automatic commit/rollback."""
        db = self._session_factory()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def dispose(self) -> None:
        self.engine.dispose()
