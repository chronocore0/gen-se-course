#!/usr/bin/env python3
"""Build a local static HTML videobook from notes/*.md with zero Python dependencies."""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import shutil
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "notes"
BOOK_DIR = NOTES_DIR / "book"
IMG_PREFIX = "../"


def slugify(text: str) -> str:
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    plain = re.sub(r"[`*_~]", "", plain)
    plain = re.sub(r"\s+", "-", plain.strip().lower())
    plain = re.sub(r"[^\w\u4e00-\u9fff-]", "", plain)
    return plain or "section"


def inline_md(text: str, bv: str | None = None) -> str:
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
    # Inline math $...$
    text = re.sub(
        r"\$([^$\n]+?)\$",
        lambda m: stash(f'<span class="math-inline">${html.escape(m.group(1))}$</span>'),
        text,
    )
    # Images ![alt](src)
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)]+)\)",
        lambda m: stash(render_img(m.group(1), m.group(2))),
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


def render_img(alt: str, src: str) -> str:
    adj_src = src
    if not src.startswith(("http://", "https://", "/", "../")):
        adj_src = IMG_PREFIX + src
    esc_src = html.escape(adj_src, quote=True)
    esc_alt = html.escape(alt)
    return (
        f'<figure class="slide-card">'
        f'<img src="{esc_src}" alt="{esc_alt}" loading="lazy" class="zoomable">'
        f'<figcaption>{esc_alt} · 点击放大</figcaption>'
        f"</figure>"
    )


def md_to_html(md: str, bv: str | None = None) -> tuple[str, list[tuple[int, str, str]], str]:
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
            hid = slugify(raw_h)
            plain_h = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\([^)]+\)", r"\1", raw_h)
            plain_h = re.sub(r"[`*_]", "", plain_h).strip()
            toc_h = re.sub(
                r"(?:[\s、，,]+\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?)+\s*$",
                "",
                plain_h,
            ).strip()
            if lvl == 1 and not title:
                title = plain_h
            if lvl in (2, 3):
                toc.append((lvl, hid, toc_h or plain_h))
            out.append(f'<h{lvl} id="{html.escape(hid, quote=True)}">{inline_md(raw_h, bv)}</h{lvl}>')
            i += 1
            continue

        # Standalone image line
        if re.match(r"^!\[[^\]]*\]\([^)]+\)$", stripped):
            out.append(inline_md(stripped, bv))
            i += 1
            continue

        # Blockquote (group consecutive > lines)
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            inner_html = []
            for ql in q_lines:
                if ql.strip():
                    inner_html.append(f"<p>{inline_md(ql.strip(), bv)}</p>")
            is_overview = any(k in "".join(q_lines) for k in ("本讲概述", "5 行速览"))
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
            thead = "".join(f"<th>{inline_md(h, bv)}</th>" for h in headers)
            tbody = ""
            for r in rows:
                cells = "".join(f"<td>{inline_md(c, bv)}</td>" for c in r)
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
                    items.append(f"<li>{inline_md(m.group(3).strip(), bv)}</li>")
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
        out.append(f"<p>{inline_md(' '.join(p_lines), bv)}</p>")

    return "\n".join(out), toc, title


THEMES_CSS = """
:root, html[data-theme="ai"] {
  --bg: #f6f7f9;
  --surface: #ffffff;
  --surface-2: #f0f2f6;
  --card: #ffffff;
  --card-hover: #f8f9fc;
  --text: #1e2430;
  --muted: #647084;
  --border: #e3e7ee;
  --accent: #5b4bdb;
  --accent-soft: rgba(91, 75, 219, 0.10);
  --shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}
html[data-theme="ai"] h1 {
  background: linear-gradient(120deg, #5b4bdb, #a855f7, #ec4899);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
html[data-theme="ai"] .badge {
  color: #fff; background: linear-gradient(135deg, #5b4bdb, #a855f7);
}
html[data-theme="ocean"] {
  --bg: #f4f7f8;
  --surface: #ffffff;
  --surface-2: #ebf1f3;
  --card: #ffffff;
  --card-hover: #f3f7f8;
  --text: #1b2832;
  --muted: #5a6c78;
  --border: #d9e3e8;
  --accent: #2a6f82;
  --accent-soft: rgba(42, 111, 130, 0.11);
  --shadow: 0 8px 24px rgba(30, 58, 95, 0.06);
}
html[data-theme="ocean"] h1 {
  background: linear-gradient(120deg, #1e3a5f, #2a6f82, #4d908e);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
html[data-theme="ocean"] .badge {
  color: #fff; background: linear-gradient(135deg, #1e3a5f, #2a6f82);
}
html[data-theme="sunset"] {
  --bg: #f9f5f3;
  --surface: #ffffff;
  --surface-2: #f3ebe8;
  --card: #ffffff;
  --card-hover: #faf5f2;
  --text: #2a2022;
  --muted: #766366;
  --border: #e8dcd9;
  --accent: #9b4459;
  --accent-soft: rgba(155, 68, 89, 0.10);
  --shadow: 0 8px 24px rgba(92, 45, 79, 0.06);
}
html[data-theme="sunset"] h1 {
  background: linear-gradient(120deg, #5c2d4f, #a44a5b, #d4896a);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
html[data-theme="sunset"] .badge {
  color: #fff; background: linear-gradient(135deg, #5c2d4f, #a44a5b);
}
html[data-theme="dusk"] {
  --bg: #f5f6fa;
  --surface: #ffffff;
  --surface-2: #eef0f7;
  --card: #ffffff;
  --card-hover: #f5f6fb;
  --text: #1f2433;
  --muted: #626b80;
  --border: #dfe3ee;
  --accent: #4f5bd5;
  --accent-soft: rgba(79, 91, 213, 0.10);
  --shadow: 0 8px 24px rgba(59, 76, 202, 0.06);
}
html[data-theme="dusk"] h1 {
  background: linear-gradient(120deg, #3b4cca, #6e63d6, #b07aa1);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
html[data-theme="dusk"] .badge {
  color: #fff; background: linear-gradient(135deg, #3b4cca, #6e63d6);
}
html[data-theme="aurora"] {
  --bg: #0f131a;
  --surface: #171c26;
  --surface-2: #1f2633;
  --card: #171c26;
  --card-hover: #1e2533;
  --text: #e6eaf2;
  --muted: #9aa4b6;
  --border: #2a3342;
  --accent: #9b8cff;
  --accent-soft: rgba(155, 140, 255, 0.16);
  --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
html[data-theme="aurora"] h1 {
  background: linear-gradient(120deg, #8b9cf7, #b78bfa, #e48bb8);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
html[data-theme="aurora"] .badge {
  color: #fff; background: linear-gradient(135deg, #5e66d8, #a97ce8);
}
html[data-theme="light"] {
  --bg: #f6f7f9;
  --surface: #ffffff;
  --surface-2: #f1f3f5;
  --card: #ffffff;
  --card-hover: #f8fafc;
  --text: #1f2328;
  --muted: #656d76;
  --border: #dfe3e8;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.10);
  --shadow: 0 2px 12px rgba(15, 23, 42, 0.05);
}
html[data-theme="paper"] {
  --bg: #f3ede2;
  --surface: #faf7f0;
  --surface-2: #efe8da;
  --card: #faf7f0;
  --card-hover: #f5efe4;
  --text: #2c251d;
  --muted: #6f6253;
  --border: #dfd6c5;
  --accent: #9a3412;
  --accent-soft: rgba(154, 52, 18, 0.10);
  --shadow: 0 2px 12px rgba(44, 37, 29, 0.06);
}
html[data-theme="slate"] {
  --bg: #14181f;
  --surface: #1b2029;
  --surface-2: #242b36;
  --card: #1b2029;
  --card-hover: #222936;
  --text: #e6edf3;
  --muted: #939fae;
  --border: #2e3644;
  --accent: #60a5fa;
  --accent-soft: rgba(96, 165, 250, 0.16);
  --shadow: 0 8px 24px rgba(0, 0, 0, 0.30);
}
html[data-theme="navy"] {
  --bg: #151824;
  --surface: #1c2130;
  --surface-2: #262c40;
  --card: #1c2130;
  --card-hover: #232a3d;
  --text: #d8dee9;
  --muted: #8f9bb3;
  --border: #313a52;
  --accent: #8ea8ff;
  --accent-soft: rgba(142, 168, 255, 0.16);
  --shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
}
.theme-select {
  appearance: auto; height: 34px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--surface-2); color: var(--text);
  font-size: 13px; font-family: inherit; cursor: pointer; outline: none;
}
.theme-select:hover, .theme-select:focus { border-color: var(--accent); }
"""

THEME_SELECT_HTML = """<select class="theme-select" id="theme-select" aria-label="切换阅读主题" title="切换主题">
  <optgroup label="渐变主题">
    <option value="ai">紫粉暮光</option>
    <option value="dusk">蓝靛雾粉</option>
    <option value="ocean">松石湖雾</option>
    <option value="sunset">焦糖梅子</option>
    <option value="aurora">暗夜极光</option>
  </optgroup>
  <optgroup label="纯色主题">
    <option value="light">素白</option>
    <option value="paper">暖纸</option>
    <option value="slate">深灰</option>
    <option value="navy">夜蓝</option>
  </optgroup>
</select>"""

THEME_JS = """
(() => {
  const htmlEl = document.documentElement;
  const sel = document.getElementById('theme-select');
  const valid = new Set(['ai', 'dusk', 'ocean', 'sunset', 'aurora', 'light', 'paper', 'slate', 'navy']);
  let saved = localStorage.getItem('gse-theme');
  if (saved === 'dark') saved = 'aurora';
  const initial = (saved && valid.has(saved))
    ? saved
    : (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'aurora' : 'ai');
  htmlEl.setAttribute('data-theme', initial);
  if (sel) {
    sel.value = initial;
    sel.addEventListener('change', () => {
      const next = valid.has(sel.value) ? sel.value : 'ai';
      htmlEl.setAttribute('data-theme', next);
      localStorage.setItem('gse-theme', next);
    });
  }
})();
"""

READER_CSS = """
:root { --sidebar-w: 270px; }
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  line-height: 1.78;
  font-size: 16px;
}
.topbar {
  position: sticky; top: 0; z-index: 40;
  height: 56px; padding: 0 20px;
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  background: color-mix(in srgb, var(--surface) 88%, transparent);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
}
.topbar-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.topbar-title { font-size: 14px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--muted); }
.btn {
  appearance: none; border: 1px solid var(--border); background: var(--surface-2);
  color: var(--text); border-radius: 8px; padding: 6px 12px; font-size: 13px;
  cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 6px;
  white-space: nowrap;
}
.btn:hover { border-color: var(--accent); color: var(--accent); }
.layout { display: flex; min-height: calc(100vh - 56px); }
.toc {
  width: var(--sidebar-w); flex-shrink: 0;
  position: sticky; top: 56px; height: calc(100vh - 56px);
  overflow-y: auto; padding: 20px 16px;
  border-right: 1px solid var(--border); background: var(--surface);
  font-size: 13px;
}
.toc.hidden { display: none; }
.toc-title { font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin: 0 0 12px 6px; font-weight: 700; }
.toc a {
  display: block; padding: 5px 8px; border-radius: 6px;
  color: var(--muted); text-decoration: none; line-height: 1.4; margin-bottom: 2px;
}
.toc a:hover { background: var(--surface-2); color: var(--text); }
.toc a.lvl-3 { padding-left: 20px; font-size: 12.5px; }
main.article-wrap { flex: 1; min-width: 0; padding: 36px 24px 80px; }
article {
  max-width: 960px; margin: 0 auto;
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 16px; padding: 44px 52px; box-shadow: var(--shadow);
}
h1 {
  font-size: 28px; line-height: 1.32; margin: 0 0 12px;
  color: var(--text); letter-spacing: -0.02em; font-weight: 700;
}
.article-meta {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px;
  font-size: 13px; color: var(--muted); margin: 0 0 22px;
  font-variant-numeric: tabular-nums;
}
h2 { font-size: 21px; margin: 40px 0 14px; padding-bottom: 8px; border-bottom: 1px solid var(--border); scroll-margin-top: 76px; }
h3 { font-size: 17px; margin: 26px 0 10px; scroll-margin-top: 76px; }
p { margin: 10px 0; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.ts-pill {
  display: inline-flex; align-items: center; gap: 3px;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 12px; font-weight: 600; line-height: 1.4;
  padding: 2px 8px; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent);
  text-decoration: none !important; vertical-align: 1px; margin-left: 4px;
}
.ts-pill:hover { background: var(--accent); color: #fff; }
code {
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 0.9em; padding: 2px 6px; border-radius: 5px;
  background: var(--surface-2); color: var(--text);
}
code.ts-range { white-space: nowrap; }
pre.code-block {
  background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 10px; padding: 14px 16px; overflow-x: auto; font-size: 13.5px; line-height: 1.6;
}
pre.code-block code { background: none; padding: 0; }
blockquote.callout {
  margin: 18px 0; padding: 14px 18px;
  border-left: 4px solid var(--accent); background: var(--surface-2);
  border-radius: 0 10px 10px 0; font-size: 14.5px;
}
blockquote.overview p:first-child { font-weight: 700; color: var(--accent); margin-bottom: 8px; }
blockquote.callout p { margin: 5px 0; }
.table-wrap { overflow-x: auto; margin: 16px 0; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { border: 1px solid var(--border); padding: 9px 12px; text-align: left; vertical-align: top; }
th { background: var(--surface-2); font-weight: 600; }
ul, ol { padding-left: 22px; margin: 8px 0; }
li { margin: 5px 0; }
hr { border: none; border-top: 1px solid var(--border); margin: 32px 0; }
figure.slide-card {
  margin: 22px 0; padding: 12px; background: var(--surface-2);
  border: 1px solid var(--border); border-radius: 12px; text-align: center;
}
figure.slide-card img {
  max-width: 100%; height: auto; border-radius: 6px; cursor: zoom-in; display: block; margin: 0 auto;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);
}
html[data-theme="aurora"] figure.slide-card img,
html[data-theme="slate"] figure.slide-card img,
html[data-theme="navy"] figure.slide-card img {
  filter: brightness(0.90) contrast(1.03);
}
figure.slide-card figcaption { margin-top: 8px; font-size: 12.5px; color: var(--muted); }
.mermaid-wrap {
  margin: 20px 0; padding: 16px; background: var(--surface-2);
  border: 1px solid var(--border); border-radius: 12px; overflow-x: auto; text-align: center;
}
.glossary-term {
  border-bottom: 1.5px dashed color-mix(in srgb, var(--accent) 55%, transparent);
  cursor: help;
  position: relative;
}
.glossary-term:hover, .glossary-term:focus {
  outline: none;
  background: var(--accent-soft);
  border-radius: 3px;
}
#glossary-tip {
  position: fixed; z-index: 90; max-width: 320px; padding: 10px 13px;
  background: var(--surface); color: var(--text);
  border: 1px solid var(--border); border-radius: 10px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.22);
  font-size: 13px; line-height: 1.55; pointer-events: auto;
  display: none;
}
#glossary-tip strong { color: var(--accent); display: block; margin-bottom: 3px; font-size: 13.5px; }
#glossary-tip .tip-link {
  display: inline-block; margin-top: 6px; font-size: 12px;
  color: var(--accent); text-decoration: none; font-weight: 500;
}
#glossary-tip .tip-link:hover { text-decoration: underline; }
article li[id] { scroll-margin-top: 84px; }
article li:target {
  background: var(--accent-soft); border-radius: 6px;
  padding: 2px 6px; margin-left: -6px;
}
.lightbox {
  position: fixed; inset: 0; z-index: 100; display: none;
  align-items: center; justify-content: center; flex-direction: column;
  background: rgba(8, 11, 16, 0.88); backdrop-filter: blur(8px); padding: 24px;
}
.lightbox.open { display: flex; }
.lightbox img { max-width: 95vw; max-height: 86vh; border-radius: 8px; box-shadow: 0 20px 60px rgba(0,0,0,.5); }
.lightbox p { color: #cbd5e1; font-size: 13px; margin-top: 12px; }
@media (max-width: 960px) {
  :root { --sidebar-w: 220px; }
  main.article-wrap { padding: 24px 16px 64px; }
  article { padding: 28px 20px; }
}
@media (max-width: 640px) {
  .toc { position: fixed; left: 0; z-index: 50; width: min(270px, 82vw); box-shadow: var(--shadow); }
}
"""

INDEX_CSS = """
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  padding: 40px 24px 36px; min-height: 100vh; display: flex; flex-direction: column;
}
.wrap { width: 100%; max-width: 1040px; margin: 0 auto; flex: 1; display: flex; flex-direction: column; }
.wrap .page-footer { width: 100%; max-width: 1040px; margin-top: auto; padding-top: 20px; }
header { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 32px; flex-wrap: wrap; }
h1 {
  margin: 0; font-size: 30px; color: var(--text);
  letter-spacing: -0.02em; font-weight: 700;
}
.sub { color: var(--muted); font-size: 14px; margin-top: 6px; }
.btn {
  border: 1px solid var(--border); background: var(--card); color: var(--text);
  border-radius: 8px; padding: 7px 14px; font-size: 13px; cursor: pointer;
}
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 18px; margin-bottom: 32px; }
.card {
  display: flex; flex-direction: column; justify-content: space-between;
  background: var(--card); border: 1px solid var(--border); border-radius: 12px;
  padding: 20px; text-decoration: none; color: inherit;
  transition: transform .15s ease, border-color .15s ease, background .15s ease;
}
.card:hover { transform: translateY(-2px); border-color: var(--accent); background: var(--card-hover); }
.badge {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 38px; height: 26px; padding: 0 8px; border-radius: 6px; font-weight: 700; font-size: 12.5px;
  color: var(--accent); background: var(--accent-soft); margin-bottom: 14px;
}
.card h2 { margin: 0 0 8px; font-size: 18px; line-height: 1.4; }
.meta { font-size: 12.5px; color: var(--muted); margin-bottom: 14px; }
.cta { font-size: 13px; font-weight: 600; color: var(--accent); }
footer { margin-top: 44px; text-align: center; font-size: 12.5px; color: var(--muted); }
"""

READER_JS = """
const toc = document.getElementById('toc');
document.getElementById('toc-btn').onclick = () => toc.classList.toggle('hidden');
if (window.innerWidth <= 640) toc.classList.add('hidden');
toc.querySelectorAll('a').forEach(a => {
  a.addEventListener('click', () => { if (window.innerWidth <= 640) toc.classList.add('hidden'); });
});

// Lightbox
const lb = document.getElementById('lightbox');
const lbImg = document.getElementById('lb-img');
const lbCap = document.getElementById('lb-cap');
document.querySelectorAll('img.zoomable').forEach(img => {
  img.onclick = () => { lbImg.src = img.src; lbCap.textContent = img.alt; lb.classList.add('open'); };
});
lb.onclick = () => lb.classList.remove('open');
document.addEventListener('keydown', e => { if (e.key === 'Escape') lb.classList.remove('open'); });

// Glossary hover/focus/click tooltip
const gTip = document.getElementById('glossary-tip');
let tipHideTimer = null;
function cancelHideTip() {
  if (tipHideTimer) { clearTimeout(tipHideTimer); tipHideTimer = null; }
}
function scheduleHideTip() {
  cancelHideTip();
  tipHideTimer = setTimeout(() => { gTip.style.display = 'none'; }, 180);
}
function showTip(el) {
  cancelHideTip();
  const link = el.dataset.href
    ? '<div><a class="tip-link" href="' + el.dataset.href + '">在术语表中查看 →</a></div>'
    : '';
  gTip.innerHTML = '<strong>' + el.dataset.term + '</strong>' + el.dataset.tip + link;
  gTip.style.display = 'block';
  const r = el.getBoundingClientRect();
  const tw = gTip.offsetWidth, th = gTip.offsetHeight;
  let left = Math.min(Math.max(12, r.left), window.innerWidth - tw - 12);
  let top = r.bottom + 8;
  if (top + th > window.innerHeight - 12) top = Math.max(12, r.top - th - 8);
  gTip.style.left = left + 'px';
  gTip.style.top = top + 'px';
}
function hideTip() { cancelHideTip(); gTip.style.display = 'none'; }
gTip.addEventListener('mouseenter', cancelHideTip);
gTip.addEventListener('mouseleave', scheduleHideTip);
gTip.addEventListener('click', e => e.stopPropagation());
document.querySelectorAll('.glossary-term').forEach(el => {
  el.addEventListener('mouseenter', () => showTip(el));
  el.addEventListener('mouseleave', scheduleHideTip);
  el.addEventListener('focus', () => showTip(el));
  el.addEventListener('blur', scheduleHideTip);
  el.addEventListener('click', e => { e.stopPropagation(); showTip(el); });
});
document.addEventListener('click', hideTip);
"""


def plain_text_from_md(text: str) -> str:
    """Strip common Markdown syntax for compact, readable search snippets."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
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
            cur_anchor = slugify(raw_h)
            plain_h = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\([^)]+\)", r"\1", raw_h)
            plain_h = re.sub(r"[`*_]", "", plain_h).strip()
            cur_heading = re.sub(r"\s*\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?\s*$", "", plain_h).strip() or plain_h
            buf = []
            continue
        if re.match(r"^-{3,}$", stripped) or re.match(r"^\|?[\s:\-|]+\|[\s:\-|]*$", stripped):
            continue
        buf.append(line)
    flush()
    return entries


SEARCH_CSS = """
.topbar-right { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.header-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.search-box {
  position: relative; width: 250px; max-width: 48vw;
}
.search-box input {
  width: 100%; height: 34px; padding: 0 36px 0 12px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--surface-2, var(--card)); color: var(--text);
  font-size: 13px; font-family: inherit; outline: none;
  transition: border-color .15s ease, box-shadow .15s ease;
}
.search-box input::placeholder { color: var(--muted); }
.search-box input:focus {
  border-color: var(--accent, #8b7cff);
  box-shadow: 0 0 0 3px rgba(91, 75, 219, 0.14);
}
.search-box .search-kbd {
  position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 10.5px; color: var(--muted); padding: 1px 5px;
  border: 1px solid var(--border); border-radius: 4px; pointer-events: none;
}
.search-panel {
  position: absolute; right: 0; top: calc(100% + 8px); z-index: 120;
  width: min(520px, 92vw); max-height: 68vh; display: none; flex-direction: column;
  background: var(--surface, var(--card)); color: var(--text);
  border: 1px solid var(--border); border-radius: 12px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.28); overflow: hidden;
}
.search-panel.open { display: flex; }
.search-results { overflow-y: auto; padding: 8px; flex: 1; }
.search-empty { padding: 20px 14px; text-align: center; color: var(--muted); font-size: 13px; }
.search-item {
  display: block; padding: 9px 11px; border-radius: 8px;
  text-decoration: none; color: inherit; margin-bottom: 2px;
}
.search-item:hover, .search-item.active {
  background: var(--surface-2, var(--card-hover));
}
.search-item-head {
  display: flex; align-items: center; gap: 7px; font-size: 13px; font-weight: 600;
  margin-bottom: 2px;
}
.search-item-badge {
  font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 5px;
  background: rgba(91, 75, 219, 0.14); color: var(--accent, #8b7cff); flex-shrink: 0;
}
.search-item-doc { font-size: 11.5px; color: var(--muted); font-weight: 400; margin-left: auto; white-space: nowrap; }
.search-item-snip { font-size: 12px; color: var(--muted); line-height: 1.5; }
.search-item mark {
  background: rgba(250, 204, 21, 0.35); color: inherit; padding: 0 2px; border-radius: 3px;
}
.search-footer {
  display: flex; justify-content: space-between; gap: 10px;
  padding: 7px 12px; border-top: 1px solid var(--border);
  font-size: 11px; color: var(--muted);
}
@media (max-width: 640px) {
  .search-box { width: 148px; }
  .search-box .search-kbd { display: none; }
}
"""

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

SEARCH_JS = """
(() => {
  const box = document.getElementById('search-box');
  const panel = document.getElementById('search-panel');
  const input = document.getElementById('search-input');
  const resultsEl = document.getElementById('search-results');
  const countEl = document.getElementById('search-count');
  if (!box || !panel || !input || !resultsEl) return;

  const indexData = Array.isArray(window.GSE_SEARCH_INDEX) ? window.GSE_SEARCH_INDEX : [];
  let activeIdx = -1;

  function escHtml(s) {
    return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function escRe(s) {
    return s.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
  }
  function highlight(text, terms) {
    let out = escHtml(text);
    for (const t of terms) {
      if (!t) continue;
      out = out.replace(new RegExp('(' + escRe(escHtml(t)) + ')', 'gi'), '<mark>$1</mark>');
    }
    return out;
  }
  function makeSnippet(text, terms) {
    if (!text) return '';
    const lower = text.toLowerCase();
    let pos = -1;
    for (const t of terms) {
      const i = lower.indexOf(t);
      if (i !== -1 && (pos === -1 || i < pos)) pos = i;
    }
    const start = pos > 36 ? pos - 36 : 0;
    const end = Math.min(text.length, start + 130);
    return (start > 0 ? '…' : '') + text.slice(start, end) + (end < text.length ? '…' : '');
  }
  function openPanel() { panel.classList.add('open'); }
  function closePanel() { panel.classList.remove('open'); activeIdx = -1; }
  function setActive(idx) {
    const items = resultsEl.querySelectorAll('.search-item');
    if (!items.length) { activeIdx = -1; return; }
    activeIdx = (idx + items.length) % items.length;
    items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    items[activeIdx].scrollIntoView({ block: 'nearest' });
  }
  function runSearch() {
    const q = input.value.trim();
    if (!q) {
      closePanel();
      resultsEl.innerHTML = '';
      countEl.textContent = '直接输入即可检索全书';
      return;
    }
    openPanel();
    const terms = q.toLowerCase().split(/\\s+/).filter(Boolean);
    const hits = [];
    for (const item of indexData) {
      const hLower = (item.heading || '').toLowerCase();
      const dLower = (item.docTitle || '').toLowerCase();
      const tLower = (item.text || '').toLowerCase();
      const combined = hLower + ' ' + dLower + ' ' + tLower;
      if (!terms.every(t => combined.includes(t))) continue;
      let score = 0;
      for (const t of terms) {
        if (hLower.includes(t)) score += 10;
        if (dLower.includes(t)) score += 4;
        if (tLower.includes(t)) score += 1;
      }
      hits.push({ item, score });
    }
    hits.sort((a, b) => b.score - a.score);
    const shown = hits.slice(0, 30);
    countEl.textContent = `找到 ${hits.length} 条结果` + (hits.length > shown.length ? `（显示前 ${shown.length} 条）` : '');
    if (!shown.length) {
      resultsEl.innerHTML = '<div class="search-empty">没有匹配的内容，换个关键词试试</div>';
      activeIdx = -1;
      return;
    }
    resultsEl.innerHTML = shown.map(({ item }) => {
      const href = item.anchor ? `${item.file}#${item.anchor}` : item.file;
      const snip = makeSnippet(item.text || '', terms);
      return `<a class="search-item" href="${escHtml(href)}">` +
        `<div class="search-item-head">` +
        `<span class="search-item-badge">${escHtml(item.badge)}</span>` +
        `<span>${highlight(item.heading || item.docTitle, terms)}</span>` +
        `<span class="search-item-doc">${escHtml(item.docTitle)}</span>` +
        `</div>` +
        (snip ? `<div class="search-item-snip">${highlight(snip, terms)}</div>` : '') +
        `</a>`;
    }).join('');
    activeIdx = 0;
    const first = resultsEl.querySelector('.search-item');
    if (first) first.classList.add('active');
    resultsEl.querySelectorAll('.search-item').forEach(el => {
      el.addEventListener('click', () => closePanel());
    });
  }
  input.addEventListener('input', runSearch);
  input.addEventListener('focus', () => { if (input.value.trim()) runSearch(); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(activeIdx + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(activeIdx - 1); }
    else if (e.key === 'Enter') {
      const cur = resultsEl.querySelector('.search-item.active');
      if (cur) { e.preventDefault(); closePanel(); window.location.href = cur.getAttribute('href'); }
    } else if (e.key === 'Escape') { closePanel(); input.blur(); }
  });
  document.addEventListener('click', e => {
    if (!box.contains(e.target)) closePanel();
  });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      input.focus();
      input.select();
    } else if (e.key === '/' && document.activeElement !== input) {
      const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
      if (tag !== 'input' && tag !== 'textarea') {
        e.preventDefault();
        input.focus();
      }
    }
  });
})();
"""


def load_glossary() -> list[tuple[str, str]]:
    g_path = NOTES_DIR / "glossary.md"
    if not g_path.exists():
        return []
    entries: list[tuple[str, str]] = []
    for ln in g_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s+\*\*([^*]+)\*\*[：:]\s*(.+)$", ln.strip())
        if m:
            term = m.group(1).strip()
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
        term_text = html.unescape(m.group(1)).strip()
        anchor = f"term-{slugify(term_text)}"
        return f'<li id="{html.escape(anchor, quote=True)}"><strong>{m.group(1)}</strong>'

    return re.sub(r"<li><strong>([^<]+)</strong>", repl, body_html)


def inject_glossary_tooltips(body_html: str, glossary: list[tuple[str, str]]) -> str:
    if not glossary:
        return body_html
    # Protect tags and blocks that must NOT be annotated
    protected: list[str] = []

    def stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"\x00G{len(protected)-1}\x00"

    skip_blocks = re.compile(
        r"(<(code|pre|a|h1|h2|h3|figure|div class=\"mermaid-wrap\")\b[^>]*>.*?</\2>|<[^>]+>)",
        re.S | re.I,
    )
    work = skip_blocks.sub(stash, body_html)

    # Mark each term at most once per page
    for term, desc in glossary:
        esc_term = html.escape(term, quote=True)
        esc_desc = html.escape(desc, quote=True)
        esc_href = html.escape(f"glossary.html#term-{slugify(term)}", quote=True)
        if re.match(r"^[A-Za-z0-9_. -]+$", term):
            pat = re.compile(rf"(?<![A-Za-z0-9_])({re.escape(html.escape(term))})(?![A-Za-z0-9_])")
        else:
            pat = re.compile(rf"({re.escape(html.escape(term))})")

        replaced = [False]

        def repl(m: re.Match[str]) -> str:
            if replaced[0]:
                return m.group(0)
            replaced[0] = True
            span_html = (
                f'<span class="glossary-term" tabindex="0" data-term="{esc_term}" '
                f'data-tip="{esc_desc}" data-href="{esc_href}">'
                f"{m.group(1)}</span>"
            )
            protected.append(span_html)
            return f"\x00G{len(protected)-1}\x00"

        work = pat.sub(repl, work, count=1)

    for idx, val in enumerate(protected):
        work = work.replace(f"\x00G{idx}\x00", val)
    return work


FOOTER_HTML = (
    '<footer class="page-footer">'
    '<div>课程来源：<a href="https://jyywiki.cn/GSE/2026/" target="_blank" rel="noopener">南京大学《生成式软件工程（2026 秋）》</a></div>'
    '<div>官网许可：<a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank" rel="noopener">CC BY-NC 4.0</a>（非商业整理；B 站回放另遵循平台条款）</div>'
    '</footer>'
)

FOOTER_CSS = """
.page-footer {
  max-width: 960px; margin: 28px auto 0; padding: 16px 8px 0;
  border-top: 1px solid var(--border);
  text-align: center; font-size: 12px; color: var(--muted); line-height: 1.75;
}
.page-footer a { color: var(--accent); text-decoration: none; }
.page-footer a:hover { text-decoration: underline; }
"""


def build(out_dir: pathlib.Path, site_mode: bool = False) -> None:
    global IMG_PREFIX
    IMG_PREFIX = "" if site_mode else "../"
    if site_mode and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if site_mode and (NOTES_DIR / "assets").exists():
        shutil.copytree(NOTES_DIR / "assets", out_dir / "assets")
    glossary = load_glossary()
    md_files = sorted(NOTES_DIR.glob("*.md"))
    cards: list[str] = []
    search_index: list[dict[str, str]] = []
    glossary_card = ""

    for md_path in md_files:
        raw = md_path.read_text(encoding="utf-8")
        is_glossary = md_path.stem == "glossary"
        bm = re.search(r"BV[0-9A-Za-z]+", raw)
        bv = bm.group(0) if bm else None
        num_m = re.match(r"^(\d+)_", md_path.stem)
        num = num_m.group(1) if num_m else "词"
        body_html, toc, title = md_to_html(raw, bv)
        if is_glossary:
            body_html = inject_glossary_anchors(body_html)
        else:
            body_html = inject_glossary_tooltips(body_html, glossary)
        display_title = title or md_path.stem
        short_doc_title = display_title.replace("（结构化精读）", "")
        img_count = len(re.findall(r"!\[[^\]]*\]\(", raw))
        char_count = len(re.sub(r"\s+", "", raw))
        out_name = f"{md_path.stem}.html"
        search_index.extend(extract_search_entries(raw, out_name, short_doc_title, num))
        if is_glossary:
            meta_html = f'<div class="article-meta">全课速查 · 收录 {len(glossary)} 个高频术语 · 正文支持悬停提示</div>'
        else:
            est_min = max(1, round(char_count / 400))
            meta_parts = [f"{char_count:,} 字", f"约 {est_min} 分钟阅读", f"{img_count} 张核心 PPT"]
            meta_html = f'<div class="article-meta">{" · ".join(html.escape(p) for p in meta_parts)}</div>'
        body_html = re.sub(r"(</h1>)", rf"\1\n{meta_html}", body_html, count=1)

        toc_links = "".join(
            f'<a class="lvl-{lvl}" href="#{html.escape(hid, quote=True)}">{html.escape(lbl)}</a>'
            for lvl, hid, lbl in toc
        )
        page = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="ai">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(display_title)}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<style>{THEMES_CSS}{READER_CSS}{SEARCH_CSS}{FOOTER_CSS}</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-left">
    <a class="btn" href="index.html">← 书架</a>
    <button class="btn" id="toc-btn" type="button">目录</button>
    <span class="topbar-title">{html.escape(display_title)}</span>
  </div>
  <div class="topbar-right">
    {SEARCH_BOX_HTML}
    {THEME_SELECT_HTML}
  </div>
</header>
<div class="layout">
  <nav class="toc" id="toc">
    <div class="toc-title">本讲目录</div>
    {toc_links}
  </nav>
  <main class="article-wrap">
    <article>{body_html}</article>
    {FOOTER_HTML}
  </main>
</div>
<div class="lightbox" id="lightbox"><img id="lb-img" alt=""><p id="lb-cap"></p></div>
<div id="glossary-tip" role="tooltip"></div>
<script src="search-index.js"></script>
<script>{THEME_JS}{READER_JS}{SEARCH_JS}</script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
  onload="renderMathInElement(document.body, {{delimiters:[{{left:'$$',right:'$$',display:true}},{{left:'$',right:'$',display:false}}]}});"></script>
<script type="module">
  import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
  const t = document.documentElement.getAttribute('data-theme');
  const theme = (t === 'aurora' || t === 'slate' || t === 'navy') ? 'dark' : 'default';
  mermaid.initialize({{ startOnLoad: true, theme }});
</script>
</body>
</html>
"""
        (out_dir / out_name).write_text(page, encoding="utf-8")
        if is_glossary:
            glossary_card = (
                f'<a class="card" href="{html.escape(out_name, quote=True)}">'
                f'<div><span class="badge">词表</span>'
                f'<h2>课程术语表（Glossary）</h2>'
                f'<div class="meta">全课速查 · 收录 {len(glossary)} 个高频术语 · 悬停提示</div></div>'
                f'<span class="cta">打开速查 →</span></a>'
            )
            print(f"Built {out_name} ({len(glossary)} glossary entries)")
        else:
            cards.append(
                f'<a class="card" href="{html.escape(out_name, quote=True)}">'
                f'<div><span class="badge">{html.escape(num)}</span>'
                f'<h2>{html.escape(display_title.replace("（结构化精读）", ""))}</h2>'
                f'<div class="meta">{char_count:,} 字 · {img_count} 张核心 PPT</div></div>'
                f'<span class="cta">开始阅读 →</span></a>'
            )
            print(f"Built {out_name} ({len(toc)} TOC entries, {img_count} images)")

    index_js = "window.GSE_SEARCH_INDEX = " + json.dumps(search_index, ensure_ascii=False) + ";\n"
    (out_dir / "search-index.js").write_text(index_js, encoding="utf-8")
    print(f"Built search-index.js ({len(search_index)} sections)")

    if glossary_card:
        cards.append(glossary_card)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lecture_count = len(cards) - (1 if glossary_card else 0)
    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="ai">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生成式软件工程 · 本地电子书架</title>
<style>{THEMES_CSS}{INDEX_CSS}{SEARCH_CSS}{FOOTER_CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>生成式软件工程 · 精读电子书</h1>
      <div class="sub">正文严格忠于课堂实录与核心 PPT · 讲义增量与未讲页隔离在附录 · 已构建 {lecture_count} 讲</div>
    </div>
    <div class="header-actions">
      {SEARCH_BOX_HTML}
      {THEME_SELECT_HTML}
    </div>
  </header>
  <section class="grid">{"".join(cards)}</section>
  {FOOTER_HTML}
</div>
<script src="search-index.js"></script>
<script>
{THEME_JS}
{SEARCH_JS}
</script>
</body>
</html>
"""
    (out_dir / "index.html").write_text(index_html, encoding="utf-8")
    print(f"Built index.html ({len(cards)} cards) -> {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build local static videobook from notes/*.md")
    parser.add_argument("--site", metavar="DIR", help="Output a self-contained deployable site (copies assets/)")
    args = parser.parse_args()
    if args.site:
        build(pathlib.Path(args.site).resolve(), site_mode=True)
    else:
        build(BOOK_DIR, site_mode=False)
