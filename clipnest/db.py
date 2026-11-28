"""SQLite 存储 + FTS5 全文索引（trigram，中文也能搜）。"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import sqlite3
from typing import Dict, List, Optional, Tuple


class ClipError(RuntimeError):
    """剪贴板相关的错误。"""


SCHEMA = """
CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hash TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL DEFAULT 'text',
    body TEXT NOT NULL DEFAULT '',
    path TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    pinned INTEGER NOT NULL DEFAULT 0,
    hits INTEGER NOT NULL DEFAULT 1,
    size INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_clips_updated ON clips(updated_at DESC);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS clips_fts USING fts5(
    body, content='clips', content_rowid='id', tokenize='trigram'
);
CREATE TRIGGER IF NOT EXISTS clips_ai AFTER INSERT ON clips BEGIN
    INSERT INTO clips_fts(rowid, body) VALUES (new.id, new.body);
END;
CREATE TRIGGER IF NOT EXISTS clips_ad AFTER DELETE ON clips BEGIN
    INSERT INTO clips_fts(clips_fts, rowid, body) VALUES ('delete', old.id, old.body);
END;
CREATE TRIGGER IF NOT EXISTS clips_au AFTER UPDATE OF body ON clips BEGIN
    INSERT INTO clips_fts(clips_fts, rowid, body) VALUES ('delete', old.id, old.body);
    INSERT INTO clips_fts(rowid, body) VALUES (new.id, new.body);
END;
"""


def default_db() -> str:
    return os.path.join(os.path.expanduser("~"), ".clipnest", "clips.db")


def default_blobs_dir() -> str:
    return os.path.join(os.path.expanduser("~"), ".clipnest", "blobs")


def now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connect(path: Optional[str] = None) -> sqlite3.Connection:
    target = path or default_db()
    parent = os.path.dirname(os.path.abspath(target))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        conn.executescript(FTS_SCHEMA)
    except sqlite3.OperationalError:
        # 老版本 SQLite 没有 trigram，退回 LIKE 搜索
        pass
    conn.commit()
    return conn


def has_fts(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT name FROM sqlite_master WHERE name = 'clips_fts'").fetchone()
    return row is not None


def digest(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def put(
    conn: sqlite3.Connection,
    body: str,
    kind: str = "text",
    path: str = "",
    source: str = "",
) -> Tuple[int, bool]:
    """存一条；同内容重复复制只加 hits 和时间。返回 (id, 是否新建)。"""
    body = body or ""
    key = digest(body) if body else "%s:%s" % (kind, path)
    stamp = now_iso()
    row = conn.execute("SELECT id FROM clips WHERE hash = ?", (key,)).fetchone()
    if row:
        conn.execute(
            "UPDATE clips SET hits = hits + 1, updated_at = ? WHERE id = ?", (stamp, row["id"])
        )
        conn.commit()
        return int(row["id"]), False
    cur = conn.execute(
        "INSERT INTO clips (hash, kind, body, path, source, size, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (key, kind, body, path, source, len(body.encode("utf-8")), stamp, stamp),
    )
    conn.commit()
    return int(cur.lastrowid or 0), True


def get(conn: sqlite3.Connection, clip_id: int) -> Optional[sqlite3.Row]:
    return conn.execute("SELECT * FROM clips WHERE id = ?", (int(clip_id),)).fetchone()


def list_clips(
    conn: sqlite3.Connection, limit: int = 30, pinned: Optional[bool] = None
) -> List[sqlite3.Row]:
    sql = "SELECT * FROM clips"
    args: List[object] = []
    if pinned is True:
        sql += " WHERE pinned = 1"
    elif pinned is False:
        sql += " WHERE pinned = 0"
    sql += " ORDER BY pinned DESC, updated_at DESC LIMIT ?"
    args.append(int(limit))
    return list(conn.execute(sql, args))


def search(conn: sqlite3.Connection, query: str, limit: int = 30) -> List[sqlite3.Row]:
    query = (query or "").strip()
    if not query:
        return list_clips(conn, limit)
    if has_fts(conn) and len(query) >= 3:
        try:
            sql = (
                "SELECT c.* FROM clips_fts f JOIN clips c ON c.id = f.rowid "
                "WHERE clips_fts MATCH ? ORDER BY c.pinned DESC, c.updated_at DESC LIMIT ?"
            )
            escaped = '"%s"' % query.replace('"', '""')
            rows = list(conn.execute(sql, (escaped, int(limit))))
            if rows:
                return rows
        except sqlite3.OperationalError:
            pass
    like = "%%%s%%" % query
    return list(
        conn.execute(
            "SELECT * FROM clips WHERE body LIKE ? ORDER BY pinned DESC, updated_at DESC LIMIT ?",
            (like, int(limit)),
        )
    )


def set_pinned(conn: sqlite3.Connection, clip_id: int, pinned: bool) -> bool:
    cur = conn.execute("UPDATE clips SET pinned = ? WHERE id = ?", (1 if pinned else 0, int(clip_id)))
    conn.commit()
    return cur.rowcount > 0


def remove(conn: sqlite3.Connection, clip_id: int) -> bool:
    cur = conn.execute("DELETE FROM clips WHERE id = ?", (int(clip_id),))
    conn.commit()
    return cur.rowcount > 0


def stats(conn: sqlite3.Connection) -> Dict[str, int]:
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(hits), 0) AS hits, "
        "COALESCE(SUM(size), 0) AS size, COALESCE(SUM(pinned), 0) AS pinned FROM clips"
    ).fetchone()
    return {
        "count": int(row["n"]),
        "hits": int(row["hits"]),
        "size": int(row["size"]),
        "pinned": int(row["pinned"]),
    }


def trim(conn: sqlite3.Connection, keep: int) -> int:
    """只保留最近 keep 条未 pin 的记录。"""
    ids = [
        row["id"]
        for row in conn.execute(
            "SELECT id FROM clips WHERE pinned = 0 ORDER BY updated_at DESC LIMIT -1 OFFSET ?",
            (int(keep),),
        )
    ]
    for clip_id in ids:
        conn.execute("DELETE FROM clips WHERE id = ?", (clip_id,))
    conn.commit()
    return len(ids)
