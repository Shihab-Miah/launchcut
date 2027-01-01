"""CLI entrypoint for LaunchCut."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from launchcut import __version__
from launchcut.readme_parser import build_storyboard_from_readme, save_storyboard, validate_storyboard
from launchcut.themes import THEMES


def _cmd_init(args: argparse.Namespace) -> int:
    src = Path(args.source).resolve()
    readme = src / "README.md" if src.is_dir() else src
    if not readme.is_file():
        print(f"ERROR: Could not find README.md at {readme}", file=sys.stderr)
        return 2
    spec = build_storyboard_from_readme(
        readme,
        repo_dir=src if src.is_dir() else src.parent,
        theme=args.theme,
        mood=args.mood,
        aspect=args.aspect,
        author=args.author or "",
    )
    out = Path(args.out)
    save_storyboard(spec, out)
    errs = validate_storyboard(spec)
    print(f"Drafted {out} (aspect={args.aspect}, theme={args.theme}, mood={args.mood}, errors={len(errs)})")
    for e in errs:
        print(f"  WARN: {e}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    errs = validate_storyboard(spec)
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"PASS: {args.spec} is valid.")
    return 0


def _cmd_render(args: argparse.Namespace) -> int:
    from launchcut.renderer import render_reel

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    errs = validate_storyboard(spec)
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    res = render_reel(
        spec,
        Path(args.out),
        aspect_override=args.aspect,
        theme_override=args.theme,
        fast_preview=args.fast,
    )
    print(json.dumps(res, indent=2))
    return 0


def _cmd_sfx(args: argparse.Namespace) -> int:
    from launchcut.audio_engine import SFX_KINDS, generate_sfx_wav

    if args.kind == "all":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        for k in SFX_KINDS:
            p = generate_sfx_wav(k, out_dir / f"{k}.wav")
            print(f"{p.name}: {p.stat().st_size:,} bytes")
        return 0
    p = generate_sfx_wav(args.kind, Path(args.out), dur=args.dur)
    print(f"{p}: {p.stat().st_size:,} bytes")
    return 0


def _cmd_themes(_args: argparse.Namespace) -> int:
    from launchcut.audio_engine import SFX_KINDS

    print("Built-in themes:", ", ".join(THEMES.keys()), "(plus any custom theme JSON path)")
    print("Aspects:", "4:5 (1080x1350), 9:16 (1080x1920), 16:9 (1280x720)")
    print("Score moods:", "pulse, crisp, minimal")
    print("Standalone SFX:", ", ".join(SFX_KINDS), "| all")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="launchcut", description="Zero-API code-only launch video & procedural WAV SFX generator.")
    p.add_argument("--version", action="version", version=f"launchcut {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    ini = sub.add_parser("init", help="Draft reel.json from a local repo or README.md.")
    ini.add_argument("source", help="Repo folder or README.md path.")
    ini.add_argument("--out", default="reel.json")
    ini.add_argument("--theme", default="obsidian")
    ini.add_argument("--mood", choices=["pulse", "crisp", "minimal"], default="pulse")
    ini.add_argument("--aspect", choices=["4:5", "9:16", "16:9"], default="4:5")
    ini.add_argument("--author", default="")
    ini.set_defaults(func=_cmd_init)

    val = sub.add_parser("validate", help="Validate a reel.json storyboard.")
    val.add_argument("spec")
    val.set_defaults(func=_cmd_validate)

    ren = sub.add_parser("render", help="Render MP4 + cover thumbnail + QA contact sheet.")
    ren.add_argument("spec")
    ren.add_argument("--out", required=True)
    ren.add_argument("--aspect", choices=["4:5", "9:16", "16:9"])
    ren.add_argument("--theme")
    ren.add_argument("--fast", action="store_true", help="Fast half-res 24fps preview render.")
    ren.set_defaults(func=_cmd_render)

    sfx = sub.add_parser("sfx", help="Generate standalone 48 kHz stereo WAV SFX in code.")
    sfx.add_argument("kind", help="sub-drop | tick | thud | riser | chime | switch | whoosh | all")
    sfx.add_argument("--out", required=True)
    sfx.add_argument("--dur", type=float)
    sfx.set_defaults(func=_cmd_sfx)

    th = sub.add_parser("themes", help="List built-in themes, aspects, moods, and SFX kinds.")
    th.set_defaults(func=_cmd_themes)

    mc = sub.add_parser("mcp", help="Run LaunchCut as a pure-stdlib MCP stdio server.")
    mc.set_defaults(func=lambda _a: __import__("launchcut.mcp_server", fromlist=["run_mcp_stdio"]).run_mcp_stdio())
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
