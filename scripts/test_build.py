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
        # External links must stay untouched
        self.assertIn(
            'href="https://jyywiki.cn/GSE/2026/lect1.md"',
            build_book.inline_md("[讲义](https://jyywiki.cn/GSE/2026/lect1.md)"),
        )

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

        glossary_html = "<ul><li><strong>焦油坑</strong>：越挣扎陷得越深。</li></ul>"
        anchored = build_book.inject_glossary_anchors(glossary_html)
        self.assertIn('<li id="term-焦油坑"><strong>焦油坑</strong>', anchored)

    def test_build_outputs_footer_search_and_themes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = pathlib.Path(tmp) / "book"
            build_book.build(out_dir, site_mode=False)

            index_html = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="search-input"', index_html)
            self.assertIn('id="theme-select"', index_html)
            self.assertIn("creativecommons.org/licenses/by-nc/4.0/", index_html)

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
                for anchor in re.findall(r'data-href="glossary\.html#(term-[^"]+)"', content):
                    self.assertIn(
                        anchor,
                        glossary_ids,
                        f"Dead glossary anchor #{anchor} in {html_file.name}",
                    )


if __name__ == "__main__":
    unittest.main()
