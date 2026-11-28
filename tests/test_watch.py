import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clipnest import db
from clipnest.backends import SequenceBackend
from clipnest.watch import capture


def test_capture_text(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    backend = SequenceBackend([{"kind": "text", "body": "笔记：买番茄"}])
    clip_id, note = capture(conn, backend, str(tmp_path / "blobs"))
    assert note == "new" and clip_id == 1
    row = db.get(conn, clip_id)
    assert row["body"] == "笔记：买番茄"
    conn.close()


def test_capture_skips_secret(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    backend = SequenceBackend([{"kind": "text", "body": "password=hunter2"}])
    clip_id, note = capture(conn, backend, str(tmp_path / "blobs"))
    assert clip_id is None
    assert note == "skipped:密码赋值"
    conn.close()


def test_capture_image_saved(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    backend = SequenceBackend([{"kind": "image", "data": b"\x89PNG\r\n\x1a\nfake"}])
    clip_id, note = capture(conn, backend, str(tmp_path / "blobs"))
    assert note == "new"
    row = db.get(conn, clip_id)
    assert row["kind"] == "image"
    assert os.path.getsize(row["path"]) > 0
    conn.close()


def test_capture_empty(tmp_path):
    conn = db.connect(str(tmp_path / "c.db"))
    assert capture(conn, SequenceBackend([None]), str(tmp_path / "b")) == (None, "empty")
    conn.close()
