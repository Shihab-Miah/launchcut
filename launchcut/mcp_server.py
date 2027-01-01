"""Pure Python stdlib MCP stdio server (JSON-RPC 2.0) for LaunchCut."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from launchcut import __version__
from launchcut.audio_engine import SFX_KINDS, generate_sfx_wav
from launchcut.readme_parser import build_storyboard_from_readme, save_storyboard, validate_storyboard
from launchcut.renderer import render_reel
from launchcut.themes import THEMES

TOOLS: list[dict[str, Any]] = [
    {
        "name": "draft_storyboard",
        "description": "Parse a local repository or README.md into an editable reel.json storyboard for LaunchCut.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Directory containing README.md."},
                "out_path": {"type": "string", "default": "reel.json"},
                "theme": {"type": "string", "default": "obsidian"},
                "aspect": {"type": "string", "enum": ["4:5", "9:16", "16:9"], "default": "4:5"},
                "mood": {"type": "string", "enum": ["pulse", "crisp", "minimal"], "default": "pulse"},
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "render_sfx",
        "description": "Generate a clean standalone 48 kHz stereo WAV sound effect purely in code (no Audio AI APIs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(SFX_KINDS)},
                "out_path": {"type": "string"},
                "duration_sec": {"type": "number"},
            },
            "required": ["kind", "out_path"],
        },
    },
    {
        "name": "list_themes",
        "description": "List built-in LaunchCut visual themes and available SFX kinds.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "render_reel",
        "description": "Render an MP4 launch video, hero thumbnail PNG, and QA contact sheet PNG from a reel.json storyboard.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec_path": {"type": "string"},
                "out_mp4": {"type": "string"},
                "aspect": {"type": "string", "enum": ["4:5", "9:16", "16:9"]},
                "theme": {"type": "string"},
                "fast_preview": {"type": "boolean", "default": False},
            },
            "required": ["spec_path", "out_mp4"],
        },
    },
]


def _handle_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "draft_storyboard":
        repo = Path(str(args["repo_path"])).resolve()
        readme = repo / "README.md" if repo.is_dir() else repo
        if not readme.is_file():
            raise ValueError(f"README.md not found at {readme}")
        spec = build_storyboard_from_readme(
            readme,
            repo_dir=repo if repo.is_dir() else repo.parent,
            theme=str(args.get("theme", "obsidian")),
            mood=str(args.get("mood", "pulse")),
            aspect=str(args.get("aspect", "4:5")),
        )
        out = Path(str(args.get("out_path", "reel.json")))
        save_storyboard(spec, out)
        return {"saved": str(out), "errors": validate_storyboard(spec), "meta": spec["meta"]}

    if name == "render_sfx":
        out = generate_sfx_wav(str(args["kind"]), Path(str(args["out_path"])), dur=args.get("duration_sec"))
        return {"wav": str(out), "bytes": out.stat().st_size}

    if name == "list_themes":
        return {"themes": list(THEMES.keys()), "sfx_kinds": list(SFX_KINDS), "aspects": ["4:5", "9:16", "16:9"]}

    if name == "render_reel":
        spec_path = Path(str(args["spec_path"]))
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        errs = validate_storyboard(spec)
        if errs:
            raise ValueError("Invalid storyboard: " + "; ".join(errs))
        return render_reel(
            spec,
            Path(str(args["out_mp4"])),
            aspect_override=args.get("aspect"),
            theme_override=args.get("theme"),
            fast_preview=bool(args.get("fast_preview", False)),
        )

    raise ValueError(f"Unknown tool: {name}")


def _send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def run_mcp_stdio() -> int:
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}
        if req_id is None:
            continue
        try:
            if method == "initialize":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "launchcut", "version": __version__}}})
            elif method == "tools/list":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
            elif method == "tools/call":
                res = _handle_tool(str(params.get("name", "")), params.get("arguments") or {})
                _send({"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}})
            elif method == "ping":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {}})
            else:
                _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})
        except Exception as exc:
            _send({"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}]}})
    return 0
