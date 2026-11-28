"""剪贴板后端：真机用 macOS 的 pbpaste/pbcopy，测试用假的。"""

from __future__ import annotations

import shutil
import subprocess
from typing import Dict, List, Optional


class ClipboardBackend:
    """读一次剪贴板，返回 {'kind': 'text'|'image', ...} 或 None。"""

    def read(self) -> Optional[Dict[str, object]]:
        raise NotImplementedError

    def write(self, text: str) -> bool:
        raise NotImplementedError


class MacBackend(ClipboardBackend):
    """macOS：文本用 pbpaste/pbcopy；图片用可选的 pngpaste。"""

    @staticmethod
    def available() -> bool:
        return shutil.which("pbpaste") is not None

    def read(self) -> Optional[Dict[str, object]]:
        if not shutil.which("pbpaste"):
            return None
        proc = subprocess.run(["pbpaste"], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            return {"kind": "text", "body": proc.stdout}
        if shutil.which("pngpaste"):
            shot = subprocess.run(["pngpaste", "-"], capture_output=True)
            if shot.returncode == 0 and shot.stdout:
                return {"kind": "image", "data": shot.stdout}
        return None

    def write(self, text: str) -> bool:
        if not shutil.which("pbcopy"):
            return False
        proc = subprocess.run(["pbcopy"], input=text.encode("utf-8"))
        return proc.returncode == 0


class SequenceBackend(ClipboardBackend):
    """按顺序吐数据的假后端，测试和演示用。"""

    def __init__(self, reads: Optional[List[Optional[Dict[str, object]]]] = None):
        self.reads = list(reads or [])
        self.writes: List[str] = []

    def read(self) -> Optional[Dict[str, object]]:
        if not self.reads:
            return None
        return self.reads.pop(0)

    def write(self, text: str) -> bool:
        self.writes.append(text)
        return True


def get_backend(name: str = "mac") -> ClipboardBackend:
    if name == "mac":
        return MacBackend()
    raise ValueError("未知后端：%s" % name)
