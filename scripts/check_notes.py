#!/usr/bin/env python3
"""Zero-dependency validator for notes/*.md and notes/assets/ against SKILL.md rules."""

from __future__ import annotations

import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_book

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "notes"
ASSETS_DIR = NOTES_DIR / "assets"

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Windows local path", re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")),
    ("Unix home path", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9_.-]+")),
    ("Private raw/ reference", re.compile(r"(?<![A-Za-z0-9_])raw/", re.IGNORECASE)),
    (
        "Private intermediate filename",
        re.compile(
            r"bili_subtitle_ai_zh|transcript_bili_raw|transcript_raw|ninzeige_|slides\d+_extracted|dashboard\.toml",
            re.IGNORECASE,
        ),
    ),
    ("<details> HTML tag", re.compile(r"</?details\b", re.IGNORECASE)),
]

IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
TS_RE = re.compile(r"\b\d{2}:\d{2}:\d{2}\b")
TS_START_RE = re.compile(r"\b(\d{2}):(\d{2}):(\d{2})\b")
BILI_TS_URL_RE = re.compile(r"^https://www\.bilibili\.com/video/BV[0-9A-Za-z]+/\?t=(\d+)$")


def extract_heading_ids(raw: str) -> set[str]:
    """Compute heading IDs matching build_book.md_to_html()."""
    ids: set[str] = set()
    in_code = False
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if not hm:
            continue
        raw_h = hm.group(2).strip()
        plain_h = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\([^)]+\)", r"\1", raw_h)
        plain_h = re.sub(r"[`*_]", "", plain_h).strip()
        toc_h = re.sub(
            r"(?:[\s、，,]+\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?)+\s*$",
            "",
            plain_h,
        ).strip()
        ids.add(build_book.slugify(toc_h or plain_h))
    return ids


def strip_code_blocks(text: str) -> str:
    """Remove fenced code blocks and inline code spans for prose-level checks."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", "", text)
    return text


def validate_notes(
    notes_dir: pathlib.Path = NOTES_DIR,
    root_dir: pathlib.Path | None = None,
) -> tuple[list[str], list[str], int, int]:
    """Validate notes/*.md and notes/assets/ against SKILL.md rules."""
    errors: list[str] = []
    warnings: list[str] = []
    base_root = root_dir if root_dir is not None else notes_dir.parent
    assets_dir = notes_dir / "assets"

    if not notes_dir.exists():
        return [f"notes directory not found: {notes_dir}"], [], 0, 0

    md_files = sorted(notes_dir.glob("*.md"))
    if not md_files:
        return [f"no markdown files found under {notes_dir}"], [], 0, 0

    raw_by_file: dict[pathlib.Path, str] = {}
    heading_ids_by_file: dict[pathlib.Path, set[str]] = {}
    for md_path in md_files:
        raw = md_path.read_text(encoding="utf-8")
        resolved = md_path.resolve()
        raw_by_file[resolved] = raw
        heading_ids_by_file[resolved] = extract_heading_ids(raw)

    referenced_assets: set[pathlib.Path] = set()

    for md_path in md_files:
        resolved_md = md_path.resolve()
        rel_md = md_path.relative_to(base_root).as_posix()
        raw = raw_by_file[resolved_md]
        lines = raw.splitlines()
        is_glossary = md_path.stem == "glossary"

        # 1. Forbidden patterns (line-by-line for accurate reporting)
        for lineno, line in enumerate(lines, start=1):
            for label, pat in FORBIDDEN_PATTERNS:
                if pat.search(line):
                    errors.append(f"{rel_md}:{lineno}: forbidden {label}: {line.strip()[:120]}")

        # 2. Image references must exist, be non-empty, and encode spaces
        for lineno, line in enumerate(lines, start=1):
            for match in IMG_RE.finditer(line):
                src = match.group(1).strip()
                if " " in src and not (src.startswith("<") and src.endswith(">")):
                    errors.append(f"{rel_md}:{lineno}: unencoded space in image URL: {src}")
                if src.startswith(("http://", "https://")):
                    continue
                img_path = (notes_dir / urllib.parse.unquote(src)).resolve()
                if not img_path.exists():
                    errors.append(f"{rel_md}:{lineno}: missing image: {src}")
                elif img_path.stat().st_size == 0:
                    errors.append(f"{rel_md}:{lineno}: empty image file: {src}")
                else:
                    referenced_assets.add(img_path)

        # 2b. Check markdown links for unencoded spaces, dead self-anchors, and cross-file .md links
        prose = strip_code_blocks(raw)
        heading_ids = heading_ids_by_file[resolved_md]
        for match in MD_LINK_RE.finditer(prose):
            label, url = match.group(1), match.group(2).strip()
            if " " in url and not (url.startswith("<") and url.endswith(">")):
                errors.append(f"{rel_md}: unencoded space in link URL: [{label}]({url})")
            if url.startswith("#"):
                target_id = build_book.slugify(urllib.parse.unquote(url[1:]))
                if target_id not in heading_ids:
                    errors.append(f"{rel_md}: dead internal anchor '{url}' (resolved id '{target_id}')")
            elif not url.startswith(("http://", "https://", "mailto:")):
                target_part, has_frag, frag = url.partition("#")
                if target_part.endswith(".md"):
                    target_path = (md_path.parent / urllib.parse.unquote(target_part)).resolve()
                    if not target_path.exists():
                        errors.append(f"{rel_md}: missing linked markdown file '{url}'")
                    elif has_frag and frag:
                        target_ids = heading_ids_by_file.get(target_path)
                        if target_ids is None:
                            target_ids = extract_heading_ids(target_path.read_text(encoding="utf-8"))
                        target_id = build_book.slugify(urllib.parse.unquote(frag))
                        if target_id not in target_ids:
                            errors.append(
                                f"{rel_md}: dead cross-file anchor '{url}' (resolved id '{target_id}')"
                            )

        # 3. Timestamp links check (skip glossary)
        if not is_glossary:
            for match in MD_LINK_RE.finditer(prose):
                label, url = match.group(1), match.group(2).strip()
                if TS_RE.search(label):
                    # Skip the video duration line in 资料来源
                    if "回放" in label:
                        continue
                    bili_m = BILI_TS_URL_RE.match(url)
                    if not bili_m:
                        errors.append(
                            f"{rel_md}: timestamp link does not match Bilibili ?t=<sec> format: [{label}]({url})"
                        )
                    else:
                        ts_m = TS_START_RE.search(label)
                        if ts_m:
                            expected_t = int(ts_m.group(1)) * 3600 + int(ts_m.group(2)) * 60 + int(ts_m.group(3))
                            actual_t = int(bili_m.group(1))
                            if abs(expected_t - actual_t) > 2:
                                errors.append(
                                    f"{rel_md}: timestamp ?t={actual_t} mismatches '{ts_m.group(0)}' (expected {expected_t})"
                                )

            # Check for unlinked bare timestamps outside markdown links & code
            no_links = MD_LINK_RE.sub("", prose)
            for match in TS_RE.finditer(no_links):
                snippet = no_links[max(0, match.start() - 12) : match.end() + 12].replace("\n", " ")
                warnings.append(f"{rel_md}: unlinked timestamp '{match.group(0)}' near '{snippet.strip()}'")

        # 4. Asset folder naming check for all lectures
        lec_m = re.match(r"^(\d+)_(.+)$", md_path.stem)
        if lec_m:
            expected_dir = assets_dir / md_path.stem
            if not expected_dir.exists():
                errors.append(f"{rel_md}: expected asset dir notes/assets/{md_path.stem}/ not found")

            # 4b. Header template consistency check across all lectures
            norm = raw.replace("\r\n", "\n")
            ov_m = re.search(r"(?m)^> \*\*本讲概述\*\*\n((?:>.*(?:\n|$))+)", norm)
            if not ov_m or not re.match(r"^> (?![-*]\s|\d+\.\s)\S", ov_m.group(1)):
                errors.append(
                    f"{rel_md}: header overview must start with '> **本讲概述**\\n> <summary line>' (non-list line)"
                )
            else:
                ov_block = ov_m.group(1)
                if re.search(r"(?m)^>\s*\d+\.\s", ov_block):
                    errors.append(
                        f"{rel_md}: header overview must not use numbered lists (use '> - ' bullets instead)"
                    )
                if re.search(r"(?m)^>\s{2,}[-*]\s", ov_block):
                    errors.append(
                        f"{rel_md}: header overview must use flat '> - ' bullets (no nested lists)"
                    )
                if not re.search(r"(?m)^>\s*[-*]\s+", ov_block):
                    errors.append(
                        f"{rel_md}: header overview must include '> - **锚点**：...' bullet points after an empty '>' line"
                    )
                else:
                    if not re.search(r"(?m)^>\s*\n>\s*[-*]\s+", ov_block):
                        errors.append(
                            f"{rel_md}: header overview must separate summary and '> - ' list with an empty '>' line"
                        )
                    for b_line in re.findall(r"(?m)^>\s*[-*]\s+.*$", ov_block):
                        if not re.match(r"^>\s*[-*]\s+\*\*[^*]+\*\*[：:]", b_line):
                            errors.append(
                                f"{rel_md}: header overview bullet must start with bold anchor '> - **锚点**：...': {b_line[:60]}"
                            )
                    ov_plain = re.sub(r"[`*]", "", re.sub(r"(?m)^>\s?", "", ov_block))
                    ov_net_len = len(re.sub(r"\s+", "", ov_plain))
                    if ov_net_len > 550:
                        warnings.append(
                            f"{rel_md}: bullet-list overview is {ov_net_len} chars (> 550); consider tightening"
                        )
            if not re.search(r"(?m)^- \*\*资料来源\*\*：\s*$", norm):
                errors.append(f"{rel_md}: header must include '- **资料来源**：' (with Chinese colon)")
            if not re.search(r"(?m)^---\n\n## 章节导航\s*$", norm):
                errors.append(f"{rel_md}: header must include '---' separator before '## 章节导航'")

    # 5. Orphaned images check under notes/assets/
    if assets_dir.exists():
        for img_file in sorted(assets_dir.rglob("*")):
            if img_file.is_file() and img_file.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                if img_file.resolve() not in referenced_assets:
                    rel_img = img_file.relative_to(base_root).as_posix()
                    errors.append(f"Orphaned asset (not referenced by any notes/*.md): {rel_img}")

    return errors, warnings, len(md_files), len(referenced_assets)


def main() -> int:
    errors, warnings, md_count, asset_count = validate_notes(NOTES_DIR, ROOT)

    # Report
    print(f"Checked {md_count} markdown file(s), {asset_count} referenced image(s).")
    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings:
            print(f"  [WARN] {w}")
    if errors:
        print(f"\nErrors ({len(errors)}):")
        for e in errors:
            print(f"  [FAIL] {e}")
        return 1

    print("All required SKILL.md checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
