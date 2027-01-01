"""Generate flat solid-color LaunchCut brand assets (Core + Studio Pro logos & hero banner)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
PRO_ASSETS = ROOT.parent / "LaunchCut_Studio_Pro" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
PRO_ASSETS.mkdir(parents=True, exist_ok=True)

F_INTER = ROOT / "fonts" / "Inter-Black.otf"
F_MONO = Path("/data/user/0/ai.antigem/files/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf")

CREAM = (245, 241, 232)
INK = (20, 23, 28)
EMERALD = (42, 168, 126)
CORAL = (224, 78, 56)
AMBER = (232, 172, 48)
SLATE = (48, 56, 68)


def _draw_logo(accent_cut: tuple[int, int, int], badge_text: str | None, out_path: Path) -> None:
    """512x512 solid screenprint clapperboard + play triangle with generous Agensi safe margins."""
    S = 2048
    img = Image.new("RGB", (S, S), CREAM)
    d = ImageDraw.Draw(img)

    pad = 310
    card = (pad, pad, S - pad, S - pad)
    d.rounded_rectangle(card, radius=210, fill=INK)

    # Top clapperbar stripe motif (solid angled geometric stripes)
    bar_y0, bar_y1 = pad + 92, pad + 265
    d.rounded_rectangle((pad + 100, bar_y0, S - pad - 100, bar_y1), radius=34, fill=SLATE)
    for sx in range(pad + 160, S - pad - 200, 220):
        d.polygon([(sx, bar_y1), (sx + 108, bar_y1), (sx + 188, bar_y0), (sx + 80, bar_y0)], fill=accent_cut)

    # Bold play triangle + audio waveform bars beside it
    d.polygon([(pad + 240, pad + 440), (pad + 240, pad + 1140), (pad + 860, pad + 790)], fill=EMERALD)

    # 3 crisp solid waveform bars centered beside play triangle (y center = pad + 790)
    yc = pad + 790
    wave = [(pad + 960, 210), (pad + 1090, 310), (pad + 1220, 155)]
    for wx, half_h in wave:
        d.rounded_rectangle((wx, yc - half_h, wx + 76, yc + half_h), radius=38, fill=CREAM if wx != pad + 1090 else accent_cut)

    if badge_text:
        fm = ImageFont.truetype(str(F_MONO), 108)
        d.rounded_rectangle((pad + 110, S - pad - 220, pad + 470, S - pad - 62), radius=36, fill=CREAM)
        d.text((pad + 158, S - pad - 202), badge_text, font=fm, fill=INK)

    logo = img.resize((512, 512), Image.LANCZOS)
    logo.save(out_path, optimize=True)


def build_hero_banner() -> None:
    W, H = 1280, 360
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for gx in range(40, W, 48):
        for gy in range(36, H, 48):
            d.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=(42, 49, 60))
    d.rectangle((0, 0, 18, H), fill=EMERALD)

    # Minimal playframe + waveform emblem on right
    d.rounded_rectangle((875, 62, 1200, 298), radius=24, fill=(28, 34, 44), outline=EMERALD, width=3)
    d.polygon([(958, 120), (958, 240), (1052, 180)], fill=EMERALD)
    for idx, hh in enumerate([52, 98, 68, 118, 44]):
        bx = 1078 + idx * 20
        d.rounded_rectangle((bx, 180 - hh // 2, bx + 11, 180 + hh // 2), radius=5, fill=AMBER if idx in (1, 3) else CREAM)

    f_tag = ImageFont.truetype(str(F_MONO), 18)
    f_title = ImageFont.truetype(str(F_INTER), 88)
    f_sub = ImageFont.truetype(str(F_MONO), 22)

    d.rounded_rectangle((72, 58, 456, 96), radius=19, fill=(24, 42, 36), outline=EMERALD, width=2)
    d.text((92, 67), "ZERO-API VIDEO · WAV SFX · MCP", font=f_tag, fill=(88, 214, 168))
    d.text((68, 120), "LaunchCut", font=f_title, fill=CREAM)
    d.text((74, 228), "README -> launch film + SFX in code.", font=f_sub, fill=(214, 220, 228))
    d.text((74, 268), "4:5 LinkedIn · 9:16 Shorts · 16:9 Show HN · 48 kHz WAV", font=f_tag, fill=(145, 158, 174))
    img.save(ASSETS / "hero_banner.png", optimize=True)


if __name__ == "__main__":
    _draw_logo(CORAL, None, ASSETS / "logo.png")
    _draw_logo(AMBER, "PRO", PRO_ASSETS / "logo_pro.png")
    build_hero_banner()
    for p in (ASSETS / "logo.png", ASSETS / "hero_banner.png", PRO_ASSETS / "logo_pro.png"):
        print(f"{p.name}: {p.stat().st_size:,} bytes")
