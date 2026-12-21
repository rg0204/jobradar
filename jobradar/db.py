"""SQLite storage for jobs and reels. One file, no server."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import ROOT

DEFAULT_DB = ROOT / "data" / "jobradar.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_kind TEXT,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    summary TEXT DEFAULT '',
    published TEXT,
    fetched_at TEXT NOT NULL,
    qualifications TEXT DEFAULT '[]',
    states TEXT DEFAULT '[]',
    salary TEXT,
    last_date TEXT,
    job_type TEXT,
    vacancies INTEGER,
    score REAL DEFAULT 0,
    used_in_reel INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notice_details (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id),
    listing_summary TEXT NOT NULL,
    checked_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    theme TEXT,
    job_ids TEXT NOT NULL,
    script TEXT NOT NULL,
    video_path TEXT,
    status TEXT NOT NULL DEFAULT 'draft',
    ig_media_id TEXT
);
"""

JSON_COLS = ("qualifications", "states")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def job_id(url: str) -> str:
    return hashlib.sha1(url.strip().encode()).hexdigest()[:16]


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _row(row: sqlite3.Row) -> dict:
    d = dict(row)
    for col in JSON_COLS:
        if col in d and d[col] is not None:
            d[col] = json.loads(d[col])
    for col in ("job_ids", "script"):
        if col in d and d[col] is not None:
            d[col] = json.loads(d[col])
    return d


def insert_job(conn, job: dict) -> bool:
    """Insert a raw job. Returns False if it was already stored."""
    jid = job_id(job["url"])
    cur = conn.execute(
        "INSERT OR IGNORE INTO jobs (id, source, source_kind, title, url, summary, published, fetched_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (jid, job["source"], job.get("source_kind"), job["title"].strip(), job["url"].strip(),
         job.get("summary", ""), job.get("published"), now()),
    )
    conn.commit()
    return cur.rowcount == 1


def update_job(conn, jid: str, **fields) -> None:
    for col in JSON_COLS:
        if col in fields:
            fields[col] = json.dumps(fields[col], ensure_ascii=False)
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), jid))
    conn.commit()


def all_jobs(conn, where: str = "1=1", params=()) -> list[dict]:
    return [_row(r) for r in conn.execute(f"SELECT * FROM jobs WHERE {where}", params)]


def reserve_reel(conn, theme: str, item_ids: list[str], script: dict, *, exam_updates: bool) -> int:
    """Claim inputs and allocate the draft ID inside the caller's transaction."""
    table = "updates" if exam_updates else "jobs"
    claimed = conn.executemany(
        f"UPDATE {table} SET used_in_reel = 1 WHERE id = ? AND used_in_reel = 0",
        [(item_id,) for item_id in item_ids],
    )
    if claimed.rowcount != len(item_ids):
        raise ValueError("Another draft already used one of the selected notices. Run again to pick fresh items.")
    cur = conn.execute(
        "INSERT INTO reels (created_at, theme, job_ids, script) VALUES (?, ?, ?, ?)",
        (now(), theme, json.dumps(item_ids), json.dumps(script, ensure_ascii=False)),
    )
    return cur.lastrowid


def update_reel(conn, rid: int, **fields) -> None:
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE reels SET {cols} WHERE id = ?", (*fields.values(), rid))
    conn.commit()


def reels(conn, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute("SELECT * FROM reels WHERE status = ? ORDER BY id", (status,))
    else:
        rows = conn.execute("SELECT * FROM reels ORDER BY id")
    return [_row(r) for r in rows]


def get_reel(conn, rid: int) -> dict | None:
    row = conn.execute("SELECT * FROM reels WHERE id = ?", (rid,)).fetchone()
    return _row(row) if row else None
