# clipnest 🔐


[![test](https://github.com/AAAAyano206/clipnest/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/clipnest/actions/workflows/test.yml)
[![release](https://github.com/AAAAyano206/clipnest/actions/workflows/release.yml/badge.svg)](https://github.com/AAAAyano206/clipnest/actions/workflows/release.yml)
macOS 的剪贴板管家：后台把复制过的文字收进一只 SQLite 窝里，全文搜索（中文也能搜）、收藏常用片段、图片自动落盘，密码类内容自动跳过。

```
$ clipnest list
    7 📌   11/28 22:41  月月的购物清单：番茄、鸡蛋、牛奶、猫粮
    8      11/28 22:40  git rebase -i HEAD~3  squash 最近三个提交
    6      11/28 22:39  https://github.com/AAAAyano206/ledger-cat

$ clipnest search 番茄
    7 📌   11/28 22:41  月月的购物清单：番茄、鸡蛋、牛奶、猫粮
```

## 特点

- **中文可搜**：SQLite FTS5 的 `trigram` 分词，搜「番茄」「评审」都能命中；老 SQLite 没有 trigram 时自动退回 `LIKE`。
- **去重不刷屏**：同样内容重复复制只累加复制次数，不会塞满一堆重复条目。
- **密码不进门**：私钥、AWS/GitHub/Slack/OpenAI 的 token、JWT、`password=` 赋值、数据库连接串、Luhn 校验通过的银行卡号，默认直接跳过并提示原因。
- **图片也收**：装了 [`pngpaste`](https://github.com/jcsalterego/pngpaste)（`brew install pngpaste`）就能把剪贴板里的图片存进 `~/.clipnest/blobs/`。
- **TUI**：`↑↓` 选、`/` 搜、`Enter` 放回剪贴板、`p` 收藏、`d` 删除。
- 纯标准库，Python 3.9+，数据只在本机。

## 用法

```bash
clipnest watch            # 后台记录剪贴板（或装 launchd 常驻）
clipnest search 发票      # 中英文全文搜索
clipnest list --pinned    # 只看收藏
```

## 安装

```bash
pipx install git+https://github.com/AAAAyano206/clipnest
# 或者
uv tool install git+https://github.com/AAAAyano206/clipnest
```

想要图片支持：`brew install pngpaste`。

## 快速开始

```bash
clipnest watch                 # 前台守着剪贴板，Ctrl-C 收工
clipnest list -n 20            # 最近 20 条
clipnest search 会议           # 全文搜索
clipnest show 12               # 看全文
clipnest copy 12               # 放回剪贴板
clipnest pin 12                # 收藏，不会被自动清理
clipnest tui                   # 界面里挑
clipnest stats                 # 一共多少条、占用多少
clipnest export -o dump.txt    # 全部导出
```

`watch` 的参数：`-i 0.6` 轮询间隔、`--once` 只读一次、`--no-filter` 关掉敏感过滤、`--max-size` 文本上限（默认 1 MB）、`--keep 5000` 只保留最近 5000 条未收藏记录（0 表示不限）。

## 后台常驻（launchd）

新建 `~/Library/LaunchAgents/dev.clipnest.watch.plist`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>dev.clipnest.watch</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/你/.local/bin/clipnest</string>
    <string>watch</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardErrorPath</key><string>/tmp/clipnest.err.log</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/dev.clipnest.watch.plist
```

## 命令

| 命令 | 作用 |
| --- | --- |
| `clipnest init` | 建库（一般不用手动跑，其他命令会自动建） |
| `clipnest watch` | 盯着剪贴板（见上面的参数） |
| `clipnest list [-n N] [--pinned]` | 最近记录 / 只看收藏 |
| `clipnest search 关键词 [-n N]` | 全文搜索，别名 `find` |
| `clipnest show <id>` | 看全文和元信息 |
| `clipnest copy <id>` | 放回剪贴板 |
| `clipnest pin <id>` / `unpin <id>` | 收藏 / 取消收藏 |
| `clipnest rm <id>` | 删除 |
| `clipnest stats` | 条数、收藏数、复制次数、占用空间 |
| `clipnest export [-o 文件]` | 导出成纯文本 |
| `clipnest tui` | curses 界面 |

全局参数：`--db 路径`（默认 `~/.clipnest/clips.db`）、`--no-color`。

## 数据放在哪

- 数据库：`~/.clipnest/clips.db`（SQLite，FTS5 索引就在同一个文件里）
- 图片：`~/.clipnest/blobs/<sha>.png`
- 没有任何网络请求，也不会上传。

想清空：删掉 `~/.clipnest/` 目录即可。

## 开发

```
clipnest/
├── db.py        # SQLite + FTS5（trigram）与去重
├── filter.py    # 敏感内容识别（含 Luhn 银行卡校验）
├── backends.py  # pbpaste/pbcopy/pngpaste 封装
├── watch.py     # 读一次剪贴板 → 过滤 → 落库
├── tui.py       # curses 界面
└── cli.py       # 命令行
```

```bash
uv venv && uv pip install -e ".[dev]"
pytest        # 18 个测试
```

## 发版

```bash
git push origin main
git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0
```

Release 工作流会跑测试、构建 wheel/sdist 并创建 Release。

## License

MIT
