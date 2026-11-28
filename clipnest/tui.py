"""一个很小的 curses 界面：上下选、输入过滤、回车复制。"""

from __future__ import annotations

import curses
from typing import List, Optional

from . import db
from .filter import preview

HELP = "↑↓/jk 选择 · / 搜索 · Enter 复制 · p pin · d 删除 · q 退出"


def fetch(conn, query: str, limit: int = 200):
    if query:
        return list(db.search(conn, query, limit))
    return list(db.list_clips(conn, limit))


def _draw(stdscr, conn, state) -> None:
    stdscr.erase()
    height, width = stdscr.getmaxyx()
    header = "clipnest · %s" % (state["query"] or "全部")
    stdscr.addnstr(0, 0, header, width - 1, curses.A_BOLD)
    rows = state["rows"]
    if state["cursor"] >= len(rows):
        state["cursor"] = max(0, len(rows) - 1)
    offset = state["offset"]
    visible = height - 5
    if state["cursor"] < offset:
        offset = state["cursor"]
    if state["cursor"] >= offset + visible:
        offset = state["cursor"] - visible + 1
    state["offset"] = max(0, offset)
    for index, row in enumerate(rows[offset : offset + visible]):
        y = index + 2
        marker = "▶" if offset + index == state["cursor"] else " "
        pin = "📌" if row["pinned"] else "  "
        stamp = (row["updated_at"] or "")[5:16]
        text = preview(row["body"] or row["path"] or "", max(10, width - 32))
        line = "%s %s%5d %s %s" % (marker, pin, row["id"], stamp, text)
        attr = curses.A_REVERSE if offset + index == state["cursor"] else curses.A_NORMAL
        stdscr.addnstr(y, 0, line, width - 1, attr)
    stdscr.addnstr(height - 2, 0, HELP, width - 1, curses.A_DIM)
    stdscr.addnstr(height - 1, 0, "> " + state["input"], width - 1)
    stdscr.move(height - 1, min(width - 1, 2 + len(state["input"])))
    stdscr.refresh()


def run(conn, backend) -> Optional[int]:
    """跑界面；返回被复制的 clip id（没复制返回 None）。"""
    copied: List[Optional[int]] = [None]

    def loop(stdscr):
        curses.curs_set(1)
        stdscr.keypad(True)
        state = {"query": "", "input": "", "rows": fetch(conn, ""), "cursor": 0, "offset": 0}
        while True:
            _draw(stdscr, conn, state)
            key = stdscr.getch()
            if key in (ord("q"), 27):
                return
            elif key in (curses.KEY_ENTER, 10, 13):
                if state["rows"]:
                    row = state["rows"][state["cursor"]]
                    backend.write(row["body"] or "")
                    copied[0] = int(row["id"])
                    return
            elif key in (curses.KEY_UP, ord("k")):
                state["cursor"] = max(0, state["cursor"] - 1)
            elif key in (curses.KEY_DOWN, ord("j")):
                state["cursor"] = min(len(state["rows"]) - 1, state["cursor"] + 1)
            elif key in (ord("p"),):
                if state["rows"]:
                    row = state["rows"][state["cursor"]]
                    db.set_pinned(conn, int(row["id"]), not bool(row["pinned"]))
                    state["rows"] = fetch(conn, state["query"])
            elif key in (ord("d"),):
                if state["rows"]:
                    row = state["rows"][state["cursor"]]
                    db.remove(conn, int(row["id"]))
                    state["rows"] = fetch(conn, state["query"])
            elif key in (ord("/"),):
                curses.echo()
                stdscr.move(len(state["rows"]) + 3, 0)
                try:
                    query = stdscr.getstr().decode("utf-8", "replace").strip()
                finally:
                    curses.noecho()
                state["query"] = query
                state["rows"] = fetch(conn, query)
                state["cursor"] = 0
            elif key in (curses.KEY_BACKSPACE, 127, 8):
                state["input"] = state["input"][:-1]

    curses.wrapper(loop)
    return copied[0]
