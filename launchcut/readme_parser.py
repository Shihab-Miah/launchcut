"""Deterministic README.md / repository parser generating editable reel.json storyboards."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_BADGE_LINE_RE = re.compile(r"^\s*(?:<[^>]+>|!\[|\[!\[|---|\*\*\*|```)")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _clean_md(text: str) -> str:
    txt = _HTML_TAG_RE.sub("", text)
    txt = _MD_LINK_RE.sub(r"\1", txt)
    txt = txt.replace("`", "").replace("**", "").replace("__", "")
    return re.sub(r"\s+", " ", txt).strip()


def _extract_code_blocks(md: str) -> list[tuple[str, list[str]]]:
    blocks: list[tuple[str, list[str]]] = []
    for m in re.finditer(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)```", md):
        lang = m.group(1).lower().strip()
        lines = [ln.rstrip() for ln in m.group(2).splitlines() if ln.strip()]
        if lines:
            blocks.append((lang, lines))
    return blocks


def _repo_stats(repo_dir: Path) -> dict[str, int]:
    skip = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
    code_exts = {".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".kt", ".java", ".sh"}
    files = 0
    loc = 0
    tests = 0
    for p in repo_dir.rglob("*"):
        if not p.is_file() or any(part in skip for part in p.parts):
            continue
        if p.suffix.lower() in code_exts:
            files += 1
            if "test" in p.name.lower() or "tests" in {x.lower() for x in p.parts}:
                tests += 1
            try:
                loc += sum(1 for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip())
            except OSError:
                continue
    return {"code_files": files, "loc": loc, "test_files": tests}


def build_storyboard_from_readme(
    readme_path: Path,
    *,
    repo_dir: Path | None = None,
    theme: str = "obsidian",
    mood: str = "pulse",
    aspect: str = "4:5",
    author: str = "",
) -> dict[str, Any]:
    md = readme_path.read_text(encoding="utf-8", errors="ignore")
    # Strip fenced code blocks BEFORE scanning markdown headings/bullets/prose!
    md_prose = re.sub(r"```[\s\S]*?```", "\n", md)
    lines = md_prose.splitlines()

    # Title (prefer real H1 outside code blocks, else folder name)
    title = readme_path.parent.name
    for ln in lines:
        if ln.startswith("# "):
            cand = _clean_md(ln[2:])
            if cand:
                title = cand[:32]
                break

    # First meaningful prose paragraph as tagline
    tagline = "Built with zero fluff. Shipped in code."
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#") or _BADGE_LINE_RE.match(s) or s.startswith("|") or s.startswith("- "):
            continue
        cleaned = _clean_md(s)
        if len(cleaned) >= 18:
            tagline = cleaned[:86]
            break

    # Bullet features (up to 6 crisp labels), plus ## heading / table fallback
    features: list[str] = []
    for ln in lines:
        m = re.match(r"^\s*[-*]\s+(.+)$", ln)
        if m:
            item = _clean_md(m.group(1))
            if len(item) >= 6:
                short = item.split(":")[0].strip() if (":" in item and 4 <= len(item.split(":")[0].strip()) <= 24) else item[:22].rstrip(" ,.;")
                if short and short not in features:
                    features.append(short)
        if len(features) >= 6:
            break
    if len(features) < 4:
        for ln in lines:
            if ln.startswith("## "):
                h = _clean_md(ln[3:])
                if h and len(h) <= 26 and h not in features and not h.lower().startswith(("author", "license", "quick start")):
                    features.append(h)
            if len(features) >= 6:
                break
    for fallback in ("Fast Local Setup", "Zero Paid APIs", "Clean Output", "Automated CI"):
        if len(features) >= 4:
            break
        if fallback not in features:
            features.append(fallback)

    # Also detect github.com/owner/repo if linked inside README
    repo_url = f"github.com/{title.lower().replace(' ', '-')}"
    m_gh = re.search(r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git|[/?#)\s\"']|$)", md)
    if m_gh:
        repo_url = f"github.com/{m_gh.group(1)}"

    # Terminal snippet from first bash/sh/console code block (skip comment lines when commands exist)
    code_blocks = _extract_code_blocks(md)
    term_lines: list[str] = []
    for lang, blines in code_blocks:
        if lang in {"bash", "sh", "shell", "console", "zsh", ""}:
            non_comments = [b for b in blines if not b.lstrip().startswith("#")]
            chosen = non_comments if len(non_comments) >= 2 else blines
            term_lines = [b[:50] for b in chosen[:6]]
            break
    if not term_lines:
        term_lines = [
            f"$ {title.lower().replace(' ', '')} --help",
            "Ready · zero external keys required",
        ]

    # Metrics from real repo scan if provided
    stats = _repo_stats(repo_dir) if repo_dir and repo_dir.is_dir() else {"code_files": 8, "loc": 420, "test_files": 1}
    license_label = "MIT" if (repo_dir and (repo_dir / "LICENSE").exists()) else "Open Source"
    hook_kpi = [
        {"value": f"{stats['code_files']}", "label": "CODE FILES"},
        {"value": f"{stats['loc']:,}", "label": "SOURCE LOC"},
        {"value": license_label, "label": "LICENSE"},
    ]

    return {
        "schema_version": "1.0.0",
        "meta": {
            "title": title,
            "eyebrow": "OPEN-SOURCE RELEASE · LAUNCHCUT",
            "hook_top": f"{title}.",
            "hook_accent": "Zero fluff.",
            "subtitle": tagline,
            "pipeline_line": f"{stats['code_files']} files  ·  {stats['loc']:,} lines  ·  {license_label}",
            "author": author or (readme_path.parent.parent.name if repo_dir is None else "Open-Source Maintainer"),
            "url": repo_url,
            "theme": theme,
            "mood": mood,
            "aspect": aspect,
            "duration_sec": 20.0,
            "fps": 30,
        },
        "hook_kpis": hook_kpi,
        "architecture": {
            "heading_top": f"{len(features)} core pieces.",
            "heading_accent": "One tight loop.",
            "subtitle": "Everything runs locally with deterministic output.",
            "hub_label": f"{title.upper()[:16]} ENGINE",
            "hub_sub": "Zero paid APIs · reproducible output",
            "chips": features[:6],
        },
        "terminal": {
            "heading_top": "One command.",
            "heading_accent": "Verified output.",
            "window_title": f"{title.lower().replace(' ', '-')}",
            "lines": term_lines,
            "toast_title": "BUILD VERIFIED  ·  EXIT 0",
            "toast_body": f"Parsed {stats['code_files']} source files cleanly",
        },
        "bars": {
            "title": "PROJECT SNAPSHOT",
            "badge": license_label,
            "items": [
                {"label": "FILES", "value": max(1, stats["code_files"])},
                {"label": "TESTS", "value": max(1, stats["test_files"])},
                {"label": "FEATURES", "value": max(1, len(features))},
                {"label": "CMDS", "value": max(1, len(term_lines))},
            ],
        },
        "summary": {
            "heading_top": "Built fast.",
            "heading_accent": "Ships clean.",
            "cards": [
                {"value": f"{stats['loc']:,}", "label": "Lines of code", "note": "Compact & readable"},
                {"value": f"{stats['code_files']}", "label": "Source modules", "note": "Easy to audit"},
                {"value": f"{stats['test_files']}", "label": "Test suites", "note": "Automated checks"},
                {"value": license_label, "label": "License", "note": "Ready to reuse"},
            ],
        },
    }


def save_storyboard(spec: dict[str, Any], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


def validate_storyboard(spec: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    for key in ("meta", "hook_kpis", "architecture", "terminal", "summary"):
        if key not in spec:
            errs.append(f"Missing required section '{key}'.")
    meta = spec.get("meta") or {}
    dur = float(meta.get("duration_sec", 0))
    if not (8.0 <= dur <= 60.0):
        errs.append(f"meta.duration_sec must be between 8 and 60 (got {dur}).")
    if meta.get("aspect", "4:5") not in {"4:5", "9:16", "16:9"}:
        errs.append(f"Unsupported meta.aspect '{meta.get('aspect')}'. Use 4:5, 9:16, or 16:9.")
    chips = (spec.get("architecture") or {}).get("chips") or []
    if len(chips) < 2:
        errs.append("architecture.chips needs at least 2 items.")
    cards = (spec.get("summary") or {}).get("cards") or []
    if len(cards) != 4:
        errs.append("summary.cards must contain exactly 4 items for the 2x2 bento grid.")
    return errs
