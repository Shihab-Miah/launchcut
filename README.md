<p align="center">
  <img src="assets/hero_banner.png" alt="LaunchCut — README to launch video + WAV SFX in code" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-14171C?style=flat-square&logo=python&logoColor=34D399" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/APIs-0%20required-2AA87E?style=flat-square" alt="Zero Paid APIs">
  <img src="https://img.shields.io/badge/aspects-4%3A5%20%7C%209%3A16%20%7C%2016%3A9-14171C?style=flat-square" alt="Multi-Aspect">
  <img src="https://img.shields.io/badge/audio-48kHz%20%7C%20--16%20LUFS-E8AC30?style=flat-square" alt="48kHz Audio">
  <a href="https://github.com/Shihab-Miah/launchcut/releases/tag/v1.0.0"><img src="https://img.shields.io/badge/demo_film-20s_MP4-34D399?style=flat-square" alt="Watch 20s Demo Film"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F5F1E8?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <a href="https://github.com/Shihab-Miah/launchcut/releases/tag/v1.0.0"><strong>Watch the 20s 1080×1350 Demo Film (Release v1.0.0) →</strong></a>
</p>

<table>
  <tr>
    <td width="50%"><img src="assets/showcase/demo_01_multidevice.png" alt="Multi-device 4:5, 9:16, 16:9 LaunchCut outputs"></td>
    <td width="50%"><img src="assets/showcase/demo_02_audio_sfx.png" alt="Procedural 48 kHz waveform and 7 WAV SFX generators"></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/showcase/demo_03_themes.png" alt="2 Free and 5 Studio Pro editorial themes"></td>
    <td width="50%"><img src="assets/showcase/demo_04_cli_mcp.png" alt="CLI workflow, MCP stdio config, and green CI"></td>
  </tr>
</table>

Turn any GitHub repo, `README.md`, or product JSON spec into a **multi-aspect launch video (`4:5`, `9:16`, `16:9`)** with **frame-locked procedural `48 kHz` stereo SFX & music** — completely in Python + FFmpeg.

No After Effects. No headless Chrome. No paid video credits. No audio AI subscriptions.

- **5 kinetic acts:** Hook + 3D-projected orbital radar, Architecture spline flow (`ArcLengthSpline`), Typing terminal + confirm toast, Animated bar chart, and 2×2 bento lockup.
- **Real motion physics:** Analytical damped springs & Newton-Raphson cubic-bezier easing (reusing math from [FluidFrame Motion Studio](https://github.com/Shihab-Miah/fluidframe-motion-studio)), locked `225°` lighting, 2-layer tinted shadows, quarter-res Gaussian bloom, and anti-banding film grain.
- **Standalone WAV SFX generator:** `launchcut sfx all --out ./sfx/` builds `sub-drop`, `tick`, `thud`, `riser`, `chime`, `switch`, and `whoosh` purely with NumPy/SciPy.
- **Pure-stdlib MCP server:** `draft_storyboard`, `render_sfx`, `list_themes`, and `render_reel` over stdio JSON-RPC 2.0.

---

## Quick Start

Requires **Python 3.10+**, **FFmpeg**, `pillow`, `numpy`, and `scipy`.

```bash
git clone https://github.com/Shihab-Miah/launchcut.git
cd launchcut
pip install -e .

# 1. Draft an editable reel.json from any repo or README
launchcut init /path/to/your-repo --out reel.json --theme obsidian --aspect 4:5

# 2. Fast half-res preview while tweaking copy
launchcut render reel.json --fast --out preview.mp4

# 3. Full crisp render (+ hero thumbnail PNG + 3x2 QA contact sheet PNG)
launchcut render reel.json --theme swiss --aspect 16:9 --out launch.mp4

# Bonus: generate standalone local 48 kHz stereo WAV SFX
launchcut sfx all --out ./sfx/
```

---

## Built-In Options

| Setting | Choices |
|---|---|
| `--aspect` | `4:5` (`1080×1350` LinkedIn/IG), `9:16` (`1080×1920` Shorts/Reels/TikTok), `16:9` (`1280×720` Show HN/YouTube/Product Hunt) |
| `--theme` | `obsidian` (dark emerald/amber), `swiss` (cream/charcoal/vermilion), or path to any custom theme JSON |
| `--mood` | `pulse` (`110 BPM` D-minor), `crisp` (`118 BPM` F-major), `minimal` (ambient bed + SFX only) |
| `sfx` | `sub-drop`, `tick`, `thud`, `riser`, `chime`, `switch`, `whoosh`, `all` |

---

## MCP Config (Claude Code / Cursor / Codex / AntiGem)

```json
{
  "mcpServers": {
    "launchcut": {
      "command": "python3",
      "args": ["-m", "launchcut", "mcp"]
    }
  }
}
```

---

## Optional Studio Pro Pack

The entire Python engine, CLI, MCP server, both built-in themes, all 3 aspect ratios, and all 7 WAV SFX generators are **free forever under MIT**. If you want **5 additional editorial theme JSONs** (`blueprint`, `crimson-press`, `matcha`, `solar`, `slate-mono`) plus ready-made storyboard templates (`show-hn-16x9`, `linkedin-4x5`, `shorts-9x16`, `changelog-digest`) and an isolated QA checklist, check out **LaunchCut Studio Pro** on [Agensi](https://www.agensi.io/creators/shihab-miah).

## Fonts & License
- Code: MIT License (`Copyright 2027 Shihab Miah`).
- Bundled `Inter-Black.otf` & `Inter-ExtraBold.otf`: SIL Open Font License 1.1.

Built by **Shihab Miah** — Global IT Engineering student at Kyungsung University (Busan, South Korea).
