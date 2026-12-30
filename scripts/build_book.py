#!/usr/bin/env python3
"""Build a local static HTML videobook from notes/*.md with zero Python dependencies."""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "notes"
BOOK_DIR = NOTES_DIR / "book"


def slugify(text: str) -> str:
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    plain = re.sub(r"[`*_~]", "", plain)
    plain = re.sub(r"\s+", "-", plain.strip().lower())
    plain = re.sub(r"[^\w\u4e00-\u9fff-]", "", plain)
    return plain or "section"


def inline_md(text: str, bv: str | None = None, img_prefix: str = "../") -> str:
    """Convert inline markdown safely while preserving math and code spans."""
    placeholders: list[str] = []

    def stash(raw: str) -> str:
        idx = len(placeholders)
        placeholders.append(raw)
        return f"\x00PH{idx}\x00"

    # Inline code (prevent timestamp ranges from wrapping mid-range)
    def code_repl(m: re.Match[str]) -> str:
        val = m.group(1)
        if re.match(r"^\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?$", val.strip()):
            return stash(f'<code class="ts-range">{html.escape(val)}</code>')
        return stash(f"<code>{html.escape(val)}</code>")

    text = re.sub(r"`([^`]+)`", code_repl, text)
    # Display math $$...$$ (must run before single-$ inline math)
    text = re.sub(
        r"(?<!\\)\$\$(.+?)(?<!\\)\$\$",
        lambda m: stash(f'<span class="math-display">$${html.escape(m.group(1))}$$</span>'),
        text,
    )
    # Inline math $...$ (ignore escaped \$ and spans containing CJK text like price ranges)
    text = re.sub(
        r"(?<!\\)\$([^$\n\u4e00-\u9fff]+?)(?<!\\)\$",
        lambda m: stash(f'<span class="math-inline">${html.escape(m.group(1))}$</span>'),
        text,
    )
    # Images ![alt](src)
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)]+)\)",
        lambda m: stash(render_img(m.group(1), m.group(2), img_prefix)),
        text,
    )
    # Links [label](url) — style Bilibili timestamp links as pills
    def link_repl(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        esc_url = html.escape(url, quote=True)
        esc_label = html.escape(label)
        if "bilibili.com/video/" in url and "?t=" in url:
            return stash(
                f'<a class="ts-pill" href="{esc_url}" target="_blank" rel="noopener" title="跳转到 B 站原视频对应时间点">▶ {esc_label}</a>'
            )
        if url.startswith("#"):
            target_id = slugify(url[1:])
            return stash(f'<a href="#{html.escape(target_id, quote=True)}">{esc_label}</a>')
        if not url.startswith(("http://", "https://", "mailto:")) and ".md" in url:
            md_path_part, sep, frag = url.partition("#")
            if md_path_part.endswith(".md"):
                new_url = md_path_part[:-3] + ".html"
                if sep:
                    new_url += "#" + slugify(frag)
                return stash(f'<a href="{html.escape(new_url, quote=True)}">{esc_label}</a>')
        target = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        return stash(f'<a href="{esc_url}"{target}>{esc_label}</a>')

    text = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\(([^)]+)\)", link_repl, text)

    # Escape remaining HTML
    text = html.escape(text)
    # Bold & italic
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)

    # Restore placeholders
    for idx, val in enumerate(placeholders):
        text = text.replace(f"\x00PH{idx}\x00", val)
    return text


def render_img(alt: str, src: str, img_prefix: str = "../") -> str:
    adj_src = src
    if not src.startswith(("http://", "https://", "/", "../")):
        adj_src = img_prefix + src
    esc_src = html.escape(adj_src, quote=True)
    esc_alt = html.escape(alt)
    return (
        f'<figure class="slide-card">'
        f'<img src="{esc_src}" alt="{esc_alt}" loading="lazy" class="zoomable">'
        f'<figcaption>{esc_alt} · 点击放大</figcaption>'
        f"</figure>"
    )


def md_to_html(md: str, bv: str | None = None, img_prefix: str = "../") -> tuple[str, list[tuple[int, str, str]], str]:
    lines = md.splitlines()
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    title = ""
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        stripped = ln.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code / mermaid block
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            buf: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # consume closing ```
            code = "\n".join(buf)
            if lang == "mermaid":
                out.append(f'<div class="mermaid-wrap"><pre class="mermaid">{html.escape(code)}</pre></div>')
            else:
                out.append(
                    f'<pre class="code-block"><code class="lang-{html.escape(lang)}">{html.escape(code)}</code></pre>'
                )
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            raw_h = hm.group(2).strip()
            plain_h = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\([^)]+\)", r"\1", raw_h)
            plain_h = re.sub(r"[`*_]", "", plain_h).strip()
            toc_h = re.sub(
                r"(?:[\s、，,]+\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?)+\s*$",
                "",
                plain_h,
            ).strip()
            hid = slugify(toc_h or plain_h)
            if lvl == 1 and not title:
                title = plain_h
            if lvl in (2, 3):
                toc.append((lvl, hid, toc_h or plain_h))
            out.append(f'<h{lvl} id="{html.escape(hid, quote=True)}">{inline_md(raw_h, bv, img_prefix)}</h{lvl}>')
            i += 1
            continue

        # Standalone image line
        if re.match(r"^!\[[^\]]*\]\([^)]+\)$", stripped):
            out.append(inline_md(stripped, bv, img_prefix))
            i += 1
            continue

        # Blockquote (group consecutive > lines, supporting inline bullet lists)
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            inner_html: list[str] = []
            li_buf: list[str] = []

            def flush_q_list() -> None:
                if li_buf:
                    inner_html.append(
                        "<ul>"
                        + "".join(f"<li>{inline_md(item, bv, img_prefix)}</li>" for item in li_buf)
                        + "</ul>"
                    )
                    li_buf.clear()

            for ql in q_lines:
                s = ql.strip()
                if not s:
                    flush_q_list()
                    continue
                lm = re.match(r"^[-*]\s+(.*)$", s)
                if lm:
                    li_buf.append(lm.group(1).strip())
                elif li_buf and ql[:1].isspace():
                    li_buf[-1] += " " + s
                else:
                    flush_q_list()
                    inner_html.append(f"<p>{inline_md(s, bv, img_prefix)}</p>")
            flush_q_list()
            first_non_empty = next((ql.strip() for ql in q_lines if ql.strip()), "")
            is_overview = any(k in first_non_empty for k in ("本讲概述", "5 行速览"))
            cls = "callout overview" if is_overview else "callout"
            out.append(f'<blockquote class="{cls}">{"".join(inner_html)}</blockquote>')
            continue

        # Markdown table
        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:\-|]+\|[\s:\-|]*$", lines[i + 1].strip()):
            def split_row(r: str) -> list[str]:
                r = r.strip()
                if r.startswith("|"):
                    r = r[1:]
                if r.endswith("|") and not r.endswith(r"\|"):
                    r = r[:-1]
                parts = re.split(r"(?<!\\)\|", r)
                return [c.strip().replace(r"\|", "|") for c in parts]

            headers = split_row(stripped)
            i += 2  # skip header + separator
            rows: list[list[str]] = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{inline_md(h, bv, img_prefix)}</th>" for h in headers)
            tbody = ""
            for r in rows:
                cells = "".join(f"<td>{inline_md(c, bv, img_prefix)}</td>" for c in r)
                tbody += f"<tr>{cells}</tr>"
            out.append(f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>')
            continue

        # Unordered or ordered list (with simple 2-space nesting)
        if re.match(r"^(\s*)([-*]|\d+\.)\s+", ln):
            def parse_list(start_i: int) -> tuple[str, int]:
                items: list[str] = []
                base_indent = len(lines[start_i]) - len(lines[start_i].lstrip())
                ordered = bool(re.match(r"^\s*\d+\.\s+", lines[start_i]))
                tag = "ol" if ordered else "ul"
                idx = start_i
                while idx < n:
                    cur = lines[idx]
                    if not cur.strip():
                        break
                    m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", cur)
                    if not m:
                        break
                    indent = len(m.group(1))
                    if indent < base_indent:
                        break
                    if indent > base_indent:
                        sub_html, idx = parse_list(idx)
                        if items:
                            items[-1] = items[-1][:-5] + sub_html + "</li>"
                        else:
                            items.append(f"<li>{sub_html}</li>")
                        continue
                    items.append(f"<li>{inline_md(m.group(3).strip(), bv, img_prefix)}</li>")
                    idx += 1
                return f"<{tag}>{''.join(items)}</{tag}>", idx

            list_html, i = parse_list(i)
            out.append(list_html)
            continue

        # Paragraph
        p_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", ">", "```", "- ", "* "))
                or re.match(r"^\d+\.\s+", nxt)
                or re.match(r"^!\[", nxt)
                or re.match(r"^-{3,}$", nxt)
            ):
                break
            p_lines.append(nxt)
            i += 1
        out.append(f"<p>{inline_md(' '.join(p_lines), bv, img_prefix)}</p>")

    return "\n".join(out), toc, title



def _load_sections(path: pathlib.Path) -> dict[str, str]:
    """Load named /* @@NAME@@ */ sections from a static CSS/JS asset file."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^/\*\s*@@([A-Z_]+)@@\s*\*/\s*$", text)
    return {parts[i]: parts[i + 1].strip() + "\n" for i in range(1, len(parts), 2)}


_SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
_CSS = _load_sections(_SCRIPTS_DIR / "reader.css")
_JS = _load_sections(_SCRIPTS_DIR / "reader.js")
THEMES_CSS = _CSS["THEMES"]
READER_CSS = _CSS["READER"]
INDEX_CSS = _CSS["INDEX"]
SEARCH_CSS = _CSS["SEARCH"]
FOOTER_CSS = _CSS["FOOTER"]
THEME_JS = _JS["THEME"]
PROGRESS_JS = _JS["PROGRESS"]
INDEX_JS = _JS["INDEX"]
READER_JS = _JS["READER"]
SEARCH_JS = _JS["SEARCH"]

THEME_TOGGLE_HTML = """<button class="theme-toggle" id="theme-toggle" type="button" aria-label="切换浅色或深色阅读模式" title="切换为深色护眼模式">
  <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
  <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
</button>"""

READ_TOGGLE_HTML = '<button class="btn read-toggle-btn" id="read-toggle-btn" type="button" aria-pressed="false" title="手动将本讲标为已读"><span class="read-icon" aria-hidden="true">○</span><span class="read-label-long">标为已读</span></button>'

PARTS_CONFIG = [
    {
        "id": 1,
        "badge": "上篇",
        "title": "构建与工程基础",
        "range": "01–09",
        "topics": [
            ("m1", "导论与协作 · 01–04"),
            ("m2", "需求与架构 · 05–07"),
            ("m3", "Agent 开发 · 08–09"),
        ],
    },
    {
        "id": 2,
        "badge": "下篇",
        "title": "演化、质量与宏大视野",
        "range": "10–18",
        "topics": [
            ("m4", "演化与质量 · 10–13"),
            ("m5", "发布与生态 · 14–15"),
            ("m6", "未来与总结 · 16–18"),
        ],
    },
]

LECTURE_META: dict[str, tuple[int, str, str]] = {
    "01": (1, "m1", "LLM 到 Agent 演进 · 课程定位与 Policy"),
    "02": (1, "m1", "上下文 Token 序列 · 可验证性与 CoT 约束"),
    "03": (1, "m1", "Virtually Implement · Git 快照核心模型"),
    "04": (1, "m1", "分叉合并思维 · Jujutsu 与 Agent 并行协作"),
    "05": (1, "m2", "MVP 与硬件抽象 · 瀑布模型与数据依赖图"),
    "06": (1, "m2", "需求爆炸与焦油坑 · 汉诺塔微型架构"),
    "07": (1, "m2", "本质与附带复杂性 · 层次抽象与可生长架构"),
    "08": (1, "m3", "Intent→Spec→Impl · 极简 ReAct 与 Ralph Loop"),
    "09": (1, "m3", "150 行循环演化 · 受限与自由的架构平衡"),
    "10": (2, "m4", "Review 与时间维度 · SWE-bench 到 Taste-bench"),
    "11": (2, "m4", "Fault/Error/Failure · 架构优先、测试与断言"),
    "12": (2, "m4", "Single Source of Truth · Hoare 逻辑与 TLA+"),
    "13": (2, "m4", "人类 RSI · 形式语义、覆盖率插装与概率验证"),
    "14": (2, "m5", "跨平台发布流水线 · localhost 到证书信任链"),
    "15": (2, "m5", "开源倒金字塔 · GitHub/浏览器生态与包管理"),
    "16": (2, "m6", "复杂性容器 · 能力溢出与 Just-in-Time 软件"),
    "17": (2, "m6", "留痕审计与 Token 分配 · 层级与扁平幻觉"),
    "18": (2, "m6", "失效的评价尺子 · 蒸馏自己与行业学术震荡"),
}


def fallback_summary(toc: list[tuple[int, str, str]]) -> str:
    """Derive a concise 1-line summary from top h2 headings if a lecture is not in LECTURE_META."""
    picks: list[str] = []
    for lvl, _, lbl in toc:
        if lvl != 2:
            continue
        if any(k in lbl for k in ("目录", "时间轴", "附录", "来源", "速览", "导航")):
            continue
        clean = re.sub(r"^[一二三四五六七八九十\d]+[、.\s]+", "", lbl).strip()
        if clean:
            picks.append(clean)
        if len(picks) >= 2:
            break
    return " · ".join(picks) or "课堂实录与核心 PPT 结构化精读"






def plain_text_from_md(text: str) -> str:
    """Strip common Markdown syntax for compact, readable search snippets."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"(?m)^\s*(?:>\s*)*(?:[-*]|\d+\.)\s+", "", text)
    text = re.sub(r"[*_~>#|]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_search_entries(md: str, out_name: str, doc_title: str, badge: str) -> list[dict[str, str]]:
    """Split a markdown document by headings (h1-h3) into searchable entries."""
    entries: list[dict[str, str]] = []
    cur_heading = doc_title
    cur_anchor = ""
    buf: list[str] = []

    def flush() -> None:
        body = plain_text_from_md("\n".join(buf))
        if cur_heading or body:
            entries.append(
                {
                    "file": out_name,
                    "docTitle": doc_title,
                    "badge": badge,
                    "heading": cur_heading,
                    "anchor": cur_anchor,
                    "text": body[:1600],
                }
            )

    in_code = False
    for line in md.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        hm = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if hm:
            flush()
            raw_h = hm.group(2).strip()
            plain_h = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\([^)]+\)", r"\1", raw_h)
            plain_h = re.sub(r"[`*_]", "", plain_h).strip()
            cur_heading = re.sub(
                r"(?:[\s、，,]+\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?)+\s*$",
                "",
                plain_h,
            ).strip() or plain_h
            cur_anchor = slugify(cur_heading)
            buf = []
            continue
        if re.match(r"^-{3,}$", stripped) or re.match(r"^\|?[\s:\-|]+\|[\s:\-|]*$", stripped):
            continue
        buf.append(line)
    flush()
    return entries



SEARCH_BOX_HTML = """<div class="search-box" id="search-box">
  <input id="search-input" type="search" placeholder="搜索正文、标题或术语…" autocomplete="off" aria-label="站内搜索">
  <span class="search-kbd">/</span>
  <div class="search-panel" id="search-panel" role="listbox" aria-label="搜索结果">
    <div class="search-results" id="search-results"></div>
    <div class="search-footer">
      <span id="search-count">直接输入即可检索全书</span>
      <span>↑↓ 选择 · Enter 跳转 · Esc 关闭</span>
    </div>
  </div>
</div>"""



def load_glossary() -> list[tuple[str, str]]:
    g_path = NOTES_DIR / "glossary.md"
    if not g_path.exists():
        return []
    entries: list[tuple[str, str]] = []
    for ln in g_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s+\*\*([^*]+)\*\*[：:]\s*(.+)$", ln.strip())
        if m:
            term = m.group(1).strip().strip("`")
            # Strip trailing markdown links for concise tooltip text
            desc = re.sub(r"（\[[^\]]+\]\([^)]+\)）\s*$", "", m.group(2).strip())
            desc = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", desc)
            desc = re.sub(r"[`*_]", "", desc)
            entries.append((term, desc))
    # Sort longest-first to avoid partial matches
    entries.sort(key=lambda x: len(x[0]), reverse=True)
    return entries


def inject_glossary_anchors(body_html: str) -> str:
    """Add stable #term-<slug> anchor IDs to each list item in glossary.html."""
    def repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        term_text = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        anchor = f"term-{slugify(term_text)}"
        return f'<li id="{html.escape(anchor, quote=True)}"><strong>{inner}</strong>'

    return re.sub(r"<li><strong>(.*?)</strong>", repl, body_html)


def _make_glossary_span(term: str, desc: str, display_html: str) -> str:
    esc_term = html.escape(term, quote=True)
    esc_desc = html.escape(desc, quote=True)
    esc_href = html.escape(f"glossary.html#term-{slugify(term)}", quote=True)
    return (
        f'<span class="glossary-term" tabindex="0" data-term="{esc_term}" '
        f'data-tip="{esc_desc}" data-href="{esc_href}">'
        f"{display_html}</span>"
    )


TERM_ALIASES: dict[str, str] = {
    "implementation": "Impl",
}


def _annotate_inline_code(code_html: str, glossary_map: dict[str, tuple[str, str]]) -> str:
    m = re.match(r"^(<code\b[^>]*>)(.*?)(</code>)$", code_html, re.S | re.I)
    if not m:
        return code_html
    open_tag, inner, close_tag = m.groups()
    if "<" in inner:
        return code_html

    def lookup(token: str) -> tuple[str, str] | None:
        key = token.lower()
        if key in glossary_map:
            return glossary_map[key]
        alias = TERM_ALIASES.get(key)
        if alias and alias.lower() in glossary_map:
            return glossary_map[alias.lower()]
        return None

    stripped = inner.strip()
    exact = lookup(stripped)
    if exact is not None:
        term, desc = exact
        return f"{open_tag}{_make_glossary_span(term, desc, inner)}{close_tag}"
    # Allow compound concept labels like `Intent-Spec-Impl` or `Intent → Spec → Implementation`
    parts = re.split(r"(\s*(?:[-–—→/>]|&rarr;|&gt;)\s*)", stripped)
    if len(parts) >= 3:
        tokens = parts[0::2]
        resolved = [lookup(t) if t else None for t in tokens]
        if all(r is not None for r in resolved):
            rebuilt: list[str] = []
            for idx, part in enumerate(parts):
                if idx % 2 == 0:
                    term, desc = resolved[idx // 2]  # type: ignore[misc]
                    rebuilt.append(_make_glossary_span(term, desc, part))
                else:
                    rebuilt.append(part)
            return f"{open_tag}{''.join(rebuilt)}{close_tag}"
    return code_html


def inject_glossary_tooltips(body_html: str, glossary: list[tuple[str, str]]) -> str:
    if not glossary:
        return body_html
    glossary_map = {html.escape(term).lower(): (term, desc) for term, desc in glossary}
    # Protect tags and blocks that must NOT be annotated
    protected: list[str] = []

    def stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"\x00G{len(protected)-1}\x00"

    def stash_code(m: re.Match[str]) -> str:
        protected.append(_annotate_inline_code(m.group(0), glossary_map))
        return f"\x00G{len(protected)-1}\x00"

    # Protect <pre>, math spans, and non-text blocks first (so <code> inside <pre> is untouched)
    skip_blocks = re.compile(
        r'(<div\s+class="mermaid-wrap"[^>]*>.*?</div>'
        r'|<span\s+class="math-(?:inline|display)"[^>]*>.*?</span>'
        r'|<(pre|a|h1|h2|h3|h4|figure)\b[^>]*>.*?</\2>)',
        re.S | re.I,
    )
    work = skip_blocks.sub(stash, body_html)
    # Handle inline <code> selectively: exact term or all-term compound labels
    work = re.compile(r"<code\b[^>]*>.*?</code>", re.S | re.I).sub(stash_code, work)
    # Protect all remaining HTML tags
    work = re.compile(r"<[^>]+>").sub(stash, work)

    # Mark every occurrence outside protected blocks
    for term, desc in glossary:
        if re.match(r"^[A-Za-z0-9_.' -]+$", term):
            letters = re.findall(r"[A-Za-z]", term)
            is_short_or_acronym = len(term) <= 3 or (bool(letters) and all(c.isupper() for c in letters))
            flags = 0 if is_short_or_acronym else re.I
            pat = re.compile(rf"(?<![A-Za-z0-9_])({re.escape(html.escape(term))})(?![A-Za-z0-9_])", flags)
        else:
            pat = re.compile(rf"({re.escape(html.escape(term))})")

        def repl(m: re.Match[str]) -> str:
            protected.append(_make_glossary_span(term, desc, m.group(1)))
            return f"\x00G{len(protected)-1}\x00"

        work = pat.sub(repl, work)

    for idx, val in enumerate(protected):
        work = work.replace(f"\x00G{idx}\x00", val)
    return work


REPO_URL = "https://github.com/chronocore0/gen-se-course"
GITHUB_CORNER_HTML = (
    f'<a class="github-corner" href="{REPO_URL}" target="_blank" rel="noopener" '
    'aria-label="在 GitHub 上查看本仓库源码" title="GitHub 仓库：chronocore0/gen-se-course">'
    '<svg viewBox="0 0 250 250" width="60" height="60" aria-hidden="true">'
    '<path d="M0,0 L115,115 L130,115 L142,142 L250,250 L250,0 Z"/>'
    '<path d="M128.3,109.0 C113.8,99.7 119.0,89.6 119.0,89.6 C122.0,82.7 120.5,78.6 120.5,78.6 '
    'C119.2,72.0 123.4,76.3 123.4,76.3 C127.3,80.9 125.5,87.3 125.5,87.3 '
    'C122.9,97.6 130.6,101.9 134.4,103.2" fill="currentColor" style="transform-origin: 130px 106px;" class="octo-arm"/>'
    '<path d="M115.0,115.0 C114.9,115.1 118.7,116.5 119.8,115.4 L133.7,101.6 '
    'C136.9,99.2 139.9,98.4 142.2,98.6 C133.8,88.0 127.5,74.4 143.8,58.0 '
    'C148.5,53.4 154.0,51.2 159.7,51.0 C160.3,49.4 163.2,43.6 171.4,40.1 '
    'C171.4,40.1 176.1,42.5 178.8,56.2 C183.1,58.6 187.2,61.8 190.9,65.4 '
    'C194.5,69.0 197.7,73.2 200.1,77.6 C213.8,80.2 216.3,84.9 216.3,84.9 '
    'C212.7,93.1 206.9,96.0 205.4,96.6 C205.1,102.4 203.0,107.8 198.3,112.5 '
    'C181.9,128.9 168.3,122.5 157.7,114.1 C157.9,116.9 156.7,120.9 152.7,124.9 '
    'L141.0,136.5 C139.8,137.7 141.6,141.9 141.8,141.8 Z" fill="currentColor" class="octo-body"/>'
    '</svg></a>'
)

FOOTER_HTML = (
    '<footer class="page-footer">'
    '<div>课程来源：<a href="https://jyywiki.cn/GSE/2026/" target="_blank" rel="noopener">南京大学《生成式软件工程（2026 秋）》</a></div>'
    '<div>官网许可：<a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank" rel="noopener">CC BY-NC 4.0</a>（非商业整理；B 站回放另遵循平台条款）</div>'
    '</footer>'
)



def build(out_dir: pathlib.Path, site_mode: bool = False) -> None:
    img_prefix = "" if site_mode else "../"
    if site_mode and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if site_mode and (NOTES_DIR / "assets").exists():
        shutil.copytree(NOTES_DIR / "assets", out_dir / "assets")
    glossary = load_glossary()
    md_files = sorted(NOTES_DIR.glob("*.md"))
    lecture_meta_list: list[tuple[pathlib.Path, str, str, str]] = []
    for p in md_files:
        if p.stem == "glossary":
            continue
        raw_p = p.read_text(encoding="utf-8")
        nm = re.match(r"^(\d+)_", p.stem)
        l_num = nm.group(1) if nm else "词"
        h1m = re.search(r"^#\s+(.*)$", raw_p, re.M)
        l_title = h1m.group(1).strip() if h1m else p.stem
        l_title = re.sub(r"[`*_]", "", l_title).replace("（结构化精读）", "")
        l_short = re.sub(r"^第\s*\d+\s*讲[：:]\s*", "", l_title).strip() or l_title
        lecture_meta_list.append((p, l_num, f"{p.stem}.html", l_short))
    lecture_nav: dict[pathlib.Path, tuple[tuple[str, str, str] | None, tuple[str, str, str] | None]] = {}
    for idx, (lp, _, _, _) in enumerate(lecture_meta_list):
        prev_item = lecture_meta_list[idx - 1][1:] if idx > 0 else None
        next_item = lecture_meta_list[idx + 1][1:] if idx + 1 < len(lecture_meta_list) else None
        lecture_nav[lp] = (prev_item, next_item)

    part_cards: dict[int, list[str]] = {1: [], 2: []}
    search_index: list[dict[str, str]] = []
    glossary_out_name = "glossary.html"
    lecture_count = 0
    total_chars = 0
    total_imgs = 0
    first_lecture: tuple[str, str, str] | None = None

    for md_path in md_files:
        raw = md_path.read_text(encoding="utf-8")
        is_glossary = md_path.stem == "glossary"
        bm = re.search(r"BV[0-9A-Za-z]+", raw)
        bv = bm.group(0) if bm else None
        num_m = re.match(r"^(\d+)_", md_path.stem)
        num = num_m.group(1) if num_m else "词"
        body_html, toc, title = md_to_html(raw, bv, img_prefix=img_prefix)
        if is_glossary:
            body_html = inject_glossary_anchors(body_html)
        else:
            body_html = inject_glossary_tooltips(body_html, glossary)
        display_title = title or md_path.stem
        short_doc_title = display_title.replace("（结构化精读）", "")
        clean_card_title = re.sub(r"^第\s*\d+\s*讲[：:]\s*", "", short_doc_title).strip() or short_doc_title
        img_count = len(re.findall(r"!\[[^\]]*\]\(", raw))
        char_count = len(re.sub(r"\s+", "", raw))
        est_min = max(1, round(char_count / 400))
        out_name = f"{md_path.stem}.html"
        search_index.extend(extract_search_entries(raw, out_name, short_doc_title, num))
        if is_glossary:
            meta_html = f'<div class="article-meta">全课速查 · 收录 {len(glossary)} 个高频术语 · 正文支持悬停提示</div>'
            body_attrs = ""
            pager_html = ""
            toc_title = "术语分类"
            reader_actions = f"{SEARCH_BOX_HTML}\n    {THEME_TOGGLE_HTML}"
        else:
            toc_title = "本讲目录"
            meta_parts = [f"{char_count:,} 字", f"约 {est_min} 分钟阅读", f"{img_count} 张核心 PPT"]
            meta_html = f'<div class="article-meta">{" · ".join(html.escape(p) for p in meta_parts)}</div>'
            body_attrs = (
                f' data-lecture-num="{html.escape(num, quote=True)}"'
                f' data-lecture-file="{html.escape(out_name, quote=True)}"'
                f' data-lecture-title="{html.escape(clean_card_title, quote=True)}"'
            )
            prev_item, next_item = lecture_nav.get(md_path, (None, None))
            if prev_item:
                p_num, p_file, p_title = prev_item
                p_label = html.escape(f"上一讲：{p_num} {p_title}", quote=True)
                prev_fab = (
                    f'<a class="chapter-fab chapter-fab-prev" href="{html.escape(p_file, quote=True)}" '
                    f'title="{p_label}" aria-label="{p_label}">'
                    f'<span class="fab-arrow" aria-hidden="true">‹</span>'
                    f'<span class="fab-text"><span class="fab-dir">上一讲</span><span class="fab-num">{html.escape(p_num)}</span></span>'
                    f'</a>'
                )
            else:
                prev_fab = ""
            if next_item:
                n_num, n_file, n_title = next_item
                n_label = html.escape(f"下一讲：{n_num} {n_title}", quote=True)
                next_fab = (
                    f'<a class="chapter-fab chapter-fab-next" href="{html.escape(n_file, quote=True)}" '
                    f'title="{n_label}" aria-label="{n_label}">'
                    f'<span class="fab-text"><span class="fab-dir">下一讲</span><span class="fab-num">{html.escape(n_num)}</span></span>'
                    f'<span class="fab-arrow" aria-hidden="true">›</span>'
                    f'</a>'
                )
            else:
                next_fab = ""
            pager_html = prev_fab + next_fab
            reader_actions = f"{READ_TOGGLE_HTML}\n    {SEARCH_BOX_HTML}\n    {THEME_TOGGLE_HTML}"
        body_html = re.sub(r"(</h1>)", rf"\1\n{meta_html}", body_html, count=1)

        toc_links = "".join(
            f'<a class="lvl-{lvl}" href="#{html.escape(hid, quote=True)}">{html.escape(lbl)}</a>'
            for lvl, hid, lbl in toc
        )
        page = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(display_title)}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<style>{THEMES_CSS}{READER_CSS}{SEARCH_CSS}{FOOTER_CSS}</style>
</head>
<body{body_attrs}>
<header class="topbar">
  <div class="topbar-left">
    <a class="btn" href="index.html">← 书架</a>
    <button class="btn" id="toc-btn" type="button">目录</button>
    <span class="topbar-title">{html.escape(display_title)}</span>
  </div>
  <div class="topbar-right">
    {reader_actions}
  </div>
</header>
<div class="layout">
  <nav class="toc" id="toc">
    <div class="toc-title">{toc_title}</div>
    {toc_links}
  </nav>
  <main class="article-wrap">
    <article>{body_html}</article>
    {FOOTER_HTML}
    {pager_html}
  </main>
</div>
<div class="lightbox" id="lightbox"><img id="lb-img" alt=""><p id="lb-cap"></p></div>
<div id="glossary-tip" role="tooltip"></div>
<script src="search-index.js"></script>
<script>{THEME_JS}{PROGRESS_JS}{READER_JS}{SEARCH_JS}</script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
  onload="renderMathInElement(document.body, {{delimiters:[{{left:'$$',right:'$$',display:true}},{{left:'$',right:'$',display:false}}]}});"></script>
<script type="module">
  import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11.16.1/dist/mermaid.esm.min.mjs';
  mermaid.initialize({{ startOnLoad: true, theme: 'default' }});
</script>
</body>
</html>
"""
        (out_dir / out_name).write_text(page, encoding="utf-8")
        if is_glossary:
            glossary_out_name = out_name
            print(f"Built {out_name} ({len(glossary)} glossary entries)")
        else:
            lecture_count += 1
            total_chars += char_count
            total_imgs += img_count
            if first_lecture is None:
                first_lecture = (num, out_name, clean_card_title)
            part_id, mod_id, summary = LECTURE_META.get(num, (2, "m6", fallback_summary(toc)))
            card_html = (
                f'<article class="card" data-num="{html.escape(num, quote=True)}"'
                f' data-mod="{html.escape(mod_id, quote=True)}"'
                f' data-file="{html.escape(out_name, quote=True)}"'
                f' data-title="{html.escape(clean_card_title, quote=True)}">'
                f'<div class="card-head">'
                f'<div class="card-head-main">'
                f'<span class="badge">{html.escape(num)}</span>'
                f'<h3 title="{html.escape(short_doc_title, quote=True)}">'
                f'<a class="card-link" href="{html.escape(out_name, quote=True)}">{html.escape(clean_card_title)}</a>'
                f'</h3>'
                f'</div>'
                f'<span class="card-status">'
                f'<span class="status-current">在读</span>'
                f'<button class="card-done-btn" type="button" title="已读（点击取消）" aria-label="取消第 {html.escape(num, quote=True)} 讲已读标记">'
                f'<svg class="icon-check" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>'
                f'<span class="icon-x" aria-hidden="true">×</span>'
                f'</button>'
                f'</span>'
                f'</div>'
                f'<p class="card-summary" title="{html.escape(summary, quote=True)}">{html.escape(summary)}</p>'
                f'<div class="card-meta">{char_count:,} 字 · 约 {est_min} 分钟</div>'
                f'</article>'
            )
            part_cards.setdefault(part_id, []).append(card_html)
            print(f"Built {out_name} ({len(toc)} TOC entries, {img_count} images)")

    index_js = "window.GSE_SEARCH_INDEX = " + json.dumps(search_index, ensure_ascii=False) + ";\n"
    (out_dir / "search-index.js").write_text(index_js, encoding="utf-8")
    print(f"Built search-index.js ({len(search_index)} sections)")

    funnel_svg = (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>'
    )
    book_svg = (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>'
        '<path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>'
    )
    parts_html_list: list[str] = []
    for part in PARTS_CONFIG:
        p_cards = part_cards.get(part["id"], [])
        if not p_cards:
            continue
        pills_html = "".join(
            f'<button class="topic-pill" type="button" data-mod="{html.escape(mid, quote=True)}" aria-pressed="false">'
            f'<span class="topic-dot" aria-hidden="true"></span>'
            f'<span>{html.escape(mlabel)}</span>'
            f'<span class="topic-clear" aria-hidden="true">×</span>'
            f'</button>'
            for mid, mlabel in part["topics"]
        )
        parts_html_list.append(
            f'<section class="part-section">'
            f'<div class="part-head">'
            f'<div class="part-title-group">'
            f'<span class="part-badge">{html.escape(part["badge"])}</span>'
            f'<h2 class="part-title">{html.escape(part["title"])}</h2>'
            f'<span class="part-range">{html.escape(part["range"])}</span>'
            f'</div>'
            f'<div class="topic-group" role="group" aria-label="{html.escape(part["badge"], quote=True)}专题高亮筛选">'
            f'<span class="topic-label" title="悬停高亮对应讲次，点击锁定">{funnel_svg}专题</span>'
            f'{pills_html}'
            f'</div>'
            f'</div>'
            f'<div class="grid">{"".join(p_cards)}</div>'
            f'</section>'
        )

    first_num, first_file, first_title = first_lecture or ("01", "01_欢迎来到未来.html", "欢迎来到未来")
    total_wan = total_chars / 10000
    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生成式软件工程 · 精读电子书</title>
<style>{THEMES_CSS}{INDEX_CSS}{SEARCH_CSS}{FOOTER_CSS}</style>
</head>
<body>
{GITHUB_CORNER_HTML}
<div class="wrap">
  <header class="index-header">
    <div>
      <h1>生成式软件工程 · 精读电子书</h1>
      <div class="sub">正文忠于课堂实录与核心 PPT · 讲义增量隔离在附录 · <strong>全书 {lecture_count} 讲 · 约 {total_wan:.1f} 万字 · {total_imgs} 张核心 PPT</strong></div>
    </div>
    <div class="header-actions">
      {SEARCH_BOX_HTML}
      {THEME_TOGGLE_HTML}
    </div>
  </header>
  <section class="utility-strip" aria-label="快捷入口">
    <a class="glossary-bar" href="{html.escape(glossary_out_name, quote=True)}">
      <span class="glossary-bar-left">
        <span class="glossary-icon">{book_svg}</span>
        <span class="glossary-copy">
          <span class="glossary-title">课程术语表</span>
          <span class="glossary-count">{len(glossary)} 条</span>
          <span class="glossary-desc">悬停释义 · 速查</span>
        </span>
      </span>
      <span class="bar-cta">打开术语表 →</span>
    </a>
    <div class="resume-card" id="resume-card">
      <a class="resume-link" id="resume-link" href="{html.escape(first_file, quote=True)}">
        <span class="resume-left">
          <span class="resume-dot" aria-hidden="true"></span>
          <span class="resume-copy">
            <span class="resume-label" id="resume-label">从头开始：{html.escape(first_num)} {html.escape(first_title)}</span>
            <span class="resume-progress" id="resume-progress"></span>
          </span>
        </span>
        <span class="resume-right">
          <span class="progress-track" aria-hidden="true"><span class="progress-fill" id="progress-fill"></span></span>
          <span class="bar-cta" id="resume-cta">开始阅读 →</span>
        </span>
      </a>
      <button class="resume-reset" id="resume-reset" type="button" title="清空本地阅读进度">重置</button>
    </div>
  </section>
  <main class="parts">{"".join(parts_html_list)}</main>
  {FOOTER_HTML}
</div>
<script src="search-index.js"></script>
<script>
{THEME_JS}
{PROGRESS_JS}
{INDEX_JS}
{SEARCH_JS}
</script>
</body>
</html>
"""
    (out_dir / "index.html").write_text(index_html, encoding="utf-8")
    print(f"Built index.html ({lecture_count} cards) -> {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build local static videobook from notes/*.md")
    parser.add_argument("--site", metavar="DIR", help="Output a self-contained deployable site (copies assets/)")
    args = parser.parse_args()
    if args.site:
        build(pathlib.Path(args.site).resolve(), site_mode=True)
    else:
        build(BOOK_DIR, site_mode=False)
