# AGENTS.md

本仓库存放南京大学《生成式软件工程》（2026 秋）的公开精读电子书源文件与零依赖静态电子书生成器。

## 目录边界

- **`raw/`**：私有原始资料（字幕、下载的原课件、临时稿），已在 `.gitignore` 中忽略——**严禁提交到 Git，严禁将本地路径或 `raw/` 文件名写入 `notes/`**。
- **`notes/`**：公开内容，仅包含结构化精读 `*.md`、`glossary.md` 及实际被引用的核心 PPT 截图（`notes/assets/`）。
- **`notes/book/` 与 `_site/`**：静态网页构建产物，**不要提交到 Git**（由 GitHub Actions 自动构建发布）。
- 严禁提交密钥或个人凭据。

## 常用命令

```bash
python scripts/check_notes.py       # 校验章节合规性、图片引用、时间戳格式与隐私边界
python scripts/test_build.py -v     # 修改 build_book.py 后运行回归测试
python scripts/build_book.py        # 本地预览（输出至 notes/book/）
python scripts/build_book.py --site _site # 生成可独立部署的静态站点（含 assets/）
```

## 工作约定

- **整理新讲次前，先完整阅读 `SKILL.md`**，严格遵守其中的命名、模板、零脑补与附录隔离规范。
- **每次执行任何 Git 操作（`add`、`commit`、`push`、`restore`、`reset`、`checkout`、`merge` 等）前，先逐个文件检查变化**：解释是否符合最佳实践、原因及相关 Git 概念，确认后再执行。
- 提交保持原子化、意图单一，优先使用 `Conventional Commits`（如 `docs(lect04): add structured reading`）。
- 每次修改 `notes/*.md` 或 `notes/glossary.md` 后，依次运行 `python scripts/check_notes.py` 与 `python scripts/build_book.py`；修改 `scripts/build_book.py` 后额外运行 `python scripts/test_build.py -v`。
- 引用课程内容时保留官网链接、`CC BY-NC 4.0` 协议链接（`https://creativecommons.org/licenses/by-nc/4.0/`）及改动说明，勿将其表述为 OSI 开源协议。
