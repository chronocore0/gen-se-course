# 生成式软件工程（2026 秋）精读电子书

[![Online Reading](https://img.shields.io/badge/在线阅读-GitHub_Pages-4f5bd5?logo=githubpages&logoColor=white)](https://chronocore0.github.io/gen-se-course/)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-2ea44f)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/course_content-CC_BY--NC_4.0-lightgrey)](https://creativecommons.org/licenses/by-nc/4.0/)

> **在线阅读**：[https://chronocore0.github.io/gen-se-course/](https://chronocore0.github.io/gen-se-course/)

南京大学蒋炎岩老师《[生成式软件工程（2026 秋季学期）](https://jyywiki.cn/GSE/2026/)》的结构化精读电子书（严格忠于课堂实录，附带零依赖静态阅读器）。

> **署名与合规说明**：课程官网 `jyywiki.cn` 页面（讲义与幻灯片）页脚声明采用 **[CC BY-NC 4.0（知识共享 署名—非商业性使用 4.0 国际许可协议）](https://creativecommons.org/licenses/by-nc/4.0/)**；B 站视频回放另遵循对应平台版权与使用条款。注：`CC BY-NC 4.0` 限制商业用途，属于内容许可协议而非严格意义上的开源协议。本仓库仅作非商业学习与结构化整理记录，不包含原始字幕或完整官方幻灯片文件；正文严格忠于课堂实录，课后修订讲义的增量内容与课堂未讲页均隔离在各讲**附录**中。

## 预览

| 电子书架首页（18 讲一屏全览） | 章节阅读页（悬浮释义 + 已读状态 + 上下讲翻页） | 课程术语表（分类速查） |
| :---: | :---: | :---: |
| ![电子书架首页预览](docs/preview-home.jpg) | ![章节阅读页预览](docs/preview-reader.jpg) | ![课程术语表预览](docs/preview-glossary.jpg) |

*全 18 讲完结版界面截图。*

## 项目定位与特点

- **严格忠于课堂实录**：正文只记录课堂实际讲授内容，课后修订讲义增量与课堂未讲页统一隔离在每讲**附录**中，不混杂、不脑补。
- **零依赖、开箱即用**：构建器、校验器与回归测试全部基于 Python 3.10+ 标准库，无需安装浏览器自动化、ASR 或复杂依赖即可复现构建。
- **可追溯、重克制**：每讲仅精选核心 PPT 图页（非全量堆图），搭配 B 站可点击时间戳直链与跨讲术语表悬停解释。
- **工程化规范闭环**：内置 [AGENTS.md](AGENTS.md) 边界约定、[SKILL.md](SKILL.md) 四步整理规范、`scripts/check_notes.py` 隐私/合规自动校验、`scripts/test_build.py` 回归测试与 GitHub Pages CI 自动发布。

## 目录结构

```text
.
├── notes/                  # 可公开的结构化精读章节
│   ├── 01_欢迎来到未来.md
│   ├── 02_提示词与上下文工程.md
│   ├── 03_版本管理1.md
│   ├── 04_版本管理2.md
│   ├── 05_软件工程的来龙去脉.md
│   ├── 06_需求和架构1.md
│   ├── 07_需求和架构2.md
│   ├── 08_Agent Native 开发.md
│   ├── 09_DeepSeek Harness.md
│   ├── 10_软件的演化.md
│   ├── 11_软件质量保障1.md
│   ├── 12_软件质量保障2.md
│   ├── 13_软件分析工具.md
│   ├── 14_软件发布与运维.md
│   ├── 15_开源软件与生态.md
│   ├── 16_软件工程的未来.md
│   ├── 17_人因软件工程.md
│   ├── 18_课程总结.md
│   ├── glossary.md         # 统一课程术语表
│   └── assets/             # 仅保留正文与附录实际引用的核心 PPT 截图
├── docs/                   # README 预览截图
├── scripts/                # 零依赖构建、校验与回归测试脚本
│   ├── build_book.py       # 静态电子书生成器
│   ├── reader.css          # 主题与页面样式
│   ├── reader.js           # 主题、阅读进度、专题高亮、搜索与术语弹窗交互
│   ├── check_notes.py      # 章节质量与合规自动校验
│   └── test_build.py       # 构建回归测试（标准库 unittest）
├── AGENTS.md               # 仓库边界、常用命令与协作约定
├── SKILL.md                # 精读电子书整理规范（可复用的 Agent Skill）
├── .github/workflows/      # GitHub Actions 自动构建并发布到 GitHub Pages
└── .gitignore              # 严格屏蔽私有 raw/ 与本地构建产物
```

## 本地构建与预览电子书

零额外 Python 依赖（Python 3.10+ 即可）：

```bash
# 1. 校验章节规范、图片引用、隐私边界与时间戳格式
python scripts/check_notes.py

# 2. 运行构建回归测试
python scripts/test_build.py -v

# 3. 本地构建（输出至 notes/book/，直接双击 notes/book/index.html 即可打开）
python scripts/build_book.py
# 如需跨页同步阅读进度，建议以 notes/ 为根目录启动本地服务并访问 http://localhost:8000/book/
# （也可先执行下方 --site _site 再运行 python -m http.server -d _site 8000）
python -m http.server -d notes 8000

# 4. 生成可独立部署的站点目录（输出至 _site/，含 index.html 与 assets/）
python scripts/build_book.py --site _site
```

网页版支持：**上下篇 9+9 满格书架与专题高亮、全站常驻实时搜索（`Ctrl/⌘ + K` 或 `/`）、本地阅读进度（`localStorage` 续读、滚动自动已读、单讲取消与重置）、左侧可折叠目录、左下/右下悬浮上下讲翻页、浅色蓝靛雾紫 / 深色护眼双模式切换、GitHub 角标、B 站时间戳直跳徽章、PPT 图片 Lightbox 全屏放大、术语悬停提示、Mermaid 流程图与 KaTeX 公式**。构建时会自动把相对 `.md` 链接转为 `.html`，确保本地 Markdown、GitHub 源码页、本地预览与 GitHub Pages 四处链接均有效。
