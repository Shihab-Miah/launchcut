---
name: launchcut
description: Turn any GitHub repository, README.md, or product spec into a crisp launch video (4:5 LinkedIn/IG, 9:16 Shorts/Reels/TikTok, 16:9 Show HN/YouTube) plus standalone 48 kHz stereo WAV sound effects — completely in code using Python, Pillow, NumPy, SciPy, and FFmpeg with zero paid video or audio APIs. Includes a pure-stdlib MCP stdio server.
author: Shihab Miah
homepage: https://github.com/Shihab-Miah/launchcut
version: 1.0.0
license: MIT
---

# LaunchCut (`v1.0.0`)

Most launch videos either require hours in a timeline editor or burn credits on video/audio APIs. **LaunchCut** renders crisp 5-act kinetic product videos (Hook + 3D orbital visual, Architecture spline flow, Typing terminal, Proof bar chart, 2×2 bento summary) and **broadcast-mastered `48 kHz` stereo SFX/scores (`-16 LUFS`, `-1.5 dBTP`)** directly from a `README.md` or editable `reel.json` spec — **zero paid APIs, zero Audio AI, zero headless browser**.

**Created by:** Shihab Miah (`https://github.com/Shihab-Miah`)

## Bundled Files

- `launchcut/` — Complete Python engine (`physics.py`, `themes.py`, `readme_parser.py`, `audio_engine.py`, `renderer.py`, `mcp_server.py`, `cli.py`).
- `fonts/` — Bundled `Inter-Black.otf` & `Inter-ExtraBold.otf` (SIL Open Font License).
- `tests/` — Unit & MCP protocol test suite.

## Workflow (3 Commands)

```bash
# 1. Draft an editable reel.json straight from any local repo or README.md
python3 -m launchcut init . --out reel.json --theme obsidian --aspect 4:5

# 2. Customize copy/numbers if desired, then validate
python3 -m launchcut validate reel.json

# 3. Render MP4 + cover thumbnail PNG + 3x2 QA contact sheet PNG
python3 -m launchcut render reel.json --out launch.mp4
```

Use `--fast` for rapid half-res `24 fps` previews while iterating on copy, and `--aspect 9:16` / `16:9` / `4:5` or `--theme swiss` to switch output formats instantly.

## Standalone Code-Only WAV SFX (`launchcut sfx`)

Generate clean `48 kHz` stereo WAV assets on disk with zero copyrighted samples:

```bash
python3 -m launchcut sfx all --out ./sfx/
python3 -m launchcut sfx whoosh --out ./sfx/cut_whoosh.wav --dur 0.42
```

Available SFX: `sub-drop`, `tick`, `thud`, `riser`, `chime`, `switch`, `whoosh`.

## MCP Server (Claude Code / Cursor / Codex / AntiGem)

Run `python3 -m launchcut mcp` for 4 stdio tools:
- `draft_storyboard`
- `render_sfx`
- `list_themes`
- `render_reel`

## Quality Check Before Sharing

1. Inspect the generated `*_qa.png` 3×2 contact sheet to confirm zero clipped headlines or overflowing terminal lines.
2. Verify codec & duration with `ffprobe`.
3. Deliver both the MP4 and `*_thumb.png` cover thumbnail.

## Creator Credit

Built with **LaunchCut** by **Shihab Miah** (`https://github.com/Shihab-Miah`).
