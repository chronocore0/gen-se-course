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

            for html_file in out_dir.glob("*.html"):
                content = html_file.read_text(encoding="utf-8")
                self.assertIn("CC BY-NC 4.0", content, f"Missing license footer in {html_file.name}")
                self.assertNotRegex(
                    content,
                    r'href="(?!https?://)[^"]*\.md',
                    f"Unrewritten relative .md link found in {html_file.name}",
                )


if __name__ == "__main__":
    unittest.main()
