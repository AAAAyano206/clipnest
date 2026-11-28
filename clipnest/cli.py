"""命令行入口。"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import List, Optional

from . import __version__, db
from .backends import MacBackend
from .filter import preview
from .watch import capture


class ClipError(RuntimeError):
    """命令行可预期的错误。"""


def _color_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _paint(text: str, code: str, enabled: bool) -> str:
    return "\033[%sm%s\033[0m" % (code, text) if enabled else text


def _parse_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ClipError("ID 要是数字：%s" % value)


def _time_short(stamp: str) -> str:
    stamp = stamp or ""
    return stamp[5:16].replace("-", "/")


def _row_line(row, color: bool, width: int = 64) -> str:
    pin = "📌" if row["pinned"] else "  "
    kind = row["kind"]
    icon = "🖼 " if kind == "image" else "  "
    body = row["body"] if kind == "text" else os.path.basename(row["path"] or "")
    text = preview(body, width)
    head = "%5d %s%s %s " % (row["id"], pin, icon, _time_short(row["updated_at"]))
    if row["pinned"]:
        return _paint(head + text, "36", color)
    return head + text


def cmd_init(args) -> int:
    conn = db.connect(args.db)
    conn.close()
    print("窝搭好了：%s" % (args.db or db.default_db()))
    return 0


def cmd_list(args) -> int:
    conn = db.connect(args.db)
    rows = db.list_clips(conn, args.limit, pinned=True if args.pinned else None)
    color = _color_enabled(args.no_color)
    if not rows:
        print("还没有记录。先跑 `clipnest watch` 吧喵。")
        return 0
    for row in rows:
        print(_row_line(row, color))
    conn.close()
    return 0


def cmd_search(args) -> int:
    conn = db.connect(args.db)
    rows = db.search(conn, " ".join(args.query), args.limit)
    color = _color_enabled(args.no_color)
    if not rows:
        print("没搜到「%s」。" % " ".join(args.query))
        return 1
    for row in rows:
        print(_row_line(row, color))
    conn.close()
    return 0


def cmd_show(args) -> int:
    conn = db.connect(args.db)
    row = db.get(conn, _parse_id(args.id))
    if not row:
        raise ClipError("没有 #%s 这条记录" % args.id)
    print("id      %d" % row["id"])
    print("时间    %s" % row["updated_at"])
    print("类型    %s" % row["kind"])
    if row["pinned"]:
        print("收藏    📌")
    if row["kind"] == "image":
        print("路径    %s" % row["path"])
    print("-" * 60)
    print(row["body"])
    conn.close()
    return 0


def cmd_copy(args) -> int:
    conn = db.connect(args.db)
    row = db.get(conn, _parse_id(args.id))
    if not row:
        raise ClipError("没有 #%s 这条记录" % args.id)
    backend = MacBackend()
    if not backend.available():
        raise ClipError("复制需要 macOS 的 pbcopy")
    text = row["body"] or ""
    if not backend.write(text):
        raise ClipError("写剪贴板失败")
    db.put(conn, text, source="copy-back")
    print("已复制 #%d：%s" % (row["id"], preview(text, 50)))
    conn.close()
    return 0


def cmd_pin(args, pinned: bool) -> int:
    conn = db.connect(args.db)
    if not db.set_pinned(conn, _parse_id(args.id), pinned):
        raise ClipError("没有 #%s 这条记录" % args.id)
    print("%s #%s" % ("📌 收藏" if pinned else "取消收藏", args.id))
    conn.close()
    return 0


def cmd_rm(args) -> int:
    conn = db.connect(args.db)
    if not db.remove(conn, _parse_id(args.id)):
        raise ClipError("没有 #%s 这条记录" % args.id)
    print("删掉 #%s 了" % args.id)
    conn.close()
    return 0


def cmd_stats(args) -> int:
    conn = db.connect(args.db)
    data = db.stats(conn)
    print("🐣 一共 %d 条 · 收藏 %d · 被复制 %d 次 · 占用 %.1f KB"
          % (data["count"], data["pinned"], data["hits"], data["size"] / 1024.0))
    print("数据库：%s" % (args.db or db.default_db()))
    conn.close()
    return 0


def cmd_export(args) -> int:
    conn = db.connect(args.db)
    rows = db.list_clips(conn, 100000)
    if not rows:
        print("还没有记录。")
        return 0
    lines: List[str] = []
    for row in rows:
        lines.append("=" * 60)
        lines.append("#%d · %s · %s%s" % (row["id"], row["updated_at"], row["kind"],
                                          " · pinned" if row["pinned"] else ""))
        lines.append(row["body"] or row["path"] or "")
    text = "\n".join(lines) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("导出好了：%s" % args.output)
    else:
        sys.stdout.write(text)
    conn.close()
    return 0


def cmd_watch(args) -> int:
    if args.backend == "mac" and not MacBackend.available():
        raise ClipError("watch 需要 macOS（pbpaste/pbcopy）")
    conn = db.connect(args.db)
    backend = MacBackend()
    blobs = db.default_blobs_dir()
    last_note = ""
    print("守着剪贴板… Ctrl-C 收工 (=ↀωↀ=)✧")
    try:
        while True:
            clip_id, note = capture(conn, backend, blobs,
                                    skip_secrets=not args.no_filter,
                                    max_text=args.max_size)
            if note != last_note and note in ("new",) and clip_id is not None:
                row = db.get(conn, clip_id)
                print("✂️  #%d  %s" % (clip_id, preview(row["body"] if row["kind"] == "text"
                                                         else row["path"], 56)))
            elif note.startswith("skipped"):
                print("🔒 跳过一条（%s）" % note.split(":", 1)[1], file=sys.stderr)
            elif note in ("too-large",):
                print("📦 太大，跳过了", file=sys.stderr)
            last_note = note
            if args.once:
                return 0
            if args.keep > 0:
                db.trim(conn, args.keep)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n收工，晚安喵 ( ˘ω˘ )")
        return 0


def cmd_tui(args) -> int:
    from . import tui

    conn = db.connect(args.db)
    backend = MacBackend()
    if not backend.available():
        raise ClipError("TUI 需要 macOS 的 pbcopy")
    copied = tui.run(conn, backend)
    if copied:
        print("已复制 #%d" % copied)
    conn.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clipnest", description="把剪贴板里的碎片收进一个能搜的窝。")
    parser.add_argument("--version", action="version", version="clipnest %s" % __version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=argparse.SUPPRESS, help="数据库路径（默认 ~/.clipnest/clips.db）")
    common.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="不要颜色")
    parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    parser.add_argument("--no-color", dest="no_color", action="store_true", default=argparse.SUPPRESS,
                        help=argparse.SUPPRESS)

    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("init", parents=[common], help="初始化数据库")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("watch", parents=[common], help="盯着剪贴板")
    p.add_argument("-i", "--interval", type=float, default=0.6, help="轮询间隔（秒）")
    p.add_argument("--once", action="store_true", help="只读一次")
    p.add_argument("--no-filter", action="store_true", help="不过滤敏感内容")
    p.add_argument("--max-size", type=int, default=1_000_000, help="超过这个字节数的文本跳过")
    p.add_argument("--keep", type=int, default=5000, help="只保留最近 N 条未收藏记录，0 表示不限")
    p.add_argument("--backend", default="mac", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("list", parents=[common], help="最近的记录")
    p.add_argument("-n", "--limit", type=int, default=30)
    p.add_argument("--pinned", action="store_true", help="只看收藏")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("search", parents=[common], aliases=["find"], help="全文搜索")
    p.add_argument("query", nargs="+")
    p.add_argument("-n", "--limit", type=int, default=30)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("show", parents=[common], help="看全文")
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("copy", parents=[common], help="把某条放回剪贴板")
    p.add_argument("id")
    p.set_defaults(func=cmd_copy)

    p = sub.add_parser("pin", parents=[common], help="收藏")
    p.add_argument("id")
    p.set_defaults(func=lambda args: cmd_pin(args, True))

    p = sub.add_parser("unpin", parents=[common], help="取消收藏")
    p.add_argument("id")
    p.set_defaults(func=lambda args: cmd_pin(args, False))

    p = sub.add_parser("rm", parents=[common], help="删掉一条")
    p.add_argument("id")
    p.set_defaults(func=cmd_rm)

    p = sub.add_parser("stats", parents=[common], help="统计")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("export", parents=[common], help="导出成文本")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("tui", parents=[common], help="curses 界面")
    p.set_defaults(func=cmd_tui)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "db"):
        args.db = None
    if not hasattr(args, "no_color"):
        args.no_color = False
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args) or 0)
    except ClipError as exc:
        print("出错：%s" % exc, file=sys.stderr)
        return 2
    except db.ClipError as exc:
        print("出错：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
