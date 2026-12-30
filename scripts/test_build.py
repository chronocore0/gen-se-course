#!/usr/bin/env python3
"""Zero-dependency unit tests for build_book.py regression checks."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_book
import check_notes


class BuildBookTests(unittest.TestCase):
    def test_escaped_pipe_in_table_stays_in_same_cell(self) -> None:
        md = (
            "| 章节 | 主题 | 时间 |\n"
            "| --- | --- | --- |\n"
            "| 三 | `Pr[token\\|context]` | 00:20:31 |\n"
        )
        html_out, _, _ = build_book.md_to_html(md)
        tds = re.findall(r"<td>(.*?)</td>", html_out, re.S)
        self.assertEqual(len(tds), 3, f"Expected 3 cells, got {len(tds)}: {tds}")
        self.assertIn("Pr[token|context]", tds[1])

    def test_relative_md_links_rewrite_to_html(self) -> None:
        self.assertIn(
            'href="glossary.html"',
            build_book.inline_md("[词表](glossary.md)"),
        )
        self.assertIn(
            'href="01_欢迎来到未来.html#附录"',
            build_book.inline_md("[附录](01_欢迎来到未来.md#附录)"),
        )
        # Encoded spaces in relative .md links must also rewrite cleanly
        self.assertIn(
            'href="08_Agent%20Native%20开发.html"',
            build_book.inline_md("[第 8 讲](08_Agent%20Native%20开发.md)"),
        )
        # External links must stay untouched
        self.assertIn(
            'href="https://jyywiki.cn/GSE/2026/lect1.md"',
            build_book.inline_md("[讲义](https://jyywiki.cn/GSE/2026/lect1.md)"),
        )

    def test_heading_slug_strips_trailing_timestamp_and_price_not_math(self) -> None:
        md = (
            "## 四、基础软件验证：CompCert 与 seL4 [00:48:40–00:51:15](https://www.bilibili.com/video/BV1LaW36WErp/?t=2920)\n\n"
            "铝锭价格从 **$4.86 跌到 $0.78**，公式 $a + b = c$ 仍保留。\n"
        )
        html_out, toc, _ = build_book.md_to_html(md)
        self.assertIn('id="四基础软件验证compcert-与-sel4"', html_out)
        self.assertEqual(toc[0][1], "四基础软件验证compcert-与-sel4")
        self.assertNotIn("math-inline\">$4.86", html_out)
        self.assertIn('<span class="math-inline">$a + b = c$</span>', html_out)

        entries = build_book.extract_search_entries(md, "12.html", "质量保障", "12")
        self.assertTrue(any(e["anchor"] == "四基础软件验证compcert-与-sel4" for e in entries))

    def test_search_index_extracts_sections(self) -> None:
        md = "# 第一讲\n引言。\n\n## 快照模型\nGit 使用快照而不是 diff。\n"
        entries = build_book.extract_search_entries(md, "01.html", "第一讲", "01")
        self.assertGreaterEqual(len(entries), 2)
        self.assertTrue(any("快照" in e["text"] and e["anchor"] == "快照模型" for e in entries))

    def test_glossary_tooltips_do_not_nest_inside_attributes(self) -> None:
        glossary = [
            ("Vibe Coding", "容易踩进焦油坑的开发方式。"),
            ("焦油坑", "越挣扎陷得越深的比喻。"),
        ]
        body = "<p>用 Vibe Coding 做原型容易陷入焦油坑。</p>"
        out = build_book.inject_glossary_tooltips(body, glossary)
        self.assertEqual(out.count('class="glossary-term"'), 2, f"Expected 2 spans, got: {out}")
        self.assertIn('data-term="焦油坑"', out)
        self.assertIn('data-href="glossary.html#term-焦油坑"', out)
        self.assertNotIn('data-tip="容易踩进<span', out)

        glossary_html = (
            "<ul>"
            "<li><strong>焦油坑</strong>：越挣扎陷得越深。</li>"
            "<li><strong><code>.i18n.yaml</code></strong>：双语文档配对契约。</li>"
            "</ul>"
        )
        anchored = build_book.inject_glossary_anchors(glossary_html)
        self.assertIn('<li id="term-焦油坑"><strong>焦油坑</strong>', anchored)
        self.assertIn('<li id="term-i18nyaml"><strong><code>.i18n.yaml</code></strong>', anchored)

    def test_glossary_tooltips_case_and_acronym_rules(self) -> None:
        glossary = [
            ("Pure Function", "纯函数。"),
            ("IR", "中间表示。"),
        ]
        body = "<p>这是 pure function 与 IR，但 ir 不应匹配。</p>"
        out = build_book.inject_glossary_tooltips(body, glossary)
        self.assertEqual(out.count('data-term="Pure Function"'), 1)
        self.assertEqual(out.count('data-term="IR"'), 1)
        self.assertIn("但 ir 不应匹配", out)

    def test_glossary_tooltips_mark_every_occurrence(self) -> None:
        glossary = [
            ("焦油坑", "越挣扎陷得越深的比喻。"),
            ("Intent", "意图。"),
            ("Spec", "规格。"),
            ("Impl", "实现。"),
        ]
        body = (
            "<p>导语里的焦油坑。</p>"
            "<h2>一、第一节</h2><p>焦油坑出现两次，第二次是焦油坑。</p>"
            "<h2>二、第二节</h2><p>新大节里的焦油坑，精确代码<code>焦油坑</code>也标，"
            "复合标签<code>Intent-Spec-Impl</code>与<code>Intent → Spec → Implementation</code>拆开各标，"
            "大小写不同<code>intent</code>也标，"
            "但长命令<code>git 焦油坑 --flag</code>与代码块<pre><code>焦油坑</code></pre>不标。</p>"
        )
        out = build_book.inject_glossary_tooltips(body, glossary)
        self.assertEqual(out.count('data-term="焦油坑"'), 5, f"Expected 5 spans (4 text + 1 exact code), got: {out}")
        self.assertEqual(out.count('data-term="Intent"'), 3, f"Expected 3 Intent spans, got: {out}")
        self.assertEqual(out.count('data-term="Spec"'), 2, f"Expected 2 Spec spans, got: {out}")
        self.assertEqual(out.count('data-term="Impl"'), 2, f"Expected 2 Impl spans, got: {out}")
        self.assertIn("<code>git 焦油坑 --flag</code>", out)
        self.assertIn("<pre><code>焦油坑</code></pre>", out)

    def test_build_outputs_footer_search_and_themes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = pathlib.Path(tmp) / "book"
            build_book.build(out_dir, site_mode=False)

            index_html = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="search-input"', index_html)
            self.assertIn('id="theme-toggle"', index_html)
            self.assertIn('class="glossary-bar"', index_html)
            self.assertIn('id="resume-card"', index_html)
            self.assertIn("上篇", index_html)
            self.assertIn("下篇", index_html)
            self.assertIn('class="topic-pill"', index_html)
            self.assertIn('class="github-corner"', index_html)
            self.assertIn("约 ", index_html)
            self.assertIn("creativecommons.org/licenses/by-nc/4.0/", index_html)

            first_lecture = next(out_dir.glob("01_*.html")).read_text(encoding="utf-8")
            self.assertIn('id="read-toggle-btn"', first_lecture)
            self.assertIn('data-lecture-num="01"', first_lecture)
            self.assertIn('class="chapter-fab chapter-fab-next"', first_lecture)
            self.assertIn('aria-label="下一讲：02 ', first_lecture)

            search_js = (out_dir / "search-index.js").read_text(encoding="utf-8")
            payload = search_js.split(" = ", 1)[1].rstrip(";\n")
            data = json.loads(payload)
            self.assertGreater(len(data), 10)

            glossary_page = (out_dir / "glossary.html").read_text(encoding="utf-8")
            glossary_ids = set(re.findall(r'id="(term-[^"]+)"', glossary_page))
            self.assertGreater(len(glossary_ids), 10)

            for html_file in out_dir.glob("*.html"):
                content = html_file.read_text(encoding="utf-8")
                self.assertIn("CC BY-NC 4.0", content, f"Missing license footer in {html_file.name}")
                self.assertNotRegex(
                    content,
                    r'href="(?!https?://)[^"]*\.md',
                    f"Unrewritten relative .md link found in {html_file.name}",
                )
                self.assertNotRegex(
                    content,
                    r'data-tip="[^"]*<span',
                    f"Nested HTML tag found inside data-tip in {html_file.name}",
                )
                self.assertNotIn(
                    '$<span class="math-inline">',
                    content,
                    f"Split $$ display math found in {html_file.name}",
                )
                for math_span in re.findall(
                    r'<span class="math-(?:inline|display)">(.*?)</span>',
                    content,
                    re.S,
                ):
                    self.assertNotIn(
                        "<",
                        math_span,
                        f"Nested HTML tag found inside math span in {html_file.name}: {math_span[:120]}",
                    )
                for anchor in re.findall(r'data-href="glossary\.html#(term-[^"]+)"', content):
                    self.assertIn(
                        anchor,
                        glossary_ids,
                        f"Dead glossary anchor #{anchor} in {html_file.name}",
                    )

    def test_site_mode_copies_assets_and_uses_root_relative_image_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = pathlib.Path(tmp) / "_site"
            build_book.build(site_dir, site_mode=True)

            self.assertTrue((site_dir / "index.html").exists())
            self.assertTrue((site_dir / "assets").is_dir())
            first_lecture = next(site_dir.glob("01_*.html")).read_text(encoding="utf-8")
            self.assertIn('src="assets/01_', first_lecture)
            self.assertNotIn('src="../assets/', first_lecture)
            self.assertIn("mermaid@11.16.1/dist/mermaid.esm.min.mjs", first_lecture)

    def test_check_notes_accepts_valid_and_rejects_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            notes = root / "notes"
            slide_dir = notes / "assets" / "01_测试讲"
            slide_dir.mkdir(parents=True)
            (slide_dir / "slide_01.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")

            valid_md = (
                "# 第 1 讲：测试讲（结构化精读）\n\n"
                "> **本讲概述**\n"
                "> 这是一段合法的本讲概述总述。\n"
                ">\n"
                "> - **核心要点**：简要说明本讲主线。\n\n"
                "- **资料来源**：\n"
                "  - 官方主页：[课程主页](https://jyywiki.cn/GSE/2026/)\n\n"
                "---\n\n"
                "## 章节导航\n\n"
                "- [一、开场](#一开场)\n\n"
                "## 一、开场 [00:01:00–00:02:00](https://www.bilibili.com/video/BV1test12345/?t=60)\n\n"
                "参考 [术语表](glossary.md#核心概念)。\n\n"
                "![第 1 页](assets/01_测试讲/slide_01.png)\n"
            )
            glossary_md = "# 课程术语表\n\n## 核心概念\n\n- **Agent**：智能体。（[第 1 讲](01_测试讲.md#一开场)）\n"
            (notes / "01_测试讲.md").write_text(valid_md, encoding="utf-8")
            (notes / "glossary.md").write_text(glossary_md, encoding="utf-8")

            errors, warnings, md_count, asset_count = check_notes.validate_notes(notes, root)
            self.assertEqual(errors, [], f"Expected valid fixture to pass, got: {errors}")
            self.assertEqual(warnings, [])
            self.assertEqual(md_count, 2)
            self.assertEqual(asset_count, 1)

            # Inject violations: private raw/ path, dead cross-file link, dead cross-file anchor, orphaned PNG
            (slide_dir / "unused.png").write_bytes(b"\x89PNG\r\n\x1a\nunused")
            bad_md = (
                valid_md
                + "\n参考 raw/01_测试讲/raw.txt 与 [缺失章节](99_不存在.md) 和 [坏锚点](glossary.md#不存在节)。\n"
            )
            (notes / "01_测试讲.md").write_text(bad_md, encoding="utf-8")

            bad_errors, _, _, _ = check_notes.validate_notes(notes, root)
            joined = "\n".join(bad_errors)
            self.assertIn("Private raw/ reference", joined)
            self.assertIn("missing linked markdown file '99_不存在.md'", joined)
            self.assertIn("dead cross-file anchor 'glossary.md#不存在节'", joined)
            self.assertIn("Orphaned asset", joined)

    def test_blockquote_renders_nested_unordered_list(self) -> None:
        md = (
            "> **本讲概述**\n"
            "> 总体描述段落。\n"
            ">\n"
            "> - **做法一**：说明原因，\n"
            ">   折行续写应留在同一条内。\n"
            "> - **做法二**：说明原因。\n"
        )
        html_out, _, _ = build_book.md_to_html(md)
        self.assertIn('<blockquote class="callout overview">', html_out)
        self.assertIn("<p><strong>本讲概述</strong></p><p>总体描述段落。</p>", html_out)
        self.assertIn(
            "<ul><li><strong>做法一</strong>：说明原因， 折行续写应留在同一条内。</li>"
            "<li><strong>做法二</strong>：说明原因。</li></ul>",
            html_out,
        )
        self.assertNotIn("<p>- ", html_out)

        # Plain-text search snippets must strip blockquote list markers
        snippet = build_book.plain_text_from_md(md)
        self.assertNotIn(" - ", snippet)
        self.assertIn("做法一", snippet)

        # Mentioning 本讲概述 on a later line must not trigger overview styling
        normal_q = "> 课堂笔记。\n> 详见上文“本讲概述”。\n"
        normal_html, _, _ = build_book.md_to_html(normal_q)
        self.assertIn('<blockquote class="callout">', normal_html)
        self.assertNotIn('callout overview', normal_html)

    def test_check_notes_validates_multiline_overview_rules(self) -> None:
        def run_with_overview(overview_block: str) -> tuple[list[str], list[str]]:
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                notes = root / "notes"
                slide_dir = notes / "assets" / "01_测试讲"
                slide_dir.mkdir(parents=True)
                md = (
                    "# 第 1 讲：测试讲（结构化精读）\n\n"
                    f"{overview_block}\n\n"
                    "- **资料来源**：\n"
                    "  - 官方主页：[课程主页](https://jyywiki.cn/GSE/2026/)\n\n"
                    "---\n\n"
                    "## 章节导航\n\n"
                    "- [一、开场](#一开场)\n\n"
                    "## 一、开场 [00:01:00–00:02:00](https://www.bilibili.com/video/BV1test12345/?t=60)\n"
                )
                (notes / "01_测试讲.md").write_text(md, encoding="utf-8")
                errors, warnings, _, _ = check_notes.validate_notes(notes, root)
                return errors, warnings

        # Valid bullet-list overview passes cleanly
        ok_errors, ok_warnings = run_with_overview(
            "> **本讲概述**\n"
            "> 一句话主线总述。\n"
            ">\n"
            "> - **要点一**：简要说明。\n"
            "> - **要点二**：简要说明。"
        )
        self.assertEqual(ok_errors, [])
        self.assertEqual(ok_warnings, [])

        # Skipping summary line (starting directly with '> - ') fails
        errs, _ = run_with_overview("> **本讲概述**\n> - **要点一**：漏了总述。")
        self.assertTrue(any("non-list line" in e for e in errs), errs)

        # Numbered list inside overview fails
        errs, _ = run_with_overview("> **本讲概述**\n> 一句话总述。\n>\n> 1. 编号要点。")
        self.assertTrue(any("numbered lists" in e for e in errs), errs)

        # Missing empty '>' separator before bullets fails
        errs, _ = run_with_overview("> **本讲概述**\n> 一句话总述。\n> - **要点一**：紧贴总述。")
        self.assertTrue(any("empty '>' line" in e for e in errs), errs)

        # Nested bullet inside overview fails
        errs, _ = run_with_overview("> **本讲概述**\n> 一句话总述。\n>\n> - **要点一**：说明。\n>   - 子要点。")
        self.assertTrue(any("flat '> - ' bullets" in e for e in errs), errs)

        # Single-paragraph overview without bullet points fails in Phase 2
        errs, _ = run_with_overview("> **本讲概述**\n> 只有一段总述没有圆点列表。")
        self.assertTrue(any("must include '> - **锚点**：...'" in e for e in errs), errs)

        # Bullet missing bold anchor prefix fails
        errs, _ = run_with_overview("> **本讲概述**\n> 一句话总述。\n>\n> - 缺少加粗锚点的要点。")
        self.assertTrue(any("bold anchor" in e for e in errs), errs)

        # Overly long bullet-list overview triggers warning (not error)
        long_errs, long_warns = run_with_overview(
            "> **本讲概述**\n> 一句话总述。\n>\n> - **要点**：" + ("这是一段过长的概述文字" * 60)
        )
        self.assertEqual(long_errs, [])
        self.assertTrue(any("> 550" in w for w in long_warns), long_warns)

    def test_math_spans_preserve_display_delimiters_and_skip_glossary_tooltips(self) -> None:
        md = (
            "条件概率 $\\Pr[\\text{token}\\mid\\text{context}]$。\n\n"
            "$$\\text{program} \\sim P(\\cdot \\mid \\text{intent, context, conventions})$$\n"
        )
        html_out, _, _ = build_book.md_to_html(md)
        glossary = [
            ("Context", "上下文。"),
            ("Intent", "意图。"),
        ]
        annotated = build_book.inject_glossary_tooltips(html_out, glossary)
        self.assertIn(
            '<span class="math-inline">$\\Pr[\\text{token}\\mid\\text{context}]$</span>',
            annotated,
        )
        self.assertIn(
            '<span class="math-display">$$\\text{program} \\sim P(\\cdot \\mid \\text{intent, context, conventions})$$</span>',
            annotated,
        )
        self.assertNotIn('$<span class="math-inline">', annotated)
        self.assertNotIn('class="glossary-term"', annotated)


if __name__ == "__main__":
    unittest.main()
