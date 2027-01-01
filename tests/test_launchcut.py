"""Unit & integration tests for LaunchCut v1.0.0."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from launchcut.audio_engine import SFX_KINDS, generate_sfx_wav
from launchcut.physics import ArcLengthSpline, analytical_spring, get_easing
from launchcut.readme_parser import build_storyboard_from_readme, validate_storyboard
from launchcut.themes import load_theme


class TestLaunchCut(unittest.TestCase):
    def test_physics_spring_and_spline(self) -> None:
        self.assertAlmostEqual(analytical_spring(0.0, 0.0, 1.0, preset="silky"), 0.0, places=5)
        self.assertAlmostEqual(analytical_spring(5.0, 0.0, 1.0, preset="silky"), 1.0, places=3)
        ez = get_easing("arrival")
        self.assertGreater(ez(0.25), 0.25)
        sp = ArcLengthSpline([(0, 0), (50, 80), (120, 40)])
        p0, p1 = sp.sample(0.0), sp.sample(1.0)
        self.assertAlmostEqual(p0[0], 0.0, places=2)
        self.assertAlmostEqual(p1[0], 120.0, places=2)

    def test_readme_parser_and_validator(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "LICENSE").write_text("MIT", encoding="utf-8")
            (d / "app.py").write_text("print('hi')\n", encoding="utf-8")
            (d / "README.md").write_text(
                "# DemoTool\n\nFast local CLI that builds static reports cleanly.\n\n- Zero deps: runs anywhere\n- Fast check: under 10ms\n\n```bash\ndemotool scan --staged\n```\n",
                encoding="utf-8",
            )
            spec = build_storyboard_from_readme(d / "README.md", repo_dir=d)
            self.assertEqual(validate_storyboard(spec), [])
            self.assertEqual(spec["meta"]["title"], "DemoTool")
            self.assertEqual(len(spec["summary"]["cards"]), 4)

    def test_themes_and_sfx_wav(self) -> None:
        self.assertEqual(load_theme("obsidian").is_dark, True)
        self.assertEqual(load_theme("swiss").is_dark, False)
        with tempfile.TemporaryDirectory() as td:
            for k in SFX_KINDS:
                p = generate_sfx_wav(k, Path(td) / f"{k}.wav")
                self.assertGreater(p.stat().st_size, 1000)

    def test_mcp_stdio_protocol(self) -> None:
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_themes", "arguments": {}}},
        ]
        proc = subprocess.run(
            [sys.executable, "-m", "launchcut", "mcp"],
            input="\n".join(json.dumps(r) for r in reqs) + "\n",
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            check=True,
        )
        replies = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
        self.assertEqual(len(replies), 3)
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "launchcut")
        self.assertEqual(len(replies[1]["result"]["tools"]), 4)
        self.assertIn("obsidian", replies[2]["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
