from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def new_job_id() -> str:
    return f"job_{uuid.uuid4().hex[:18]}"


class JobStore:
    """Small SQLite-backed job store with an async interface.

    The interface intentionally mirrors a future Redis/Celery store: create,
    update, get. Swap this class without touching route handlers.
    """

    _FIELDS = {
        "status",
        "step",
        "progress",
        "result_url",
        "file_size_kb",
        "duration_sec",
        "error",
        "meta_json",
        "updated_at",
    }

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    step TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    result_url TEXT,
                    file_size_kb INTEGER,
                    duration_sec REAL,
                    error TEXT,
                    meta_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at)")
            await db.commit()

    async def create(self, job_id: str, kind: str, meta: dict[str, Any] | None = None) -> None:
        now = utc_now()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO jobs (id, kind, status, step, progress, meta_json, created_at, updated_at)
                VALUES (?, ?, 'queued', 'queued', 1, ?, ?, ?)
                """,
                (job_id, kind, json.dumps(meta or {}, ensure_ascii=False), now, now),
            )
            await db.commit()

    async def update(self, job_id: str, **fields: Any) -> None:
        clean = {key: value for key, value in fields.items() if key in self._FIELDS}
        if not clean:
            return
        clean["updated_at"] = utc_now()
        assignments = ", ".join(f"{key} = ?" for key in clean)
        values = list(clean.values()) + [job_id]
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"UPDATE jobs SET {assignments} WHERE id = ?", values)
            await db.commit()

    async def get(self, job_id: str) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)) as cursor:
                row = await cursor.fetchone()
        if row is None:
            return None
        item = dict(row)
        try:
            item["meta"] = json.loads(item.pop("meta_json") or "{}")
        except json.JSONDecodeError:
            item["meta"] = {}
        return item

    async def set_meta(self, job_id: str, meta: dict[str, Any]) -> None:
        await self.update(job_id, meta_json=json.dumps(meta, ensure_ascii=False))

    async def prune(self, older_than_hours: int = 24) -> int:
        cutoff = (datetime.now(UTC) - timedelta(hours=older_than_hours)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM jobs WHERE created_at < ?", (cutoff,))
            await db.commit()
            return cursor.rowcount

    async def count_active(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'processing')"
            ) as cursor:
                row = await cursor.fetchone()
        return int(row[0]) if row else 0


def public_job(row: dict[str, Any]) -> dict[str, Any]:
    meta = row.get("meta") or {}
    spec = meta.get("spec")
    return {
        "job_id": row["id"],
        "status": row["status"],
        "step": row["step"],
        "progress": row["progress"],
        "result_url": row.get("result_url"),
        "file_size_kb": row.get("file_size_kb"),
        "duration_sec": row.get("duration_sec"),
        "error": row.get("error"),
        "spec": spec,
        "caption_text": meta.get("caption_text"),
        "source": meta.get("source"),
        "kind": row.get("kind"),
        "created_at": row.get("created_at"),
    }
