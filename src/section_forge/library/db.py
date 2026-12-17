"""SQLite connection, schema and small helpers for the Section Library."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 2   # 2: section_vector also holds 'expressive' (library/expressive.py)


def data_dir() -> Path:
    return Path(os.environ.get("SF_DATA", "data"))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def short_id(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


class Library:
    """Thin wrapper over the SQLite file. Use as a context manager or call close()."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else data_dir()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "library.db")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
            self.db.executescript(resources.files("section_forge.library").joinpath("schema.sql").read_text(encoding="utf-8"))
            self._migrate()
            self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            self.db.commit()

    def _migrate(self) -> None:
        """v1 → v2: SQLite can't alter a CHECK constraint, so rebuild section_vector with the new kinds, keeping every row."""
        sql = self.db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='section_vector'").fetchone()[0]
        if "'expressive'" in sql:
            return
        self.db.executescript("""
            BEGIN;
            ALTER TABLE section_vector RENAME TO section_vector_v1;
            CREATE TABLE section_vector (
              section_id  TEXT NOT NULL REFERENCES section(id) ON DELETE CASCADE,
              kind        TEXT NOT NULL CHECK (kind IN ('visual','structure','content','expressive')),
              vec         BLOB NOT NULL,
              PRIMARY KEY (section_id, kind)
            );
            INSERT INTO section_vector SELECT section_id, kind, vec FROM section_vector_v1;
            DROP TABLE section_vector_v1;
            COMMIT;""")

    def __enter__(self) -> "Library":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    # ---- paths ----
    def rel(self, path: str | Path) -> str:
        p = Path(path).resolve()
        try:
            return p.relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return p.as_posix()

    def abs(self, rel: str | None) -> str | None:
        if not rel:
            return None
        p = Path(rel)
        return str(p if p.is_absolute() else (self.root / p).resolve())

    # ---- vectors ----
    def put_vector(self, section_id: str, kind: str, vec: np.ndarray) -> None:
        self.db.execute("INSERT OR REPLACE INTO section_vector VALUES (?,?,?)",
                        (section_id, kind, np.asarray(vec, dtype=np.float32).tobytes()))

    def vectors(self, kind: str, ids: list[str] | None = None) -> dict[str, np.ndarray]:
        q = "SELECT section_id, vec FROM section_vector WHERE kind = ?"
        rows = self.db.execute(q, (kind,)).fetchall()
        out = {r["section_id"]: np.frombuffer(r["vec"], dtype=np.float32) for r in rows}
        return {i: out[i] for i in ids if i in out} if ids is not None else out

    # ---- rows ----
    def section(self, section_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM section WHERE id = ?", (section_id,)).fetchone()
        return decode(r) if r else None

    def source(self, source_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM source_site WHERE id = ?", (source_id,)).fetchone()
        return decode(r) if r else None


JSON_COLS = {"outline", "tags", "lists", "archetype_sequence", "section_ids", "source_ids", "operators", "token_profile"}


def decode(row: sqlite3.Row) -> dict:
    d = dict(row)
    for k in JSON_COLS & d.keys():
        if isinstance(d[k], str):
            d[k] = json.loads(d[k])
    for k in [k for k, v in d.items() if isinstance(v, bytes)]:
        d.pop(k)
    return d
