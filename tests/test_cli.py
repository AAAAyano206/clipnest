import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clipnest import db
from clipnest.cli import main


def seed(path):
    conn = db.connect(path)
    db.put(conn, "git rebase 的三种用法")
    db.put(conn, "today's smoothie recipe")
    conn.close()


def test_list_and_search(tmp_path, capsys):
    path = str(tmp_path / "c.db")
    seed(path)
    assert main(["list", "--db", path, "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "smoothie" in out
    assert main(["search", "rebase", "--db", path]) == 0
    assert "rebase" in capsys.readouterr().out


def test_search_miss_returns_1(tmp_path, capsys):
    path = str(tmp_path / "c.db")
    seed(path)
    assert main(["search", "没有的东西", "--db", path]) == 1
    capsys.readouterr()


def test_show_pin_rm(tmp_path, capsys):
    path = str(tmp_path / "c.db")
    seed(path)
    assert main(["show", "1", "--db", path]) == 0
    assert "rebase" in capsys.readouterr().out
    assert main(["pin", "1", "--db", path]) == 0
    capsys.readouterr()
    assert main(["list", "--pinned", "--db", path]) == 0
    assert "rebase" in capsys.readouterr().out
    assert main(["rm", "1", "--db", path]) == 0
    capsys.readouterr()
    assert main(["show", "1", "--db", path]) == 2
    assert "没有" in capsys.readouterr().err


def test_stats_and_export(tmp_path, capsys):
    path = str(tmp_path / "c.db")
    seed(path)
    assert main(["stats", "--db", path]) == 0
    assert "2" in capsys.readouterr().out
    out = tmp_path / "dump.txt"
    assert main(["export", "--db", path, "-o", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "rebase" in text and "smoothie" in text


def test_bad_id(tmp_path, capsys):
    path = str(tmp_path / "c.db")
    seed(path)
    assert main(["show", "abc", "--db", path]) == 2
    assert "数字" in capsys.readouterr().err


def test_version(capsys):
    try:
        main(["--version"])
    except SystemExit:
        pass
