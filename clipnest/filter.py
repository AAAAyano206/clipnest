"""敏感内容识别：宁可漏一点，也别把密码收进历史。"""

from __future__ import annotations

import re
from typing import Optional

_RULES = (
    ("私钥", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS 密钥", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("OpenAI key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("密码赋值", re.compile(r"(?i)\b(password|passwd|pwd|secret|token)\s*[:=]\s*\S{4,}")),
    ("连接串", re.compile(r"(?i)\b(mysql|postgres|postgresql|mongodb|redis)://[^\s]+:[^\s]+@")),
)

_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _luhn(number: str) -> bool:
    digits = [int(ch) for ch in number if ch.isdigit()]
    if len(digits) < 13:
        return False
    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def looks_secret(text: str) -> Optional[str]:
    """命中敏感模式时返回原因，否则 None。"""
    if not text:
        return None
    for name, pattern in _RULES:
        if pattern.search(text):
            return name
    for match in _CARD_CANDIDATE.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19 and _luhn(digits):
            return "银行卡号"
    return None


def preview(text: str, width: int = 60) -> str:
    flat = " ".join((text or "").split())
    return flat[:width] + ("…" if len(flat) > width else "")
