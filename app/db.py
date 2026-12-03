"""SQLite engine + session helpers. The engine is re-creatable so tests can point at a temp DB."""
from __future__ import annotations

import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app import models  # noqa: F401  (register tables)
from app.settings import db_path

_engine = None
_lock = threading.RLock()
write_lock = threading.RLock()  # serialise rule evaluation across camera workers


def _make(path: Path):
    eng = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 30})

    @event.listens_for(eng, "connect")
    def _pragmas(conn, _rec):  # type: ignore[no-untyped-def]
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.close()

    return eng


def engine():
    global _engine
    with _lock:
        if _engine is None:
            _engine = _make(db_path())
        return _engine


def use_db(path: Path | str) -> None:
    """Switch to another database file (tests, offline harness)."""
    global _engine
    with _lock:
        if _engine is not None:
            _engine.dispose()
        _engine = _make(Path(path))


def init_db() -> None:
    SQLModel.metadata.create_all(engine())
    _add_missing_columns()


def _add_missing_columns() -> None:
    """Tiny forward-only migration: add new nullable columns (e.g. display_name) to an existing DB file."""
    from sqlalchemy import inspect, text

    eng = engine()
    insp = inspect(eng)
    with eng.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have and col.nullable:
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col.type.compile(eng.dialect)}'))


def drop_all() -> None:
    SQLModel.metadata.drop_all(engine())


@contextmanager
def session() -> Iterator[Session]:
    with Session(engine(), expire_on_commit=False) as s:
        yield s
