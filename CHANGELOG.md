# Changelog

## v0.1.0 — 2026-11-28

第一个版本。

- `watch` 守着剪贴板，文本自动入库、图片落盘（需要 pngpaste）
- SQLite FTS5 trigram 全文索引，中文也能搜；老版本 SQLite 自动退回 LIKE
- 内容哈希去重：重复复制只累加次数
- 敏感内容过滤：私钥、云服务 token、JWT、密码赋值、连接串、Luhn 校验的银行卡号
- `list` / `search` / `show` / `copy` / `pin` / `rm` / `stats` / `export`
- curses TUI：选择、搜索、收藏、删除、回车复制
- `--keep` 自动清理旧记录，收藏的永不清
