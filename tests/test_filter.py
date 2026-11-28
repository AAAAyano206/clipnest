import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clipnest import filter


def test_secrets_detected():
    assert filter.looks_secret("-----BEGIN OPENSSH PRIVATE KEY-----") == "私钥"
    assert filter.looks_secret("AKIAABCDEFGHIJKLMNOP") == "AWS 密钥"
    assert filter.looks_secret("token: ghp_" + "a" * 20) == "GitHub token"
    assert filter.looks_secret('password="hunter2"') == "密码赋值"
    assert filter.looks_secret("mysql://root:pass@localhost/db") == "连接串"


def test_plain_text_ok():
    assert filter.looks_secret("今天的晚饭是番茄炒蛋") is None
    assert filter.looks_secret("https://example.com/a?b=1") is None


def test_card_luhn():
    assert filter.looks_secret("4111 1111 1111 1111") == "银行卡号"
    assert filter.looks_secret("4111 1111 1111 1112") is None


def test_preview():
    assert filter.preview("a\nb  c", 10) == "a b c"
    assert filter.preview("x" * 80, 10) == "x" * 10 + "…"
