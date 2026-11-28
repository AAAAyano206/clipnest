import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clipnest import db


def test_put_dedupe_and_hits(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    first, created = db.put(conn, "hello world")
    assert created
    second, created2 = db.put(conn, "hello world")
    assert second == first and not created2
    row = db.get(conn, first)
    assert row["hits"] == 2
    conn.close()


def test_search_english_and_chinese(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    db.put(conn, "SELECT * FROM users WHERE id = 1")
    db.put(conn, "咱今天想吃麻辣烫")
    assert db.search(conn, "users")[0]["body"].startswith("SELECT")
    assert "麻辣烫" in db.search(conn, "麻辣烫")[0]["body"]
    assert db.search(conn, "no-such-token") == []
    conn.close()


def test_pin_rm_stats_trim(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    a, _ = db.put(conn, "one")
    b, _ = db.put(conn, "two")
    assert db.set_pinned(conn, a, True)
    assert [r["body"] for r in db.list_clips(conn, 10)] == ["one", "two"]
    assert [r["body"] for r in db.list_clips(conn, 10, pinned=True)] == ["one"]
    assert db.stats(conn)["pinned"] == 1
    assert db.remove(conn, b)
    assert db.stats(conn)["count"] == 1
    conn.close()


def test_trim_keeps_pinned(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    for index in range(6):
        db.put(conn, "text %d" % index)
    db.set_pinned(conn, 1, True)
    db.trim(conn, 2)
    assert db.stats(conn)["count"] == 3
    conn.close()
