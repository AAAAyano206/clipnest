"""把剪贴板内容收进窝：去重、过滤敏感信息、图片落盘。"""

from __future__ import annotations

import hashlib
import os
from typing import Dict, Optional, Tuple

from . import db
from .filter import looks_secret

MAX_TEXT = 1_000_000


def save_blob(blobs_dir: str, data: bytes) -> str:
    os.makedirs(blobs_dir, exist_ok=True)
    name = hashlib.sha256(data).hexdigest()[:24] + ".png"
    path = os.path.join(blobs_dir, name)
    if not os.path.exists(path):
        with open(path, "wb") as fh:
            fh.write(data)
    return path


def capture(
    conn,
    backend,
    blobs_dir: str,
    skip_secrets: bool = True,
    max_text: int = MAX_TEXT,
) -> Tuple[Optional[int], str]:
    """读一次剪贴板并保存。返回 (clip_id, 说明)。"""
    payload = backend.read()
    if not payload:
        return None, "empty"
    kind = str(payload.get("kind") or "text")
    if kind == "image":
        data = payload.get("data") or b""
        if not isinstance(data, bytes) or not data:
            return None, "empty"
        path = save_blob(blobs_dir, data)
        clip_id, created = db.put(conn, path, kind="image", path=path, source="clipboard")
        return clip_id, "new" if created else "seen"
    body = str(payload.get("body") or "")
    if not body.strip():
        return None, "empty"
    if len(body) > max_text:
        return None, "too-large"
    if skip_secrets:
        reason = looks_secret(body)
        if reason:
            return None, "skipped:%s" % reason
    clip_id, created = db.put(conn, body, source="clipboard")
    return clip_id, "new" if created else "seen"
