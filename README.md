# 生成式软件工程（2026 秋）精读电子书

[![在线阅读](https://img.shields.io/badge/在线阅读-GitHub_Pages-4f5bd5?logo=githubpages&logoColor=white)](https://chronocore0.github.io/gen-se-course/)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?logo=python&logoColor=white)
[![Code License: MIT](https://img.shields.io/badge/code-MIT-2ea44f)](LICENSE)
[![Content License: CC BY-NC 4.0](https://img.shields.io/badge/notes-CC_BY--NC_4.0-lightgrey)](https://creativecommons.org/licenses/by-nc/4.0/)

> **直接在线阅读**：[https://chronocore0.github.io/gen-se-course/](https://chronocore0.github.io/gen-se-course/)

南京大学蒋炎岩老师《[生成式软件工程（2026 秋季学期）](https://jyywiki.cn/GSE/2026/)》全 18 讲的课堂实录精读与静态阅读站，按上课原话整理，附跨讲术语表与 B 站原视频时间戳直跳。

## 预览

**电子书架首页**（18 讲一屏全览，支持专题高亮与本地阅读进度；点击截图直达在线阅读）：

[![电子书架首页预览](docs/preview-home.jpg)](https://chronocore0.github.io/gen-se-course/)

**章节阅读页**（左侧目录 + 术语悬停释义 + B 站时间戳直链 + 上下讲翻页）：

[![章节阅读页预览](docs/preview-reader.jpg)](https://chronocore0.github.io/gen-se-course/01_%E6%AC%A2%E8%BF%8E%E6%9D%A5%E5%88%B0%E6%9C%AA%E6%9D%A5.html)

<details>
<summary>展开查看：课程术语表预览（全课 131 条高频术语速查）</summary>

[![课程术语表预览](docs/preview-glossary.jpg)](https://chronocore0.github.io/gen-se-course/glossary.html)

</details>

## 适合怎么用

- **正文严格忠于课堂实录**：只记录课堂实际讲授内容；课后修订讲义的新增部分与课堂未讲 PPT 统一隔离在各讲**附录**中，不混杂、不脑补。
- **配合原视频与官方讲义**：每节附 B 站可点击时间戳直链，高频术语悬停即看释义，适合追课复盘、查漏补缺与快速检索。
- **核心入口**：全部 18 讲 Markdown 源码在 [`notes/`](notes/)（含 [课程术语表](notes/glossary.md)）；整理规范见 [SKILL.md](SKILL.md)，协作边界见 [AGENTS.md](AGENTS.md)。

## 本地构建与预览

构建、校验与回归测试仅依赖 **Python 3.10+ 标准库**（无需安装第三方 Python 包；网页端数学公式与 Mermaid 流程图通过 jsDelivr CDN 按需加载）：

```bash
python scripts/check_notes.py          # 校验章节规范、图片引用、隐私边界与时间戳
python scripts/test_build.py -v        # 运行构建回归测试
python scripts/build_book.py           # 生成至 notes/book/，双击 index.html 即可打开
python -m http.server -d notes 8000    # 如需跨页保存阅读进度，访问 http://localhost:8000/book/
```

如需生成包含静态资源的独立部署目录，运行 `python scripts/build_book.py --site _site`。

## 勘误与反馈

如果你在阅读时发现听写偏差、概念表述问题、时间戳偏移或排版错误，欢迎直接提 [Issue](https://github.com/chronocore0/gen-se-course/issues) 或发起 PR（PR 会自动运行规范校验与构建测试）。

## 许可与合规说明

- **原创工具与规范**：本仓库的静态站点构建器、校验脚本、回归测试（[`scripts/`](scripts/)）与 [SKILL.md](SKILL.md) 采用 [MIT License](LICENSE)。
- **课程内容整理**：课程官网 `jyywiki.cn`（讲义与幻灯片）页脚声明采用 **[CC BY-NC 4.0（知识共享 署名—非商业性使用 4.0 国际许可协议）](https://creativecommons.org/licenses/by-nc/4.0/)**；B 站视频回放另遵循对应平台版权与使用条款。注：`CC BY-NC 4.0` 限制商业用途，属于内容许可协议而非 OSI 开源协议。本仓库仅作非商业学习与结构化整理记录，不包含原始字幕或完整官方幻灯片文件。
